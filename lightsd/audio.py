"""Audio sources that produce AudioFeatures for the engine.

- NullAudio:      silence (no mic, or audio disabled)
- SyntheticSource: fake 120 BPM music in real time (testing)
- LiveAudio:      PyAudio capture -> numpy FFT bands -> beats from madmom (RNN + DBN, falls back
                  to aubio tempo) and onsets from aubio
- FileAudio:      an MP3 (decoded by mpg123) fed through the same analysis in real time,
                  optionally played out of the Pi's audio jack in sync ("simulated mic")

The engine calls source.features() once per frame. Beat/onset are latched by
the capture thread and reported True exactly once, on the next frame.
"""
from __future__ import annotations

import logging
import subprocess
import threading
import time

import numpy as np

from .sdk.audio import NUM_BANDS, AudioFeatures, SyntheticAudio

log = logging.getLogger("lightsd.audio")


class NullAudio:
    name = "none"

    def start(self):
        pass

    def stop(self):
        pass

    def features(self) -> AudioFeatures:
        return AudioFeatures()

    def status(self) -> dict:
        return {"source": self.name, "active": False}


class SyntheticSource(NullAudio):
    name = "synthetic"

    def __init__(self, bpm: float = 120.0):
        self._synth = SyntheticAudio(bpm)
        self._t0 = time.monotonic()

    def features(self) -> AudioFeatures:
        return self._synth.features(time.monotonic() - self._t0)

    def status(self) -> dict:
        return {"source": self.name, "active": True, "bpm": self._synth.bpm}


class MadmomBeats:
    """Causal neural beat tracker (madmom online LSTM + DBN), fed with arbitrary-sized blocks.

    Runs at madmom's native 100 frames/s (hop 441 @ 44.1 kHz) on a sliding 2048-sample window.
    One LSTM model costs ~4-5 ms per frame on the Orange Pi 3 LTS (~45% of one core).
    """
    HOP, FRAME, FPS = 441, 2048, 100

    def __init__(self, models: int = 1, min_bpm: float = 60, max_bpm: float = 190):
        import warnings
        warnings.filterwarnings("ignore", module="madmom")
        from madmom.features.beats import DBNBeatTrackingProcessor, RNNBeatProcessor
        from madmom.models import BEATS_LSTM
        self._rnn = RNNBeatProcessor(online=True, nn_files=BEATS_LSTM[:max(1, models)],
                                     origin="stream", num_frames=1)
        self._dbn = DBNBeatTrackingProcessor(online=True, fps=self.FPS, min_bpm=min_bpm, max_bpm=max_bpm)
        self._buf = np.zeros(self.FRAME, dtype=np.float32)
        self._pending = np.zeros(0, dtype=np.float32)
        self.bpm = 0.0
        self.activation = 0.0

    def __call__(self, block: np.ndarray) -> bool:
        """Feed audio (float -1..1); True if a beat was detected in this block."""
        self._pending = np.concatenate([self._pending, block * 32768.0])   # model expects int16 scale
        beat = False
        while len(self._pending) >= self.HOP:
            step, self._pending = self._pending[:self.HOP], self._pending[self.HOP:]
            self._buf = np.concatenate([self._buf[self.HOP:], step])
            act = np.atleast_1d(self._rnn.process(self._buf, reset=False))
            self.activation = float(act[0])
            if len(self._dbn.process_online(act, reset=False)):
                beat = True
                self.bpm = float(self._dbn.tempo)
        return beat


class BeatClock:
    """Turns late beat reports from a tracker into on-time beats by predicting ahead.

    A causal tracker only knows a beat happened `latency` seconds after it did. Each report
    re-anchors a clock (true beat = report - latency); beats are fired when the clock says the
    next one is due, so the lights land on the beat instead of behind it. The clock coasts for a
    few beats if reports stop (fills, breaks) and then goes quiet.
    """

    def __init__(self, latency: float = 0.0, coast_beats: float = 3.0):
        self.latency = latency
        self.coast = coast_beats
        self.next = 0.0          # predicted time of the next beat (0 = not locked)
        self.period = 0.0
        self.last_fire = -1e9
        self.last_report = -1e9

    def update(self, now: float, reported: bool, bpm: float) -> bool:
        if reported and 40 <= bpm <= 220:
            self.period = 60.0 / bpm
            true_t = now - self.latency
            self.last_report = now
            nxt = true_t + self.period
            while nxt <= now:                      # latency longer than a beat: skip ahead
                nxt += self.period
            self.next = nxt
            # first beat after locking (or after a gap): nothing was predicted for it, fire now
            if now - self.last_fire > 0.6 * self.period:
                self.last_fire = now
                return True
            return False
        if self.next and now >= self.next:
            if now - self.last_report > self.coast * self.period:
                self.next = 0.0                    # lost the music: stop inventing beats
                return False
            self.next += self.period
            if now - self.last_fire > 0.5 * self.period:
                self.last_fire = now
                return True
        return False


class _MadmomTempo:
    """Adapts MadmomBeats to aubio.tempo's call shape: tempo(block)[0], tempo.get_bpm()."""

    LATENCY = 0.0    # measured on the Pi: online LSTM+DBN reports land within ~10 ms of the kick

    def __init__(self, mm: MadmomBeats, rate: int):
        self.mm = mm
        self.clock = BeatClock(self.LATENCY)
        self.t = 0.0                              # audio-stream time, advances with each block
        self.rate = rate

    def __call__(self, block):
        self.t += len(block) / self.rate
        return (self.clock.update(self.t, self.mm(block), self.mm.bpm),)

    def get_bpm(self):
        return self.mm.bpm


class LiveAudio(NullAudio):
    name = "live"
    HOP = 512
    WIN = 2048
    BAND_LO_HZ = 40.0
    BAND_HI_HZ = 16000.0
    GATE = 1e-4  # RMS below this is treated as silence

    def __init__(self, device: str | None = None, rate: int = 44100, gate: float | None = None,
                 beats: str = "madmom"):
        self.device_hint = device
        self.beat_engine = beats       # "madmom" (neural, preferred) or "aubio"
        self.beat_backend = None       # what is actually running
        self.rate = rate
        self.gate = self.GATE if gate is None else float(gate)   # mic hiss level to treat as silence
        self._lock = threading.Lock()
        self._running = False
        self._thread = None
        self._error: str | None = None
        self.device_name: str | None = None
        self._buf = np.zeros(self.WIN, dtype=np.float32)
        self._win = np.hanning(self.WIN).astype(np.float32)
        freqs = np.fft.rfftfreq(self.WIN, 1.0 / rate)
        edges = np.geomspace(self.BAND_LO_HZ, self.BAND_HI_HZ, NUM_BANDS + 1)
        self._band_idx = [np.where((freqs >= lo) & (freqs < hi))[0] for lo, hi in zip(edges, edges[1:])]
        self._peaks = np.full(NUM_BANDS, 1e-3)
        self._level_peak = 1e-3
        self._bands = np.zeros(NUM_BANDS)
        self._level = 0.0
        self._beats = 0
        self._onsets = 0
        self._seen_beats = 0
        self._seen_onsets = 0
        self._last_beat_t = 0.0
        self._bpm = 0.0
        self._energy_avg = 0.0
        self._rms = 0.0        # raw input level (smoothed), for tuning the gate

    # ---- lifecycle -------------------------------------------------------
    def start(self):
        self._running = True
        self._thread = threading.Thread(target=self._run, name="audio", daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False

        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(timeout=2)

    def _open_stream(self):
        import pyaudio  # imported lazily: optional dependency
        pa = pyaudio.PyAudio()
        index = None
        for i in range(pa.get_device_count()):
            info = pa.get_device_info_by_index(i)
            if info.get("maxInputChannels", 0) < 1:
                continue
            if self.device_hint is None or self.device_hint.lower() in info["name"].lower():
                index, self.device_name = i, info["name"]
                break
        if index is None:
            pa.terminate()
            raise RuntimeError(f"no audio input device matching {self.device_hint!r}")
        for channels in (1, 2):
            try:
                stream = pa.open(format=pyaudio.paFloat32, channels=channels, rate=self.rate, input=True,
                                 input_device_index=index, frames_per_buffer=self.HOP)
                return pa, stream, channels
            except Exception:  # noqa: BLE001 - some devices are stereo-only
                continue
        pa.terminate()
        raise RuntimeError(f"could not open {self.device_name!r} at {self.rate} Hz")

    def _run(self):
        while self._running:
            try:
                pa, stream, channels = self._open_stream()
            except Exception as e:  # noqa: BLE001
                if str(e) != self._error:  # log once per distinct problem, keep retrying quietly
                    log.warning("audio unavailable: %s (retrying every 5 s)", e)
                self._error = str(e)
                time.sleep(5)
                continue
            self._error = None
            log.info("audio capture from %r", self.device_name)
            tempo, onset = self._detectors()
            try:
                while self._running:
                    raw = stream.read(self.HOP, exception_on_overflow=False)
                    block = np.frombuffer(raw, dtype=np.float32)
                    if channels == 2:
                        block = block.reshape(-1, 2).mean(axis=1)
                    self._process(block.astype(np.float32), tempo, onset)
            except Exception as e:  # noqa: BLE001
                self._error = f"capture stopped: {e}"
                log.warning(self._error)
            finally:
                try:
                    stream.close()
                    pa.terminate()
                except Exception:  # noqa: BLE001
                    pass
            time.sleep(1)

    def _detectors(self):
        """(tempo, onset) detectors. tempo(block) -> truthy on a beat; tempo.get_bpm() -> float."""
        try:
            import aubio
            onset = aubio.onset("hfc", 1024, self.HOP, self.rate)
            tempo = aubio.tempo("default", 1024, self.HOP, self.rate)
            self.beat_backend = "aubio"
        except Exception as e:  # noqa: BLE001
            log.warning("aubio unavailable (%s); using energy beat detection", e)
            self.beat_backend = "energy"
            return None, None
        if self.beat_engine == "madmom" and self.rate == 44100:
            try:
                mm = MadmomBeats()
                tempo = _MadmomTempo(mm, self.rate)
                self.beat_backend = "madmom"
            except Exception as e:  # noqa: BLE001
                log.warning("madmom unavailable (%s); using aubio beat tracking", e)
        log.info("beat tracking: %s", self.beat_backend)
        return tempo, onset

    # ---- analysis (capture thread) -----------------------------------------
    def _process(self, block: np.ndarray, tempo, onset):
        now = time.monotonic()
        self._buf = np.concatenate([self._buf[len(block):], block])
        rms = float(np.sqrt(np.mean(block * block)))
        self._rms = 0.95 * self._rms + 0.05 * rms
        spec = np.abs(np.fft.rfft(self._buf * self._win))
        raw = np.array([spec[idx].mean() if len(idx) else 0.0 for idx in self._band_idx])

        # auto-gain: slowly decaying peak per band, so quiet and loud rooms both span 0..1
        self._peaks = np.maximum(raw, self._peaks * 0.998)
        self._level_peak = max(rms, self._level_peak * 0.998)
        gated = rms < self.gate
        bands = np.zeros(NUM_BANDS) if gated else np.clip(raw / self._peaks, 0, 1)
        level = 0.0 if gated else min(1.0, rms / self._level_peak)

        is_beat = is_onset = False
        if tempo is not None:
            is_beat = bool(tempo(block)[0])
            bpm = float(tempo.get_bpm())
            is_onset = bool(onset(block)[0])
        else:  # fallback: bass energy spike with 250 ms refractory period
            energy = float(bands[:2].mean())
            self._energy_avg = 0.95 * self._energy_avg + 0.05 * energy
            is_beat = (not gated and energy > 0.35 and energy > 1.5 * self._energy_avg
                       and now - self._last_beat_t > 0.25)
            is_onset = is_beat
            bpm = self._bpm
            if is_beat and self._last_beat_t:
                inst = 60.0 / max(0.25, now - self._last_beat_t)
                bpm = inst if not self._bpm else 0.9 * self._bpm + 0.1 * inst

        with self._lock:
            # fast attack, slower release so visuals don't jitter
            self._bands = np.maximum(bands, self._bands * 0.82)
            self._level = max(level, self._level * 0.85)
            if is_beat and not gated:
                self._beats += 1
                self._last_beat_t = now
            if is_onset and not gated:
                self._onsets += 1
            if not gated and 40 <= bpm <= 220:  # silence keeps the last real tempo
                self._bpm = bpm

    # ---- engine side --------------------------------------------------------
    def features(self) -> AudioFeatures:
        with self._lock:
            bands = [float(b) for b in self._bands]
            beat = self._beats != self._seen_beats
            onset = self._onsets != self._seen_onsets
            self._seen_beats, self._seen_onsets = self._beats, self._onsets
            period = 60.0 / self._bpm if self._bpm else 0.5
            phase = min(1.0, (time.monotonic() - self._last_beat_t) / period) if self._last_beat_t else 0.0
            return AudioFeatures(
                level=float(self._level), bands=bands,
                bass=sum(bands[:2]) / 2, mid=sum(bands[2:5]) / 3, treble=sum(bands[5:]) / 3,
                beat=beat, onset=onset, beat_phase=phase, bpm=round(self._bpm, 1),
                active=self._error is None and self._thread is not None,
            )

    def status(self) -> dict:
        return {"source": self.name, "device": self.device_name, "active": self._error is None,
                "error": self._error, "bpm": round(self._bpm, 1),
                "input_rms": round(self._rms, 4), "gate": self.gate, "beats": self.beat_backend}


class FileAudio(LiveAudio):
    """Plays an audio file through the analysis pipeline as if it were a mic."""
    name = "file"

    def __init__(self, path: str, rate: int = 44100, loop: bool = True, play: bool = True,
                 out_device: str | None = None, beats: str = "madmom"):
        super().__init__(device=None, rate=rate, beats=beats)
        self.path, self.loop, self.play, self.out_device = str(path), loop, play, out_device
        self.device_name = path.rsplit("/", 1)[-1]
        self._proc = None
        self.playing_out = False
        self.finished = False

    def stop(self):
        self._running = False
        proc = self._proc
        if proc and proc.poll() is None:
            proc.kill()
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(timeout=2)

    def _open_output(self):
        try:
            import pyaudio
            pa = pyaudio.PyAudio()
            index = None
            if self.out_device:
                for i in range(pa.get_device_count()):
                    info = pa.get_device_info_by_index(i)
                    if info.get("maxOutputChannels", 0) > 0 and self.out_device.lower() in info["name"].lower():
                        index = i
                        break
            stream = pa.open(format=pyaudio.paFloat32, channels=1, rate=self.rate, output=True,
                             output_device_index=index, frames_per_buffer=self.HOP)
            return pa, stream
        except Exception as e:  # noqa: BLE001
            log.warning("no audio output (%s); analysing silently in real time", e)
            return None, None

    def _run(self):
        pa = out = None
        if self.play:
            pa, out = self._open_output()
        self.playing_out = out is not None
        nbytes = self.HOP * 4
        try:
            while self._running:
                try:
                    self._proc = subprocess.Popen(
                        ["mpg123", "-q", "-s", "-m", "-r", str(self.rate), "-e", "f32", self.path],
                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                except OSError as e:
                    self._error = f"cannot decode: {e} (is mpg123 installed?)"
                    log.warning(self._error)
                    return
                self._error = None
                log.info("audio from file %r (output: %s)", self.device_name, "jack" if out else "none")
                tempo, onset = self._detectors()
                next_t = time.monotonic()
                got_any = False
                while self._running:
                    raw = self._proc.stdout.read(nbytes)
                    if len(raw) < nbytes:
                        break
                    got_any = True
                    block = np.frombuffer(raw, dtype=np.float32).copy()
                    self._process(block, tempo, onset)
                    if out is not None:
                        out.write(raw)            # blocks at playback speed: keeps lights and sound in sync
                    else:
                        next_t += self.HOP / self.rate
                        time.sleep(max(0.0, next_t - time.monotonic()))
                if self._proc.poll() is None:
                    self._proc.kill()
                self._proc.wait()
                if not got_any:
                    self._error = f"could not decode {self.device_name!r}"
                    log.warning(self._error)
                    return
                if not self.loop:
                    self.finished = True
                    self._error = "finished"
                    return
        finally:
            with self._lock:
                self._bands = np.zeros(NUM_BANDS)
                self._level = 0.0
            if out is not None:
                try:
                    out.close()
                    pa.terminate()
                except Exception:  # noqa: BLE001
                    pass

    def status(self) -> dict:
        return {**super().status(), "file": self.device_name, "loop": self.loop,
                "playing_out": self.playing_out, "finished": self.finished}


def make_audio(cfg_audio: dict):
    if not cfg_audio.get("enabled", True):
        return NullAudio()
    if cfg_audio.get("synthetic"):
        return SyntheticSource()
    return LiveAudio(cfg_audio.get("device"), int(cfg_audio.get("rate", 44100)), cfg_audio.get("gate"),
                     beats=cfg_audio.get("beats", "madmom"))


def source_from_spec(cfg, spec: dict):
    """Runtime audio switching: {"source": "mic" | "file" | "synthetic" | "none", ...}."""
    src = spec.get("source")
    if src == "music":
        from .library import check_name
        from .music.source import MusicSource
        name = check_name(spec.get("name", ""))
        source = MusicSource(cfg.music_dir / name, volume=spec.get('volume', 0.25),
                           loop=spec.get('loop', True), play=spec.get('play', True),
                           mic=spec.get('mic', False), output=cfg.audio.get('output'),
                           device=cfg.audio.get('device'), latency_ms=spec.get('latency_ms', 0),
                           echo_delay_ms=spec.get('echo_delay_ms', 10),
                           gate=cfg.audio.get('gate') or 0.015)
        if source.bundle.lights.shape[1] != cfg.num_leds:
            raise ValueError('music bundle pixel count does not match controller')
        if ('branches' in source.bundle.manifest
                and source.bundle.manifest['branches'] != cfg.layout.logical_spec()):
            raise ValueError('music bundle branch layout does not match controller')
        return source
    if src == "mic":
        return make_audio({**cfg.audio, "enabled": True, "synthetic": False})
    if src == "synthetic":
        return SyntheticSource(float(spec.get("bpm", 120)))
    if src == "none":
        return NullAudio()
    if src == "file":
        path = cfg.media_dir / str(spec.get("file", ""))
        if not spec.get("file") or not path.is_file():
            raise FileNotFoundError(f"no media file {spec.get('file')!r}")
        return FileAudio(str(path), int(cfg.audio.get("rate", 44100)), loop=bool(spec.get("loop", True)),
                         play=bool(spec.get("play", True)), out_device=cfg.audio.get("output"),
                         beats=cfg.audio.get("beats", "madmom"))
    raise ValueError(f"unknown audio source {src!r} (mic, file, synthetic, none)")

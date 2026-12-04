"""Music audio source: one output callback supplies both mixer and presentation clock."""
from __future__ import annotations

import threading
import time
import math

import numpy as np

from ..sdk.audio import AudioFeatures
from .bundle import load_bundle, number
from .echo import EchoCanceller, Reference
from .transport import Transport


class MusicSource:
    name = 'music'
    HOP = 480

    def __init__(self, path, *, volume=0.25, loop=True, play=True, mic=False,
                 output=None, device=None, latency_ms=0, echo_delay_ms=10, gate=0.015):
        self.bundle = load_bundle(path)
        self.transport = Transport(self.bundle, volume, loop)
        if not isinstance(play, bool) or not isinstance(mic, bool) or not isinstance(loop, bool):
            raise ValueError('play, mic and loop must be booleans')
        if mic and not play:
            raise ValueError('microphone reactivity requires real output playback')
        self.play, self.mic = play, mic
        self.output_hint, self.input_hint = output, device
        self.latency_ms = number(latency_ms, 0, 500, 'light delay')
        self.echo_delay_ms = number(echo_delay_ms, 0, 250, 'acoustic delay')
        self.gate = number(gate, 0.0001, 1, 'microphone gate')
        self.reference = Reference(self.bundle.rate)
        self._pa = self._out = self._input = self._echo = self._thread = None
        self._running = False
        self._anchor_position, self._anchor_time = 0, 0.0
        self._clock_offset = None
        self._callback_time = None
        self._paused_position = 0
        self._finished_time = None
        self.error = self.mic_error = None
        self.underruns = 0
        self.input_rms = 0.0
        self._noise = 0.001
        self._warmup = 0
        self._last_onset = 0.0

    def _device(self, hint, direction):
        if hint is None:
            return None
        for i in range(self._pa.get_device_count()):
            info = self._pa.get_device_info_by_index(i)
            if info[f'max{direction}Channels'] > 0 and hint.lower() in info['name'].lower():
                return i
        raise RuntimeError(f'no {direction.lower()} device matching {hint!r}')

    def start(self):
        if self._running:
            return
        self._running = True
        self.error = None
        self._clock_offset = None
        self._callback_time = time.monotonic()
        try:
            if not self.play:
                self._thread = threading.Thread(target=self._silent_run, name='music-clock', daemon=True)
                self._thread.start()
                return
            import pyaudio
            self._pa = pyaudio.PyAudio()
            if self.mic:
                self._echo = EchoCanceller(self.bundle.rate, self.HOP)
            self._input_channels = 2
            # The AC200 shares an I2S clock: one duplex stream keeps ADC/DAC aligned.
            self._out = self._pa.open(
                format=pyaudio.paFloat32, channels=2, rate=self.bundle.rate,
                output=True, output_device_index=self._device(self.output_hint, 'Output'),
                input=self.mic, input_device_index=self._device(self.input_hint, 'Input') if self.mic else None,
                frames_per_buffer=self.HOP, stream_callback=self._duplex if self.mic else self._output,
                start=False)
            self._out.start_stream()
        except Exception:
            self.stop()
            raise

    def stop(self):
        self._running = False
        for attr in ('_input', '_out'):
            stream = getattr(self, attr)
            if stream:
                try:
                    stream.stop_stream()
                except Exception:
                    pass
                finally:
                    try:
                        stream.close()
                    except Exception:
                        pass
                    setattr(self, attr, None)
        if self._thread:
            self._thread.join(timeout=2)
            self._thread = None
        if self._echo:
            self._echo.close()
            self._echo = None
        if self._pa:
            self._pa.terminate()
            self._pa = None

    def _output(self, _data, frames, timing, flags):
        import pyaudio
        try:
            self._callback_time = time.monotonic()
            with self.transport.lock:
                start = self.transport.cursor
                block = self.transport.mix(frames)
                now = time.monotonic()
                if not all(math.isfinite(timing[k]) for k in ('current_time', 'output_buffer_dac_time')):
                    raise RuntimeError('invalid output clock timestamp')
                if self._clock_offset is None:
                    self._clock_offset = now - timing['current_time']
                dac = self._clock_offset + timing['output_buffer_dac_time']
                if self.transport.finished and self._finished_time is None:
                    remaining = max(0, len(self.bundle.audio) - start)
                    self._finished_time = dac + remaining / self.bundle.rate
                if not self.transport.paused:
                    self._anchor_position, self._anchor_time = start, dac
                self.reference.add(dac, block)
                self.underruns += bool(flags & pyaudio.paOutputUnderflow)
            return block.tobytes(), pyaudio.paContinue
        except Exception as exc:
            self.error = str(exc)
            return bytes(frames * 8), pyaudio.paAbort

    def _silent_run(self):
        deadline = time.monotonic()
        while self._running:
            with self.transport.lock:
                self._anchor_position = self.transport.cursor
                self._anchor_time = time.monotonic()
                self.transport.mix(self.HOP)
                if self.transport.finished and self._finished_time is None:
                    remaining = max(0, len(self.bundle.audio) - self._anchor_position)
                    self._finished_time = self._anchor_time + remaining / self.bundle.rate
            deadline += self.HOP / self.bundle.rate
            time.sleep(max(0, deadline - time.monotonic()))

    def _duplex(self, data, frames, timing, flags):
        import pyaudio
        _, capture_state = self._capture(data, frames, timing, flags)
        if capture_state == pyaudio.paAbort:
            self.error = f'microphone processing failed: {self.mic_error}'
            return bytes(frames * 8), pyaudio.paAbort
        return self._output(None, frames, timing, flags)

    def position(self):
        with self.transport.lock:
            if self.transport.paused:
                return self._paused_position
            elapsed = time.monotonic() - self._anchor_time
            pos = self._anchor_position + int(elapsed * self.bundle.rate)
            return max(0, min(self.transport.cursor, pos))

    def _capture(self, data, frames, timing, flags):
        import pyaudio
        try:
            if frames != self.HOP or flags:
                self.mic_error = 'capture discontinuity; skipping input'
                return None, pyaudio.paContinue
            mono = np.frombuffer(data, np.float32).reshape(-1, self._input_channels).mean(axis=1)
            if self._clock_offset is None:
                return None, pyaudio.paContinue
            timestamp = self._clock_offset + timing['input_buffer_adc_time']
            ref = self.reference.read(timestamp - self.echo_delay_ms / 1000, frames)
            if ref is None:
                self.mic_error = 'waiting for aligned output reference'
                return None, pyaudio.paContinue
            residual = self._echo.process(mono, ref)
            self.input_rms = float(np.sqrt(np.mean(residual * residual)))
            self._warmup += frames
            reference_rms = float(np.sqrt(np.mean(ref * ref)))
            onset = (self.input_rms > max(self.gate, self._noise * 3, reference_rms * 0.35)
                     and time.monotonic() - self._last_onset > 0.8)
            self._noise = self._noise * 0.99 + min(self.input_rms, self.gate) * 0.01
            if self._warmup > self.bundle.rate * 2 and onset:
                self.transport.trigger(min(1, self.input_rms / max(self.gate * 4, 0.01)), self.visual_position())
                self._last_onset = time.monotonic()
            self.mic_error = None
            return None, pyaudio.paContinue
        except Exception as exc:
            self.mic_error = str(exc)
            return None, pyaudio.paAbort

    def visual_position(self):
        return max(0, self.position() - round(self.latency_ms * self.bundle.rate / 1000))

    def pixels(self):
        return self.transport.pixels(self.visual_position())

    def playback_finished(self):
        """Submission is not completion: let final audio and delayed pixels drain."""
        with self.transport.lock:
            return (self.transport.finished and not self.transport.paused
                    and self._finished_time is not None
                    and time.monotonic() >= self._finished_time + self.latency_ms / 1000)

    def features(self):
        self._check_callback()
        pos = self.position()
        section = self.transport.section(pos)
        beat = self.bundle.rate * 60 / section['bpm']
        return AudioFeatures(active=self._running and not self.error and not self.transport.finished,
                             level=min(1, self.input_rms / self.gate), bpm=section['bpm'],
                             beat_phase=((pos % len(self.bundle.audio) - section['start']) / beat) % 1)

    def control(self, updates):
        if set(updates) - {'paused', 'volume', 'trigger'}:
            raise ValueError('music controls: paused, volume, trigger')
        volume = number(updates.get('volume', self.transport.volume), 0, 1, 'volume')
        if 'paused' in updates and type(updates['paused']) is not bool:
            raise ValueError('paused must be a boolean')
        if 'trigger' in updates:
            number(updates['trigger'], 0, 1, 'trigger strength')
        with self.transport.lock:
            self.transport.volume = volume
            if 'paused' in updates:
                self._paused_position = self.position()
                self.transport.paused = updates['paused']
            result = self.transport.trigger(updates['trigger'], self.visual_position()) if 'trigger' in updates else None
        return {**self.status(), 'trigger': result} if result else self.status()

    def status(self):
        self._check_callback()
        return {**self.transport.status(), 'source': 'music', 'active': self._running and not self.error,
                'position_s': round(self.position() / self.bundle.rate, 3), 'error': self.error,
                'clock': 'device DAC' if self.play else 'silent simulation',
                'mic': self.mic, 'mic_error': self.mic_error, 'input_rms': round(self.input_rms, 5),
                'latency_ms': self.latency_ms, 'echo_delay_ms': self.echo_delay_ms,
                'underruns': self.underruns}

    def _check_callback(self):
        if (self._running and self.play and not self.error and self._callback_time is not None
                and time.monotonic() - self._callback_time > 1):
            self.error = 'audio device callback stalled'

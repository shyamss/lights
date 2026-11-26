"""The render loop: active animation (sandboxed) -> frames -> ESP32.

- Hot-swap: a new animation is loaded and warmed up in its own worker first,
  then swapped in at a frame boundary with a short crossfade.
- Failure handling: an error or timeout holds the last good frame and counts a
  strike. A dead/stuck worker is restarted. After max_strikes the animation is
  marked broken and the engine reverts to the previous animation; with none,
  it stops sending and the ESP32 runs its built-in fallback.
"""
from __future__ import annotations

import json
import logging
import threading
import time
from collections import deque
from dataclasses import dataclass, field

import numpy as np

from . import protocol
from .sandbox import AnimationError, AnimationTimeout, Sandbox

log = logging.getLogger("lightsd.engine")


@dataclass
class Slot:
    name: str
    code: str
    box: Sandbox
    params: dict
    meta: dict
    t0: float = field(default_factory=time.monotonic)
    frame: int = 0
    strikes: int = 0
    last_rgb: bytes | None = None

    def render(self, now: float, dt: float, audio: dict, timeout: float) -> bytes:
        rgb, _ = self.box.render(now - self.t0, dt, self.frame, self.params, audio, timeout)
        self.frame += 1
        self.last_rgb = rgb
        return rgb


def _coerce(old, new):
    """Keep param types stable: '0.5' -> float if the default was a float, etc."""
    if isinstance(old, bool):
        return new if isinstance(new, bool) else str(new).lower() in ("1", "true", "yes", "on")
    if isinstance(old, int) and not isinstance(old, bool):
        return int(float(new))
    if isinstance(old, float):
        return float(new)
    return new if not isinstance(old, str) else str(new)


class Engine:
    def __init__(self, cfg, library, audio, serial_factory=None, audio_factory=None):
        self.cfg = cfg
        self.library = library
        self.audio = audio
        self.audio_factory = audio_factory   # spec dict -> audio source (for runtime switching)
        self.audio_spec: dict | None = None
        self.n = cfg.num_leds
        self._serial_factory = serial_factory
        self._ser = None
        self._lock = threading.RLock()
        self._write_lock = threading.Lock()
        self.current: Slot | None = None
        self.previous: Slot | None = None
        self._fade_from: Slot | None = None
        self._fade_t0 = 0.0
        self.broken: dict[str, str] = {}
        self.errors: deque = deque(maxlen=30)
        self.latest_rgb = bytes(self.n * 3)
        self.esp_stats: dict = {}
        self._running = False
        self._render_ms: deque = deque(maxlen=120)
        self._frame_times: deque = deque(maxlen=120)
        self.frames_sent = 0
        self.saved_params: dict[str, dict] = {}
        self.fallback_mode: str | None = None
        self._last_audio: dict = {}

    # ---- lifecycle -------------------------------------------------------
    def start(self, restore: bool = True):
        self._running = True
        self._load_state()
        spec = self._state.get("audio")
        if spec and self.audio_factory:
            try:
                self.audio, self.audio_spec = self.audio_factory(spec), spec
            except Exception as e:  # noqa: BLE001
                log.warning("could not restore audio source %s: %s", spec, e)
        self.audio.start()
        if self.cfg.serial_port or self._serial_factory:
            threading.Thread(target=self._serial_reader, name="serial", daemon=True).start()
        threading.Thread(target=self._loop, name="render", daemon=True).start()
        if restore:
            name = self._state.get("active") or self.cfg.default_animation
            if name and self.library.exists(name):
                try:
                    self.activate(name)
                except AnimationError as e:
                    self._record_error(name, f"restore failed: {e}")

    def stop(self):
        self._running = False
        with self._lock:
            for slot in (self.current, self.previous, self._fade_from):
                if slot:
                    slot.box.close()
            self.current = self.previous = self._fade_from = None
        self.audio.stop()

    # ---- state persistence ---------------------------------------------------
    def _load_state(self):
        self._state = {}
        try:
            self._state = json.loads(self.cfg.state_file.read_text())
        except (OSError, ValueError):
            pass
        self.saved_params = self._state.get("params", {})
        self.fallback_mode = self._state.get("fallback")

    def _save_state(self):
        state = {
            "active": self.current.name if self.current else None,
            "params": self.saved_params,
            "fallback": self.fallback_mode,
            "audio": self.audio_spec,
        }
        try:
            self.cfg.state_file.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.cfg.state_file.with_suffix(".tmp")
            tmp.write_text(json.dumps(state, indent=2))
            tmp.replace(self.cfg.state_file)
        except OSError as e:
            log.warning("could not save state: %s", e)

    # ---- control ---------------------------------------------------------------
    def activate(self, name: str, params: dict | None = None, crossfade: bool = True) -> Slot:
        """Load `name` from the library into a fresh worker and swap it in."""
        code = self.library.get(name)
        box = Sandbox(self.n)
        try:
            meta, defaults = box.load(code, name)
            merged = dict(defaults)
            for k, v in {**self.saved_params.get(name, {}), **(params or {})}.items():
                if k in merged:
                    merged[k] = _coerce(merged[k], v)
            slot = Slot(name=name, code=code, box=box, params=merged, meta=meta)
            slot.render(time.monotonic(), 0.0, self.audio.features().to_dict(), self.cfg.render_timeout_s)
            slot.frame = 0
            slot.t0 = time.monotonic()
        except AnimationError:
            box.close()
            raise
        with self._lock:
            old_prev = self.previous
            if self.current:
                self.previous = self.current  # also when re-pushing the same name: revert target
            if old_prev and old_prev is not self.previous:
                old_prev.box.close()
            if crossfade and self.cfg.crossfade_s > 0 and self.previous is not None:
                self._fade_from, self._fade_t0 = self.previous, time.monotonic()
            self.current = slot
            self.broken.pop(name, None)
            self.saved_params[name] = dict(merged)
        self._save_state()
        log.info("activated %s %s", name, merged)
        return slot

    def deactivate(self):
        """Stop sending frames: the ESP32 switches to its built-in fallback after ~1 s."""
        with self._lock:
            for slot in (self.current, self._fade_from):
                if slot and slot is not self.previous:
                    slot.box.close()
            self.current = self._fade_from = None
        self._save_state()

    def set_audio(self, spec: dict):
        """Switch the audio source at runtime (mic, file, synthetic, none); persisted across restarts."""
        if not self.audio_factory:
            raise RuntimeError("audio switching not configured")
        new = self.audio_factory(spec)   # raises ValueError/FileNotFoundError on a bad spec
        old = self.audio
        old.stop()
        new.start()
        self.audio, self.audio_spec = new, spec
        self._save_state()
        return new.status()

    def forget_params(self, name: str):
        """Drop live-tweaked params so the next activation uses the code's PARAMS defaults."""
        with self._lock:
            self.saved_params.pop(name, None)
        self._save_state()

    def set_params(self, updates: dict) -> dict:
        with self._lock:
            if not self.current:
                raise KeyError("no active animation")
            p = self.current.params
            unknown = [k for k in updates if k not in p]
            if unknown:
                raise KeyError(f"unknown params {unknown}; available: {sorted(p)}")
            for k, v in updates.items():
                p[k] = _coerce(p[k], v)
            self.saved_params[self.current.name] = dict(p)
            result = dict(p)
        self._save_state()
        return result

    def set_fallback(self, mode: str):
        packet = protocol.set_fallback(mode)
        self.fallback_mode = mode
        self._save_state()
        self._write(packet)

    # ---- serial -------------------------------------------------------------------
    def _open_serial(self):
        if self._serial_factory:
            return self._serial_factory()
        import serial
        s = serial.Serial()
        s.port, s.baudrate, s.timeout = self.cfg.serial_port, self.cfg.baud, 0.5
        s.dtr = False
        s.rts = False
        s.open()
        return s

    def _serial_reader(self):
        while self._running:
            if self._ser is None:
                try:
                    ser = self._open_serial()
                    with self._write_lock:
                        self._ser = ser
                    log.info("serial open %s", self.cfg.serial_port)
                    if self.fallback_mode:
                        time.sleep(1.0)  # let the ESP32 boot (opening the port resets it)
                        self._write(protocol.set_fallback(self.fallback_mode))
                except Exception as e:  # noqa: BLE001
                    self.esp_stats["error"] = f"serial: {e}"
                    time.sleep(2)
                    continue
            try:
                line = self._ser.readline()
            except Exception as e:  # noqa: BLE001
                self._drop_serial(e)
                continue
            if line:
                self._parse_esp_line(line.decode(errors="replace").strip())

    def _parse_esp_line(self, text: str):
        if text.startswith("stats"):
            for part in text.split()[1:]:
                k, _, v = part.partition("=")
                self.esp_stats[k] = int(v) if v.isdigit() else v
            self.esp_stats["updated"] = time.time()
            self.esp_stats.pop("error", None)
        elif "ready" in text:
            self.esp_stats["firmware"] = text

    def _drop_serial(self, err):
        log.warning("serial error: %s", err)
        with self._write_lock:
            try:
                if self._ser:
                    self._ser.close()
            except Exception:  # noqa: BLE001
                pass
            self._ser = None
        self.esp_stats["error"] = f"serial: {err}"

    def _write(self, data: bytes):
        with self._write_lock:
            ser = self._ser
            if ser is None:
                return False
            try:
                ser.write(data)
                return True
            except Exception as e:  # noqa: BLE001
                err = e
        self._drop_serial(err)
        return False

    # ---- render loop --------------------------------------------------------------
    def _record_error(self, name: str, msg: str):
        log.warning("%s: %s", name, msg)
        self.errors.append({"time": time.time(), "animation": name, "error": msg})

    def _render_slot(self, slot: Slot, now: float, dt: float, audio: dict) -> bytes | None:
        try:
            t = time.perf_counter()
            rgb = slot.render(now, dt, audio, self.cfg.render_timeout_s)
            self._render_ms.append((time.perf_counter() - t) * 1000)
            return rgb
        except AnimationError as e:
            slot.strikes += 1
            self._record_error(slot.name, f"strike {slot.strikes}: {e}")
            if isinstance(e, AnimationTimeout) or not slot.box.alive:
                self._restart_worker(slot)
            return None

    def _restart_worker(self, slot: Slot):
        if slot.strikes >= self.cfg.max_strikes:
            return
        slot.box.close()
        slot.box = Sandbox(self.n)
        try:
            slot.box.load(slot.code, slot.name)
        except AnimationError as e:
            slot.strikes = self.cfg.max_strikes
            self._record_error(slot.name, f"reload failed: {e}")

    def _handle_broken(self):
        slot = self.current
        if not slot or slot.strikes < self.cfg.max_strikes:
            return
        self.broken[slot.name] = self.errors[-1]["error"] if self.errors else "failed"
        log.error("animation %s broken; reverting", slot.name)
        slot.box.close()
        prev = self.previous
        self.previous = None
        self._fade_from = None
        if prev and prev.strikes < self.cfg.max_strikes and prev.box.alive:
            prev.strikes = 0
            self.current = prev
        else:
            self.current = None  # ESP32 built-in fallback takes over
        self._save_state()

    def _loop(self):
        period = 1.0 / self.cfg.fps
        next_t = time.monotonic()
        last = next_t
        while self._running:
            now = time.monotonic()
            dt, last = now - last, now
            audio = self.audio.features().to_dict()
            self._last_audio = audio
            rgb = None
            with self._lock:
                slot = self.current
                if slot:
                    rgb = self._render_slot(slot, now, dt, audio)
                    if rgb is None:
                        rgb = slot.last_rgb  # hold last good frame
                        self._handle_broken()
                    fade = self._fade_from
                    if fade is not None and rgb is not None:
                        k = (now - self._fade_t0) / self.cfg.crossfade_s
                        old = None
                        if k < 1.0:
                            old = self._render_slot(fade, now, dt, audio) or fade.last_rgb
                        if old is None or k >= 1.0:
                            self._fade_from = None
                        else:
                            a = np.frombuffer(old, np.uint8).astype(np.float32)
                            b = np.frombuffer(rgb, np.uint8).astype(np.float32)
                            rgb = (a + (b - a) * k).astype(np.uint8).tobytes()
            if rgb is not None:
                self.latest_rgb = rgb
                if self._write(protocol.encode_frame(rgb)):
                    self.frames_sent += 1
                self._frame_times.append(now)
            next_t += period
            sleep = next_t - time.monotonic()
            if sleep > 0:
                time.sleep(sleep)
            else:
                next_t = time.monotonic()

    # ---- status ----------------------------------------------------------------------
    def status(self) -> dict:
        ft = list(self._frame_times)
        fps = (len(ft) - 1) / (ft[-1] - ft[0]) if len(ft) > 2 and ft[-1] > ft[0] else 0.0
        rm = list(self._render_ms)
        cur = self.current
        return {
            "active": cur.name if cur else None,
            "params": dict(cur.params) if cur else {},
            "uptime_s": round(time.monotonic() - cur.t0, 1) if cur else 0,
            "strikes": cur.strikes if cur else 0,
            "previous": self.previous.name if self.previous else None,
            "fps": round(fps, 1),
            "render_ms_avg": round(sum(rm) / len(rm), 2) if rm else 0,
            "render_ms_max": round(max(rm), 2) if rm else 0,
            "frames_sent": self.frames_sent,
            "serial": "connected" if self._ser else "disconnected",
            "esp32": dict(self.esp_stats),
            "fallback": self.fallback_mode,
            "audio": {**self.audio.status(), **{k: round(v, 3) for k, v in self._last_audio.items()
                                                  if k in ("level", "bass", "mid", "treble", "bpm")}},
            "broken": dict(self.broken),
            "errors": list(self.errors)[-5:],
        }

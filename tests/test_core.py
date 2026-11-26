import json
import threading
import time
from pathlib import Path

import numpy as np
import pytest

from lightsd import protocol
from lightsd.audio import SyntheticSource
from lightsd.config import Config
from lightsd.engine import Engine
from lightsd.library import Library, check_name
from lightsd.sdk import SDK, SyntheticAudio
from lightsd.validate import static_check, validate

ROOT = Path(__file__).resolve().parents[1]
N = 100

GOOD = '''
META = {"name": "good"}
PARAMS = {"speed": 0.5, "on": True}
def render(t, dt, n, sdk, params):
    return [sdk.hsv(i / n + t * params["speed"]) for i in range(n)]
'''
CRASH_LATER = '''
META = {"name": "crasher"}
def render(t, dt, n, sdk, params):
    if sdk.frame > 3:
        raise RuntimeError("boom")
    return [(255, 0, 0)] * n
'''


# ---------------------------------------------------------------- protocol
def test_frame_encoding_matches_firmware_format():
    pkt = protocol.encode([(1, 2, 3)] * N, N)
    assert pkt[:4] == bytes([0xAA, 0x55, 0xC3, 0x3C])
    assert len(pkt) == 4 + N * 3 + 1
    assert pkt[-1] == (6 * N) & 0xFF


def test_values_are_clamped_and_numpy_accepted():
    arr = np.full((N, 3), 300.0)
    arr[0] = (-5, 0.4, 254.6)
    rgb = protocol.to_rgb_bytes(arr, N)
    assert rgb[:3] == bytes([0, 0, 255]) and rgb[3] == 255


def test_wrong_shape_and_nan_rejected():
    with pytest.raises(ValueError):
        protocol.to_rgb_bytes([(0, 0, 0)] * (N - 1), N)
    with pytest.raises(ValueError):
        protocol.to_rgb_bytes(np.full((N, 3), np.nan), N)


def test_control_packet():
    pkt = protocol.set_fallback("warm_breathe")
    assert pkt == bytes([0xAA, 0x55, 0xC3, 0x3D, 0x01, 0x01, 0x02, 0x04])
    with pytest.raises(ValueError):
        protocol.set_fallback("disco")


# ---------------------------------------------------------------- sdk
def test_sdk_color_helpers():
    assert SDK.hsv(0) == (255, 0, 0)
    assert SDK.blend((0, 0, 0), (255, 255, 255), 0.5) == (128, 128, 128)
    for name in SDK.PALETTES:
        c = SDK.palette(name, 0.37)
        assert len(c) == 3 and all(0 <= v <= 255 for v in c)
    warm, cool = SDK.kelvin(2700), SDK.kelvin(9000)
    assert warm[0] > warm[2] and cool[2] >= cool[0]


def test_sdk_motion_helpers():
    assert all(0 <= SDK.noise(x * 0.37, 1.3) <= 1 for x in range(50))
    assert SDK.noise(3.2, 1.1) == SDK.noise(3.2, 1.1)  # deterministic
    assert len(SDK.mirror(list(range(10)))) == 10
    tr = SDK.Trail(5)
    tr.set(2, (200, 100, 0)); tr.fade(0.5)
    assert tr.pixels()[2] == (100, 50, 0)


def test_synthetic_audio_beats_at_tempo():
    a = SyntheticAudio(bpm=120)
    beats = sum(a.features(i / 60).beat for i in range(60 * 4))  # 4 s at 60 fps
    assert beats in (8, 9)


# ---------------------------------------------------------------- validator
@pytest.mark.parametrize("code,needle", [
    ("import os\ndef render(t, dt, n, sdk, params):\n    return []\n", "import of 'os'"),
    ("def render(t, dt, n, sdk, params):\n    return open('x')\n", "'open'"),
    ("def render(t, dt, n, sdk, params):\n    return ().__class__\n", "private attribute"),
    ("def render(t, dt, n, sdk, params):\n    return sdk.np.load('x')\n", "'load'"),
    ("def draw(t):\n    return []\n", "missing top-level function render"),
    ("PARAMS = {'a': [1]}\ndef render(t, dt, n, sdk, params):\n    return []\n", "PARAMS"),
])
def test_static_check_rejects(code, needle):
    rep = static_check(code)
    assert not rep.ok and any(needle in e for e in rep.errors), rep.errors


def test_validate_accepts_good_and_reports_timing():
    rep = validate(GOOD, seconds=0.5)
    assert rep.ok, rep.errors
    assert rep.frames == 30 and rep.avg_ms >= 0 and rep.params["speed"] == 0.5


def test_validate_kills_infinite_loop():
    rep = validate("def render(t, dt, n, sdk, params):\n    while True:\n        pass\n", seconds=0.2)
    assert not rep.ok and "killed" in rep.errors[0]


def test_all_bundled_animations_validate():
    for f in sorted((ROOT / "animations").glob("*.py")):
        rep = validate(f.read_text(), seconds=0.5)
        assert rep.ok, (f.name, rep.errors)
        assert rep.meta.get("name") == f.stem, f.name


def test_library_names():
    assert check_name("beat_pulse")
    for bad in ("Beat", "1x", "a-b", "../x", ""):
        with pytest.raises(ValueError):
            check_name(bad)


# ---------------------------------------------------------------- engine
class FakeSerial:
    def __init__(self):
        self.packets = []
        self._lock = threading.Lock()

    def write(self, data):
        with self._lock:
            self.packets.append(bytes(data))

    def readline(self):
        time.sleep(0.05)
        return b""

    def close(self):
        pass

    def frames(self):
        with self._lock:
            return [p for p in self.packets if p[:4] == protocol.FRAME_MAGIC]


def _engine(tmp_path, **cfg_kw):
    cfg = Config(serial_port=None, data_dir=str(tmp_path), crossfade_s=0.2, **cfg_kw)
    lib = Library(cfg.animations_dir)
    fake = FakeSerial()
    eng = Engine(cfg, lib, SyntheticSource(), serial_factory=lambda: fake)
    return eng, lib, fake


def _wait(pred, timeout=5.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if pred():
            return True
        time.sleep(0.02)
    return False


def test_engine_streams_frames_and_persists_state(tmp_path):
    eng, lib, fake = _engine(tmp_path)
    lib.save("good", GOOD)
    eng.start(restore=False)
    try:
        eng.activate("good", params={"speed": "0.9"})
        assert _wait(lambda: len(fake.frames()) > 10)
        pkt = fake.frames()[-1]
        assert len(pkt) == 4 + N * 3 + 1
        assert eng.current.params == {"speed": 0.9, "on": True}  # coerced to float
        eng.set_params({"on": "false"})
        assert eng.current.params["on"] is False
        state = json.loads((tmp_path / "state.json").read_text())
        assert state["active"] == "good" and state["params"]["good"]["speed"] == 0.9
    finally:
        eng.stop()


def test_engine_reverts_to_previous_when_animation_breaks(tmp_path):
    eng, lib, fake = _engine(tmp_path, max_strikes=3)
    lib.save("good", GOOD)
    lib.save("crasher", CRASH_LATER)
    eng.start(restore=False)
    try:
        eng.activate("good")
        eng.activate("crasher")
        assert _wait(lambda: eng.current is not None and eng.current.name == "good", timeout=8)
        assert "crasher" in eng.broken
        n_before = len(fake.frames())
        assert _wait(lambda: len(fake.frames()) > n_before + 5)  # still streaming, no gap
    finally:
        eng.stop()


def test_engine_fallback_packet(tmp_path):
    eng, lib, fake = _engine(tmp_path)
    eng.start(restore=False)
    try:
        assert _wait(lambda: eng._ser is not None)
        eng.set_fallback("off")
        assert protocol.set_fallback("off") in fake.packets
    finally:
        eng.stop()


def test_file_audio_drives_features(tmp_path):
    """A generated 120 BPM kick-drum track, decoded by mpg123, produces bands, beats and tempo."""
    import shutil
    import subprocess
    import time as _t
    import wave

    import numpy as np
    import pytest

    from lightsd.audio import FileAudio
    if not (shutil.which("mpg123") and shutil.which("ffmpeg")):
        pytest.skip("mpg123/ffmpeg not installed")
    rate = 44100
    t = np.arange(rate * 4) / rate
    kick = np.sin(2 * np.pi * 60 * t) * np.exp(-((t % 0.5) * 25))       # thump every 0.5 s
    hat = np.random.default_rng(0).normal(0, 0.05, len(t)) * ((t % 0.25) < 0.02)
    pcm = (np.clip(kick * 0.8 + hat, -1, 1) * 32767).astype("<i2")
    wav = tmp_path / "beat.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(pcm.tobytes())
    mp3 = tmp_path / "beat.mp3"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(wav), str(mp3)], check=True)
    src = FileAudio(str(mp3), rate, loop=False, play=False)
    src.start()
    beats, bass = 0, 0.0
    deadline = _t.monotonic() + 6
    while _t.monotonic() < deadline and not src.finished:
        f = src.features()
        beats += f.beat
        bass = max(bass, f.bass)
        _t.sleep(1 / 60)
    status = src.status()
    src.stop()
    assert status["error"] in (None, "finished"), status
    assert bass > 0.5 and beats >= 3, (bass, beats)

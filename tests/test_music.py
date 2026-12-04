import ctypes.util
import io
import json
import math
from pathlib import Path
import time
from types import SimpleNamespace
import wave
import zipfile

import numpy as np
import pytest

from lightsd.music.bundle import install_bundle, load_bundle
from lightsd.music.echo import EchoCanceller, Reference
from lightsd.music.source import MusicSource
from lightsd.music.transport import Transport
from .test_api import client  # noqa: F401 - shared running-engine fixture


def make_bundle(root, name='quiet_test', n=100):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    rate, duration = 48000, 96000
    def wav(file, data):
        with wave.open(str(root / file), 'wb') as f:
            f.setnchannels(2)
            f.setsampwidth(2)
            f.setframerate(rate)
            f.writeframes((data * 32767).astype('<i2').tobytes())
    wav('backdrop.wav', np.full((duration, 2), 0.08))
    wav('sample.wav', np.full((rate * 4, 2), 0.3))
    np.save(root / 'lights.npy', np.zeros((120, n, 3), np.uint8))
    meta = dict(version=1, name=name, sample_rate=rate, fps=60, num_leds=n,
                duration_samples=duration, audio='backdrop.wav', lights='lights.npy',
                sections=[dict(start=0, end=rate, bpm=120, instrument='harp', pitches=[60]),
                          dict(start=rate, end=duration, bpm=60, instrument='piano', pitches=[64])],
                samples=[dict(file='sample.wav', instrument=i, pitch=p)
                         for i, p in [('harp', 60), ('piano', 64)]])
    (root / 'manifest.json').write_text(json.dumps(meta))
    return root


def bundle_zip(path):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w') as z:
        for asset in Path(path).iterdir():
            z.write(asset, asset.name)
    return stream.getvalue()


def test_transport_boundary_uses_next_section_sample(tmp_path):
    transport = Transport(load_bundle(make_bundle(tmp_path / 'score')), volume=1)
    transport.mix(45000)
    result = transport.trigger(0.5)
    assert result['scheduled_sample'] == 48000
    assert result['instrument'] == 'piano'
    assert result['pitch'] == 64
    before = transport.mix(3000)
    after = transport.mix(100)
    assert np.max(after) > np.max(before)


def test_mix_loop_pause_and_once(tmp_path):
    bundle = load_bundle(make_bundle(tmp_path / 'score'))
    transport = Transport(bundle, volume=1)
    transport.mix(len(bundle.audio) + 100)
    assert transport.cursor == len(bundle.audio) + 100
    assert not transport.finished
    transport.paused = True
    cursor = transport.cursor
    transport.mix(1000)
    assert np.all(transport.mix(1000) == 0)
    assert transport.cursor == cursor
    assert not transport.trigger()['accepted']
    transport.paused = False
    assert np.any(transport.mix(1000))
    once = Transport(bundle, loop=False)
    once.mix(len(bundle.audio) + 100)
    assert once.finished and once.cursor == len(bundle.audio)
    assert not once.trigger()['accepted']


def test_voice_limit_and_output_bound(tmp_path):
    transport = Transport(load_bundle(make_bundle(tmp_path / 'score')), volume=1)
    for _ in range(6):
        assert transport.trigger(1)['accepted']
        transport.mix(28800)
    assert not transport.trigger(1)['accepted']
    assert len(transport.voices) <= transport.MAX_VOICES
    assert np.max(np.abs(transport.mix(480))) <= 0.95
    with pytest.raises(ValueError):
        transport.trigger(math.nan)


def test_single_callback_clock_accounts_for_future_dac(tmp_path, monkeypatch):
    source = MusicSource(make_bundle(tmp_path / 'score'), play=False)
    source.transport.cursor = 4800
    source._anchor_position = 4320
    source._anchor_time = 10.01
    monkeypatch.setattr('lightsd.music.source.time.monotonic', lambda: 10.0)
    assert source.position() == pytest.approx(3840, abs=1)
    source.control({'paused': True})
    assert source.position() == pytest.approx(3840, abs=1)
    source.control({'volume': 0.1})
    assert source.transport.volume == 0.1
    with pytest.raises(ValueError):
        source.control({'volume': float('inf')})


def test_reference_timestamp_alignment():
    ref = Reference(100)
    first = np.column_stack([np.arange(10), np.arange(10)]).astype(np.float32)
    ref.add(1.0, first)
    ref.add(1.1, first + 10)
    np.testing.assert_array_equal(ref.read(1.05, 10), np.arange(5, 15))
    assert ref.read(0.99, 10) is None


def test_native_echo_canceller_suppresses_known_playback():
    if not ctypes.util.find_library('speexdsp'):
        pytest.skip('SpeexDSP not installed')
    rng = np.random.default_rng(2)
    echo = EchoCanceller(48000, 480)
    powers = []
    try:
        for _ in range(220):
            ref = rng.normal(0, 0.08, 480).astype(np.float32)
            residual = echo.process(ref * 0.6, ref)
            powers.append(float(np.mean(residual ** 2)))
    finally:
        echo.close()
    assert np.mean(powers[-20:]) < np.mean(powers[:20]) * 0.2


def test_zip_install_is_validated_and_immutable(tmp_path):
    score = make_bundle(tmp_path / 'source')
    destination = tmp_path / 'library'
    install_bundle(destination, 'quiet_test', bundle_zip(score))
    assert load_bundle(destination / 'quiet_test').name == 'quiet_test'
    with pytest.raises(FileExistsError):
        install_bundle(destination, 'quiet_test', bundle_zip(score))
    malicious = io.BytesIO()
    with zipfile.ZipFile(malicious, 'w') as z:
        z.writestr('../escape', 'bad')
    with pytest.raises(ValueError, match='unsafe'):
        install_bundle(destination, 'other', malicious.getvalue())
    assert not (tmp_path / 'escape').exists()


def test_music_api_upload_control_and_restore(client, tmp_path):
    from tests.test_api import H
    score = make_bundle(tmp_path / 'source')
    assert client.get('/api/music').status_code == 401
    assert client.patch('/api/music', headers=H, json={'paused': True}).status_code == 422
    assert client.put('/api/music/bundles/quiet_test', headers=H, content=bundle_zip(score)).status_code == 200
    assert client.put('/api/music/bundles/quiet_test', headers=H, content=bundle_zip(score)).status_code == 409
    result = client.post('/api/audio/source', headers=H,
                         json={'source': 'music', 'name': 'quiet_test', 'play': False})
    assert result.status_code == 200, result.text
    time.sleep(0.04)
    status = client.get('/api/music', headers=H).json()['status']
    assert status['position_s'] > 0
    assert client.patch('/api/music', headers=H, json={'paused': True}).json()['paused']
    assert client.patch('/api/music', headers=H, json={'trigger': 0.5}).json()['trigger']['accepted'] is False
    assert not client.patch('/api/music', headers=H, json={'paused': False}).json()['paused']
    assert client.patch('/api/music', headers=H, json={'trigger': 0.5}).json()['trigger']['accepted']
    assert client.patch('/api/music', headers=H, json={'volume': -1}).status_code == 422
    assert client.post('/api/audio/source', headers=H, json={'source': 'none'}).status_code == 200
    assert client.get('/api/music', headers=H).json()['status'] is None


def test_failed_device_open_restores_previous_source(client, tmp_path, monkeypatch):
    from .test_api import H
    score = make_bundle(tmp_path / 'source')
    client.put('/api/music/bundles/quiet_test', headers=H, content=bundle_zip(score))
    client.post('/api/audio/source', headers=H, json={'source': 'synthetic'})
    def fail(_self):
        raise OSError('device unavailable')
    monkeypatch.setattr(MusicSource, 'start', fail)
    result = client.post('/api/audio/source', headers=H, json={'source': 'music', 'name': 'quiet_test'})
    assert result.status_code == 422
    assert client.get('/api/audio', headers=H).json()['status']['source'] == 'synthetic'


def test_music_selection_and_volume_survive_daemon_restart(tmp_path):
    from lightsd.audio import NullAudio, source_from_spec
    from lightsd.config import Config
    from lightsd.engine import Engine
    from lightsd.library import Library
    from .test_core import GOOD
    cfg = Config(serial_port=None, data_dir=str(tmp_path))
    make_bundle(cfg.music_dir / 'quiet_test')
    library = Library(cfg.animations_dir)
    library.save('good', GOOD)
    factory = lambda spec: source_from_spec(cfg, spec)
    engine = Engine(cfg, library, NullAudio(), audio_factory=factory)
    engine.start(restore=False)
    try:
        engine.activate('good')
        engine.set_audio({'source': 'music', 'name': 'quiet_test', 'play': False})
        engine.music_control({'volume': 0.17})
    finally:
        engine.stop()
    restored = Engine(cfg, library, NullAudio(), audio_factory=factory)
    restored.start()
    try:
        assert restored.audio.name == 'music'
        assert restored.current.name == 'good'
        assert restored.audio.status()['volume'] == 0.17
        restored.activate('good')
        assert restored.audio.name == 'none'
    finally:
        restored.stop()


def test_output_callback_uses_dac_clock_and_releases_device(tmp_path, monkeypatch):
    streams = []
    class Stream:
        closed = False
        def start_stream(self):
            pass
        def stop_stream(self):
            pass
        def close(self):
            self.closed = True
    class Audio:
        terminated = False
        def open(self, **_kw):
            stream = Stream()
            streams.append(stream)
            return stream
        def terminate(self):
            self.terminated = True
    audio = Audio()
    monkeypatch.setitem(__import__('sys').modules, 'pyaudio', SimpleNamespace(
        PyAudio=lambda: audio, paFloat32=1, paContinue=0, paAbort=2, paOutputUnderflow=4))
    clock = [1.0]
    monkeypatch.setattr('lightsd.music.source.time.monotonic', lambda: clock[0])
    source = MusicSource(make_bundle(tmp_path / 'score'))
    source.start()
    raw, flag = source._output(None, 480, {'current_time': 100, 'output_buffer_dac_time': 100.02}, 4)
    assert flag == 0 and len(raw) == 480 * 8
    assert source.position() == 0
    clock[0] = 1.025
    assert source.position() == pytest.approx(240, abs=1)
    assert source.underruns == 1
    source.stop()
    assert streams[0].closed and audio.terminated


def test_stalled_audio_callback_is_reported(tmp_path, monkeypatch):
    source = MusicSource(make_bundle(tmp_path / 'score'))
    source._running = True
    source._callback_time = 1.0
    monkeypatch.setattr('lightsd.music.source.time.monotonic', lambda: 3.0)
    assert not source.features().active
    assert source.error == 'audio device callback stalled'

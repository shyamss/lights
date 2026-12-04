import json
import time

import pytest

from lightsd.audio import NullAudio, source_from_spec
from lightsd.config import Config
from lightsd.engine import Engine
from lightsd.library import Library
from lightsd.music.playlist import Playlist
from lightsd.music.source import MusicSource
from .test_api import client, H
from .test_music import make_bundle, bundle_zip


def wait_for(predicate, seconds=4):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(.02)
    assert predicate()


def test_sequence_wrap_shuffle_and_removed_current():
    p = Playlist(dict(entries=['one', 'two', 'three'], mode='sequence', enabled=True))
    assert p.next_index() == 0
    p.index = 2
    assert p.next_index() == 0
    p.index = 1
    p.update({'entries':['one','three']})
    assert p.next_index() == 1
    p.index = 0
    p.update({'mode':'shuffle'})
    assert {p.next_index() for _ in range(20)} == {1}
    p.update({'entries':['one']})
    assert p.next_index() == 0
    for bad in ({'entries':['../escape']}, {'mode':'bogus'}, {'enabled':1}, {'entries':['one','one']}, {'entries':[], 'enabled':True}):
        with pytest.raises(ValueError):
            p.update(bad)


def test_playlist_api_validation_and_edit_does_not_interrupt(client, tmp_path):
    for name in ('one','two','three'):
        source = make_bundle(tmp_path / name, name)
        assert client.put(f'/api/music/bundles/{name}', headers=H, content=bundle_zip(source)).status_code == 200
    assert client.get('/api/playlist').status_code == 401
    assert client.put('/api/playlist', headers=H, json={'entries':['missing']}).status_code == 422
    assert client.post('/api/playlist/next', headers=H).status_code == 422
    client.post('/api/audio/source', headers=H, json={'source':'music','name':'one','play':False,'volume':.37,'latency_ms':90})
    result = client.put('/api/playlist', headers=H, json={'entries':['one','two','three'], 'enabled':True}).json()
    assert result['current'] == 'one' and result['enabled']
    status = client.get('/api/music', headers=H).json()['status']
    assert status['volume'] == .37 and status['latency_ms'] == 90 and not status['loop']
    client.patch('/api/music', headers=H, json={'paused':True})
    position = client.get('/api/music', headers=H).json()['status']['position_s']
    result = client.put('/api/playlist', headers=H, json={'entries':['two','three']}).json()
    assert result['current'] == 'one'  # finish removed song
    assert client.get('/api/music', headers=H).json()['status']['position_s'] == position
    assert client.post('/api/playlist/next', headers=H).json()['current'] == 'two'
    assert client.post('/api/playlist/next', headers=H).json()['current'] == 'three'
    assert client.post('/api/playlist/next', headers=H).json()['current'] == 'two'
    client.put('/api/playlist', headers=H, json={'enabled':False})
    assert client.get('/api/music', headers=H).json()['status']['loop']
    client.put('/api/playlist', headers=H, json={'enabled':True})
    client.post('/api/audio/source', headers=H, json={'source':'none'})
    assert not client.get('/api/playlist', headers=H).json()['enabled']


def test_automatic_advancement_pause_and_restart_persistence(tmp_path):
    cfg = Config(serial_port=None, data_dir=str(tmp_path))
    for name in ('one','two'):
        make_bundle(cfg.music_dir / name, name)
    factory = lambda spec: source_from_spec(cfg, spec)
    engine = Engine(cfg, Library(cfg.animations_dir), NullAudio(), audio_factory=factory)
    engine.start(restore=False)
    try:
        engine.set_audio({'source':'music','name':'one','play':False,'volume':.42,'latency_ms':40})
        engine.update_playlist({'entries':['one','two'],'enabled':True})
        engine.music_control({'paused':True})
        source = engine.audio
        source.transport.cursor = len(source.bundle.audio)
        source.transport.finished = True
        source._finished_time = time.monotonic() - 1
        engine._playlist_tick()
        assert engine.audio is source
        engine.music_control({'paused':False})
        wait_for(lambda: engine.audio.bundle.name == 'two')
        assert engine.audio.status()['volume'] == .42
        assert engine.audio.status()['latency_ms'] == 40
    finally:
        engine.stop()
    restored = Engine(cfg, Library(cfg.animations_dir), NullAudio(), audio_factory=factory)
    restored.start(restore=False)
    try:
        assert restored.playlist.enabled and restored.playlist.index == 1
        assert restored.audio.bundle.name == 'two' and not restored.audio.transport.loop
        source = restored.audio
        with source.transport.lock:
            source.transport.cursor = len(source.bundle.audio)
            source.transport.finished = True
            source._finished_time = time.monotonic() - 1
        wait_for(lambda: restored.audio.bundle.name == 'one')
    finally:
        restored.stop()


def test_waits_for_dac_and_light_delay(tmp_path, monkeypatch):
    source = MusicSource(make_bundle(tmp_path), play=False, loop=False, latency_ms=100)
    source.transport.finished = True
    source._finished_time = 10
    monkeypatch.setattr('lightsd.music.source.time.monotonic', lambda: 10.05)
    assert not source.playback_finished()
    monkeypatch.setattr('lightsd.music.source.time.monotonic', lambda: 10.11)
    assert source.playback_finished()


def test_failed_next_is_not_retried_and_previous_source_survives(tmp_path):
    cfg = Config(serial_port=None, data_dir=str(tmp_path))
    for name in ('one','two'):
        make_bundle(cfg.music_dir / name, name)
    fail = [False]
    def factory(spec):
        if fail[0] and spec.get('name') == 'two':
            raise OSError('unreadable bundle')
        return source_from_spec(cfg, spec)
    engine = Engine(cfg, Library(cfg.animations_dir), NullAudio(), audio_factory=factory)
    engine.start(restore=False)
    try:
        engine.set_audio({'source':'music','name':'one','play':False})
        engine.update_playlist({'entries':['one','two'],'enabled':True})
        fail[0] = True
        engine.update_playlist({}, action='next')
        assert engine.audio.bundle.name == 'one'
        assert not engine.playlist.enabled
        assert 'unreadable bundle' in engine.playlist.error
    finally:
        engine.stop()

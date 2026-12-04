import io
import json

from lightsd.audio import NullAudio, source_from_spec
from lightsd.config import Config
from lightsd.engine import Engine
from lightsd.library import Library
from lightsd.music.gallery import GallerySync
from .test_music import make_bundle


def test_bridge_reports_catalog_applies_edits_once_and_hides_private_audio(tmp_path, monkeypatch):
    cfg = Config(serial_port=None, data_dir=str(tmp_path))
    key = tmp_path / 'bridge-key'
    key.write_text('private-test-key')
    cfg.gallery = {'url':'https://example.test/api/tree/sync','token_file':str(key)}
    make_bundle(cfg.music_dir / 'one', 'one')
    make_bundle(cfg.music_dir / 'two', 'two')
    manifest = cfg.music_dir / 'two' / 'manifest.json'
    meta = json.loads(manifest.read_text())
    meta['title'] = 'A long historical animation description. ' * 10
    manifest.write_text(json.dumps(meta))
    engine = Engine(cfg, Library(cfg.animations_dir), NullAudio(), audio_factory=lambda s: source_from_spec(cfg,s))
    engine._load_state()
    engine._running = True
    requests = []
    desired = dict(entries=['one','two'],mode='sequence',enabled=True,revision=1,action='restart')
    def request(req, timeout):
        requests.append(json.loads(req.data))
        assert req.headers['Authorization'] == 'Bearer private-test-key'
        assert req.headers['User-agent'] == 'LightsController/1.0'
        return io.BytesIO(json.dumps(desired).encode())
    monkeypatch.setattr('lightsd.music.gallery._post', request)
    bridge = GallerySync(engine)
    try:
        engine.set_audio({'source':'music','name':'one','play':False,'volume':.29})
        bridge.sync()
        source = engine.audio
        bridge.sync()
        assert engine.audio is source  # restart command is acknowledged only once
        assert engine.gallery_revision == 1
        assert requests[-1]['applied_revision'] == 1
        assert [s['name'] for s in requests[-1]['catalog']] == ['one','two']
        assert requests[-1]['catalog'][1]['title'] == 'Two'
        assert set(requests[-1]['playback']) == {'name','volume','paused','position_s','finished'}
        assert 'private-test-key' not in json.dumps(requests)
        desired.update(revision=2, action='next')
        bridge.sync()
        assert engine.audio.bundle.name == 'two'
        desired.update(revision=3, entries=['missing'], action=None)
        bridge.sync()
        assert engine.audio.bundle.name == 'two'
        assert engine.gallery_revision == 3 and 'no installed' in engine.playlist.error
    finally:
        engine.stop()


def test_corrupt_catalog_entries_are_skipped(tmp_path):
    cfg=Config(serial_port=None,data_dir=str(tmp_path))
    for name,content in [('broken','[]'),('zero','{"duration_samples":1,"sample_rate":0}'),('good','{"duration_samples":48000,"sample_rate":48000}')]:
        directory=cfg.music_dir/name
        directory.mkdir(parents=True)
        (directory/'manifest.json').write_text(content)
    engine=Engine(cfg,Library(cfg.animations_dir),NullAudio())
    assert GallerySync(engine).catalog()==[{'name':'good','title':'Good','duration_s':1.0}]

"""Regression cases from the reliability audit; no live hardware is used."""
import json
from types import SimpleNamespace
import sys
import numpy as np
import pytest

from lightsd import cli
from lightsd.audio import NullAudio, source_from_spec
from lightsd.config import Config
from lightsd.engine import Engine
from lightsd.library import Library, check_name
from lightsd.music.bundle import load_bundle
from lightsd.music.source import MusicSource
from lightsd.validate import static_check
from .test_core import GOOD
from .test_music import make_bundle
from .test_api import client, H


@pytest.mark.parametrize('statement', [
    'from numpy import load as read',
    'from numpy import fromfile as read',
    'from numpy import lib as helper',
    'from numpy import *',
    'import numpy.lib.npyio as helper',
    'from numpy.lib.npyio import load as read',
    'from numpy import __dict__ as namespace',
])
def test_validator_rejects_import_bypasses(statement):
    assert not static_check(statement+'\n'+GOOD).ok


def test_validator_rejects_dump_file_access_and_nonfinite_defaults():
    assert not static_check('import numpy as np\n'+GOOD+"\nx=np.zeros(1).dump('anything')\n").ok
    assert not static_check(GOOD.replace('0.5','1e999')).ok
    assert not static_check(GOOD.replace('"good"','17')).ok


@pytest.mark.parametrize('name',['good\n',17,None])
def test_names_reject_nonidentifiers(name):
    with pytest.raises(ValueError):
        check_name(name)


def test_parameter_patch_is_atomic_and_finite(tmp_path):
    cfg=Config(serial_port=None,data_dir=str(tmp_path))
    lib=Library(cfg.animations_dir)
    lib.save('good',GOOD.replace('"on": True','"on": True, "count": 2'))
    eng=Engine(cfg,lib,NullAudio())
    eng._load_state()
    try:
        eng.activate('good')
        before=dict(eng.current.params)
        with pytest.raises((ValueError,TypeError)):
            eng.set_params({'speed':.9,'count':'invalid'})
        assert eng.current.params==before
        with pytest.raises(ValueError):
            eng.set_params({'speed':'nan'})
        assert eng.current.params==before
    finally:
        eng.stop()


def test_activation_bad_parameter_returns_validation_error(client):
    assert client.post('/api/animations',headers=H,json={'code':GOOD}).status_code==200
    result=client.post('/api/animations/good/activate',headers=H,json={'params':{'speed':'oops'}})
    assert result.status_code==422
    assert client.get('/api/status',headers=H).json()['active'] is None


@pytest.mark.parametrize('state',[[],None,{'params':[],'gallery_revision':'bad'},{'playlist':17}])
def test_malformed_persisted_state_does_not_prevent_start(tmp_path,state):
    cfg=Config(serial_port=None,data_dir=str(tmp_path))
    cfg.state_file.write_text(json.dumps(state))
    engine=Engine(cfg,Library(cfg.animations_dir),NullAudio())
    engine.start(restore=False)
    try:
        assert engine.status()['playlist']['gallery_revision']==0
        assert isinstance(engine.saved_params,dict)
    finally:
        engine.stop()


def test_music_settings_survive_source_changes(tmp_path):
    cfg=Config(serial_port=None,data_dir=str(tmp_path))
    make_bundle(cfg.music_dir/'one','one')
    make_bundle(cfg.music_dir/'two','two')
    engine=Engine(cfg,Library(cfg.animations_dir),NullAudio(),audio_factory=lambda s:source_from_spec(cfg,s))
    engine._load_state()
    options=dict(volume=.83,play=False,loop=False,mic=False,latency_ms=73,echo_delay_ms=29)
    try:
        engine.set_audio(dict(source='music',name='one',**options))
        engine.set_audio({'source':'none'})
        engine.set_audio({'source':'music','name':'two'})
        status=engine.audio.status()
        assert all(status[key]==options[key] for key in ('volume','loop','mic','latency_ms','echo_delay_ms'))
        assert engine.audio.play is False
    finally:
        engine.stop()


def test_cli_preserves_saved_options_and_allows_explicit_overrides(monkeypatch):
    calls=[]
    options=dict(volume=.8,loop=False,play=False,mic=True,latency_ms=60,echo_delay_ms=24)
    def api(method,path,data=None,**kw):
        calls.append((method,path,data))
        if method=='GET':
            return {'spec':dict(source='none',**options)}
        return data
    monkeypatch.setattr(cli,'_api',api)
    monkeypatch.setattr(cli,'_print',lambda _:None)
    cli.main(['music','play','piece'])
    assert calls[-1][2]==dict(source='music',name='piece',**options)
    cli.main(['music','play','piece','--volume','.4','--no-mic','--loop','--audible'])
    assert calls[-1][2]==dict(source='music',name='piece',**{**options,'volume':.4,'mic':False,'loop':True,'play':True})


def test_bundle_rejects_npz_disguised_as_light_array(tmp_path):
    path=make_bundle(tmp_path)
    with (path/'lights.npy').open('wb') as out:
        np.savez(out,frames=np.zeros((120,100,3),np.uint8))
    with pytest.raises(ValueError):
        load_bundle(path)


def test_microphone_failure_aborts_duplex_output(tmp_path,monkeypatch):
    monkeypatch.setitem(sys.modules,'pyaudio',SimpleNamespace(paAbort=2,paContinue=0))
    source=MusicSource(make_bundle(tmp_path))
    source.mic_error='echo failure'
    monkeypatch.setattr(source,'_capture',lambda *a:(None,2))
    raw,flag=source._duplex(b'',480,{},0)
    assert flag==2 and raw==bytes(480*8)
    assert 'echo failure' in source.error


@pytest.mark.parametrize('updates',[{'fps':0},{'fps':float('nan')},{'crossfade_s':-1},{'baud':0},{'audio':[]},{'max_strikes':False}])
def test_invalid_config_rejected_before_workers(tmp_path,updates):
    cfg=Config(serial_port=None,data_dir=str(tmp_path),**updates)
    with pytest.raises(ValueError):
        Engine(cfg,Library(cfg.animations_dir),NullAudio())


def test_upload_stream_limit_keeps_existing_file(client,monkeypatch,tmp_path):
    import lightsd.api as api
    monkeypatch.setattr(api,'MAX_MEDIA_BYTES',8)
    assert client.put('/api/audio/files/test.mp3',headers=H,content=b'original').status_code==200
    result=client.put('/api/audio/files/test.mp3',headers={**H,'content-length':'1'},content=b'oversized')
    assert result.status_code==413
    # The successful upload is untouched; no temporary files appear in the list.
    assert client.get('/api/audio',headers=H).json()['files']==['test.mp3']
    assert (tmp_path/'media'/'test.mp3').read_bytes()==b'original'


def test_sandbox_load_validates_before_execution(tmp_path):
    from lightsd.sandbox import Sandbox,AnimationError
    marker=tmp_path/'must_not_exist.npy'
    box=Sandbox(2)
    try:
        with pytest.raises(AnimationError):
            box.load(f"from numpy import save as emit\nemit({str(marker)!r},[1])\n"+GOOD,'unsafe')
        assert not marker.exists()
    finally:
        box.close()


def test_shutdown_joins_render_and_serial_and_closes_port(tmp_path):
    from .test_core import FakeSerial,_wait
    class Serial(FakeSerial):
        closed=False
        def close(self):
            self.closed=True
    port=Serial()
    cfg=Config(serial_port=None,data_dir=str(tmp_path),fps=.01)
    engine=Engine(cfg,Library(cfg.animations_dir),NullAudio(),serial_factory=lambda:port)
    engine.start(restore=False)
    assert _wait(lambda:engine._ser is not None)
    engine.stop()
    assert port.closed
    assert not engine._render_thread.is_alive() and not engine._serial_thread.is_alive()


def test_short_serial_write_is_a_failure_not_a_sent_frame(tmp_path):
    class Port:
        closed=False
        def write(self,data):return len(data)-1
        def close(self):self.closed=True
    cfg=Config(serial_port=None,data_dir=str(tmp_path))
    engine=Engine(cfg,Library(cfg.animations_dir),NullAudio())
    port=Port()
    engine._ser=port
    assert not engine._write(b'packet')
    assert port.closed and engine._ser is None


def test_parallel_preview_builders_use_isolated_scratch_files(tmp_path,monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    import threading
    from tools import music_build
    barrier=threading.Barrier(2)
    def render(bundle,directory,**kwargs):
        scratch=directory/'preview.wav'
        scratch.write_text(bundle.name)
        barrier.wait(timeout=5)
        assert scratch.read_text()==bundle.name
        result=directory/f'{bundle.name}_preview.mp4'
        result.write_text(bundle.name)
        return result
    monkeypatch.setattr(music_build,'_preview',render)
    with ThreadPoolExecutor(2) as pool:
        futures=[pool.submit(music_build.preview,SimpleNamespace(name=name),tmp_path) for name in ('one','two')]
        assert [f.result().read_text() for f in futures]==['one','two']
    assert sorted(p.name for p in tmp_path.iterdir())==['one_preview.mp4','two_preview.mp4']


def test_failed_preview_render_keeps_existing_preview(tmp_path,monkeypatch):
    from tools import music_build
    destination=tmp_path/'one_preview.mp4'
    destination.write_bytes(b'previous-complete-preview')
    def fail(bundle,directory,**kwargs):
        (directory/'preview.wav').write_bytes(b'partial')
        raise RuntimeError('encoder failed')
    monkeypatch.setattr(music_build,'_preview',fail)
    with pytest.raises(RuntimeError,match='encoder failed'):
        music_build.preview(SimpleNamespace(name='one'),tmp_path)
    assert destination.read_bytes()==b'previous-complete-preview'
    assert list(tmp_path.iterdir())==[destination]


def test_numpy_array_reductions_work_with_import_restrictions():
    from lightsd.validate import validate
    code='''import numpy as np
META = {"name": "reduction"}
def render(t,dt,n,sdk,params):
    values=np.full((n,3),120.0)
    values-=values.min(axis=1)[:,None]
    return values
'''
    result=validate(code,seconds=.05)
    assert result.ok,result.errors
    assert not static_check('import numpy._core._methods as helper\n'+GOOD).ok


def test_volume_change_during_bundle_load_applies_to_new_source(tmp_path):
    import threading
    cfg=Config(serial_port=None,data_dir=str(tmp_path))
    for name in ('one','two'):
        make_bundle(cfg.music_dir/name,name)
    loading=threading.Event()
    release=threading.Event()
    changing=threading.Event()
    changed=threading.Event()
    errors=[]
    def factory(spec):
        if spec.get('name')=='two':
            loading.set()
            assert release.wait(5)
        return source_from_spec(cfg,spec)
    engine=Engine(cfg,Library(cfg.animations_dir),NullAudio(),audio_factory=factory)
    engine._load_state()
    engine.set_audio({'source':'music','name':'one','volume':.8,'play':False})
    def switch():
        try: engine.set_audio({'source':'music','name':'two'})
        except Exception as error: errors.append(error)
    def volume():
        changing.set()
        try: engine.music_control({'volume':.43})
        except Exception as error: errors.append(error)
        finally: changed.set()
    swap=threading.Thread(target=switch)
    control=threading.Thread(target=volume)
    try:
        swap.start()
        assert loading.wait(5)
        control.start()
        assert changing.wait(5)
        changed.wait(.1)
        release.set()
        swap.join(5)
        control.join(5)
        assert not swap.is_alive() and not control.is_alive() and not errors
        assert engine.audio.bundle.name=='two' and engine.audio.transport.volume==.43
    finally:
        release.set()
        swap.join(5)
        if control.ident is not None: control.join(5)
        engine.stop()


def test_reconnect_does_not_reuse_previous_receivers_wiring_profile(tmp_path):
    cfg=Config(serial_port=None,data_dir=str(tmp_path),branches=[
        {'name':'left','count':50,'pin':16},{'name':'right','count':50,'pin':17}])
    engine=Engine(cfg,Library(cfg.animations_dir),NullAudio())
    engine._parse_esp_line(f'serial_receiver ready pixels=100 branches=2 layout={engine.layout.wiring_id}')
    assert engine.layout_status()['hardware_verified']
    engine._drop_serial(OSError('disconnected'))
    assert not engine.layout_status()['hardware_verified']
    assert not engine.layout_status()['hardware_compatible']
    engine._parse_esp_line(f'serial_receiver ready pixels=100 branches=2 layout={engine.layout.wiring_id}')
    engine._parse_esp_line('serial_receiver ready fallback=rainbow')
    assert not engine.layout_status()['hardware_verified']

import json
from pathlib import Path
import time

import numpy as np
import pytest

from lightsd import protocol
from lightsd.audio import NullAudio, source_from_spec
from lightsd.config import Config
from lightsd.engine import Engine
from lightsd.layout import Layout
from lightsd.library import Library
from lightsd.sdk import SDK
from lightsd.strip_video import LayoutRenderer
from lightsd.validate import validate
from .test_api import client, H
from .test_core import FakeSerial
from .test_music import make_bundle
from .test_music_rescore import digest

BRANCHES=[dict(name='left',count=3,pin=16),dict(name='right',count=5,pin=17,reverse=True)]
PROGRAM='''META = {"name": "branch_test"}
PARAMS = {}
def setup(sdk):
    sdk.branch("left").state["color"] = (220, 10, 5)
def render(t, dt, n, sdk, params):
    out = sdk.canvas()
    left = sdk.branch("left")
    right = sdk.branch("right")
    left.paint(out, left.state["color"])
    right.view(out)[:] = (5, 20, 230)
    right.view(out)[:, 0] = right.u * 100
    return out
'''


def test_layout_validation_direction_and_firmware_generation(tmp_path):
    layout=Layout(branches=BRANCHES,require_pins=True)
    assert layout.n==8 and layout.branches[1].offset==3
    pixels=np.arange(24,dtype=np.uint8).reshape(8,3)
    mapped=np.frombuffer(layout.to_wire(pixels.tobytes()),np.uint8).reshape(8,3)
    np.testing.assert_array_equal(mapped[:3],pixels[:3])
    np.testing.assert_array_equal(mapped[3:],pixels[3:][::-1])
    header=layout.firmware_header()
    assert 'NUM_LEDS 8' in header and 'BRANCH_COUNT 2' in header
    assert 'WS2811, 17, COLOR_ORDER>(pixels + 3, 5)' in header
    changed=[dict(b,reverse=False) for b in BRANCHES]
    assert Layout(branches=changed).wiring_id==layout.wiring_id
    changed[0]['name']='renamed'
    assert Layout(branches=changed).wiring_id==layout.wiring_id
    for branches in ([dict(name='left',count=0,pin=16)],
                     [dict(name='left',count=True,pin=16)],
                     [BRANCHES[0],dict(BRANCHES[1],name='left')],
                     [BRANCHES[0],dict(BRANCHES[1],pin=16)],
                     [dict(name='../escape',count=2,pin=16)],
                     [dict(name='left',count=1001,pin=16)],
                     [dict(name='left',count=2,pin=8)],
                     [dict(name='left',count=2,pin=16,reverse='yes')]):
        with pytest.raises(ValueError):Layout(branches=branches,require_pins=True)
    with pytest.raises(ValueError,match='sum'):Layout(100,BRANCHES)
    with pytest.raises(ValueError,match='needs an output pin'):Layout(branches=[dict(name='left',count=3)],require_pins=True)
    path=tmp_path/'config.json';path.write_text(json.dumps({'branches':BRANCHES}))
    cfg=Config.load(str(path))
    assert cfg.num_leds==8 and cfg.layout.logical_spec()==layout.logical_spec()


def test_branch_local_coordinates_state_and_sandbox():
    layout=Layout(branches=BRANCHES)
    sdk=SDK(8,layout.logical_spec())
    frame=sdk.canvas()
    sdk.branch('left').paint(frame,(200,0,0))
    sdk.branch('right').paint(frame,np.tile((0,30,100),(5,1)))
    np.testing.assert_array_equal(frame[:3],np.tile((200,0,0),(3,1)))
    assert sdk.branch('right').u.tolist()==[0,.25,.5,.75,1]
    assert sdk.branch('right').indices.tolist()==[3,4,5,6,7]
    sdk.branch('left').state['count']=1
    assert sdk.branch('right').state=={}
    report=validate(PROGRAM,n=8,branches=layout.logical_spec(),seconds=.2)
    assert report.ok,report.errors
    legacy=SDK(100)
    assert list(legacy.branches)==['main'] and legacy.branch('main').n==100


def test_engine_routes_named_branches_and_rejects_wrong_firmware(tmp_path):
    cfg=Config(serial_port=None,data_dir=str(tmp_path),num_leds=8,branches=BRANCHES,crossfade_s=0)
    library=Library(cfg.animations_dir);library.save('branch_test',PROGRAM)
    serial=FakeSerial()
    engine=Engine(cfg,library,NullAudio(),serial_factory=lambda:serial)
    engine.start(restore=False)
    try:
        engine.activate('branch_test')
        time.sleep(.12)
        assert not serial.frames()  # unverified multi-output firmware cannot receive frames
        engine._parse_esp_line(f'serial_receiver ready pixels=8 branches=2 layout={engine.layout.wiring_id}')
        deadline=time.monotonic()+3
        while not serial.frames() and time.monotonic()<deadline:time.sleep(.02)
        assert serial.frames()
        pixels=np.frombuffer(serial.frames()[-1][4:-1],np.uint8).reshape(8,3)
        np.testing.assert_array_equal(pixels[:3],np.tile((220,10,5),(3,1)))
        np.testing.assert_array_equal(pixels[3:],np.column_stack((np.arange(4,-1,-1)*25,np.full(5,20),np.full(5,230))))
        assert engine.layout_status()['hardware_verified']
        engine._parse_esp_line('stats pixels=100 branches=1 layout=wrong')
        assert not engine._write(protocol.encode_frame(bytes(24)))
        assert not engine.layout_status()['hardware_compatible']
    finally:engine.stop()


def test_layout_api_and_row_preview(client):
    assert client.get('/api/layout').status_code==401
    data=client.get('/api/layout',headers=H).json()
    assert data['num_leds']==100 and data['branches'][0]['name']=='main'
    layout=Layout(branches=BRANCHES)
    renderer=LayoutRenderer(layout)
    pixels=np.zeros((8,3),np.uint8);pixels[:3,0]=230;pixels[3:,2]=230
    frame=renderer.frame(pixels)
    assert frame.shape==(96,40,3)
    assert frame[:48,:,0].sum()>frame[:48,:,2].sum()
    assert frame[48:,:,2].sum()>frame[48:,:,0].sum()


def test_music_rescore_changes_layout_without_changing_audio(tmp_path):
    import subprocess,sys
    root=Path(__file__).resolve().parents[1]
    source=make_bundle(tmp_path/'source',n=100)
    animation=tmp_path/'branch_test.py';animation.write_text(PROGRAM)
    layout_file=tmp_path/'layout.json';layout_file.write_text(json.dumps({'branches':BRANCHES}))
    destination=tmp_path/'branch_test'
    result=subprocess.run([sys.executable,str(root/'tools/music_rescore.py'),'--bundle',str(source),
                           '--animation',str(animation),'--out',str(destination),'--layout',str(layout_file),'--no-preview'],
                          cwd=root,capture_output=True,text=True,timeout=30)
    assert result.returncode==0,result.stdout+result.stderr
    from lightsd.music.bundle import load_bundle
    bundle=load_bundle(destination)
    assert bundle.lights.shape==(120,8,3)
    assert bundle.manifest['branches']==Layout(branches=BRANCHES).logical_spec()
    assert digest(source/'backdrop.wav')==digest(destination/'backdrop.wav')
    # Exercise the combined audio/video path too: it formerly assumed 100 pixels.
    from tools.music_build import preview
    clip=preview(bundle,tmp_path,stimuli=[],volume=.2)
    streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries',
                        'stream=codec_type','-of','json',str(clip)],text=True))['streams']
    assert {s['codec_type'] for s in streams}=={'audio','video'}
    cfg=Config(serial_port=None,data_dir=str(tmp_path),num_leds=8,branches=BRANCHES)
    cfg.music_dir.mkdir()
    destination.rename(cfg.music_dir/'branch_test')
    assert source_from_spec(cfg,dict(source='music',name='branch_test',play=False)).bundle.name=='branch_test'
    cfg.branches=[dict(BRANCHES[0],name='other'),BRANCHES[1]]
    with pytest.raises(ValueError,match='branch layout'):
        source_from_spec(cfg,dict(source='music',name='branch_test',play=False))

import importlib.util
from pathlib import Path
import numpy as np
from lightsd.sdk import SDK
from lightsd.validate import static_check
from tools import carol_bells

ROOT=Path(__file__).resolve().parents[1]
def module(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'animations'/f'{name}.py')
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m
v=module('carol_bells_living_glass')
old=module('carol_bells_cathedral')

def frame(b,n=100):
    return v.render(b/2.2,1/60,n,SDK(n),v.PARAMS)

def test_exact_melodic_evidence_and_preserved_musical_clock():
    notes=[vars(n) for n in carol_bells.compose()[0]]
    for beat,pitch in v.MELODY_CUES:
        if beat==333:
            continue
        assert any(abs(n['t']*2.2-beat)<1e-5 and n['pitch']==pitch for n in notes)
    for b in np.arange(0,333,.37):
        assert v.attack(b)==old.attack(b)
    assert [(c['start'],c['end']) for c in v.LIGHT_SCORE]==[(c['start'],c['end']) for c in old.LIGHT_SCORE]

def test_varied_fluid_spatial_behavior_and_color_development():
    x=np.linspace(0,1,100)
    for b in (42,83,137,183,240):
        a=frame(b).astype(float)
        c=frame(b+.75).astype(float)
        # Motion must change the spatial distribution, not just brightness.
        p=a.max(axis=1)/max(1,a.max())
        q=c.max(axis=1)/max(1,c.max())
        assert np.linalg.norm(p-q)>.35
        # Broad textures include many intermediate intensities.
        assert np.count_nonzero((p>.05)&(p<.75))>20
    # Melody varies color within one harmony, and returning harmony develops it.
    assert abs(v.note_state(30.4)[2]-v.note_state(31.4)[2])>.1
    assert np.linalg.norm(v.palette(30.4)-v.palette(31.4))>5
    assert np.linalg.norm(v.palette(32)-v.palette(38))>10
    # Retain actual phrase releases rather than filling them with ambient color.
    assert frame(311).max()==0
    assert frame(303).max()>35
    assert not frame(0).any() and not frame(350).any()

def test_cue_launched_trails_persist_and_spread():
    x=np.linspace(0,1,100)
    # The violin tide is always present; different last-note positions add
    # decaying afterimages. Exercise a real launch, and its subsequent frames.
    for beat in (75,76,76.5):
        a=v.scene(2,beat+.15,x,100,v.palette(beat+.15))
        b=v.scene(2,beat+.65,x,100,v.palette(beat+.65))
        assert np.count_nonzero(a.max(axis=1)>20)>15
        assert np.linalg.norm(a-b)>100

def test_full_timeline_scales_and_remains_in_warm_green_gamut():
    report=static_check((ROOT/'animations/carol_bells_living_glass.py').read_text())
    assert report.ok,report.errors
    for n in (20,100):
        for b in np.arange(0,349,.63):
            a=frame(b,n).astype(float)
            assert a.shape==(n,3) and np.isfinite(a).all()
            assert np.all(a[:,2]<=.4*np.max(a[:,:2],axis=1)+1)
    np.testing.assert_array_equal(frame(86),frame(86))
    for beat in (24,72,120,168,216,288):
        idx=[0,24,72,120,168,216,288].index(beat)
        a=v.scene(idx-1,beat,np.linspace(0,1,100),100,v.palette(beat))
        np.testing.assert_array_equal(frame(beat),np.clip(a,0,255).astype(np.uint8))

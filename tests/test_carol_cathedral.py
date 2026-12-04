import importlib.util
from pathlib import Path
import numpy as np
from lightsd.sdk import SDK
from lightsd.validate import static_check

ROOT = Path(__file__).resolve().parents[1]
def module(name):
    path = ROOT / 'animations' / f'{name}.py'
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

old = module('carol_bells_emerald')
new = module('carol_bells_cathedral')

def test_green_and_gold_gamut_through_the_whole_piece():
    assert static_check((ROOT/'animations/carol_bells_cathedral.py').read_text()).ok
    for b in np.arange(0,349,.17):
        p = new.palette(b)
        assert p[0,1] > 3*max(p[0,0],p[0,2]) # emerald stays green, away from cyan
        assert p[1,0] > p[1,1] > p[1,2]      # warm gold, away from magenta
        rgb = new.render(b/2.2,1/60,100,SDK(100),new.PARAMS).astype(float)
        assert np.all(rgb[:,2] <= .4*np.max(rgb[:,:2],axis=1)+1)
    assert not new.render(new.MUSICAL_CONTEXT['duration'],1/60,100,SDK(100),new.PARAMS).any()

def test_geometry_and_attack_clock_preserved():
    for b in np.arange(0,349,.37):
        assert new.attack(b) == old.attack(b)
    assert [(c['start'],c['end'],c['scene']) for c in new.LIGHT_SCORE] == [(c['start'],c['end'],c['scene']) for c in old.LIGHT_SCORE]
    for n in (20,100):
        x = np.linspace(0,1,n)
        for scene, beat in enumerate((12,40,90,140,190,240,310)):
            for offset in np.arange(0,3,.1):
                a = old.scene(scene,beat+offset,x,n,new.palette(beat+offset))
                b = new.scene(scene,beat+offset,x,n,new.palette(beat+offset))
                # Geometry's illuminated support is identical despite layer hue selection.
                np.testing.assert_array_equal(a.max(axis=1)>0,b.max(axis=1)>0)
                if scene != 5: # the peak's champagne highlight was warmed as well
                    np.testing.assert_allclose(a.max(axis=1),b.max(axis=1))

def test_overlaps_preserve_a_whole_color():
    out=np.zeros((1,3))
    new.put(out,np.array([1]),(5,166,37))
    new.put(out,np.array([1]),(126,85,14))
    np.testing.assert_array_equal(out[0],(5,166,37))

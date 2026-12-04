import colorsys
import importlib.util
from pathlib import Path
import numpy as np
from lightsd.sdk import SDK
from lightsd.validate import static_check

ROOT=Path(__file__).resolve().parents[1]
def module(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'animations'/f'{name}.py')
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m
old=module('carol_bells_living_glass')
new=module('carol_bells_color_journey')

def test_approved_motion_and_intensity_unchanged_throughout_piece():
    assert new.MELODY_CUES==old.MELODY_CUES
    assert new.LIGHT_SCORE==old.LIGHT_SCORE
    for n in (20,100):
        for t in np.arange(0,159,.31):
            a=old.render(t,1/60,n,SDK(n),old.PARAMS)
            b=new.render(t,1/60,n,SDK(n),new.PARAMS)
            np.testing.assert_array_equal(a.max(axis=1),b.max(axis=1))
            assert b.dtype==np.uint8 and b.shape==(n,3)
    assert not new.render(0,1/60,100,SDK(100),new.PARAMS).any()

def test_broad_color_range_and_transformed_returning_themes():
    bins=set()
    for beat in np.arange(10,333,1.7):
        rgb=new.render(beat/2.2,1/60,100,SDK(100),new.PARAMS)
        for pixel in rgb[::3]:
            h,s,v=colorsys.rgb_to_hsv(*(pixel.astype(float)/255))
            if s>.55 and v>.15:
                bins.add(int(h*6)%6)
    assert len(bins)==6, bins
    # Same high-violin phrase in the three returns inhabits different color worlds.
    palettes=[new.lch_to_rgb(new.expressive_palette(b)) for b in (228,252,276)]
    for a,b in zip(palettes,palettes[1:]):
        assert np.linalg.norm(a-b)>.65
    # Meaningful color inflection during a motif within one phrase.
    assert np.linalg.norm(new.expressive_palette(30.4)-new.expressive_palette(31.4))>.01

def test_chromatic_transitions_are_continuous_and_saturated():
    report=static_check((ROOT/'animations/carol_bells_color_journey.py').read_text())
    assert report.ok,report.errors
    for cue in new.COLOR_SCORE[1:]:
        beat=cue['beat']
        assert np.abs(new.lch_to_rgb(new.expressive_palette(beat-1e-5))-new.lch_to_rgb(new.expressive_palette(beat))).max()<.001
    # Interpolation between opposed hues retains chroma, instead of fading to grey.
    a,b=new.COLOR_SCORE[2]['lch'][:2]
    middle=new.lch_blend(a,b,.5)
    assert middle[1]>=min(a[1],b[1])-.00001
    rgb=new.lch_to_rgb(middle)
    assert np.isfinite(rgb).all() and max(rgb)==1
    assert max(rgb)-min(rgb)>.4

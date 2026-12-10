import colorsys
import importlib.util
from pathlib import Path
import numpy as np
from lightsd.sdk import SDK
from lightsd.validate import static_check
from tools import trepak

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('trepak_visual',ROOT/'animations/trepak_chromatic_fireworks.py')
v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)

def frame(b,n=100):
    return v.render(trepak.beat_seconds(b),1/60,n,SDK(n),v.PARAMS)

def test_complete_source_and_independent_orchestral_arrangement():
    source,end=trepak.source_notes()
    assert len(source)==1029 and end==152
    notes,sections,duration=trepak.compose()
    keys={(round(n.t,7),n.pitch) for n in notes}
    assert all((round(trepak.beat_seconds(n['beat']+8),7),n['pitch']) in keys for n in source)
    assert {n.instrument for n in notes}==set(trepak.PROGRAMS)
    assert len(trepak.PROGRAMS)<=9 # never assign a melodic GM voice to drum channel 10
    assert all(n.t>=0 and n.dur>0 and 0<n.velocity<=127 for n in notes)
    assert max(n.t+n.dur for n in notes)<duration/48000
    assert 70<duration/48000<80
    assert abs(duration/48000-v.MUSICAL_CONTEXT['duration'])<1/48000
    assert sections[0]['start']==0 and sections[-1]['end']==duration
    assert all(a['end']==b['start'] for a,b in zip(sections,sections[1:]))
    assert all(40<=s['bpm']<=180 for s in sections)


def test_visual_clock_matches_actual_source_onsets_through_acceleration():
    for n in trepak.source_notes()[0]:
        b=n['beat']+8
        assert abs(v.musical_beat(trepak.beat_seconds(b))-b)<1e-6
    assert trepak.beat_seconds(153)-trepak.beat_seconds(152)<trepak.beat_seconds(129)-trepak.beat_seconds(128)
    assert trepak.beat_seconds(159)-trepak.beat_seconds(158)<trepak.beat_seconds(153)-trepak.beat_seconds(152)
    source={(round(n['beat']+8,7),n['pitch']) for n in trepak.source_notes()[0] if n['staff']==1}
    assert all((round(b,7),p) in source for b,p in v.MELODY)
    assert list(v.IMPACTS)==[(e['beat'],round(e['strength'],3)) for e in trepak.percussion_events() if e['kind']=='bass_drum']


def test_percussion_has_contrast_and_a_single_conclusive_cadence():
    events=trepak.percussion_events()
    assert max(e['beat'] for e in events)==159
    assert {e['kind'] for e in events if e['beat']==159}=={'bass_drum','snare','cymbal'}
    middle=[e for e in events if 72<=e['beat']<104]
    assert not any(e['kind'] in ('snare','cymbal') for e in middle)
    first=trepak.percussion_audio(round((trepak.beat_seconds(160)+4.5)*48000))
    second=trepak.percussion_audio(len(first))
    np.testing.assert_array_equal(first,second)
    assert np.isfinite(first).all()
    at=round(trepak.beat_seconds(159)*48000)
    assert np.max(abs(first[at:at+12000]))>np.max(abs(first[round(trepak.beat_seconds(80)*48000):round(trepak.beat_seconds(82)*48000)]))*1.5
    assert not first[-48000:].any()


def test_motion_travels_and_fluid_fields_keep_depth():
    x=np.linspace(0,1,100)
    for b in (16.2,47.2,82.2,109.2,136.2,155.2):
        a=frame(b).max(axis=1).astype(float)
        c=frame(b+.6).max(axis=1).astype(float)
        a/=max(a.max(),1);c/=max(c.max(),1)
        assert np.linalg.norm(a-c)>(.35 if b==82.2 else .6) # weighted middle deliberately moves more slowly
        assert np.count_nonzero((a>.05)&(a<.8))>15
    # Drum pressure fronts expand away from a changing center.
    colors=v.palette(24,0)
    a=np.zeros((100,3));c=np.zeros((100,3))
    v.pressure(a,x,24.05,colors,1)
    v.pressure(c,x,24.55,colors,1)
    assert np.linalg.norm(a/a.max()-c/c.max())>1
    # Whole-stage use happens through motion, not through constant uniform light.
    frames=np.array([frame(b) for b in np.arange(8,40,.19)])
    assert np.all((frames.max(axis=2)>35).any(axis=0))


def test_color_develops_on_phrases_and_transforms_return():
    a=v.palette(14,0);b=v.palette(126,0)
    assert np.linalg.norm(v.rgb(a)-v.rgb(b))>150
    bins=set()
    for b in np.arange(9,159,1.3):
        for pixel in frame(b)[::4]:
            h,s,val=colorsys.rgb_to_hsv(*(pixel.astype(float)/255))
            if s>.5 and val>.15:bins.add(int(h*6)%6)
    assert len(bins)==6,bins
    for at,_ in v.COLOR_SCORE[1:]:
        before=v.rgb(v.palette(at-1e-6,0));after=v.rgb(v.palette(at,0))
        assert np.max(abs(before-after))<.01


def test_scaling_sandbox_final_explosion_and_silence():
    report=static_check((ROOT/'animations/trepak_chromatic_fireworks.py').read_text())
    assert report.ok,report.errors
    for n in (20,100):
        for b in np.arange(0,160,.57):
            pixels=frame(b,n)
            assert pixels.shape==(n,3) and pixels.dtype==np.uint8
        at=trepak.beat_seconds(159)
        explosion=v.render(at+.025,1/60,n,SDK(n),v.PARAMS)
        assert np.all(explosion.max(axis=1)>70)
        assert not v.render(at+2.3,1/60,n,SDK(n),v.PARAMS).any()
        assert not frame(0,n).any() and not frame(176,n).any()
    np.testing.assert_array_equal(frame(43),frame(43))

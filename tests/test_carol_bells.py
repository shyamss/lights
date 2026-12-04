import importlib.util
from pathlib import Path
import numpy as np
from lightsd.sdk import SDK
from lightsd.validate import static_check
from tools import carol_bells as score

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('carol_visual', ROOT / 'animations/carol_bells_emerald.py')
visual = importlib.util.module_from_spec(spec)
spec.loader.exec_module(visual)

def frame(b, n=100):
    return visual.render(b / 2.2, 1/60, n, SDK(n), visual.PARAMS)

def test_orchestration_form_and_recognizable_theme():
    notes, sections, duration = score.compose()
    assert {n.instrument for n in notes} == set(score.PROGRAMS)
    assert all(n.t >= 0 and n.dur > 0 and 0 < n.velocity <= 127 for n in notes)
    assert max(n.t+n.dur for n in notes) < duration/48000 < 300
    assert sections[0]['start'] == 0 and sections[-1]['end'] == duration
    assert all(a['end'] == b['start'] for a,b in zip(sections, sections[1:]))
    assert abs(duration/48000-visual.MUSICAL_CONTEXT['duration']) < 1/48000
    opening = [n for n in notes if n.instrument == 'celesta' and n.t < 3*score.BEAT]
    assert [n.pitch for n in opening] == [65,64,65,62]
    assert np.allclose([n.t for n in opening], np.array([0,1,1.5,2])*score.BEAT)
    # Suspended middle deliberately removes busy inner ostinato and horn.
    middle = [n for n in notes if 120*score.BEAT <= n.t < 168*score.BEAT]
    assert not any(n.instrument in ('horn','violin','cello','timpani') for n in middle)
    assert sum(n.instrument == 'violin' for n in notes if 216*score.BEAT <= n.t < 288*score.BEAT) > 80
    final = [n for n in notes if n.t >= 333*score.BEAT-1e-7]
    assert final and {n.pitch%12 for n in final} <= {2,5,9}
    assert duration/48000-max(n.t+n.dur for n in final) > 6

def test_sandbox_scaling_finite_determinism_and_dark_seam():
    report = static_check((ROOT/'animations/carol_bells_emerald.py').read_text())
    assert report.ok, report.errors
    for n in (20,100):
        for b in np.arange(0,349,1.3):
            image = frame(b,n)
            assert image.shape == (n,3) and image.dtype == np.uint8
        assert not frame(0,n).any()
        assert not frame(350,n).any()
    np.testing.assert_array_equal(frame(87),frame(87))

def test_travel_coverage_tails_and_local_articulation():
    # Golden opening traveler reaches both ends over a phrase; it has a tail.
    x = np.linspace(0,1,100)
    tail = visual.ribbon(x,.65,.012,.12)
    assert np.count_nonzero(tail > .03) >= 8
    assert tail[np.argmin(abs(x-.60))] > tail[np.argmin(abs(x-.55))]
    frames = np.array([frame(b) for b in np.arange(1,24,.08)])
    gold = (frames[:,:,0] > frames[:,:,1]*1.2) & (frames[:,:,0]>70)
    coverage = gold.any(axis=0)
    assert coverage[:5].any() and coverage[-5:].any()
    assert coverage.sum() > 90
    # Changes must move shape after normalizing brightness.
    for start in (31,81,132,182,225):
        a,b = frame(start).max(axis=1).astype(float), frame(start+1).max(axis=1).astype(float)
        a /= max(a.max(),1)
        b /= max(b.max(),1)
        assert np.linalg.norm(a-b) > .5
    assert np.count_nonzero(frame(13).max(axis=1)<8) > 40
    assert frame(301).max() > 60
    assert frame(311).max() < 30  # authored phrase release

def test_palette_development_and_transition_continuity():
    # Distinct passages, controlled interpolation, saturated jewel colors.
    a,b = visual.palette(40),visual.palette(100)
    assert np.linalg.norm(a-b)>130
    for beat in np.arange(0,333,.5):
        assert np.max(np.abs(visual.palette(beat+.01)-visual.palette(beat))) < 1
        for color in visual.palette(beat):
            assert min(color)/max(color)<.65
    # Crossfades must avoid an unplanned discontinuity at scene changes.
    for beat in (24,72,120,168,216,288):
        idx = [0,24,72,120,168,216,288].index(beat)
        expected = visual.scene(idx-1,beat,np.linspace(0,1,100),100,visual.palette(beat))
        np.testing.assert_array_equal(frame(beat),np.clip(expected,0,255).astype(np.uint8))
        # Colors remain continuous even when an authored downbeat adds an accent.
        assert np.abs(visual.palette(beat-1e-5)-visual.palette(beat)).max() < .01

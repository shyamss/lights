import importlib.util
from pathlib import Path

import numpy as np

from lightsd.sdk import SDK
from lightsd.validate import static_check

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('reverie', ROOT / 'animations/christmas_reverie.py')
reverie = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reverie)


def frame(t, n=100, sdk=None):
    return reverie.render(t, 1 / 60, n, sdk or SDK(n), reverie.PARAMS)


def test_independent_visual_score_declares_counterpoint():
    assert static_check((ROOT / 'animations/christmas_reverie.py').read_text()).ok
    assert len({cue['scene'] for cue in reverie.LIGHT_SCORE}) == 7
    assert any(cue['phase'] < 0 for cue in reverie.LIGHT_SCORE)
    assert any(cue['phase'] > 0 for cue in reverie.LIGHT_SCORE)
    lantern = next(c for c in reverie.LIGHT_SCORE if c['scene'] == 'lanterns')
    # Three independent visual pulses span two dotted musical pulses.
    assert lantern['pulse'] * 3 == reverie.MUSICAL_CONTEXT['dotted_pulse_beats'] * 2
    assert not hasattr(reverie, 'NOTES')


def test_light_score_covers_loop_and_has_a_shared_rest():
    for t in np.arange(0, 172, .25):
        assert any(c['start'] <= t < c['end'] for c in reverie.LIGHT_SCORE)
    assert not frame(0).any()
    assert not frame(172).any()
    assert np.mean(frame(171.99)) < 1
    for n in (20, 100):
        for t in (4, 28, 59, 84, 106, 144, 164):
            pixels = frame(t, n)
            assert pixels.shape == (n, 3) and pixels.dtype == np.uint8
            assert np.isfinite(pixels).all()


def test_scenes_move_across_space_and_survive_random_access():
    sdk = SDK(100)
    for t in (28.25, 60.25, 107.25, 142.25):
        first = frame(t, sdk=sdk)
        frame(162, sdk=sdk)
        np.testing.assert_array_equal(first, frame(t, sdk=sdk))
        difference = np.abs(first.astype(int) - frame(t + 1).astype(int)).max(axis=1)
        assert np.count_nonzero(difference > 15) > 8
    # Falling flakes have a directional path, not four assigned instrument regions.
    a, b = frame(28), frame(29)
    assert np.count_nonzero(a.max(axis=1) > 50) > 8
    assert not np.array_equal(a, b)

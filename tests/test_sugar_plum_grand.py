import math

import numpy as np

from animations import sugar_plum_fairy as original
from animations import sugar_plum_grand_ballet as visual
from lightsd.sdk import SDK
from tools.sugar_plum_fairy import compose


def test_attack_cues_match_the_approved_score_without_anticipation():
    notes = compose()[0]
    for instrument, cues in (('piano', visual.PIANO_CUES), ('glockenspiel', visual.BELL_CUES)):
        expected = sorted({round(n.t * 72 / 60, 7) for n in notes if n.instrument == instrument})
        np.testing.assert_allclose([c[0] for c in cues], expected, atol=1e-7)
        for i, (beat, _, _) in enumerate(cues):
            assert visual.recent(cues, beat) == i
            assert visual.recent(cues, beat - .00001) == i - 1
    assert len(visual.PIANO_CUES) == 486 and len(visual.BELL_CUES) == 197
    assert visual.LIGHT_SCORE[1]['start'] == 8.5
    assert visual.LIGHT_SCORE[5]['start'] == 74.5
    assert visual.LIGHT_SCORE[-1]['start'] == 105.5


def test_whole_string_coverage_and_stronger_passage_response():
    for n in (20, 100):
        sdk = SDK(n)
        for beat in (4, 10, 20, 30, 40, 50, 64, 70, 80, 92, 100, 105.5):
            t = beat * 60 / 72
            frame = visual.render(t, 1 / 60, n, sdk, visual.PARAMS)
            old = original.render(t, 1 / 60, n, sdk, original.PARAMS)
            assert frame.shape == (n, 3) and frame.dtype == np.uint8
            assert np.count_nonzero(frame.max(axis=1) > 35) >= n * .9
            if n == 100:
                assert frame.max(axis=1).mean() > old.max(axis=1).mean() * 1.5
            assert frame.max(axis=1)[:max(1, n // 10)].mean() > 35
            assert frame.max(axis=1)[-max(1, n // 10):].mean() > 35


def test_written_attacks_make_broad_visible_gestures():
    n = 100
    sdk = SDK(n)
    off = dict(visual.PARAMS, music_accents=0)
    for beat in sorted({c[0] for c in visual.PIANO_CUES + visual.BELL_CUES if c[0] >= 2}):
        t = math.ceil(beat * 60 / 72 * 60) / 60
        frame = visual.render(t, 1 / 60, n, sdk, visual.PARAMS)
        baseline = visual.render(t, 1 / 60, n, sdk, off)
        difference = frame.astype(int) - baseline.astype(int)
        assert difference.sum() > n * 5, beat
        assert np.count_nonzero(difference.max(axis=1) > 2) >= n * .4, beat
        visual.render(t + 1, 1 / 60, n, sdk, visual.PARAMS)
        np.testing.assert_array_equal(frame, visual.render(t, 1 / 60, n, sdk, visual.PARAMS))
    for t in (0, visual.MUSICAL_CONTEXT['duration']):
        assert not visual.render(t, 1 / 60, n, sdk, visual.PARAMS).any()

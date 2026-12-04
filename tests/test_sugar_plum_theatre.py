import math

import numpy as np

from animations import sugar_plum_fairy_theatre as visual
from animations import sugar_plum_grand_ballet as approved
from lightsd.sdk import SDK
from tools.sugar_plum_fairy import compose


def isolated(beat):
    params = dict(visual.PARAMS, beat_anchor=0, chord_pulses=0)
    return visual.render(beat * 5 / 6, 1 / 60, 100, SDK(100), params)


def test_passages_and_real_chord_cues():
    assert visual.PIANO_CUES == approved.PIANO_CUES
    assert visual.BELL_CUES == approved.BELL_CUES
    cues = visual.LIGHT_SCORE
    assert all(a['end'] == b['start'] for a, b in zip(cues, cues[1:]))
    assert [c['start'] for c in cues if c['scene'] == 'triplet_stream'] == [44, 52]
    assert next(c['start'] for c in cues if c['scene'] == 'crown_streamers') == 74.5
    notes = compose()[0]
    for beat, _, _ in visual.CHORD_CUES:
        pitches = {n.pitch % 12 for n in notes if n.instrument == 'piano' and abs(n.t * 1.2 - beat) < 1e-6}
        assert len(pitches) >= 3
    assert min(np.diff([c[0] for c in visual.CHORD_CUES])) >= 1 - 1e-7


def test_note_stepped_chase_has_travel_tail_and_a_real_phrase_gap():
    def head(beat):
        energy = isolated(beat).max(axis=1).astype(float)
        energy *= energy > 120
        assert energy.sum() > 0
        return np.dot(np.arange(100), energy) / energy.sum()
    assert head(15) - head(8.5) > 85
    union = np.zeros(100, bool)
    for beat in np.arange(8.5, 15.01, .025):
        union |= isolated(beat).max(axis=1) > 25
    assert union.all()
    frame = isolated(15).max(axis=1)
    assert np.count_nonzero(frame[80:98] > 20) >= 10
    assert isolated(17.1).sum() < isolated(12.1).sum() * .25


def test_staircase_holds_then_changes_geometry_instead_of_only_brightness():
    a, held, advanced = isolated(40.55), isolated(40.69), isolated(40.8)
    np.testing.assert_array_equal(a, held)
    first, second = a.max(axis=1).astype(float), advanced.max(axis=1).astype(float)
    assert np.abs(first / first.sum() - second / second.sum()).sum() > .35
    assert np.count_nonzero(first < 8) >= 60


def test_streamers_use_the_full_string_over_time_and_keep_dark_windows():
    for start, end in ((44, 48), (64, 66)):
        union = np.zeros(100, bool)
        for beat in np.arange(start, end + .01, .025):
            union |= isolated(beat).max(axis=1) > 25
        assert union.sum() >= 95
    for beat in (45.1, 65.2):
        frame = isolated(beat).max(axis=1)
        assert np.count_nonzero(frame < 8) >= 40
        assert np.count_nonzero(frame > 30) >= 15


def test_beat_and_chord_responsiveness_remain_visible():
    for n in (20, 100):
        sdk = SDK(n)
        no_beat = dict(visual.PARAMS, beat_anchor=0)
        for beat in range(2, 106):
            t = math.ceil(beat * 5 / 6 * 60) / 60
            a = visual.render(t, 1 / 60, n, sdk, visual.PARAMS).astype(int)
            b = visual.render(t, 1 / 60, n, sdk, no_beat).astype(int)
            assert (a - b).sum() > 0, (n, beat)
        no_chord = dict(visual.PARAMS, chord_pulses=0)
        for beat, _, _ in visual.CHORD_CUES:
            t = math.ceil(beat * 5 / 6 * 60) / 60
            a = visual.render(t, 1 / 60, n, sdk, visual.PARAMS).astype(int)
            b = visual.render(t, 1 / 60, n, sdk, no_chord).astype(int)
            assert (a - b).sum() > n * 8


def test_random_access_scaling_and_final_score_arrival():
    assert visual.LIGHT_SCORE[-1]['start'] == 105.5
    for n in (20, 100):
        sdk = SDK(n)
        with np.errstate(all='raise'):
            for beat in (1, 10, 26, 34, 42, 45, 50, 53, 57.6, 65, 76, 92, 100, 104.8, 105.5):
                t = beat * 5 / 6
                frame = visual.render(t, 1 / 60, n, sdk, visual.PARAMS)
                assert frame.shape == (n, 3) and frame.dtype == np.uint8
                visual.render(t + 1, 1 / 60, n, sdk, visual.PARAMS)
                np.testing.assert_array_equal(frame, visual.render(t, 1 / 60, n, sdk, visual.PARAMS))
        for t in (0, visual.MUSICAL_CONTEXT['duration']):
            assert not visual.render(t, 1 / 60, n, sdk, visual.PARAMS).any()

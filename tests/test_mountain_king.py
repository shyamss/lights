from collections import Counter

import numpy as np

from animations import hall_of_the_mountain_king as visual
from lightsd.sdk import SDK
from tools import mountain_king as music


def test_complete_source_score_and_orchestration():
    source, end = music.source_notes()
    notes, sections, duration = music.compose()
    assert len(source) == 1453 and end == 350.03125
    # Every source note survives at its written pitch/onset and arranged gate.
    actual = Counter((round(n.t, 7), round(n.dur, 7), n.pitch) for n in notes)
    for beat, length, pitch, velocity, hand in source:
        onset = music.beat_seconds(beat)
        key = (round(onset, 7), round(max(.025, music.beat_seconds(beat + length) - onset), 7), pitch)
        assert actual[key] > 0
        actual[key] -= 1
    assert set(n.instrument for n in notes) == set(music.PROGRAMS)
    assert duration == round((music.beat_seconds(end) + 6) * 48000)
    assert 140 < duration / 48000 < 150
    assert sections[0]['start'] == 0 and sections[-1]['end'] == duration
    assert all(a['end'] == b['start'] for a, b in zip(sections, sections[1:]))
    assert all(40 <= s['bpm'] <= 180 for s in sections)


def test_tempo_map_and_actual_attack_cues():
    melody, blows = music.choreography_cues()
    np.testing.assert_allclose(visual.MELODY, melody)
    np.testing.assert_allclose(visual.BLOWS, blows)
    for beat in np.arange(0, 350, .125):
        assert abs(visual.time_at(beat) - music.beat_seconds(beat)) < .0001
    periods = np.diff(visual.BEAT_TIMES)
    assert np.all(np.diff(periods) <= 1e-8)
    assert abs(periods[4] - 60 / 138) < 1e-8
    assert abs(periods[340] - 60 / 180) < 1e-8
    assert blows[-1] == 349.15625


def test_footstep_travel_tails_and_shape_changes():
    n = 100
    sdk = SDK(n)
    positions = [visual.head_position(k, n) for k in range(57)]
    assert min(positions) == 0 and max(positions) == n - 1
    # The quiet opening uses the entire stage over time, with dark gaps per frame.
    coverage = np.zeros(n, bool)
    for beat, pitch in visual.MELODY:
        if 4 <= beat < 68:
            frame = visual.render(visual.time_at(beat) + .02, 1 / 60, n, sdk, visual.PARAMS)
            coverage |= frame.max(axis=1) > 25
            assert np.count_nonzero(frame.max(axis=1) < 8) > 65
    assert coverage.all()
    x = np.arange(n)
    tail = visual.streamer(x, 65, 1, 3, 18)
    assert tail[65] > tail[58] > tail[50] > tail[47]
    a = visual.render(visual.time_at(206.1), 1 / 60, n, sdk, visual.PARAMS).max(axis=1).astype(float)
    b = visual.render(visual.time_at(208.1), 1 / 60, n, sdk, visual.PARAMS).max(axis=1).astype(float)
    assert np.abs(a / a.sum() - b / b.sum()).sum() > .3


def test_whole_string_activations_motion_and_rests():
    sdk = SDK(100)
    # Broad activation on a phrase entrance, and a full moving field later.
    for beat in (132.05, 196.05, 260.05, 264.05):
        frame = visual.render(visual.time_at(beat), 1 / 60, 100, sdk, visual.PARAMS)
        assert np.all(frame.max(axis=1) > 50)
    a = visual.render(visual.time_at(264.05), 1 / 60, 100, sdk, visual.PARAMS).astype(float)
    b = visual.render(visual.time_at(268.05), 1 / 60, 100, sdk, visual.PARAMS).astype(float)
    assert np.mean(np.abs(a - b)) > 20
    # Final blow and the true two-beat rest immediately before the grace run.
    frame = visual.render(visual.time_at(349.15625) + .13, 1 / 60, 100, sdk, visual.PARAMS)
    assert np.all(frame.max(axis=1) > 100)
    assert not visual.render(visual.time_at(348.5), 1 / 60, 100, sdk, visual.PARAMS).any()


def test_random_access_scaling_and_loop_rest():
    for n in (20, 100):
        sdk = SDK(n)
        for beat in (1, 12, 72, 112, 148, 180, 220, 276, 293.1, 333.2, 344, 349.5):
            t = visual.time_at(beat)
            frame = visual.render(t, 1 / 60, n, sdk, visual.PARAMS)
            assert frame.shape == (n, 3) and frame.dtype == np.uint8
            visual.render(t + 1, 1 / 60, n, sdk, visual.PARAMS)
            np.testing.assert_array_equal(frame, visual.render(t, 1 / 60, n, sdk, visual.PARAMS))
        for t in (0, visual.time_at(350.03125) + 6):
            assert not visual.render(t, 1 / 60, n, sdk, visual.PARAMS).any()

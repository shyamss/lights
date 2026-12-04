import numpy as np

from animations import hall_of_the_mountain_king as original
from animations import mountain_king_fire as fire
from lightsd.sdk import SDK


def test_approved_timing_and_fiery_palette():
    assert fire.BEAT_TIMES == original.BEAT_TIMES
    assert fire.MELODY == original.MELODY
    assert fire.BLOWS == original.BLOWS
    sdk = SDK(100)
    for beat in np.arange(1, 352, .43):
        frame = fire.render(fire.time_at(beat), 1 / 60, 100, sdk, fire.PARAMS).astype(int)
        assert np.all(frame[:, 0] >= frame[:, 1])
        assert np.all(frame[:, 1] >= frame[:, 2])
        assert frame[:, 2].max() <= 58


def test_movements_overlap_and_keep_evolving():
    sdk = SDK(100)
    for index, (beat, duration) in enumerate(fire.TRANSITIONS):
        boundary = fire.time_at(beat)
        start = boundary if beat >= 340 else boundary - duration / 2
        before, after, blend = fire.scene_mix(start + duration / 2)
        assert (before, after) == (index, index + 1)
        assert .49 < blend < .51
        assert fire.scene_mix(start + duration * .001)[2] < .00001
        assert fire.scene_mix(start + duration * .999)[2] > .99999
    # Both live patterns continue moving throughout an overlap, rather than
    # dissolving a frozen screenshot or losing the original cue timing.
    at = fire.time_at(196)
    a = fire.render(at - .25, 1 / 60, 100, sdk, fire.PARAMS).astype(float)
    b = fire.render(at + .25, 1 / 60, 100, sdk, fire.PARAMS).astype(float)
    assert np.mean(np.abs(a - b)) > 10
    assert fire.scene_mix(at - .25)[:2] == fire.scene_mix(at + .25)[:2]


def test_chase_travel_is_continuous_across_attacks():
    sdk = SDK(100)
    # Check a run in the pursuit away from intentional phrase-wide accents.
    for beat in (206, 206.5, 208.5, 210, 210.5):
        t = fire.time_at(beat)
        a = fire.render(t - .00001, 1 / 60, 100, sdk, fire.PARAMS).max(axis=1).astype(float)
        b = fire.render(t + .00001, 1 / 60, 100, sdk, fire.PARAMS).max(axis=1).astype(float)
        assert np.abs(a / a.sum() - b / b.sum()).sum() < .02
    a = fire.render(fire.time_at(206.1), 1 / 60, 100, sdk, fire.PARAMS).max(axis=1).astype(float)
    b = fire.render(fire.time_at(208.1), 1 / 60, 100, sdk, fire.PARAMS).max(axis=1).astype(float)
    assert np.abs(a / a.sum() - b / b.sum()).sum() > .3


def test_whole_string_accents_closing_rest_and_scaling():
    for n in (20, 100):
        sdk = SDK(n)
        for beat in (132.05, 196.05, 260.05, 264.05, 349.6):
            t = fire.time_at(beat)
            frame = fire.render(t, 1 / 60, n, sdk, fire.PARAMS)
            assert frame.shape == (n, 3) and frame.dtype == np.uint8
            assert np.all(frame.max(axis=1) > 50)
            fire.render(t + 1, 1 / 60, n, sdk, fire.PARAMS)
            np.testing.assert_array_equal(frame, fire.render(t, 1 / 60, n, sdk, fire.PARAMS))
        for t in (0, fire.time_at(348.5), fire.time_at(350.03125) + 6):
            assert not fire.render(t, 1 / 60, n, sdk, fire.PARAMS).any()

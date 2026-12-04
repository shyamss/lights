import math

import numpy as np

from animations import march_of_the_penguins as visual
from lightsd.sdk import SDK
from tools import penguin_march as music


def test_musical_timeline_and_actual_beats():
    notes, sections, duration = music.compose()
    assert duration == round((256 * music.BEAT + 4) * 48000)
    assert sections[0]['start'] == 0
    assert sections[-1]['end'] == duration
    assert all(a['end'] == b['start'] for a, b in zip(sections, sections[1:]))
    assert all(s['bpm'] == 104 for s in sections)
    assert {n.instrument for n in notes} == set(music.PROGRAMS)
    assert all(0 <= n.pitch <= 127 and 0 < n.velocity <= 127
               and 0 <= n.t < duration / 48000 and n.dur > 0 for n in notes)
    steps = [n.t for n in notes if n.instrument == 'woodblock']
    np.testing.assert_allclose(steps, np.arange(256) * music.BEAT)


def test_independent_visual_timeline():
    assert not hasattr(visual, 'NOTES')
    assert visual.MUSICAL_CONTEXT['bpm'] == music.BPM
    assert abs(visual.MUSICAL_CONTEXT['duration'] - music.compose()[2] / 48000) < 1 / 48000
    assert visual.MUSICAL_CONTEXT['visual_resolution_beat'] == 252
    cues = visual.LIGHT_SCORE
    assert cues[0]['start'] == 0
    assert all(a['end'] >= b['start'] for a, b in zip(cues, cues[1:]))
    assert cues[-1]['end'] >= visual.MUSICAL_CONTEXT['duration'] / music.BEAT


def test_visible_quarter_beat_anchors_throughout():
    sdk = SDK(100)
    disabled = dict(visual.PARAMS, beat_anchor=0)
    for beat in range(4, 256):
        t = math.ceil(beat * music.BEAT * 60) / 60
        accented = visual.render(t, 1 / 60, 100, sdk, visual.PARAMS)
        plain = visual.render(t, 1 / 60, 100, sdk, disabled)
        assert np.sum(accented.astype(int) - plain.astype(int)) > 0, beat
        t = (beat + .5) * music.BEAT
        np.testing.assert_array_equal(
            visual.render(t, 1 / 60, 100, sdk, visual.PARAMS),
            visual.render(t, 1 / 60, 100, sdk, disabled))


def test_random_access_scaling_and_loop_rest():
    for n in (20, 100):
        sdk = SDK(n)
        for t in (0, 5, 42, 83, 108, 145):
            frame = visual.render(t, 1 / 60, n, sdk, visual.PARAMS)
            assert frame.shape == (n, 3) and frame.dtype == np.uint8
            visual.render(t + 1, 1 / 60, n, sdk, visual.PARAMS)
            np.testing.assert_array_equal(frame, visual.render(t, 1 / 60, n, sdk, visual.PARAMS))
        assert not visual.render(0, 1 / 60, n, sdk, visual.PARAMS).any()
        assert not visual.render(visual.MUSICAL_CONTEXT['duration'], 1 / 60, n, sdk, visual.PARAMS).any()

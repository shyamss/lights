import math

import numpy as np

from animations import strasburg_railway as visual
from lightsd.sdk import SDK
from tools import strasburg_railway as music


def test_music_timeline_and_beat_events():
    notes, sections, duration = music.compose()
    assert duration == 134 * 48000
    assert sections[0]['start'] == 0 and sections[-1]['end'] == duration
    assert all(a['end'] == b['start'] for a, b in zip(sections, sections[1:]))
    assert {n.instrument for n in notes} == set(music.PROGRAMS)
    assert all(0 <= n.pitch <= 127 and 0 < n.velocity <= 127
               and 0 <= n.t < n.t + n.dur <= 134 for n in notes)
    np.testing.assert_allclose([n.t for n in notes if n.instrument == 'woodblock'],
                               np.arange(208) * music.BEAT)


def test_independent_story_and_cadence():
    assert not hasattr(visual, 'NOTES')
    assert visual.MUSICAL_CONTEXT['bpm'] == music.BPM
    assert visual.MUSICAL_CONTEXT['duration'] == music.compose()[2] / 48000
    assert visual.MUSICAL_CONTEXT['visual_resolution_beat'] == 204
    assert visual.LIGHT_SCORE[0]['start'] == 0
    assert all(a['end'] >= b['start'] for a, b in zip(visual.LIGHT_SCORE, visual.LIGHT_SCORE[1:]))
    assert visual.LIGHT_SCORE[-1]['end'] >= 134 / music.BEAT
    notes = music.compose()[0]
    final = [n for n in notes if n.t == 204 * music.BEAT and n.dur > 2]
    assert {n.pitch % 12 for n in final} == {7, 11, 2}


def test_beat_anchors_scaling_and_random_access():
    for n in (20, 100):
        sdk = SDK(n)
        off = dict(visual.PARAMS, beat_anchor=0)
        for beat in range(4, 208):
            t = math.ceil(beat * music.BEAT * 60) / 60
            a = visual.render(t, 1 / 60, n, sdk, visual.PARAMS)
            b = visual.render(t, 1 / 60, n, sdk, off)
            assert a.shape == (n, 3) and a.dtype == np.uint8
            assert np.sum(a.astype(int) - b.astype(int)) > 0, (n, beat)
            visual.render(t + 1, 1 / 60, n, sdk, visual.PARAMS)
            np.testing.assert_array_equal(a, visual.render(t, 1 / 60, n, sdk, visual.PARAMS))
            t = (beat + .5) * music.BEAT
            np.testing.assert_array_equal(visual.render(t, 1 / 60, n, sdk, visual.PARAMS),
                                          visual.render(t, 1 / 60, n, sdk, off))
        assert not visual.render(0, 1 / 60, n, sdk, visual.PARAMS).any()
        assert not visual.render(134, 1 / 60, n, sdk, visual.PARAMS).any()

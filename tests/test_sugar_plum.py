import math

import numpy as np

from animations import sugar_plum_fairy as visual
from lightsd.sdk import SDK
from tools import sugar_plum_fairy as music


def test_score_arrangement_and_requested_ensemble():
    source, end = music.source_notes()
    notes, sections, duration = music.compose()
    assert end == 106 and len(source) == 1098
    assert duration == round((106 * music.BEAT + 6) * 48000)
    assert {n.instrument for n in notes} == {'piano', 'glockenspiel'}
    assert music.PROGRAMS == {'piano': 0, 'glockenspiel': 9}
    assert min(n.pitch for n in notes if n.instrument == 'piano') <= 28
    assert all(0 <= n.pitch <= 127 and 0 < n.velocity <= 127
               and 0 <= n.t < n.t + n.dur < duration / 48000 for n in notes)
    assert sections[0]['start'] == 0 and sections[-1]['end'] == duration
    assert all(a['end'] == b['start'] for a, b in zip(sections, sections[1:]))
    for original in source:
        pitch = original['pitch'] - (12 if original['staff'] == 1 else 0)
        start = original['beat'] * music.BEAT
        length = original['length'] * music.BEAT * (.6 if original['staccato'] else .9)
        assert any(n.instrument == 'piano' and n.pitch == pitch and n.t <= start + 1e-8
                   and n.t + n.dur >= start + length - 1e-8 for n in notes)
    assert any(n.instrument == 'glockenspiel' and abs(n.t - 8.5 * music.BEAT) < 1e-8 for n in notes)
    final = [n for n in notes if abs(n.t - 105.5 * music.BEAT) < 1e-8]
    assert {n.pitch % 12 for n in final} == {4, 7, 11}


def test_rendered_beat_landings_and_release():
    assert visual.MUSICAL_CONTEXT['visual_resolution_beat'] == 105.5
    assert not hasattr(visual, 'NOTES')
    for n in (20, 100):
        sdk = SDK(n)
        off = dict(visual.PARAMS, beat_anchor=0)
        for beat in range(3, 106):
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
        assert not visual.render(visual.MUSICAL_CONTEXT['duration'], 1 / 60, n, sdk, visual.PARAMS).any()

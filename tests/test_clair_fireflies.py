import math

import numpy as np

from animations import clair_de_lune_for_fireflies as visual
from lightsd.sdk import SDK
from tools import clair_fireflies as music


def test_public_domain_score_preserved_and_complete():
    source, end = music.source_notes()
    notes, sections, duration = music.compose()
    assert len(source) == 1468 and end == 215
    assert duration == round(273.75 * 48000)
    assert sections[0]['start'] == 0 and sections[-1]['end'] == duration
    assert all(a['end'] == b['start'] for a, b in zip(sections, sections[1:]))
    assert music.PROGRAMS == {'piano': 0}
    assert all(n.instrument == 'piano' and 0 < n.velocity <= 55 for n in notes)
    for beat, length, pitch in source:
        assert any(n.pitch == pitch and n.t <= beat * music.BEAT + 1e-8
                   and n.t + n.dur >= (beat + length) * music.BEAT - 1e-8 for n in notes)
    final = [n for n in notes if abs(n.t - 213 * music.BEAT) < 1e-8]
    assert {n.pitch % 12 for n in final} == {1, 5, 8}


def test_real_piano_attack_anchors_and_independent_cadence():
    source, _ = music.source_notes()
    first = {}
    for beat, _, _ in source:
        first.setdefault(int(beat), beat)
    np.testing.assert_allclose(visual.ATTACK_BEATS, list(first.values()), atol=1e-8)
    assert max(np.diff(visual.ATTACK_BEATS)) <= 2
    assert visual.MUSICAL_CONTEXT['final_chord_beat'] == 213
    assert visual.MUSICAL_CONTEXT['visual_resolution_beat'] == 213
    assert not hasattr(visual, 'NOTES')
    assert visual.LIGHT_SCORE[-1]['end'] == 219


def test_rendered_pulse_attack_accents_and_loop():
    for n in (20, 100):
        sdk = SDK(n)
        off = dict(visual.PARAMS, beat_anchor=0)
        for beat in list(range(3, 215)) + [b for b in visual.ATTACK_BEATS if b >= 3]:
            t = math.ceil(beat * music.BEAT * 60) / 60
            a = visual.render(t, 1 / 60, n, sdk, visual.PARAMS)
            b = visual.render(t, 1 / 60, n, sdk, off)
            assert a.shape == (n, 3) and a.dtype == np.uint8
            assert np.sum(a.astype(int) - b.astype(int)) > 0, (n, beat)
            visual.render(t + 1, 1 / 60, n, sdk, visual.PARAMS)
            np.testing.assert_array_equal(a, visual.render(t, 1 / 60, n, sdk, visual.PARAMS))
        for t in (0, 273.75):
            assert not visual.render(t, 1 / 60, n, sdk, visual.PARAMS).any()
        np.testing.assert_array_equal(visual.render(270, 1 / 60, n, sdk, visual.PARAMS),
                                      visual.render(270, 1 / 60, n, sdk, off))

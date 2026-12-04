import math

import numpy as np

from animations import the_fire_march as visual
from lightsd.sdk import SDK
from tools import fire_march as music


def test_timeline_ensemble_and_beat_events():
    notes, sections, duration = music.compose()
    assert duration == 164 * 48000
    assert sections[0]['start'] == 0 and sections[-1]['end'] == duration
    assert all(a['end'] == b['start'] for a, b in zip(sections, sections[1:]))
    assert {n.instrument for n in notes} == set(music.PROGRAMS)
    assert len(music.PROGRAMS) <= 9  # Keep melodic parts off MIDI percussion channel 10.
    assert all(0 <= n.pitch <= 127 and 0 < n.velocity <= 127
               and 0 <= n.t < n.t + n.dur <= 164 for n in notes)
    np.testing.assert_allclose([n.t for n in notes if n.instrument == 'bass'],
                               np.arange(288) * music.BEAT)
    final = [n for n in notes if n.t == 284 * music.BEAT and n.dur > 2]
    assert {n.pitch % 12 for n in final} == {2, 6, 9}


def test_independent_visual_score_and_cadence():
    assert not hasattr(visual, 'NOTES')
    assert visual.MUSICAL_CONTEXT['bpm'] == music.BPM
    assert visual.MUSICAL_CONTEXT['duration'] == music.compose()[2] / 48000
    assert visual.MUSICAL_CONTEXT['visual_resolution_beat'] == 284
    assert visual.LIGHT_SCORE[0]['start'] == 0
    assert all(a['end'] >= b['start'] for a, b in zip(visual.LIGHT_SCORE, visual.LIGHT_SCORE[1:]))
    assert visual.LIGHT_SCORE[-1]['end'] >= 164 / music.BEAT


def test_actual_beat_accents_release_and_loop():
    for n in (20, 100):
        sdk = SDK(n)
        off = dict(visual.PARAMS, beat_anchor=0)
        for beat in range(4, 288):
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
        assert not visual.render(164, 1 / 60, n, sdk, visual.PARAMS).any()


def test_electronic_percussion_present_on_every_beat():
    audio = music.electronic_layer(np.zeros((164 * 48000, 2), np.float32), [])
    assert np.isfinite(audio).all()
    for beat in range(288):
        start = round(beat * music.BEAT * 48000)
        assert np.max(np.abs(audio[start:start + 4800])) > .015
    assert not audio[160 * 48000:].any()

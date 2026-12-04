import math

import numpy as np

from animations import mortal_combat_deep_house as visual
from lightsd.sdk import SDK
from tools import mortal_combat as music


def test_score_and_drop_structure():
    notes, sections, duration = music.compose()
    assert duration == round((352 * music.BEAT + 4) * 48000)
    assert sections[0]['start'] == 0 and sections[-1]['end'] == duration
    assert all(a['end'] == b['start'] for a, b in zip(sections, sections[1:]))
    assert {n.instrument for n in notes} == set(music.PROGRAMS)
    assert all(0 <= n.pitch <= 127 and 0 < n.velocity <= 127
               and 0 <= n.t < n.t + n.dur < duration / 48000 for n in notes)
    assert music.section_kind(175) == 'break'
    assert music.section_kind(223) == 'build'
    assert music.section_kind(224) == 'drop'
    assert music.section_kind(319) == 'drop'
    assert any(c['scene'] == 'combat' and c['start'] == 224 for c in visual.LIGHT_SCORE)
    assert visual.MUSICAL_CONTEXT['visual_resolution_beat'] == 348
    assert not hasattr(visual, 'NOTES')


def test_every_kick_including_breakdown_and_real_drop_contrast():
    duration = music.compose()[2]
    drums = music.drum_layer(duration)
    assert np.isfinite(drums).all()
    for beat in range(352):
        start = round(beat * music.BEAT * 48000)
        assert np.max(np.abs(drums[start:start + 2400])) > .04, beat
    def rms(beat):
        start = round(beat * music.BEAT * 48000)
        return np.sqrt(np.mean(drums[start:start + 2400] ** 2))
    assert rms(224) > rms(160) * 3
    assert not drums[math.ceil(352 * music.BEAT * 48000) + 48000:].any()


def test_rendered_beat_impacts_and_release():
    for n in (20, 100):
        sdk = SDK(n)
        off = dict(visual.PARAMS, beat_anchor=0)
        for beat in range(4, 352):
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
        for t in (0, visual.MUSICAL_CONTEXT['duration']):
            assert not visual.render(t, 1 / 60, n, sdk, visual.PARAMS).any()


def test_custom_voices_are_finite_and_deterministic():
    for instrument in music.PROGRAMS:
        note = music.renderer.Note(0, .3, 66, 70, instrument)
        wave = music.voice(note)
        assert np.isfinite(wave).all() and np.max(np.abs(wave)) > .01
        np.testing.assert_array_equal(wave, music.voice(note))

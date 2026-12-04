import numpy as np

from animations import pachelbel_canon_d as visual
from lightsd.sdk import SDK
from tools import pachelbel_canon as music


def test_complete_chamber_score_and_ground():
    source, end = music.source_notes()
    notes, sections, duration = music.compose()
    assert end == 225 and len(source) == len(notes) == 1956
    assert duration == round((225 * music.BEAT + 6) * 48000)
    assert music.PROGRAMS == {'violin_one': 40, 'violin_two': 40, 'violin_three': 40, 'cello': 42}
    for part, entry, count in [('violin_one', 8, 593), ('violin_two', 16, 577), ('violin_three', 24, 561), ('cello', 0, 225)]:
        voice = [n for n in notes if n.instrument == part]
        assert len(voice) == count and abs(voice[0].t - entry * music.BEAT) < 1e-8
    bass = [pitch for beat, _, pitch, part in source if part == 'cello' and beat < 8]
    assert bass == [50, 45, 47, 42, 43, 38, 43, 45]
    final = [n for n in notes if abs(n.t - 224 * music.BEAT) < 1e-8]
    assert {n.pitch % 12 for n in final} == {2, 6, 9}
    assert sections[0]['start'] == 0 and sections[-1]['end'] == duration
    assert all(a['end'] == b['start'] for a, b in zip(sections, sections[1:]))


def test_written_imitation_and_visual_subject():
    source, _ = music.source_notes()
    leader = [(t - 8, length, pitch) for t, length, pitch, part in source if part == 'violin_one' and 8 <= t < 40]
    for part, entry in [('violin_two', 16), ('violin_three', 24)]:
        follower = [(t - entry, length, pitch) for t, length, pitch, voice in source if voice == part and entry <= t < entry + 32]
        assert follower == leader
    lead_times = [t - 8 for t, _, _, part in source if part == 'violin_one']
    np.testing.assert_allclose([c[0] for c in visual.SUBJECT_CUES], lead_times)
    assert visual.MUSICAL_CONTEXT['entry_beats'] == [8, 16, 24]
    # The three answers stay spatially distinct during a regular running variation.
    heads = sorted(visual.subject_position(120 - entry, 100)[0] for entry in (8, 16, 24))
    assert min(np.diff(heads)) > 20


def test_subject_travel_and_choreographic_contrast():
    positions = [visual.subject_position(beat, 100)[0] for beat in np.arange(0, 40, .05)]
    assert min(positions) < 1 and max(positions) > 98
    params = dict(visual.PARAMS, ground=0)
    sdk = SDK(100)
    a = visual.render(12.2 * music.BEAT, 1 / 60, 100, sdk, params).max(axis=1).astype(float)
    b = visual.render(13.2 * music.BEAT, 1 / 60, 100, sdk, params).max(axis=1).astype(float)
    assert np.abs(a / a.sum() - b / b.sum()).sum() > .3
    for beat in (18, 44, 60, 80, 120, 144, 176, 200):
        frame = visual.render(beat * music.BEAT, 1 / 60, 100, sdk, visual.PARAMS)
        assert np.count_nonzero(frame.max(axis=1) < 8) >= 20
        assert frame.max() > 50
    assert next(c for c in visual.LIGHT_SCORE if c['scene'] == 'arches')['relation'].startswith('The lead')
    assert visual.LIGHT_SCORE[-1]['start'] == 224


def test_random_access_scaling_and_loop_rest():
    for n in (20, 100):
        sdk = SDK(n)
        with np.errstate(all='raise'):
            for beat in (4, 8, 16, 24, 44, 60, 80, 120, 144, 176, 216, 224):
                t = beat * music.BEAT
                frame = visual.render(t, 1 / 60, n, sdk, visual.PARAMS)
                assert frame.shape == (n, 3) and frame.dtype == np.uint8
                visual.render(t + 1, 1 / 60, n, sdk, visual.PARAMS)
                np.testing.assert_array_equal(frame, visual.render(t, 1 / 60, n, sdk, visual.PARAMS))
        for t in (0, visual.MUSICAL_CONTEXT['duration']):
            assert not visual.render(t, 1 / 60, n, sdk, visual.PARAMS).any()

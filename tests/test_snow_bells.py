import importlib.util
from pathlib import Path

import numpy as np

from lightsd.sdk import SDK
from lightsd.validate import static_check
from tools import snow_bells

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('snow_visual', ROOT / 'animations/snow_bells_icicle_suns.py')
visual = importlib.util.module_from_spec(spec)
spec.loader.exec_module(visual)


def frame(t, n=100, sdk=None):
    return visual.render(t, 1 / 60, n, sdk or SDK(n), visual.PARAMS)


def test_original_musical_timeline_and_instrument_registers():
    notes, sections, duration = snow_bells.compose()
    assert snow_bells.BPM == visual.MUSICAL_CONTEXT['bpm']
    assert {n.instrument for n in notes} == set(snow_bells.PROGRAMS)
    assert all(n.t >= 0 and n.dur > 0 and 0 <= n.pitch <= 127 and 0 < n.velocity <= 127 for n in notes)
    assert all(n.pitch % 12 in snow_bells.SCALE for n in notes)
    assert notes == sorted(notes, key=lambda n: (n.t, n.instrument, n.pitch))
    assert max(n.t + n.dur for n in notes) < duration / 48000 <= 300
    assert sections[0]['start'] == 0 and sections[-1]['end'] == duration
    assert all(a['end'] == b['start'] for a, b in zip(sections, sections[1:]))
    assert all(s['bpm'] == snow_bells.BPM for s in sections)
    assert abs(duration / 48000 - visual.MUSICAL_CONTEXT['duration']) <= 1 / 48000


def test_musical_close_returns_to_tonic_with_a_real_decay_tail():
    notes, _, duration = snow_bells.compose()
    close = visual.MUSICAL_CONTEXT['final_chord_beat'] * snow_bells.BEAT
    melody = [n for n in notes if n.t >= close and n.instrument in ('celesta', 'flute')]
    assert melody and all(n.pitch % 12 == 2 for n in melody)
    assert duration / 48000 - max(n.t + n.dur for n in notes) >= 4


def test_independent_cue_score_covers_music_and_keeps_counter_rhythms():
    assert static_check((ROOT / 'animations/snow_bells_icicle_suns.py').read_text()).ok
    assert not hasattr(visual, 'NOTES')
    assert any(c['phase'] < 0 for c in visual.LIGHT_SCORE)
    assert any(c['phase'] > 0 for c in visual.LIGHT_SCORE)
    assert any(c['pulse'] == 3 for c in visual.LIGHT_SCORE)
    assert any(c['pulse'] == 1.5 for c in visual.LIGHT_SCORE)
    assert visual.MUSICAL_CONTEXT['visual_resolution_beat'] > visual.MUSICAL_CONTEXT['final_chord_beat']
    for t in np.arange(0, visual.MUSICAL_CONTEXT['duration'], .25):
        beat = t * snow_bells.BPM / 60
        assert any(c['start'] <= beat < c['end'] for c in visual.LIGHT_SCORE)


def test_visuals_scale_move_and_support_random_access():
    sdk = SDK(100)
    for t in (4, 22, 49, 76, 102, 126, 153):
        initial = frame(t, sdk=sdk)
        frame(8, sdk=sdk)
        np.testing.assert_array_equal(initial, frame(t, sdk=sdk))
        for n in (20, 100):
            pixels = frame(t, n)
            assert pixels.shape == (n, 3) and pixels.dtype == np.uint8
        diff = np.abs(initial.astype(int) - frame(t + 1).astype(int)).max(axis=1)
        assert np.count_nonzero(diff > 15) > 8
    assert not frame(0).any()
    assert not frame(visual.MUSICAL_CONTEXT['duration']).any()
    assert np.mean(frame(visual.MUSICAL_CONTEXT['duration'] - .01)) < 1

import importlib.util
import math
from pathlib import Path

import numpy as np

from lightsd.sdk import SDK
from lightsd.validate import static_check
from tools import snow_bells

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('beat_visual', ROOT / 'animations/snow_bells_beat_sync.py')
visual = importlib.util.module_from_spec(spec)
spec.loader.exec_module(visual)


def frame(t, strength=1, n=100):
    return visual.render(t, 1 / 60, n, SDK(n), {**visual.PARAMS, 'beat_anchor': strength})


def test_visible_quarter_beats_throughout_every_scene():
    for beat in range(4, 288):
        scheduled = beat * 60 / snow_bells.BPM
        video_time = math.ceil(scheduled * 60 - 1e-8) / 60
        assert -1e-9 <= video_time - scheduled < 1 / 60 + 1e-9
        accent = frame(video_time).astype(int) - frame(video_time, 0).astype(int)
        assert accent.sum() > 150, (beat, accent.sum())
        assert np.count_nonzero(accent.max(axis=1)) >= 2


def test_beat_gestures_release_between_beats_and_during_tail():
    for beat in range(4, 288, 3):
        halfway = (beat + .5) * 60 / snow_bells.BPM
        np.testing.assert_array_equal(frame(halfway), frame(halfway, 0))
    for beat in (288, 290, 293):
        t = beat * 60 / snow_bells.BPM
        np.testing.assert_array_equal(frame(t), frame(t, 0))


def test_actual_musical_downbeats_and_final_chord_are_anchored():
    notes, _, _ = snow_bells.compose()
    bass = [n.t for n in notes if n.instrument == 'bass']
    for beat in range(0, 288, 4):
        assert any(abs(t - beat * snow_bells.BEAT) < 1e-8 for t in bass)
    assert visual.MUSICAL_CONTEXT['visual_resolution_beat'] == visual.MUSICAL_CONTEXT['final_chord_beat']
    assert visual.MUSICAL_CONTEXT['beat_anchors']['counterpoint_window_beats'] <= 4


def test_theme_specific_accents_keep_spatial_shapes_and_valid_frames():
    assert static_check((ROOT / 'animations/snow_bells_beat_sync.py').read_text()).ok
    for cue in visual.LIGHT_SCORE:
        beat = math.ceil((cue['start'] + cue['end']) / 2)
        accent = visual.beat_accent(np, np.arange(100), beat, beat - cue['start'], 100, SDK(100), cue)
        assert 0 < np.count_nonzero(accent.max(axis=1)) < 65
    for n in (20, 100):
        for beat in (4, 32, 96, 144, 192, 240, 284):
            f = frame(beat * snow_bells.BEAT, n=n)
            assert f.shape == (n, 3) and f.dtype == np.uint8
    assert not frame(0).any()
    assert not frame(visual.MUSICAL_CONTEXT['duration']).any()

"""The raga studies and lullaby: seamless loops built by tools/loop_bundle.py."""
import importlib
import json
from pathlib import Path

import numpy as np
import pytest

from lightsd.sdk import SDK
from lightsd.validate import static_check
from tools import bhairavi_lamplight, brass_and_indigo, mohanam_morning_light, raga_recording_loops, stillwater_lullaby
from tools.loop_bundle import new_destination, write_bundle
from tools.music_build import RATE

ROOT = Path(__file__).resolve().parents[1]
DURATIONS = dict(bhairavi_lamplight=72, brass_and_indigo=96, malkauns_night_water=64,
                 mohanam_morning_light=60, naattai_opening=42, stillwater_lullaby=64)


@pytest.mark.parametrize("name,duration", DURATIONS.items())
def test_lights_are_valid_dark_grounded_and_loop_without_a_jump(name, duration):
    visual = importlib.import_module(f"animations.{name}")
    report = static_check((ROOT / "animations" / f"{name}.py").read_text())
    assert report.ok, report.errors
    starts = [cue["start_s"] for cue in visual.LIGHT_SCORE]
    assert starts[0] == 0 and starts == sorted(starts) and starts[-1] < duration
    for n in (20, 100):
        sdk = SDK(n)
        frames = np.array([visual.render(t, 1 / 60, n, sdk, visual.PARAMS) for t in np.arange(0, duration, 0.5)])
        assert frames.shape[1:] == (n, 3) and frames.dtype == np.uint8
        assert frames.max() > 80 and frames.mean() < 60
        first, last = (visual.render(t, 1 / 60, n, sdk, visual.PARAMS).astype(int) for t in (0, duration - 1 / 60))
        assert np.abs(first - last).max() <= 2


@pytest.mark.parametrize("phrases,duration,scale", [
    (bhairavi_lamplight.PHRASES, 72, None),
    (mohanam_morning_light.PHRASES, 60, {0, 2, 4, 7, 9}),
])
def test_phrases_fit_the_loop_and_hold_notes_of_the_raga(phrases, duration, scale):
    ends = [start + knots[-1][0] for start, _, knots in phrases]
    assert all(end < following[0] for end, following in zip(ends, phrases[1:])) and ends[-1] <= duration
    for _, _, knots in phrases:
        times = [t for t, _ in knots]
        assert times[0] == 0 and all(a < b for a, b in zip(times, times[1:]))
        if scale:
            assert {pitch % 12 for _, pitch in knots} <= scale


def test_two_raga_movements_stay_apart():
    assert max(start + length for start, length, *_ in brass_and_indigo.NAATTAI) < 48
    assert min(start for start, *_ in brass_and_indigo.MALKAUNS) > 48
    assert max(start + length for start, length, *_ in brass_and_indigo.MALKAUNS) < 96


def test_lullaby_notes_are_playable():
    notes = stillwater_lullaby.compose()
    assert {n.instrument for n in notes} == {"foundation", "pad", "keys", "glass"}
    assert all(0 < n.dur < stillwater_lullaby.DURATION and 0 < n.velocity <= 127 for n in notes)


def test_recordings_keep_noncommercial_credit_and_match_their_light_scores():
    assert "by-nc" in raga_recording_loops.LICENSE
    for visual, excerpt in raga_recording_loops.DESIGNS.values():
        assert excerpt.credits and excerpt.mbid
        assert excerpt.end - excerpt.start - excerpt.overlap == pytest.approx(DURATIONS[visual.META["name"]])


def test_bundle_is_complete_and_never_overwritten(tmp_path):
    visual = importlib.import_module("animations.naattai_opening")
    destination = new_destination(tmp_path / "out", visual)
    silence = np.zeros((RATE, 2))
    options = dict(title="Test", sections=[dict(name="All", start=0, end=RATE, bpm=40, instrument="silent", pitches=[60])],
                   samples=[(dict(instrument="silent", pitch=60, file="silent.wav"), silence)])
    with pytest.raises(ValueError, match="whole-second"):
        write_bundle(destination, visual, silence[:-1], **options)
    frames = write_bundle(destination, visual, silence, files={"ATTRIBUTION.md": "credit\n"}, **options)
    assert frames.shape == (60, 100, 3)
    assert destination.with_suffix(".zip").is_file() and (destination / "ATTRIBUTION.md").read_text() == "credit\n"
    assert json.loads((destination / "manifest.json").read_text())["duration_samples"] == RATE
    with pytest.raises(FileExistsError):
        new_destination(tmp_path / "out", visual)

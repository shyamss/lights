import math

import numpy as np
import pytest

import overlays
import score


@pytest.fixture
def sections():
    return overlays.movements(score.tidewater())


def test_quantization_across_all_tempos_and_boundaries(sections):
    for section in sections:
        eighth = 30 / section.bpm
        for t in np.linspace(section.start, section.end - 1e-6, 100):
            target = overlays.quantize(t, sections)
            assert t - 1e-9 <= target <= min(t + eighth, section.end) + 1e-9
            if target < section.end:
                assert (target - section.start) / eighth == pytest.approx(
                    round((target - section.start) / eighth))
        assert overlays.quantize(section.end - 0.001, sections) == section.end
    assert overlays.quantize(sections[1].start, sections) == sections[1].start


def test_cooldown_range_and_boundary_instrument(sections):
    boundary = sections[1].start
    events = overlays.schedule([-1, 2.13, 2.17, 2.22, 2.41, boundary - 0.01,
                                sections[-1].end - 0.001, sections[-1].end + 1], sections)
    assert [e['accepted'] for e in events] == [False, True, False, False, True, True, False, False]
    assert events[5]['movement'] == 'Current'
    assert events[5]['instrument'] == 'harp'
    assert events[6]['reason'] == 'no grid point before score end'


def test_sample_exact_placement_and_overlap():
    sample = np.ones((4, 2), np.float32)
    audio = overlays.place_samples(12, [(3, sample, 0.2), (5, sample, 0.3)])
    assert np.all(audio[:3] == 0)
    np.testing.assert_allclose(audio[3:5], 0.2)
    np.testing.assert_allclose(audio[5:7], 0.5)
    np.testing.assert_allclose(audio[7:9], 0.3)
    assert np.all(audio[9:] == 0)


def test_tail_truncation_and_negative_position():
    sample = np.ones((10, 2), np.float32)
    assert overlays.place_samples(4, [(3, sample, 1)]).sum() == 2
    with pytest.raises(ValueError):
        overlays.place_samples(4, [(-1, sample, 1)])


def test_common_gain_preserves_reference_and_prevents_clipping():
    backdrop = np.array([[0.8, -0.8], [0.2, 0.2]], np.float32)
    overlay = np.array([[0.6, -0.6], [0.1, -0.1]], np.float32)
    gain, mix = overlays.common_gain(backdrop, overlay)
    assert 0 < gain < 1
    assert np.max(np.abs(mix * gain)) == pytest.approx(0.95)
    np.testing.assert_allclose(mix * gain - backdrop * gain, overlay * gain, atol=1e-7)


def test_scheduled_audio_and_light_times_agree(sections):
    events = overlays.schedule(overlays.scripted_stimuli(sections), sections)
    assert events == overlays.schedule(overlays.scripted_stimuli(sections), sections)
    accepted = [e for e in events if e['accepted']]
    assert {e['movement'] for e in accepted} == {'Dawn', 'Current', 'Storm', 'Coda'}
    for event in accepted:
        assert event['scheduled_s'] == event['scheduled_sample'] / score.SR
        for time, frame in [(event['stimulus_s'], event['acknowledgement_frame']),
                            (event['scheduled_s'], event['note_frame'])]:
            assert 0 <= frame / score.FPS - time < 1 / score.FPS + 1e-9
        assert event['wait_ms'] >= -1000 / score.SR


def test_invalid_nonfinite_stimulus(sections):
    for t in [math.nan, math.inf, -math.inf]:
        with pytest.raises(ValueError):
            overlays.quantize(t, sections)

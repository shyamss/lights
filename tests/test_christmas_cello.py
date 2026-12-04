import math

import numpy as np

from lightsd.sdk import SDK
from lightsd.validate import static_check
from tools import christmas_cello as cello


def test_quartet_is_four_monophonic_cello_parts():
    notes, sections, duration = cello.compose()
    assert set(cello.PROGRAMS.values()) == {42}
    assert {n.instrument for n in notes} == set(cello.PROGRAMS)
    assert duration / cello.RATE == 172
    assert sections[0]['start'] == 0 and sections[-1]['end'] == duration
    assert all(a['end'] == b['start'] for a, b in zip(sections, sections[1:]))
    assert all(s['bpm'] == 60 for s in sections)
    for instrument in cello.PROGRAMS:
        part = sorted((n for n in notes if n.instrument == instrument), key=lambda n: n.t)
        assert all(a.t + a.dur <= b.t + 1e-9 for a, b in zip(part, part[1:]))
        assert all(36 <= n.pitch <= 67 and 1 <= n.velocity <= 60 for n in part)
        assert part[-1].t + part[-1].dur < duration / cello.RATE


def test_melody_phrase_meter_and_voice_handoff():
    assert all(sum(duration for _, duration in phrase) == 6 for phrase in cello.MELODY)
    notes, _, _ = cello.compose()
    first = [(n.pitch, round(n.t - 8, 5)) for n in notes if n.instrument == 'cello_1' and 8 <= n.t < 80]
    second = [(n.pitch, round(n.t - 88, 5)) for n in notes if n.instrument == 'cello_2' and 88 <= n.t < 160]
    assert first == second


def test_shared_light_score_is_safe_and_scales_with_pixel_count():
    notes, _, duration = cello.compose()
    source = cello.animation_source(notes, duration)
    assert static_check(source).ok
    namespace = {}
    exec(compile(source, '<test-cello-score>', 'exec'), namespace)
    for n in (20, 100):
        sdk = SDK(n)
        frames = [namespace['render'](t, 1 / 60, n, sdk, {'glow': 1})
                  for t in [0, 1.5, 9, 28, 80, 110, 164, 171.99]]
        assert all(f.shape == (n, 3) and f.dtype == np.uint8 for f in frames)
        assert not frames[0].any()
        assert max(f.max() for f in frames) > 100
        assert np.mean(frames[-1]) < np.mean(frames[3])


def test_light_onset_and_audio_note_share_event_time():
    notes, _, duration = cello.compose()
    namespace = {}
    exec(cello.animation_source(notes, duration), namespace)
    sdk = SDK(100)
    # First cello II entrance has no light in its quarter until its audio note starts.
    t = next(n.t for n in notes if n.instrument == 'cello_2')
    before = namespace['render'](t - 1 / 60, 1 / 60, 100, sdk, {'glow': 1})
    after = namespace['render'](math.ceil(t * 60) / 60 + 1 / 60, 1 / 60, 100, sdk, {'glow': 1})
    assert not before[25:50].any()
    assert after[25:50].any()

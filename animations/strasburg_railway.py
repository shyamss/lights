META = {
    "name": "strasburg_railway",
    "description": "A lantern-lit steam locomotive pulls emerald carriages through golden fields, over a blue trestle and home to the station; copper wheels keep the beat beneath drifting steam",
    "audio": False,
}
PARAMS = {"glow": 1.0, "beat_anchor": 1.0, "steam": 1.0}
MUSICAL_CONTEXT = {
    "bpm": 96, "meter": "4/4", "key": "G major", "duration": 134.0,
    "musical_beats": 208, "final_chord_beat": 204,
    "visual_resolution_beat": 204, "cue_units": "quarter-note beats",
    "beat_anchors": {"pulse_beats": 1.0, "bar_beats": 4},
}
LIGHT_SCORE = [
    {"scene": "platform", "start": 0, "end": 16,
     "relation": "Station lamps reveal the waiting train; wheel glints establish the pulse"},
    {"scene": "departure", "start": 12, "end": 48,
     "relation": "The train draws away as the melody opens; steam answers each bar"},
    {"scene": "farmland", "start": 40, "end": 96,
     "relation": "Golden fields pass slowly against the rolling guitar figure"},
    {"scene": "trestle", "start": 88, "end": 128,
     "relation": "Blue river reflections pass under a bridge while wheel strokes stay on beat"},
    {"scene": "orchard", "start": 120, "end": 168,
     "relation": "Orchard silhouettes answer a gentler piano and harmonica passage"},
    {"scene": "homeward", "start": 160, "end": 200,
     "relation": "Warm windows travel through dusk as the fiddle theme returns"},
    {"scene": "arrival", "start": 192, "end": 214.4,
     "relation": "The train settles beside the station with the final chord at beat 204"},
]


def spot(np, idx, x, width):
    return np.maximum(0, 1 - np.abs(idx - x) / width)


def box(np, idx, x, width):
    return np.clip(np.minimum(idx + 1, x + width) - np.maximum(idx, x), 0, 1)


def pulse(beat, sdk):
    phase = beat % 1
    if beat >= 208 or phase >= .34:
        return 0
    return sdk.math.exp(-phase * 8) * (1 - phase / .34) * (1.2 if int(beat) % 4 == 0 else .9)


def scene(np, idx, beat, n, sdk, kind, params):
    scale = n / 100
    out = np.tile(np.array((1.0, 2.0, 3.0)), (n, 1))
    travel = beat * .47
    if kind in ("platform", "arrival"):
        for p in (.08, .88):
            out += spot(np, idx, p * n, 2.2 * scale)[:, None] * np.array((140, 72, 14))
        roof = box(np, idx, n * .80, n * .16)
        out += roof[:, None] * np.array((18, 5, 2))
    elif kind == "trestle":
        river = (np.sin(idx * .38 - beat * .14) + 1) * .5
        out += river[:, None] * np.array((2, 19, 42))
        for j in range(9):
            x = (j + .5) * n / 9
            out += spot(np, idx, x, .75 * scale)[:, None] * np.array((20, 35, 49))
    else:
        dusk = .45 if kind == "homeward" else 1
        for j in range(7):
            x = ((j * .163 - travel / 250) % 1) * n
            out += spot(np, idx, x, 4 * scale)[:, None] * np.array((23, 37, 3)) * dusk
        for j in range(11):
            x = ((j * .103 - travel / 100) % 1) * n
            color = (34, 19, 2) if kind in ("farmland", "departure") else (8, 36, 9)
            out += spot(np, idx, x, 1.3 * scale)[:, None] * np.array(color) * dusk
    # Rails pass independently of the musical attacks, with space between sleepers.
    for j in range(14):
        x = ((j / 14 - travel / 130) % 1) * n
        out += spot(np, idx, x, .5 * scale)[:, None] * np.array((9, 11, 12))
    if kind == "platform":
        head = n * .48
    elif kind == "departure":
        head = n * (.48 + .27 * sdk.ease_in_out(sdk.clamp((beat - 12) / 32)))
    elif kind == "arrival":
        head = n * (.63 + .12 * sdk.ease_in_out(sdk.clamp((beat - 192) / 12)))
    else:
        head = n * (.69 + .07 * sdk.math.sin(beat * .065))
    engine = head - 8 * scale
    silhouette = box(np, idx, head - 38 * scale, 40 * scale)
    out *= (1 - silhouette * .96)[:, None]
    # Emerald coaches with separated amber windows and red end lamps.
    for j in range(3):
        coach = head - (17 + j * 9) * scale
        out += box(np, idx, coach - 5 * scale, 7 * scale)[:, None] * np.array((3, 33, 15))
        for w in (0, 3):
            out += box(np, idx, coach - (4 - w) * scale, 1.4 * scale)[:, None] * np.array((165, 87, 20))
    out += spot(np, idx, head - 38 * scale, .9 * scale)[:, None] * np.array((140, 8, 1))
    out += box(np, idx, engine - 3 * scale, 9 * scale)[:, None] * np.array((39, 18, 4))
    out += box(np, idx, engine - 4 * scale, 2 * scale)[:, None] * np.array((85, 24, 3))
    out += spot(np, idx, head, 1.2 * scale)[:, None] * np.array((235, 192, 95))
    anchor = pulse(beat, sdk) * params["beat_anchor"]
    # Alternating copper driving wheels provide an actual quarter-beat gesture.
    for j in range(3):
        x = engine + (j * 2.6 - 2) * scale
        x += (.35 if int(beat) % 2 else -.35) * scale
        out += spot(np, idx, x, max(.8, .95 * scale))[:, None] * np.array((180, 62, 8)) * anchor
    # Old puffs drift away; a new, brighter puff appears on each bar start.
    for j in range(4):
        age = (beat % 4) + j * 4
        x = head - (3 + age * 2.2) * scale
        width = (1 + age * .12) * scale
        steam = spot(np, idx, x, width) * sdk.math.exp(-age * .21)
        out += steam[:, None] * np.array((55, 65, 72)) * params["steam"]
    if kind == "trestle":
        out += spot(np, idx, n * .9, 1.5 * scale)[:, None] * np.array((25, 85, 130)) * anchor
    return out


def render(t, dt, n, sdk, params):
    t %= MUSICAL_CONTEXT["duration"]
    beat = t * 96 / 60
    np = sdk.np
    idx = np.arange(n, dtype=float)
    out, total = np.zeros((n, 3)), 0.0
    for cue in LIGHT_SCORE:
        if cue["start"] <= beat < cue["end"]:
            weight = sdk.ease_in_out(min(1, (beat - cue["start"]) / 3, (cue["end"] - beat) / 3))
            out += scene(np, idx, beat, n, sdk, cue["scene"], params) * weight
            total += weight
    fade = min(1, t / 1.5, (134 - t) / 4)
    return np.clip(out / max(1, total) * fade * params["glow"], 0, 255).astype(np.uint8)

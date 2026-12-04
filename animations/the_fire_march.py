META = {
    "name": "the_fire_march",
    "description": "Ember processions become flame arches and a molten crown, cross a cool glass interlude, then converge into one hearth; traveling gold fire-knots mark the orchestral electronic march",
    "audio": False,
}
PARAMS = {"glow": 1.0, "beat_anchor": 1.0, "embers": 1.0}
MUSICAL_CONTEXT = {
    "bpm": 108, "meter": "4/4", "key": "D minor to D major",
    "duration": 164.0, "musical_beats": 288, "final_chord_beat": 284,
    "visual_resolution_beat": 284, "cue_units": "quarter-note beats",
    "beat_anchors": {"pulse_beats": 1.0, "bar_beats": 4},
}
LIGHT_SCORE = [
    {"scene": "kindling", "start": 0, "end": 20, "relation": "A single hearth sends its first sparks into the piano motif"},
    {"scene": "procession", "start": 12, "end": 68, "relation": "Ember lanterns march through darkness; gold knots land on each beat"},
    {"scene": "arches", "start": 60, "end": 116, "relation": "Opposing flames grow into arches over the string ostinato"},
    {"scene": "glass", "start": 108, "end": 148, "relation": "Cool glass carries a small living flame through the chamber interlude"},
    {"scene": "counterfire", "start": 140, "end": 196, "relation": "Two ember streams cross in counterpoint, returning to the beat at every knot"},
    {"scene": "crown", "start": 188, "end": 244, "relation": "Molten spokes spread into a crown over the orchestral electronic reprise"},
    {"scene": "homefire", "start": 236, "end": 276, "relation": "The separate fires gather as the harmony turns toward warmth"},
    {"scene": "hearth", "start": 268, "end": 295.2, "relation": "The flame closes into one hearth with the final D-major chord at beat 284"},
]


def spot(np, idx, center, width):
    return np.maximum(0, 1 - np.abs(idx - center) / max(.7, width))


def pulse(beat, sdk):
    phase = beat % 1
    if beat >= 288 or phase >= .34:
        return 0
    return sdk.math.exp(-phase * 8) * (1 - phase / .34) * (1.2 if int(beat) % 4 == 0 else .9)


def flame(out, np, idx, x, width, life, beat, n, sdk):
    scale = n / 100
    lean = sdk.math.sin(beat * .37 + x) * scale
    out += spot(np, idx, x + lean, width * scale)[:, None] * np.array((115, 12, 1)) * life
    out += spot(np, idx, x + lean * .6, width * .42 * scale)[:, None] * np.array((130, 62, 4)) * life
    out += spot(np, idx, x, .75 * scale)[:, None] * np.array((12, 20, 35)) * life


def scene(np, idx, beat, n, sdk, kind, params):
    out = np.zeros((n, 3))
    scale = n / 100
    if kind == "kindling":
        flame(out, np, idx, n * .5, 6, .7, beat, n, sdk)
        for j in range(4):
            age = (beat * .15 + j / 4) % 1
            x = n * (.5 + (-1 if j % 2 else 1) * age * .4)
            out += spot(np, idx, x, scale)[:, None] * np.array((130, 35, 2)) * (1 - age)
    elif kind in ("procession", "counterfire"):
        for j in range(6):
            direction = -1 if kind == "counterfire" and j % 2 else 1
            x = ((j / 6 + direction * beat * .006) % 1) * (n - 1)
            flame(out, np, idx, x, 4.5, .8, beat + j, n, sdk)
            tail = spot(np, idx, x - direction * 4 * scale, 3 * scale)
            out += tail[:, None] * np.array((30, 3, 1))
    elif kind == "arches":
        for j in range(3):
            center = n * (.18 + j * .32)
            spread = (3 + 7 * (.5 + .5 * sdk.math.sin(beat * .09 + j))) * scale
            for side in (-1, 1):
                flame(out, np, idx, center + side * spread, 4, .85, beat + j, n, sdk)
            out += spot(np, idx, center, spread)[:, None] * np.array((12, 2, 0))
    elif kind == "glass":
        for j in range(7):
            x = (.08 + j * .14) * n
            shimmer = .6 + .4 * sdk.math.sin(beat * .11 + j)
            out += spot(np, idx, x, 1.7 * scale)[:, None] * np.array((5, 36, 57)) * shimmer
        x = n * (.5 + .31 * sdk.math.sin((beat - 108) * .055))
        flame(out, np, idx, x, 4, .85, beat, n, sdk)
    elif kind == "crown":
        radius = (.15 + .22 * sdk.ease_in_out(sdk.clamp((beat - 188) / 32))) * n
        for j in range(7):
            x = n * .5 + (j / 3 - 1) * radius
            life = .65 + .25 * sdk.math.sin(beat * .13 + j)
            flame(out, np, idx, x, 3.6, life, beat, n, sdk)
    else:
        gather = sdk.ease_in_out(sdk.clamp((beat - 236) / 48))
        for j in range(5):
            x = n * (.5 + (j - 2) * .2 * (1 - gather * .86))
            flame(out, np, idx, x, 4, .65, beat + j, n, sdk)
        if beat >= 284:
            out += spot(np, idx, n * .5, n * .13)[:, None] * np.array((36, 17, 2))
    for j in range(9):
        phase = (beat * .027 + j * .173) % 1
        x = ((j * .137 + phase * .08) % 1) * (n - 1)
        out += spot(np, idx, x, .8 * scale)[:, None] * np.array((24, 5, 0)) * (1 - phase) * params["embers"]
    # Traveling fire-knots are common to every scene; only their paths change.
    accent = pulse(beat, sdk) * params["beat_anchor"]
    x = (.12 + .76 * ((int(beat) % 16) / 15)) * (n - 1)
    if kind in ("homefire", "hearth"):
        gather = sdk.clamp((beat - 236) / 48)
        x = x * (1 - gather) + n * .5 * gather
    for center in (x, n - 1 - x):
        out += spot(np, idx, center, max(.9, 1.2 * scale))[:, None] * np.array((135, 125, 65)) * accent
    return out


def render(t, dt, n, sdk, params):
    t %= MUSICAL_CONTEXT["duration"]
    beat = t * MUSICAL_CONTEXT["bpm"] / 60
    np = sdk.np
    idx = np.arange(n, dtype=float)
    out, total = np.zeros((n, 3)), 0.0
    for cue in LIGHT_SCORE:
        if cue["start"] <= beat < cue["end"]:
            weight = sdk.ease_in_out(min(1, (beat - cue["start"]) / 3, (cue["end"] - beat) / 3))
            out += scene(np, idx, beat, n, sdk, cue["scene"], params) * weight
            total += weight
    fade = min(1, t / 1.5, (MUSICAL_CONTEXT["duration"] - t) / 4)
    return np.clip(out / max(1, total) * fade * params["glow"], 0, 255).astype(np.uint8)

META = {
    "name": "sugar_plum_fairy",
    "description": "A fairy-light ballet: pearl wings emerge from deep blue, gold and rose fairies orbit in rings, jade ribbons weave through a crystal palace, and a sparkling company gathers into a final star with piano and glockenspiel",
    "audio": False,
}
PARAMS = {"glow": 1.0, "beat_anchor": 1.0, "sparkles": 1.0}
MUSICAL_CONTEXT = {
    "bpm": 72, "meter": "2/4", "key": "E minor", "duration": 94.33333333333333,
    "musical_beats": 106, "final_chord_beat": 105.5, "visual_resolution_beat": 105.5,
    "composer": "Pyotr Ilyich Tchaikovsky", "cue_units": "quarter-note beats",
    "beat_anchors": {"pulse_beats": 1.0, "bar_beats": 2},
}
LIGHT_SCORE = [
    {"scene": "curtain", "start": 0, "end": 10, "relation": "The low piano opens a dark curtain around the first wing lights"},
    {"scene": "fairy_rings", "start": 6, "end": 42, "relation": "The familiar glockenspiel melody awakens circling fairy pairs"},
    {"scene": "ribbons", "start": 38, "end": 66, "relation": "Jade and rose ribbons weave independently through the busier passage"},
    {"scene": "palace", "start": 62, "end": 82, "relation": "A crystal palace opens around traveling pearl-winged fairies"},
    {"scene": "grand_dance", "start": 78, "end": 102, "relation": "The fairy company fills the space in counter-moving arcs"},
    {"scene": "final_star", "start": 98, "end": 113.2, "relation": "The company gathers into a star on the last E-minor chord at beat 105.5"},
]
GOLD = (220, 165, 35)
ROSE = (205, 48, 90)
JADE = (20, 175, 120)
PEARL = (150, 195, 225)


def spot(np, idx, x, width):
    return np.maximum(0, 1 - np.abs(idx - x) / max(.7, width))


def pulse(beat, sdk):
    phase = beat % 1
    if beat >= 106 or phase >= .32:
        return 0
    return sdk.math.exp(-phase * 8) * (1 - phase / .32) * (1.15 if int(beat) % 2 == 0 else .85)


def fairy(out, np, idx, x, color, beat, scale, sdk):
    wings = (.8 + .8 * (.5 + .5 * sdk.math.sin(beat * 2.3 + x))) * scale
    for side in (-1, 1):
        out += spot(np, idx, x + side * wings, .85 * scale)[:, None] * np.array(color) * .6
    out += spot(np, idx, x, .6 * scale)[:, None] * np.array(PEARL) * .55


def scene(np, idx, beat, n, sdk, kind, params):
    scale = n / 100
    out = np.tile(np.array((.5, 1.0, 3.0)), (n, 1))
    if kind == "curtain":
        opening = sdk.ease_in_out(sdk.clamp(beat / 8))
        for side in (-1, 1):
            x = n * (.5 + side * opening * .35)
            fairy(out, np, idx, x, PEARL, beat, scale, sdk)
    elif kind in ("fairy_rings", "grand_dance"):
        count = 4 if kind == "fairy_rings" else 8
        for j in range(count):
            center = n * (.26 if j % 2 == 0 else .74)
            radius = n * (.16 if kind == "fairy_rings" else .23)
            x = center + radius * sdk.math.sin(beat * (.13 if kind == "fairy_rings" else .20) * (-1 if j % 2 else 1) + j * 2.4)
            fairy(out, np, idx, x, GOLD if j % 2 else ROSE, beat + j, scale, sdk)
    elif kind == "ribbons":
        for j in range(5):
            x = ((j * .213 + beat * .008 * (-1 if j % 2 else 1)) % 1) * (n - 1)
            fairy(out, np, idx, x, JADE if j % 2 else ROSE, beat + j, scale, sdk)
            for k in range(1, 5):
                tail = x - (k * 2 * scale) * (-1 if j % 2 else 1)
                out += spot(np, idx, tail, scale)[:, None] * np.array(JADE if j % 2 else ROSE) * .09 / k
    elif kind == "palace":
        spread = sdk.ease_in_out(sdk.clamp((beat - 62) / 12))
        for j in range(7):
            x = n * (.5 + (j - 3) * .14 * spread)
            out += spot(np, idx, x, 1.4 * scale)[:, None] * np.array(PEARL) * .35
        for j in range(3):
            x = ((j / 3 + beat * .006) % 1) * (n - 1)
            fairy(out, np, idx, x, GOLD, beat + j, scale, sdk)
    else:
        gather = sdk.ease_in_out(sdk.clamp((beat - 98) / 7.5))
        for j in range(7):
            x = n * (.5 + (j - 3) * .145 * (1 - gather * .88))
            fairy(out, np, idx, x, GOLD if j % 2 else ROSE, beat + j, scale, sdk)
        if beat >= 105.5:
            for side in (-1, 1):
                out += spot(np, idx, n * .5 + side * n * .065, 2 * scale)[:, None] * np.array(GOLD) * .55
    # Wandering dust and wing paths remain independent of the rhythmic landing glints.
    for j in range(10):
        life = (.5 + .5 * sdk.math.sin(beat * .7 + j * 2.1)) ** 6
        x = ((j * .173 + .025 * sdk.math.sin(beat * .08 + j)) % 1) * (n - 1)
        out += spot(np, idx, x, .7 * scale)[:, None] * np.array(GOLD if j % 2 else JADE) * life * .28 * params["sparkles"]
    accent = pulse(beat, sdk) * params["beat_anchor"]
    x = (.12 + .76 * ((int(beat) % 8) / 7)) * (n - 1)
    if kind == "final_star":
        gather = sdk.clamp((beat - 98) / 7.5)
        x = x * (1 - gather) + (n * .5 + n * .18) * gather
    for center in (x, n - 1 - x):
        out += spot(np, idx, center, max(.85, 1.3 * scale))[:, None] * np.array((120, 125, 150)) * accent
    return out


def render(t, dt, n, sdk, params):
    t %= MUSICAL_CONTEXT["duration"]
    beat = t * MUSICAL_CONTEXT["bpm"] / 60
    np = sdk.np
    idx = np.arange(n, dtype=float)
    out, total = np.zeros((n, 3)), 0.0
    for cue in LIGHT_SCORE:
        if cue["start"] <= beat < cue["end"]:
            weight = sdk.ease_in_out(min(1, (beat - cue["start"]) / 2, (cue["end"] - beat) / 2))
            out += scene(np, idx, beat, n, sdk, cue["scene"], params) * weight
            total += weight
    fade = min(1, t / 1, (MUSICAL_CONTEXT["duration"] - t) / 6)
    return np.clip(out / max(1, total) * fade * params["glow"], 0, 255).astype(np.uint8)

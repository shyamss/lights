META = {
    "name": "mortal_combat_deep_house",
    "description": "A deep-techno arena: ember-red and jade forces circle through bronze gates, leave crossing strike trails, pause in a dark chamber and collide in a luminous final duel; the arena floor answers every kick",
    "audio": False,
}
PARAMS = {"glow": 1.0, "beat_anchor": 1.0, "trails": 1.0}
MUSICAL_CONTEXT = {
    "bpm": 126, "meter": "4/4", "key": "C minor",
    "duration": 171.61904166666667, "musical_beats": 352,
    "drop_beat": 224, "final_chord_beat": 348, "visual_resolution_beat": 348,
    "cue_units": "quarter-note beats", "beat_anchors": {"pulse_beats": 1.0, "bar_beats": 4},
}
LIGHT_SCORE = [
    {"scene": "gates", "start": 0, "end": 20, "relation": "Bronze arena gates open around two distant forces"},
    {"scene": "footwork", "start": 12, "end": 68, "relation": "Red and jade lights circle independently over a steady kick-lit floor"},
    {"scene": "duel", "start": 60, "end": 116, "relation": "Alternating feints and crossing strikes answer the metallic calls"},
    {"scene": "chamber", "start": 108, "end": 148, "relation": "Bronze pillars reveal the resonant pulse hall"},
    {"scene": "stillness", "start": 140, "end": 180, "relation": "The opposing forces hold their ground while the subdued pulse continues"},
    {"scene": "charge", "start": 172, "end": 224, "relation": "Two paths close in toward the beat-224 arena release"},
    {"scene": "combat", "start": 224, "end": 324, "relation": "The drop unfolds into long dueling arcs, parries and traveling shock rings"},
    {"scene": "convergence", "start": 316, "end": 360.4, "relation": "Red and jade resolve into a bronze center with the last chord at beat 348"},
]
RED = (215, 27, 6)
JADE = (4, 170, 100)
BRONZE = (160, 85, 20)


def spot(np, idx, x, width):
    return np.maximum(0, 1 - np.abs(idx - x) / max(.75, width))


def pulse(beat, sdk):
    phase = beat % 1
    if beat >= 352 or phase >= .38:
        return 0
    return sdk.math.exp(-phase * 7) * (1 - phase / .38) * (1.2 if int(beat) % 4 == 0 else .9)


def comet(out, np, idx, x, color, direction, scale, trails):
    out += spot(np, idx, x, 1.5 * scale)[:, None] * np.array(color)
    for k in range(1, 5):
        out += spot(np, idx, x - direction * k * 2 * scale, 1.6 * scale)[:, None] * np.array(color) * (.28 / k) * trails


def scene(np, idx, beat, n, sdk, kind, params):
    scale = n / 100
    out = np.tile(np.array((1.5, .6, .3)), (n, 1))
    if kind in ("gates", "chamber"):
        opening = sdk.ease_in_out(sdk.clamp(beat / 16)) if kind == "gates" else .8
        for side in (-1, 1):
            x = (n - 1) * (.5 + side * (.08 + .33 * opening))
            out += spot(np, idx, x, 2 * scale)[:, None] * np.array(BRONZE)
        for j in range(6):
            x = (.12 + j * .15) * (n - 1)
            out += spot(np, idx, x, scale)[:, None] * np.array((34, 18, 6))
    if kind in ("footwork", "duel", "combat"):
        period = 24 if kind == "footwork" else (16 if kind == "duel" else 12)
        phase = (beat / period) % 1
        sweep = .5 - .5 * sdk.math.cos(phase * 2 * sdk.math.pi)
        left = (.12 + .76 * sweep) * (n - 1)
        right = (.88 - .76 * sweep) * (n - 1)
        direction = 1 if phase < .5 else -1
        comet(out, np, idx, left, RED, direction, scale, params["trails"])
        comet(out, np, idx, right, JADE, -direction, scale, params["trails"])
        if kind in ("duel", "combat"):
            travel = (beat / 4) % 1
            striker = travel if int(beat / 4) % 2 == 0 else 1 - travel
            x = (.08 + .84 * striker) * (n - 1)
            comet(out, np, idx, x, BRONZE, 1 if int(beat / 4) % 2 == 0 else -1, scale, .6)
        if kind == "combat":
            radius = ((beat / 8) % 1) * n * .52
            for side in (-1, 1):
                out += spot(np, idx, n * .5 + side * radius, 1.1 * scale)[:, None] * np.array((55, 75, 100))
    elif kind in ("stillness", "charge", "convergence"):
        gather = 0 if kind == "stillness" else sdk.ease_in_out(sdk.clamp((beat - (172 if kind == "charge" else 316)) / (52 if kind == "charge" else 32)))
        radius = (.32 * (1 - gather) + .025 * gather) * n
        for side, color in ((-1, RED), (1, JADE)):
            x = n * .5 + side * radius
            comet(out, np, idx, x, color, -side, scale, params["trails"])
        if kind == "charge":
            for j in range(5):
                offset = ((beat * .055 + j / 5) % 1) * radius
                for side in (-1, 1):
                    out += spot(np, idx, n * .5 + side * offset, scale)[:, None] * np.array(BRONZE) * .4
        if kind == "convergence" and beat >= 348:
            out += spot(np, idx, n * .5, n * .065)[:, None] * np.array(BRONZE) * .7
    # Floor tiles hand the beat across the arena independently of the dueling arcs.
    anchor = pulse(beat, sdk) * params["beat_anchor"]
    x = (.16 + .68 * ((int(beat) % 8) / 7)) * (n - 1)
    if kind in ("charge", "convergence"):
        target = 224 if kind == "charge" else 348
        distance = sdk.clamp((target - beat) / 24)
        x = x * distance + (n - 1) * .5 * (1 - distance)
    for center in (x, n - 1 - x):
        out += spot(np, idx, center, max(.9, 1.5 * scale))[:, None] * np.array((100, 115, 155)) * anchor
    return out


def render(t, dt, n, sdk, params):
    t %= MUSICAL_CONTEXT["duration"]
    beat = t * MUSICAL_CONTEXT["bpm"] / 60
    np = sdk.np
    idx = np.arange(n, dtype=float)
    out, total = np.zeros((n, 3)), 0.0
    for cue in LIGHT_SCORE:
        if cue["start"] <= beat < cue["end"]:
            fade_in = 1 if cue["scene"] == "combat" else min(1, (beat - cue["start"]) / 3)
            weight = sdk.ease_in_out(min(fade_in, (cue["end"] - beat) / 3, 1))
            out += scene(np, idx, beat, n, sdk, cue["scene"], params) * weight
            total += weight
    fade = min(1, t / 1, (MUSICAL_CONTEXT["duration"] - t) / 4)
    return np.clip(out / max(1, total) * fade * params["glow"], 0, 255).astype(np.uint8)

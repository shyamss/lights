META = {
    "name": "icy_techno_blitz",
    "description": "A psychedelic ice rave: crystalline gates, cobalt tunnels, acid-lime fractures, a suspended frozen lake and a neon blizzard explode into mirrored prisms; moving ice impacts strike every kick",
    "audio": False,
}
PARAMS = {"glow": 1.0, "beat_anchor": 1.0, "depth": 1.0}
MUSICAL_CONTEXT = {
    "bpm": 132, "meter": "4/4", "key": "F-sharp minor",
    "duration": 178.54545833333333, "musical_beats": 384,
    "final_chord_beat": 380, "visual_resolution_beat": 380,
    "cue_units": "quarter-note beats", "beat_anchors": {"pulse_beats": 1.0, "bar_beats": 4},
}
LIGHT_SCORE = [
    {"scene": "portal", "start": 0, "end": 20, "relation": "An ice gate splits open on the first kick sequence"},
    {"scene": "tunnel", "start": 12, "end": 68, "relation": "Mirrored ice rings rush through a cobalt tunnel"},
    {"scene": "prism", "start": 60, "end": 132, "relation": "Rotating cyan and hot-pink shards refract the house hook"},
    {"scene": "acid", "start": 124, "end": 180, "relation": "Lime fractures chase backwards against forward-moving ice impacts"},
    {"scene": "suspension", "start": 172, "end": 212, "relation": "The rave freezes over a deep lake, with every quiet kick still visible"},
    {"scene": "ignition", "start": 204, "end": 256, "relation": "Converging crystal tracks tighten toward the drop at beat 256"},
    {"scene": "blizzard", "start": 256, "end": 356, "relation": "The drop releases neon snow, mirrored prisms and kaleidoscopic ice ribbons"},
    {"scene": "afterimage", "start": 348, "end": 392.8, "relation": "The blizzard folds back into one icy portal on the final chord at beat 380"},
]
COLORS = [(0, 170, 225), (20, 55, 200), (230, 10, 125), (135, 220, 4), (65, 200, 190)]


def spot(np, idx, x, width):
    return np.maximum(0, 1 - np.abs(idx - x) / max(.75, width))


def pulse(beat, sdk):
    phase = beat % 1
    if beat >= 384 or phase >= .38:
        return 0
    return sdk.math.exp(-phase * 7) * (1 - phase / .38) * (1.15 if int(beat) % 4 == 0 else .9)


def scene(np, idx, beat, n, sdk, kind, params):
    scale = n / 100
    u = idx / max(1, n - 1)
    out = np.tile(np.array((0.0, .5, 2.0)), (n, 1))
    if kind in ("portal", "tunnel"):
        for j in range(6):
            age = (beat * .12 + j / 6) % 1
            radius = age ** 1.6 * n * .55
            for side in (-1, 1):
                x = n * .5 + side * radius
                color = np.array(COLORS[j % 2])
                out += spot(np, idx, x, (1 + age) * scale)[:, None] * color * (.25 + .65 * age)
    elif kind in ("prism", "blizzard"):
        warp = .04 * np.sin(u * 18 + beat * .16)
        for j in range(7):
            center = ((j / 7 + beat * .006 * (-1 if j % 2 else 1)) % 1) * (n - 1)
            width = (1.2 + 1.8 * (.5 + .5 * sdk.math.sin(beat * .21 + j))) * scale
            shard = spot(np, idx + warp * n, center, width)
            out += shard[:, None] * np.array(COLORS[(j + int(beat / 16)) % 5]) * .75
        if kind == "blizzard":
            for j in range(13):
                x = ((j * .237 + beat * .021 * (1 if j % 2 else -1)) % 1) * (n - 1)
                out += spot(np, idx, x, .8 * scale)[:, None] * np.array(COLORS[j % 5]) * .42
    elif kind == "acid":
        for j in range(5):
            x = (.5 + .43 * sdk.math.sin(beat * .13 + j * 1.2)) * (n - 1)
            out += spot(np, idx, x, 1.8 * scale)[:, None] * np.array(COLORS[3 if j % 2 else 2]) * .75
            for k in range(3):
                trail = x - (k + 1) * 2 * scale
                out += spot(np, idx, trail, scale)[:, None] * np.array((10, 35, 16)) / (k + 1)
    elif kind == "suspension":
        for j in range(5):
            x = (.12 + j * .19 + .02 * sdk.math.sin(beat * .07 + j)) * (n - 1)
            out += spot(np, idx, x, 2 * scale)[:, None] * np.array((9, 55, 100))
        ripple = np.maximum(0, np.cos(u * 24 - beat * .2)) ** 14
        out += ripple[:, None] * np.array((0, 15, 28))
    elif kind == "ignition":
        gather = sdk.clamp((beat - 204) / 52)
        for j in range(9):
            x = n * .5 + (j - 4) * n * .105 * (1 - gather * .8)
            out += spot(np, idx, x, 1.3 * scale)[:, None] * np.array(COLORS[j % 5]) * (.35 + .4 * gather)
    else:
        gather = sdk.ease_in_out(sdk.clamp((beat - 348) / 32))
        for j in range(7):
            x = n * .5 + (j - 3) * n * .14 * (1 - gather * .85)
            out += spot(np, idx, x, 1.6 * scale)[:, None] * np.array(COLORS[j % 5]) * .75
    # Crystal impacts articulate the kick independently of the moving scene layers.
    accent = pulse(beat, sdk) * params["beat_anchor"]
    phase = (int(beat) % 8) / 7
    radius = (.08 + .36 * phase) * (n - 1)
    if kind == "suspension":
        radius = n * .28
    elif kind in ("ignition", "afterimage"):
        target = 256 if kind == "ignition" else 380
        radius *= min(1, max(0, (target - beat) / 24))
    for side in (-1, 1):
        x = (n - 1) * .5 + side * radius
        out += spot(np, idx, x, max(.85, 1.5 * scale))[:, None] * np.array((125, 175, 200)) * accent
    return out * params["depth"]


def render(t, dt, n, sdk, params):
    t %= MUSICAL_CONTEXT["duration"]
    beat = t * MUSICAL_CONTEXT["bpm"] / 60
    np = sdk.np
    idx = np.arange(n, dtype=float)
    out, total = np.zeros((n, 3)), 0.0
    for cue in LIGHT_SCORE:
        if cue["start"] <= beat < cue["end"]:
            # The drop is a deliberate hard arrival rather than a crossfade.
            fade_in = 1 if cue["scene"] == "blizzard" else min(1, (beat - cue["start"]) / 3)
            weight = sdk.ease_in_out(min(fade_in, (cue["end"] - beat) / 3, 1))
            out += scene(np, idx, beat, n, sdk, cue["scene"], params) * weight
            total += weight
    fade = min(1, t / .8, (MUSICAL_CONTEXT["duration"] - t) / 4)
    return np.clip(out / max(1, total) * fade * params["glow"], 0, 255).astype(np.uint8)

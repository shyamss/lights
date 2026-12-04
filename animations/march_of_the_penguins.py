META = {
    "name": "march_of_the_penguins",
    "description": "A playful polar procession: tuxedo-bright penguins waddle over blue ice, leave footprints, gather into a warm huddle, belly-slide and march home; their feet and ice splashes land on the musical beat",
    "audio": False,
}
PARAMS = {
    "glow": 1.0,       # overall scene brightness
    "beat_anchor": 1.0,  # beat-synchronized feet and ice splashes
    "ice": 1.0,        # drifting floes and blue reflections
}
MUSICAL_CONTEXT = {
    "bpm": 104, "meter": "2/4", "key": "B-flat major", "musical_beats": 256,
    "duration": 151.6923125, "cue_units": "quarter-note beats",
    "final_chord_beat": 252, "visual_resolution_beat": 252,
    "beat_anchors": {"pulse_beats": 1.0, "bar_beats": 2, "counterpoint_window_beats": 2},
}
LIGHT_SCORE = [
    {"scene": "tracks", "start": 0.0, "end": 16.0, "phase": 0.0, "pulse": 1.0,
     "relation": "The first paired footprints establish the real two-step pulse"},
    {"scene": "waddle", "start": 6.0, "end": 64.0, "phase": 0.0, "pulse": 2.0,
     "relation": "Alternating feet mark every beat while the line travels independently"},
    {"scene": "floes", "start": 54.0, "end": 96.0, "phase": 0.5, "pulse": 4.0,
     "relation": "Ice drifts across the clarinet phrase; the stepping pulse stays clear"},
    {"scene": "procession", "start": 84.0, "end": 144.0, "phase": 0.0, "pulse": 8.0,
     "relation": "The group reforms for the bassoon/clarinet call and answer"},
    {"scene": "huddle", "start": 132.0, "end": 176.0, "phase": 0.0, "pulse": 4.0,
     "relation": "The music softens; the group gathers but feet still mark the meter"},
    {"scene": "slide", "start": 164.0, "end": 208.0, "phase": 0.5, "pulse": 4.0,
     "relation": "Brief belly-slide journeys answer the runs; splashes land on each beat"},
    {"scene": "homeward", "start": 198.0, "end": 250.0, "phase": 0.0, "pulse": 8.0,
     "relation": "A homeward line passes the returning theme between its leaders"},
    {"scene": "home", "start": 244.0, "end": 262.93335, "phase": 0.0, "pulse": 2.0,
     "relation": "The procession meets in the center on the last chord at beat 252"},
]
BELLY = (170, 190, 215)
ICE = (75, 155, 205)
FOOT = (235, 150, 25)


def point(np, idx, x, width=1):
    return np.maximum(0, 1 - np.abs(idx - x) / width)


def bar(np, idx, x, width):
    return np.clip(np.minimum(idx + 1, x + width) - np.maximum(idx, x), 0, 1)


def step_pulse(beat, sdk):
    phase = beat % 1
    if beat >= MUSICAL_CONTEXT["musical_beats"] or phase >= .35:
        return 0
    return sdk.math.exp(-phase * 9) * (1 - phase / .35) * (1.1 if int(beat) % 2 == 0 else .85)


def polar(np, idx, beat, n, strength):
    out = np.tile(np.array((.4, 1.8, 5.0)), (n, 1))
    reflection = np.maximum(0, np.sin(idx * .17 + beat * .06) * 1.6 - .6) ** 2
    out += reflection[:, None] * np.array((2, 12, 24)) * strength
    for j in range(5):
        x = ((j * .217 + .07 - beat * .003) % 1) * (n - 1)
        out += point(np, idx, x, .8)[:, None] * np.array(ICE) * .16
    return out


def bird(out, np, idx, x, direction, beat, n, sdk, anchor, slide=False):
    scale = max(.6, n / 100)
    bob = .35 * sdk.math.sin(sdk.math.pi * (beat % 1))
    x += bob * direction
    width = 3.5 if slide else 2.0
    silhouette = bar(np, idx, x - 2.7 * scale, 5.4 * scale)
    out *= (1 - silhouette * .94)[:, None]
    belly = bar(np, idx, x - width / 2 * scale, width * scale)
    out += belly[:, None] * np.array(BELLY) * (.78 if slide else .9)
    # A dark head/flipper around a white belly, with a small amber beak.
    head = point(np, idx, x + direction * 1.8 * scale, .8 * scale)
    out += head[:, None] * np.array((9, 18, 32))
    out += point(np, idx, x + direction * 2.8 * scale, .8 * scale)[:, None] * np.array(FOOT) * .8
    out += point(np, idx, x + direction * 1.75 * scale, .35 * scale)[:, None] * np.array((55, 65, 75))
    pulse = step_pulse(beat, sdk) * anchor
    side = -1 if int(beat) % 2 == 0 else 1
    if slide:
        splash = point(np, idx, x + direction * 3.6 * scale, 1.2 * scale)
        splash += point(np, idx, x - direction * 3 * scale, .9 * scale) * .65
        out += splash[:, None] * np.array((125, 190, 225)) * pulse
        out += point(np, idx, x - direction * 3.4 * scale, 1.2 * scale)[:, None] * np.array(ICE) * .3
    else:
        toe = point(np, idx, x + side * 1.5 * scale, 1.05 * scale)
        out += toe[:, None] * np.array(FOOT) * pulse


def footprints(np, idx, beat, n, sdk, anchor):
    out = np.zeros((n, 3))
    step = int(beat)
    for age in range(7):
        number = step - age
        if number < 0:
            continue
        x = ((number * .073) % 1) * (n - 5) + 2
        side = -1 if number % 2 == 0 else 1
        glow = sdk.math.exp(-(age + beat % 1) * .55)
        out += point(np, idx, x + side, 1.1)[:, None] * np.array(ICE) * glow * .35
        if age == 0:
            out += point(np, idx, x + side, 1.25)[:, None] * np.array(FOOT) * step_pulse(beat, sdk) * anchor
    return out


def scene(np, idx, beat, local, n, sdk, cue, params):
    kind = cue["scene"]
    out = polar(np, idx, beat, n, params["ice"])
    anchor = params["beat_anchor"]
    if kind == "tracks":
        out += footprints(np, idx, beat, n, sdk, anchor)
        x = (.08 + min(.7, local * .055)) * (n - 1)
        bird(out, np, idx, x, 1, beat, n, sdk, anchor)
    elif kind in ("waddle", "procession", "homeward"):
        count = 5 if kind != "homeward" else 6
        direction = -1 if kind == "homeward" else 1
        speed = 1.35 if kind == "waddle" else 1.65
        for j in range(count):
            x = ((local * speed + j * (n + 20) / count) % (n + 20)) - 10
            if direction < 0:
                x = n - 1 - x
            bird(out, np, idx, x, direction, beat, n, sdk, anchor)
        if kind == "procession":
            out += footprints(np, idx, beat - .0, n, sdk, anchor * .25)
    elif kind == "floes":
        for j in range(3):
            x = (.17 + j * .31 + .04 * sdk.math.sin(local * .09 + j)) * (n - 1)
            floe = bar(np, idx, x - 4, 8)
            out += floe[:, None] * np.array((12, 39, 64)) * params["ice"]
            bird(out, np, idx, x, 1 if j != 1 else -1, beat, n, sdk, anchor)
        crack = ((local * .021 + .2) % 1) * n
        out *= (1 - point(np, idx, crack, 1) * .8)[:, None]
    elif kind == "huddle":
        gather = sdk.ease_in_out(sdk.clamp(local / 8))
        for j in range(5):
            wide, close = (.08 + j * .22) * (n - 1), (.32 + j * .09) * (n - 1)
            x = wide * (1 - gather) + close * gather
            bird(out, np, idx, x, 1 if j < 2 else -1, beat, n, sdk, anchor)
        aurora = np.maximum(0, np.sin(idx * .18 + local * .035) * 1.6 - .7) ** 2
        out += aurora[:, None] * np.array((1, 16, 14)) * .5
    elif kind == "slide":
        for j in range(2):
            fraction = (local / 8 + j * .5) % 1
            direction = 1 if j == 0 else -1
            x = fraction * (n + 16) - 8
            if direction < 0:
                x = n - 1 - x
            bird(out, np, idx, x, direction, beat, n, sdk, anchor, slide=True)
        out += footprints(np, idx, beat, n, sdk, anchor * .35)
    else:
        gather = sdk.ease_in_out(sdk.clamp((beat - 244) / 8))
        for j in range(5):
            start = (.03 + j * .235) * (n - 1)
            end = (.32 + j * .09) * (n - 1)
            x = start * (1 - gather) + end * gather
            bird(out, np, idx, x, 1 if j < 2 else -1, beat, n, sdk, anchor)
        if beat >= 252:
            # A small warm pocket of light, with the group together on the last chord.
            glow = bar(np, idx, n * .3, n * .4)
            out += glow[:, None] * np.array((10, 6, 1))
    return out


def render(t, dt, n, sdk, params):
    np = sdk.np
    t %= MUSICAL_CONTEXT["duration"]
    beat = t * MUSICAL_CONTEXT["bpm"] / 60
    idx = np.arange(n, dtype=float)
    out, total = np.zeros((n, 3)), 0.0
    for cue in LIGHT_SCORE:
        if cue["start"] <= beat < cue["end"]:
            age, remaining = beat - cue["start"], cue["end"] - beat
            weight = sdk.ease_in_out(min(1, age / 3, remaining / 3))
            out += scene(np, idx, beat, age, n, sdk, cue, params) * weight
            total += weight
    fade = min(1, beat / 2, (MUSICAL_CONTEXT["duration"] - t) / 4)
    return np.clip(out / max(1, total) * max(0, fade) * params["glow"], 0, 255).astype(np.uint8)

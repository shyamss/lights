META = {
    "name": "snow_bells_beat_sync",
    "description": "Snow Bells and Icicle Suns with clear recurring beat gestures: swinging snow bells, growing blue-white icicles, refracted golden suns, racing sunlit ribbons and a prismatic sunbow; an independent visual score over an original upbeat tune",
    "audio": False,
}
PARAMS = {
    "glow": 1.0,      # overall light level
    "snow": 1.0,      # gliding snow crystals
    "sun": 1.0,       # warm sunlight and rays
    "ribbons": 1.0,   # traveling Christmas ribbons
    "beat_anchor": 1.0,  # motif-specific quarter-beat articulation
}
MUSICAL_CONTEXT = {
    "bpm": 112, "meter": "4/4", "key": "D major", "musical_beats": 288,
    "duration": 158.28570833333333, "cue_units": "quarter-note beats",
    "final_chord_beat": 284, "visual_resolution_beat": 284.0,
    "beat_anchors": {"pulse_beats": 1.0, "bar_beats": 4, "counterpoint_window_beats": 4},
}
LIGHT_SCORE = [
    {"scene": "morning", "start": 0.0, "end": 25.0, "phase": 0.0, "pulse": 8.0,
     "relation": "Morning sunlight reveals ice before the main tune arrives"},
    {"scene": "snowbells", "start": 13.5, "end": 88.0, "phase": 0.0, "pulse": 4.0,
     "relation": "Bell figures settle on every bar, with clear quarter-beat clappers"},
    {"scene": "icicles", "start": 77.5, "end": 121.0, "phase": 0.75, "pulse": 6.0,
     "relation": "Growing crystals anticipate the flute answer and refract sunlight"},
    {"scene": "sunrun", "start": 108.5, "end": 184.0, "phase": 0.0, "pulse": 8.0,
     "relation": "Golden paths anticipate the returning tune with offbeat answers"},
    {"scene": "prisms", "start": 173.5, "end": 216.0, "phase": 0.25, "pulse": 1.5,
     "relation": "Cool counterflow makes two visual pulses against three musical beats"},
    {"scene": "parade", "start": 204.5, "end": 281.0, "phase": -0.5, "pulse": 12.0,
     "relation": "A sunlit Christmas garland returns, with its own long arcs and short replies"},
    {"scene": "sunbow", "start": 269.5, "end": 295.46666666666664, "phase": 0.0, "pulse": 8.0,
     "relation": "Two suns gather and land exactly with the final chord"},
]
ICE = (130, 190, 225)
SUN = (245, 165, 25)
WARM = (210, 185, 95)
RUBY = (185, 10, 32)
MINT = (5, 145, 65)


def point(np, idx, x, width=1.0):
    return np.maximum(0, 1 - np.abs(idx - x) / width)


def bar(np, idx, x, width):
    return np.clip(np.minimum(idx + 1, x + width) - np.maximum(idx, x), 0, 1)


def daylight(np, idx, beat, n):
    sky = np.tile(np.array((0.25, 1.2, 3.5)), (n, 1))
    pools = np.maximum(0, np.sin(idx * 0.13 + beat * 0.035)) ** 4
    sky += pools[:, None] * np.array((15, 9, 1))
    return sky


def sun_shape(np, idx, center, phase, strength):
    out = point(np, idx, center, 2.3)[:, None] * np.array(SUN)
    for distance, weight in ((5, .5), (10, .25), (16, .1)):
        rays = point(np, idx, center - distance, 1.2) + point(np, idx, center + distance, 1.2)
        out += rays[:, None] * np.array(WARM) * weight * (0.7 + 0.3 * np.sin(phase + distance) ** 2)
    return out * strength


def crystals(np, idx, beat, n, amount):
    out = np.zeros((n, 3))
    for j in range(7):
        x = (1 - (beat * (0.048 + j % 3 * .008) + j * .157) % 1) * (n + 6) - 3
        out += point(np, idx, x, .85)[:, None] * np.array(ICE) * (0.35 + j % 3 * .12) * amount
    return out


def morning(np, idx, beat, local, n, sdk, cue):
    out = daylight(np, idx, beat, n)
    sun_x = (0.05 + 0.6 * sdk.ease_in_out(sdk.clamp(local / 20))) * (n - 1)
    out += sun_shape(np, idx, sun_x, beat * .4, .72 * sdk.state["sun"])
    for j in range(6):
        x = (j + .6) * n / 6
        length = 2 + j % 3
        show = sdk.clamp((local - j * 1.5) / 3)
        taper = np.clip((x + length - idx) / length, 0, 1) * bar(np, idx, x, length)
        out += taper[:, None] * np.array(ICE) * .6 * show
    out += crystals(np, idx, beat, n, sdk.state["snow"] * .45)
    return out


def snowbells(np, idx, beat, local, n, sdk, cue):
    out = daylight(np, idx, beat, n)
    for j in range(6):
        swing = sdk.math.sin(2 * sdk.math.pi * beat / 4 + .45 * sdk.math.sin(2 * sdk.math.pi * beat / 8) + j * .3 * sdk.math.sin(sdk.math.pi * (beat % 4) / 4))
        anchor = (j + .5) * n / 6
        x = anchor + swing * n * .025
        # A paired rim and warm clapper travel together as an actual visual figure.
        out += bar(np, idx, x - 1.9, 3.8)[:, None] * np.array((90, 72, 20)) * .55
        rim = point(np, idx, x - 1.7, .85) + point(np, idx, x + 1.7, .85)
        out += rim[:, None] * np.array(ICE) * .55
        ring = .45 + .3 * abs(swing) ** 3
        out += point(np, idx, x + swing * 1.1, .9)[:, None] * np.array(SUN) * ring
        if j % 2 == 0:
            out += point(np, idx, anchor, .8)[:, None] * np.array(RUBY) * .35
    out += crystals(np, idx, beat, n, sdk.state["snow"] * .6)
    return out


def icicles(np, idx, beat, local, n, sdk, cue):
    out = daylight(np, idx, beat, n)
    for j in range(7):
        anchor = (j + .25) * n / 7
        growth = .5 + .5 * sdk.math.sin((beat - cue["phase"]) * 2 * sdk.math.pi / cue["pulse"] + j * .9)
        length = 1.4 + growth * 4.2
        shape = bar(np, idx, anchor, length)
        taper = np.clip((anchor + length + .3 - idx) / length, 0, 1)
        out += (shape * taper)[:, None] * np.array(ICE) * .72
        out += point(np, idx, anchor + length, .8)[:, None] * np.array(WARM) * growth * .6
    center = (0.23 + .1 * sdk.math.sin(local * .075)) * (n - 1)
    out += sun_shape(np, idx, center, beat * .3, .57 * sdk.state["sun"])
    beam = ((local * .052) % 1) * (n + 6) - 3
    out += point(np, idx, beam, 1.3)[:, None] * np.array(SUN) * .8
    return out


def sunrun(np, idx, beat, local, n, sdk, cue):
    out = daylight(np, idx, beat, n)
    direction = 1 if int((beat - cue["phase"]) / cue["pulse"]) % 2 == 0 else -1
    fraction = ((beat - cue["phase"]) / cue["pulse"]) % 1
    fraction = fraction if direction > 0 else 1 - fraction
    front = fraction * (n + 8) - 4
    for lag, strength in ((0, .9), (.13, .35), (.26, .12)):
        x = front - direction * lag * n / cue["pulse"]
        out += point(np, idx, x, 1.3)[:, None] * np.array(SUN) * strength * sdk.state["ribbons"]
    ripple = np.maximum(0, np.sin(idx * .22 - beat * .22) * 1.7 - .8) ** 2
    out += ripple[:, None] * np.array((4, 42, 29))
    out += crystals(np, idx, beat, n, sdk.state["snow"] * .65)
    opposite = (1 - (local / 24) % 1) * (n - 1)
    out += sun_shape(np, idx, opposite, beat * .23, .25 * sdk.state["sun"])
    return out


def prisms(np, idx, beat, local, n, sdk, cue):
    out = daylight(np, idx, beat, n)
    wave = np.maximum(0, np.sin(idx * .25 + local * .19) * 1.7 - .7) ** 2
    out += wave[:, None] * np.array((14, 55, 85)) * .65
    for j in range(5):
        x = (1 - (local / 19 + j * .21) % 1) * (n + 5) - 2.5
        age = (beat - cue["phase"] - j * .3) % cue["pulse"]
        glint = .25 + .55 * sdk.math.exp(-age * 2.2)
        out += point(np, idx, x, .9)[:, None] * np.array(ICE) * glint
    gold_x = ((local / 28 + .14) % 1) * (n - 1)
    out += sun_shape(np, idx, gold_x, beat * .3, .47 * sdk.state["sun"])
    return out


def parade(np, idx, beat, local, n, sdk, cue):
    out = daylight(np, idx, beat, n)
    path = (beat - cue["phase"]) / cue["pulse"]
    for j in range(14):
        x = (j + .5) * n / 14
        sway = sdk.math.sin(2 * sdk.math.pi * (path - j / 14))
        bright = .23 + .48 * max(0, sway) ** 2
        color = (MINT, RUBY, ICE, SUN)[j % 4]
        out += bar(np, idx, x - .7, 1.5)[:, None] * np.array(color) * bright
    for j in range(2):
        fraction = (local / 20 + j * .5) % 1
        x = fraction * (n + 10) - 5
        out += sun_shape(np, idx, x, beat * .4 + j, .5 * sdk.state["sun"])
    out += crystals(np, idx, beat, n, sdk.state["snow"] * .5)
    return out


def sunbow(np, idx, beat, local, n, sdk, cue):
    out = daylight(np, idx, beat, n) * .6
    center = (n - 1) / 2
    progress = sdk.ease_in_out(sdk.clamp((beat - 269.5) / 14.5))
    separation = (1 - progress) * center * .9
    if beat < 284:
        paths = np.maximum(point(np, idx, center - separation, 1.8), point(np, idx, center + separation, 1.8))
        out += paths[:, None] * np.array(SUN) * .8 * sdk.state["sun"]
    else:
        out += sun_shape(np, idx, center, beat * .4, .8 * sdk.state["sun"])
    for j in range(5):
        distance = (j + 1) * n * .065
        reach = sdk.clamp((beat - 279 - j * 1.1) / 2)
        rays = point(np, idx, center - distance, .9) + point(np, idx, center + distance, .9)
        out += rays[:, None] * np.array((ICE, WARM, MINT, WARM, ICE)[j]) * reach * .38
    return out


def beat_accent(np, idx, beat, local, n, sdk, cue):
    out = np.zeros((n, 3))
    phase = beat % 1
    if phase >= .32 or beat >= MUSICAL_CONTEXT["musical_beats"]:
        return out
    number = int(beat)
    emphasis = 1.15 if number % 4 == 0 else (.85 if number % 2 == 0 else .7)
    # The second bar can loosen its motion while keeping the beat connection present.
    emphasis *= 1 if number % 8 < 4 else .85
    pulse = sdk.math.exp(-phase * 10) * (1 - phase / .32) * emphasis
    scene = cue["scene"]
    if scene == "snowbells":
        for j in range(6):
            swing = sdk.math.sin(2 * sdk.math.pi * beat / 4 + .45 * sdk.math.sin(2 * sdk.math.pi * beat / 8) + j * .3 * sdk.math.sin(sdk.math.pi * (beat % 4) / 4))
            x = (j + .5) * n / 6 + swing * n * .025
            rims = point(np, idx, x - 1.7, .85) + point(np, idx, x + 1.7, .85)
            out += rims[:, None] * np.array(ICE) * .72
            out += point(np, idx, x + swing * 1.1, .9)[:, None] * np.array(SUN) * .7
    elif scene == "icicles":
        for j in range(7):
            growth = .5 + .5 * sdk.math.sin((beat - cue["phase"]) * 2 * sdk.math.pi / cue["pulse"] + j * .9)
            x = (j + .25) * n / 7 + 1.4 + growth * 4.2
            out += point(np, idx, x, 1.1)[:, None] * np.array(ICE) * .9
    elif scene == "parade":
        for j in range(14):
            if number % 4 == 0 or j % 2 == number % 2:
                x = (j + .5) * n / 14
                out += bar(np, idx, x - .7, 1.5)[:, None] * np.array((MINT, RUBY, ICE, SUN)[j % 4]) * .85
    elif scene == "prisms":
        for j in range(5):
            x = (1 - (local / 19 + j * .21) % 1) * (n + 5) - 2.5
            out += point(np, idx, x, 1.1)[:, None] * np.array(ICE) * .95
    else:
        if scene == "morning":
            centers = [(0.05 + .6 * sdk.ease_in_out(sdk.clamp(local / 20))) * (n - 1)]
        elif scene == "sunrun":
            phase8 = (beat / 8) % 1
            fraction = phase8 if int(beat / 8) % 2 == 0 else 1 - phase8
            centers = [np.clip(fraction * (n + 8) - 4, 1, n - 2)]
        else:
            center = (n - 1) / 2
            separation = (1 - sdk.ease_in_out(sdk.clamp((beat - 269.5) / 14.5))) * center * .9
            centers = [center - separation, center + separation] if beat < 284 else [center]
        shape = np.zeros(n)
        for x in centers:
            core = point(np, idx, x, 1.7)
            rays = (point(np, idx, x - 4, 1.0) + point(np, idx, x + 4, 1.0)) * .65
            shape = np.maximum(shape, core + rays)
        out += shape[:, None] * np.array(SUN) * .9
    return out * pulse


def render(t, dt, n, sdk, params):
    np = sdk.np
    t = t % MUSICAL_CONTEXT["duration"]
    beat = t * MUSICAL_CONTEXT["bpm"] / 60
    idx = np.arange(n, dtype=float)
    sdk.state["snow"], sdk.state["sun"], sdk.state["ribbons"] = params["snow"], params["sun"], params["ribbons"]
    acts = {"morning": morning, "snowbells": snowbells, "icicles": icicles,
            "sunrun": sunrun, "prisms": prisms, "parade": parade, "sunbow": sunbow}
    out, weight_sum = np.zeros((n, 3)), 0.0
    for cue in LIGHT_SCORE:
        if cue["start"] <= beat < cue["end"]:
            age, remaining = beat - cue["start"], cue["end"] - beat
            weight = sdk.ease_in_out(min(1, age / 4, remaining / 4))
            scene = acts[cue["scene"]](np, idx, beat, age, n, sdk, cue)
            scene += beat_accent(np, idx, beat, age, n, sdk, cue) * params["beat_anchor"]
            out += scene * weight
            weight_sum += weight
    fade = min(1, beat / 2, (MUSICAL_CONTEXT["duration"] - t) / 4)
    return np.clip(out / max(1, weight_sum) * max(0, fade) * params["glow"], 0, 255).astype(np.uint8)

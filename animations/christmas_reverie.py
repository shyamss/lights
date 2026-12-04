META = {
    "name": "christmas_reverie",
    "description": "A Silent Night reverie: candlelit windows, falling snow, traveling evergreen garlands, a lantern procession and a star-led homecoming; an independent visual score in dialogue with the cello quartet",
    "audio": False,
}
PARAMS = {
    "glow": 1.0,       # overall light level
    "snow": 1.0,       # falling-snow accents
    "ribbons": 1.0,    # traveling garlands
    "star": 1.0,       # the returning star motif
}
MUSICAL_CONTEXT = {
    "bpm": 60, "meter": "6/8", "dotted_pulse_beats": 1.5,
    "duration": 172.0, "verse_starts": [8.0, 88.0], "cadence": 160.0,
}
LIGHT_SCORE = [
    {"scene": "candles", "start": 0.0, "end": 20.0, "phase": 0.0,
     "pulse": 3.0, "relation": "Unhurried candle-lighting across the opening; no note tracking"},
    {"scene": "snow", "start": 14.75, "end": 48.0, "phase": 0.75,
     "pulse": 1.5, "relation": "Snow answers the second phrase three quarters of a beat late"},
    {"scene": "garland", "start": 42.5, "end": 82.0, "phase": -1.5,
     "pulse": 6.0, "relation": "Anticipates a phrase; opposite-direction answers alternate every six beats"},
    {"scene": "starpath", "start": 77.0, "end": 96.0, "phase": -1.5,
     "pulse": 12.0, "relation": "The star bridges the interlude and anticipates the returning tune"},
    {"scene": "lanterns", "start": 86.5, "end": 129.0, "phase": 0.5,
     "pulse": 1.0, "relation": "Three visual pulses against two dotted musical beats, offset by half a beat"},
    {"scene": "stargarden", "start": 123.25, "end": 158.0, "phase": 0.75,
     "pulse": 4.5, "relation": "Snow drifts against the returning garland; stars linger past musical attacks"},
    {"scene": "homecoming", "start": 151.5, "end": 172.0, "phase": 1.5,
     "pulse": 6.0, "relation": "The star resolves at 161.5, a beat and a half after the final chord"},
]
GOLD = (240, 165, 35)
IVORY = (160, 175, 195)
RED = (195, 12, 24)
GREEN = (5, 150, 38)


def point(np, idx, position, width=0.9):
    return np.maximum(0, 1 - np.abs(idx - position) / width)


def bar(np, idx, left, width):
    return np.clip(np.minimum(idx + 1, left + width) - np.maximum(idx, left), 0, 1)


def night(np, idx, t, n):
    out = np.tile(np.array((0.1, 0.2, 1.8)), (n, 1))
    for j in range(7):
        p = ((j * 0.137 + 0.09) % 1) * (n - 1)
        light = (0.5 + 0.5 * np.sin(t * (0.31 + j * 0.027) + j * 2.1)) ** 4
        out += point(np, idx, p, 0.85)[:, None] * np.array(IVORY) * light * 0.26
    return out


def candles(np, idx, t, lt, n, sdk, cue):
    out = np.zeros((n, 3))
    for j, fraction in enumerate((0.07, 0.24, 0.45, 0.69, 0.91)):
        x = fraction * (n - 1)
        lit = sdk.clamp((lt - fraction * 10) / 1.1)
        flicker = 0.82 + 0.1 * sdk.math.sin(t * 3.1 + j * 7) + 0.08 * sdk.math.sin(t * 7.3 + j)
        # A wax column and distinct hot wick read as a candle rather than a note lamp.
        out += bar(np, idx, x - 2.5, 3.8)[:, None] * np.array((85, 38, 9)) * lit
        out += point(np, idx, x + 0.8, 1.6)[:, None] * np.array(GOLD) * lit * flicker
        out += point(np, idx, x + 1.1, 0.7)[:, None] * np.array((160, 140, 90)) * lit
    match = min(1, max(0, lt / 10)) * (n - 1)
    if lt < 10:
        out += point(np, idx, match, 1.2)[:, None] * np.array((210, 150, 45))
    return out


def snow(np, idx, t, lt, n, sdk, cue):
    out = night(np, idx, t, n)
    phase = cue["phase"]
    for j in range(8):
        speed = 0.045 + (j % 3) * 0.013
        x = (1 - ((t - phase) * speed + j * 0.179) % 1) * (n + 6) - 3
        sway = sdk.math.sin(t * 0.7 + j * 3) * 0.6
        flake = point(np, idx, x + sway, 0.95)
        flake += point(np, idx, x + sway + 1.2, 1.1) * 0.22
        out += flake[:, None] * np.array(IVORY) * (0.48 + (j % 3) * 0.12) * sdk.state["snow"]
    drift = min(n * 0.16, lt * 0.48)
    out += (np.clip(drift - idx, 0, 1) * (0.4 + 0.2 * np.sin(idx * 0.8)))[:, None] * np.array((58, 72, 92))
    # The opening's warm window remains visible through the snow.
    out += bar(np, idx, n * 0.12, max(1, n * 0.035))[:, None] * np.array((62, 30, 5))
    return out


def garland(np, idx, t, lt, n, sdk, cue):
    out = np.zeros((n, 3))
    phase = (t - cue["phase"]) / cue["pulse"]
    direction = 1 if int(phase) % 2 == 0 else -1
    travel = (phase % 1) if direction > 0 else 1 - phase % 1
    for j in range(16):
        x = (j + 0.5) * n / 16
        swell = 0.22 + 0.55 * max(0, 1 - abs(j / 15 - travel) / 0.24)
        color = (RED, GREEN, GOLD, GREEN)[j % 4]
        out += bar(np, idx, x - 0.65, 1.5)[:, None] * np.array(color) * swell
    # Moving ribbons cross the full strip instead of assigning regions to instruments.
    front = travel * (n + 4) - 2
    out += point(np, idx, front, 1.3)[:, None] * np.array((220, 175, 70)) * sdk.state["ribbons"]
    for lag, strength in ((0.12, 0.4), (0.24, 0.15)):
        tail = front - direction * lag * n / cue["pulse"]
        out += point(np, idx, tail, 0.95)[:, None] * np.array(GOLD) * strength * sdk.state["ribbons"]
    return out


def star_shape(np, idx, center, t, strength):
    core = point(np, idx, center, 1.35)
    rays = np.zeros(len(idx))
    for distance, weight in ((3, 0.5), (7, 0.25), (12, 0.1)):
        breathing = 0.55 + 0.45 * np.sin(t * 0.65 + distance * 0.4) ** 2
        rays += (point(np, idx, center - distance, 0.9) + point(np, idx, center + distance, 0.9)) * weight * breathing
    return (core + rays)[:, None] * np.array((220, 180, 80)) * strength


def starpath(np, idx, t, lt, n, sdk, cue):
    out = night(np, idx, t, n)
    progress = sdk.clamp((lt - 1.5) / 12)
    x = (0.06 + 0.88 * sdk.ease_in_out(progress)) * (n - 1)
    for lag, strength in ((0, 0.85), (0.16, 0.35), (0.32, 0.12)):
        p = sdk.clamp((lt - 1.5 - lag) / 12)
        tail = (0.06 + 0.88 * sdk.ease_in_out(p)) * (n - 1)
        out += point(np, idx, tail, 1.0)[:, None] * np.array(GOLD) * strength
    out += star_shape(np, idx, x, t, 0.55 * sdk.state["star"])
    return out


def lanterns(np, idx, t, lt, n, sdk, cue):
    out = night(np, idx, t, n) * 0.6
    # One-second accents are 3:2 against the music's dotted 1.5-second pulse.
    for j in range(3):
        x = (((lt / 18 + j / 3) % 1) * (n + 10)) - 5
        breath = 0.74 + 0.16 * sdk.math.sin(2 * sdk.math.pi * (t - cue["phase"]) / cue["pulse"] + j * 2.1)
        out += bar(np, idx, x - 2, 4.2)[:, None] * np.array((125, 35, 6)) * breath
        out += bar(np, idx, x - 0.8, 1.7)[:, None] * np.array((220, 165, 65)) * breath
        out += point(np, idx, x + 2.5, 0.8)[:, None] * np.array(GOLD) * 0.55
        out *= (1 - bar(np, idx, x - 1.1, 0.4) * 0.5)[:, None]
    boughs = np.maximum(0, np.sin(idx * 0.22 + 0.08 * lt) * 1.6 - 0.7) ** 2
    out += boughs[:, None] * np.array((1, 15, 4))
    return out


def stargarden(np, idx, t, lt, n, sdk, cue):
    out = night(np, idx, t, n)
    branches = np.maximum(0, np.sin(idx * 0.25 - lt * 0.07) * 1.6 - 0.65) ** 2
    out += branches[:, None] * np.array((2, 38, 10))
    for j in range(5):
        x = ((j * 0.219 + 0.11 + lt * 0.004) % 1) * (n - 1)
        # Slow golden after-images answer rather than duplicate the bow attacks.
        age = (t - cue["phase"] - j * 0.75) % cue["pulse"]
        light = sdk.math.exp(-age * 0.7) * 0.7 + 0.12
        out += point(np, idx, x, 1.0)[:, None] * np.array(GOLD) * light
    for j in range(4):
        x = (1 - (t * 0.036 + j * 0.263) % 1) * (n - 1)
        out += point(np, idx, x, 0.9)[:, None] * np.array(IVORY) * 0.48 * sdk.state["snow"]
    return out


def homecoming(np, idx, t, lt, n, sdk, cue):
    out = candles(np, idx, t, lt + 12, n, sdk, cue) * 0.32
    # Two paths arrive together a dotted beat AFTER the last chord starts.
    center = (n - 1) / 2
    progress = sdk.ease_in_out(sdk.clamp((t - 151.5) / 10))
    if t < 161.5:
        distance = center * (1 - progress)
        paths = np.maximum(point(np, idx, center - distance, 1.1), point(np, idx, center + distance, 1.1))
        out += paths[:, None] * np.array(GOLD) * 0.8
    else:
        light = 0.78 + 0.1 * sdk.math.sin(t * 0.7)
        out += star_shape(np, idx, center, t, light * sdk.state["star"])
    return out


def render(t, dt, n, sdk, params):
    np = sdk.np
    t = t % MUSICAL_CONTEXT["duration"]
    idx = np.arange(n, dtype=float)
    sdk.state["snow"], sdk.state["ribbons"], sdk.state["star"] = params["snow"], params["ribbons"], params["star"]
    acts = {"candles": candles, "snow": snow, "garland": garland,
            "starpath": starpath, "lanterns": lanterns, "stargarden": stargarden, "homecoming": homecoming}
    out, total = np.zeros((n, 3)), 0.0
    for cue in LIGHT_SCORE:
        if cue["start"] <= t < cue["end"]:
            age, remaining = t - cue["start"], cue["end"] - t
            weight = sdk.ease_in_out(min(1, age / 2.5, remaining / 2.5))
            out += acts[cue["scene"]](np, idx, t, age, n, sdk, cue) * weight
            total += weight
    # Shared rest at the loop seam, without forcing the motifs onto note attacks.
    fade = min(1, t / 1.5, (MUSICAL_CONTEXT["duration"] - t) / 4)
    return np.clip(out / max(1, total) * max(0, fade) * params["glow"], 0, 255).astype(np.uint8)

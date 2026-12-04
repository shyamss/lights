META = {
    "name": "clair_de_lune_for_fireflies",
    "description": "A wandering moon and silver water reflections shelter little gold-green fireflies; pairs answer across the grove, gather under a luminous canopy, then float home along the moonpath with Debussy's piano",
    "audio": False,
}
PARAMS = {"glow": 1.0, "beat_anchor": 1.0, "moon": 1.0, "flies": 1.0}
MUSICAL_CONTEXT = {
    "bpm": 48, "meter": "9/8", "beat_unit": "dotted quarter", "key": "D-flat major",
    "duration": 273.75, "musical_beats": 215, "final_chord_beat": 213,
    "visual_resolution_beat": 213, "cue_units": "dotted-quarter beats",
    "composer": "Claude Debussy", "score_source": "Mutopia-2010/12/21-1778",
    "beat_anchors": {"pulse_beats": 1.0, "bar_beats": 3, "maximum_attack_gap_beats": 2.0},
}
# First piano attack in each occupied pulse, without any pitch-to-light mapping.
ATTACK_BEATS = [0.333333333, 2.0, 3.0, 4.0, 6.0, 7.0, 8.5, 9.0, 10.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.5, 39.0, 40.0, 42.0, 43.333333333, 44.0, 45.0, 46.0, 47.0, 48.0, 49.333333333, 50.0, 51.0, 52.0, 53.0, 54.0, 55.0, 56.0, 57.0, 58.0, 59.0, 60.0, 61.0, 62.0, 63.0, 64.0, 65.0, 66.0, 67.0, 68.0, 69.0, 70.0, 71.0, 72.0, 74.0, 75.0, 77.0, 78.0, 79.0, 80.0, 81.0, 82.0, 83.0, 84.0, 85.0, 86.0, 87.0, 88.0, 89.0, 90.0, 91.0, 92.0, 93.0, 94.0, 95.0, 96.0, 97.0, 98.0, 99.0, 100.0, 101.0, 102.0, 103.0, 104.0, 105.0, 106.0, 107.0, 108.0, 109.0, 110.0, 111.0, 112.0, 113.0, 114.0, 115.0, 116.0, 117.0, 118.0, 119.0, 120.0, 121.0, 122.0, 123.0, 124.0, 125.0, 126.0, 127.0, 128.0, 129.0, 130.0, 131.0, 132.0, 133.0, 134.0, 135.0, 136.0, 137.0, 138.0, 139.0, 140.0, 141.0, 142.0, 143.0, 144.0, 145.166666667, 146.166666667, 147.0, 148.0, 149.0, 150.0, 151.0, 152.0, 153.0, 154.0, 155.0, 156.0, 157.0, 158.0, 159.0, 160.0, 161.0, 162.0, 163.0, 164.0, 165.0, 166.0, 167.0, 168.0, 169.0, 170.0, 171.0, 172.0, 173.0, 174.0, 175.0, 176.0, 177.0, 178.0, 180.0, 181.0, 182.0, 183.0, 184.0, 185.0, 186.0, 187.0, 188.0, 189.0, 190.0, 191.0, 192.0, 193.0, 194.0, 195.0, 196.0, 197.0, 198.0, 199.0, 200.0, 201.0, 202.0, 203.0, 204.0, 205.0, 206.0, 207.0, 208.0, 209.0, 210.0, 211.0, 212.0, 213.0]
LIGHT_SCORE = [
    {"scene": "moonrise", "start": 0, "end": 30, "relation": "The opening piano reveals a moon above a dark bank"},
    {"scene": "courtship", "start": 24, "end": 81, "relation": "Firefly pairs answer across the grove, returning to the piano's pulse"},
    {"scene": "stream", "start": 75, "end": 129, "relation": "Traveling ripples carry the flowing middle passage past independent firefly flights"},
    {"scene": "canopy", "start": 123, "end": 156, "relation": "A broad canopy opens around a circling constellation"},
    {"scene": "homeward", "start": 150, "end": 198, "relation": "The opening theme returns as the scattered lights glide back"},
    {"scene": "moonpath", "start": 192, "end": 219, "relation": "Fireflies converge into a quiet moonpath with the final chord at pulse 213"},
]


def spot(np, idx, x, width):
    return np.exp(-((idx - x) / max(.7, width)) ** 2)


def attack_pulse(beat, sdk):
    # Binary search keeps the full score's attack timing cheap to sample at 60 fps.
    lo, hi = 0, len(ATTACK_BEATS)
    while lo < hi:
        mid = (lo + hi) // 2
        if ATTACK_BEATS[mid] <= beat:
            lo = mid + 1
        else:
            hi = mid
    if lo == 0:
        return 0
    age = beat - ATTACK_BEATS[lo - 1]
    return sdk.math.exp(-age * 13) * max(0, 1 - age / .14)


def scene(np, idx, beat, n, sdk, kind, params):
    scale = n / 100
    out = np.tile(np.array((.3, .8, 2.4)), (n, 1))
    moon = (.52 + .27 * sdk.math.sin(beat * .018 - .7)) * (n - 1)
    if kind == "moonpath":
        settle = sdk.ease_in_out(sdk.clamp((beat - 192) / 21))
        moon = moon * (1 - settle) + n * .5 * settle
    halo = spot(np, idx, moon, n * .085) * .10 + spot(np, idx, moon, 1.7 * scale) * .55
    out += halo[:, None] * np.array((145, 170, 185)) * params["moon"]
    water = np.maximum(0, np.sin(idx * .31 - beat * .11)) ** 6
    water *= spot(np, idx, moon, n * .19)
    out += water[:, None] * np.array((6, 18, 27))
    count = 4 if kind == "moonrise" else (10 if kind == "canopy" else 7)
    accent = attack_pulse(beat, sdk) * params["beat_anchor"]
    # A soft dotted-quarter breath continues under sustained piano notes.
    breath = (.5 + .5 * sdk.math.cos(beat * 2 * sdk.math.pi)) ** 4
    if beat >= 215:
        breath = 0
    for j in range(count):
        base = .08 + .84 * ((j * .381966) % 1)
        drift = .045 * sdk.math.sin(beat * (.044 + j * .002) + j * 2.4)
        x = (base + drift) * (n - 1)
        if kind == "courtship":
            pair = j // 2
            x = ( .18 + pair * .21 + (-1 if j % 2 else 1) * (.035 + .04 * sdk.math.sin(beat * .13 + pair))) * (n - 1)
        elif kind == "stream":
            x = ((base + beat * .0028) % 1) * (n - 1)
        elif kind == "canopy":
            x = (.5 + (base - .5) * (.75 + .2 * sdk.math.sin(beat * .055))) * (n - 1)
        elif kind in ("homeward", "moonpath"):
            gather = sdk.ease_in_out(sdk.clamp((beat - 150) / 63))
            x = x * (1 - gather * .8) + (moon + (j - 3) * 2.4 * scale) * gather * .8
        glow = (.5 + .5 * sdk.math.sin(beat * (.85 + .07 * j) + j * 2.1)) ** 4
        color = np.array((150, 165, 22)) if j % 3 else np.array((175, 125, 18))
        out += spot(np, idx, x, .65 * scale)[:, None] * color * (.08 + .48 * glow) * params["flies"]
        out += spot(np, idx, x - scale, 1.4 * scale)[:, None] * color * glow * .035
        if j % 3 == int(beat) % 3:
            out += spot(np, idx, x, max(.85, scale))[:, None] * np.array((70, 90, 16)) * accent * params["flies"]
    # The reflection marks the underlying pulse without flashing the whole scene.
    out += spot(np, idx, moon + 3 * scale, 1.4 * scale)[:, None] * np.array((15, 29, 34)) * breath * params["beat_anchor"]
    if kind == "stream":
        for j in range(3):
            x = ((beat * .009 + j / 3) % 1) * (n - 1)
            out += spot(np, idx, x, 2 * scale)[:, None] * np.array((8, 24, 39))
    if kind == "moonpath" and beat >= 213:
        out += spot(np, idx, moon, n * .075)[:, None] * np.array((9, 17, 16))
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
    fade = min(1, t / 1.5, (MUSICAL_CONTEXT["duration"] - t) / 5)
    return np.clip(out / max(1, total) * fade * params["glow"], 0, 255).astype(np.uint8)

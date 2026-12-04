import numpy as np

META = {"name": "carol_bells_cathedral", "audio": False,
        "description": "Carol of the Bells: deep emerald glass, malachite arches, antique gold and candlelit bronze"}
PARAMS = {"glow": 1.0}
MUSICAL_CONTEXT = {"bpm": 132, "meter": "3/4", "key": "D minor", "bars": 112,
                   "duration": 158.72727083333334, "final_chord_beat": 333,
                   "cue_units": "quarter-note beats", "reactivity": "authored score; room microphone optional"}
LIGHT_SCORE = [
    {"start": 0, "end": 24, "scene": "lantern", "relation": "four-note celesta turns a separated gold traveler through emerald arches"},
    {"start": 24, "end": 72, "scene": "mechanism", "relation": "inner ostinato rotates nested wheels; bass opens alternating gates"},
    {"start": 72, "end": 120, "scene": "city", "relation": "soaring violin opens emerald ribbons over bronze; every melodic figure advances their heads"},
    {"start": 120, "end": 168, "scene": "suspension", "relation": "low celesta islands become malachite pendulums in dark bronze space; harp glints answer late"},
    {"start": 168, "end": 216, "scene": "stairs", "relation": "returning ostinato builds staggered gold vaults, horn answers widen them"},
    {"start": 216, "end": 288, "scene": "cathedral", "relation": "brass and deep bell phrases open full-stage coronas with clear traveling dark apertures"},
    {"start": 288, "end": 349.2, "scene": "farewell", "relation": "departing phrases shed their tails; tonic chord gathers candlelit stars then clears"},
]
# Greens are intentionally green-led, with little blue. Warm shades contain
# enough green to read gold on WS2811; bronze supplies depth without pink.
# Passage changes stay in this green / antique gold / candlelight vocabulary.
PALETTES = [
    (0, (5, 132, 27), (219, 151, 25), (103, 72, 12)),
    (24, (5, 166, 37), (238, 166, 29), (126, 85, 14)),
    (72, (14, 157, 32), (226, 158, 32), (104, 121, 17)),
    (120, (24, 107, 23), (178, 130, 40), (116, 79, 14)),
    (168, (9, 151, 32), (232, 158, 24), (142, 96, 17)),
    (216, (5, 178, 41), (248, 177, 37), (160, 111, 20)),
    (288, (10, 123, 26), (203, 145, 36), (102, 76, 16)),
    (333, (14, 107, 24), (202, 151, 60), (114, 84, 19)),
]


def smooth(v):
    v = np.clip(v, 0, 1)
    return v * v * (3 - 2 * v)


def palette(b):
    result = np.array(PALETTES[0][1:], float)
    for stop in PALETTES[1:]:
        k = smooth((b - stop[0]) / 9)
        result = result * (1 - k) + np.array(stop[1:]) * k
    return result


def put(out, shape, color, strength=1):
    # Select the brighter layer's complete color. Per-channel maximum can combine
    # different hues into an unintended third color at crossings.
    layer = np.clip(shape, 0, 1)[:, None] * np.array(color) * strength
    choose = np.max(layer, axis=1) > np.max(out, axis=1)
    out[choose] = layer[choose]


def point(x, at, width):
    return np.maximum(0, 1 - np.abs(x - at) / width)


def ribbon(x, at, width, tail, direction=1):
    d = (at - x) * direction
    return np.maximum(point(x, at, width), np.where((d > 0) & (d < tail), .62 * np.clip(1 - d / tail, 0, 1) ** 1.5, 0))


def attack(b):
    p = b % 3
    times = [0, 1, 1.5, 2]
    # Upper development's five-note bars.
    bar = int(b // 3)
    if (24 <= bar < 40 or 72 <= bar < 96) and bar % 8 >= 4:
        times = [0, 1, 1.5, 2, 2.5]
    last = 0
    step = 0
    for i, at in enumerate(times):
        if p >= at:
            last, step = at, i
    age = p - last
    extra = 0
    for start, end in ((24, 40), (72, 96)):
        count = max(0, min(bar, end) - start)
        extra += (count // 8) * 4 + max(0, count % 8 - 4)
    travel = (bar * 4 + extra + step + smooth(age / .22))
    return travel, np.exp(-age / .22), age


def scene(index, b, x, n, colors):
    out = np.zeros((n, 3))
    jewel, gold, wine = colors
    travel, hit, age = attack(b)
    u = b % 3
    down = np.exp(-u / .40)
    bar = int(b // 3)
    # Triangular traversal is continuous across a whole phrase and reaches both ends.
    path = 1 - abs((travel / 15) % 2 - 1)
    width = max(.012, 1.0 / n)
    if index == 0:
        # Sparse illuminated arch fragments; no permanent color regions.
        for j in range(4):
            center = .12 + j * .25
            opening = .025 + .065 * smooth(b / 24)
            edges = point(x, center - opening, width) + point(x, center + opening, width)
            put(out, edges, jewel, .22 + .15 * np.sin(b * .3 + j) ** 2)
        put(out, ribbon(x, path, width, .10), gold, .58 + .34 * hit)
        put(out, point(x, 1 - path, width), wine, .36 * hit)
    elif index == 1:
        for j in range(3):
            center = (j + .5) / 3
            radius = .035 + .105 * (1 + np.sin(b * .13 + j * 2)) / 2
            put(out, point(x, center - radius, width) + point(x, center + radius, width), jewel, .62)
        put(out, ribbon(x, path, width * 1.1, .14), gold, .65 + .3 * hit)
        put(out, ribbon(x, 1-path, width, .07, -1), wine, .5)
        # Bass downbeat briefly opens gates, rather than brightening the full frame.
        radius = .04 + u * .12
        put(out, point(x, .5-radius, width)+point(x, .5+radius, width), gold, down * .6)
    elif index == 2:
        # Long melodic arc; three separated heads move in counterflow.
        for j in range(3):
            pos = (path + j / 3) % 1.06 - .03
            put(out, ribbon(x, pos, width * 1.1, .12), jewel if j % 2 == 0 else gold, .65 + .3 * hit)
        pos = (1-path + .17) % 1
        put(out, ribbon(x, pos, width, .065, -1), wine, .7)
        # Gold windows only at the two-bar harmonic arrival.
        if bar % 2 == 0:
            put(out, point(x, .5 - u*.22, width) + point(x, .5+u*.22, width), wine, down * .65)
    elif index == 3:
        # The arrangement leaves holes in every fourth bar; let the celesta fall away.
        for j in range(3):
            pos = .16 + j*.34 + .12*np.sin(b*.22 + j*1.9)
            put(out, point(x, pos, width * 1.2), jewel, .42 + .20 * np.sin(b*.4+j)**2)
        put(out, ribbon(x, path, width, .055), gold, .55 * hit)
        # Late harp answers are local, slow bronze reflections.
        q = (b - .5) % 12
        put(out, point(x, .5 + .38*np.sin(b*.09), .035), wine, .43*np.exp(-q/1.8))
    elif index == 4:
        growth = smooth((b - 168) / 48)
        for j in range(7):
            offset = (j * .143 + (travel % 7) / 7) % 1
            block = np.clip((np.minimum(x + 1/n, offset+.045+.025*growth) - np.maximum(x, offset))*n, 0, 1)
            put(out, block, jewel if j % 2 else gold, (.35+.45*growth) * (.75 + .25*np.sin(b*.3+j)**2))
        put(out, ribbon(x, path, width, .17), wine, .75)
        if bar % 2 == 0:
            put(out, point(x, .5-u*.18, width)+point(x, .5+u*.18, width), gold, .75*down)
    elif index == 5:
        # Rich broad ribbons, black slits and traveling crowns. Color stays saturated.
        field = np.maximum(0, np.sin(x * 18.85 - b*.8)) ** 1.4
        put(out, field, jewel, .70)
        inverse = np.maximum(0, np.sin(x * 18.85 - b*.8 + 3.14159)) ** 3
        put(out, inverse, gold, .72)
        for j in range(3):
            pos = (path + j/3) % 1
            put(out, ribbon(x, pos, width*1.2, .055), wine, .9)
        # True deep bell only on four-bar starts: an expanding candlelight corona.
        q = b % 12
        ring = point(x, .5 - q*.19, width*1.5) + point(x, .5 + q*.19, width*1.5)
        put(out, ring, (202, 151, 60), .82*np.exp(-q/1.5))
        slit = np.minimum(1, np.abs(x - ((b*.044) % 1)) / .045)
        out *= slit[:, None]
    else:
        if b < 333:
            phrase_gate = 1 - smooth((b % 12 - 8.6) / 1.2)
            for j in range(2):
                pos = (path + j*.5) % 1
                put(out, ribbon(x, pos, width, .09), gold if j == 0 else jewel, (.68+.22*hit) * phrase_gate)
            put(out, point(x, .5+.4*np.sin(b*.12), width), wine, .25 * phrase_gate)
        else:
            age = b - 333
            radius = .055 + .055 * min(age, 5)
            for j in range(5):
                pos = .5 + (j-2)*radius
                put(out, point(x, pos, width * (1.5 if j == 2 else 1)),
                    gold if j % 2 == 0 else jewel, np.exp(-age/4.0))
    return out


def render(t, dt, n, sdk, params):
    b = max(0, t * 2.2)
    if t >= MUSICAL_CONTEXT['duration']:
        return np.zeros((n, 3), np.uint8)
    x = np.linspace(0, 1, n)
    colors = palette(b)
    boundaries = [0, 24, 72, 120, 168, 216, 288]
    idx = 0
    for j in range(1, len(boundaries)):
        if b >= boundaries[j]:
            idx = j
    out = scene(idx, b, x, n, colors)
    if idx > 0 and b < boundaries[idx] + 3:
        k = smooth((b - boundaries[idx]) / 3)
        out = scene(idx-1, b, x, n, colors) * (1-k) + out*k
    fade = min(1, t/.9, max(0, (MUSICAL_CONTEXT['duration']-t)/4))
    return np.clip(out * fade * params.get('glow', 1), 0, 255).astype(np.uint8)

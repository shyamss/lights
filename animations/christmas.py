META = {
    "name": "christmas",
    "audio": True,
    "description": "A Christmas show in five acts that crossfade forever: snowfall piling into a drift, "
                   "old-fashioned C9 tree bulbs that switch on and chase, a shining candy cane, Santa's "
                   "sleigh led by a red-nosed reindeer across the night sky, and a golden star finale",
}
PARAMS = {
    "scene": "auto",   # auto | snow | tree | candy | sleigh | finale
    "pace": 1.0,       # story speed
}

FADE = 2.5
SCENES = [("snow", 18.0), ("tree", 18.0), ("candy", 10.0), ("sleigh", 12.0), ("finale", 14.0)]
BULBS = [(255, 20, 0), (0, 200, 20), (255, 110, 0), (0, 40, 255), (255, 0, 90)]
GOLD = (255, 170, 30)


# ----------------------------------------------------------------------------- helpers
def _blobs(np, idx, xs, width, colors, bs):
    """Sum of soft round lights: xs (k,), colors (k,3), bs (k,) brightness -> (n,3)."""
    if len(xs) == 0:
        return np.zeros((len(idx), 3))
    w = np.exp(-((idx[None, :] - np.asarray(xs, float)[:, None]) / width) ** 2) * np.asarray(bs, float)[:, None]
    return w.T @ np.asarray(colors, float)


def _night(np, n, lt, sdk, s, stars=10):
    if "stars" not in s:
        s["stars"] = [(s["rng"].randrange(n), s["rng"].random()) for _ in range(stars)]
    sky = np.tile(np.array((0.0, 1.5, 9.0)), (n, 1))
    for i, k in s["stars"]:
        tw = 0.5 + 0.5 * sdk.math.sin(lt * (0.8 + 1.5 * k) + k * 30)
        sky[i] += np.array((40.0, 40.0, 55.0)) * tw ** 3
    return sky


# ----------------------------------------------------------------------------- act 1
def snow(lt, dt, dur, n, sdk, s, a):
    np, m, rng = sdk.np, sdk.math, s["rng"]
    if "flakes" not in s:
        s["flakes"] = [[rng.uniform(n * 0.2, n), rng.uniform(3, 7), rng.uniform(0, 6.3), rng.uniform(0.4, 1)]
                       for _ in range(12)]
        s["pile"] = 0.0
    rate = 2.8 + (4.0 * a.level if a.active else 0.0)
    if rng.random() < rate * dt:
        s["flakes"].append([n + rng.random() * 2, rng.uniform(3, 7), rng.uniform(0, 6.3), rng.uniform(0.4, 1)])
    keep = []
    for f in s["flakes"]:
        f[0] -= f[1] * dt
        if f[0] <= s["pile"]:
            s["pile"] = min(n * 0.22, s["pile"] + 0.3)   # lands on the drift
        else:
            keep.append(f)
    s["flakes"] = keep
    idx = np.arange(n, dtype=float)
    xs = [f[0] + 1.2 * m.sin(lt * 1.3 + f[2]) for f in keep]
    bs = [f[3] * (0.7 + 0.3 * m.sin(lt * 7 + f[2] * 3)) for f in keep]
    out = _night(np, n, lt, sdk, s, stars=6)
    out += _blobs(np, idx, xs, 0.65, [(190, 215, 255)] * len(xs), bs)
    drift = np.clip(s["pile"] - idx, 0, 1)
    out += drift[:, None] * np.array((110.0, 120.0, 150.0))
    if s["pile"] > 1 and rng.random() < 0.3:              # glints on the drift
        out[rng.randrange(int(s["pile"]))] += 140
    return out


# ----------------------------------------------------------------------------- act 2
def tree(lt, dt, dur, n, sdk, s, a):
    np, m, rng = sdk.np, sdk.math, s["rng"]
    spacing = 5
    pos = list(range(2, n, spacing))
    mid = len(pos) / 2
    if "flare" not in s:
        s["flare"] = [0.0] * len(pos)
    if a.beat and a.active:
        s["flare"][rng.randrange(len(pos))] = 1.0
    # marquee chase in the middle third of the act, eased in and out
    chase = sdk.clamp(min(lt - dur * 0.4, dur * 0.75 - lt) / 1.5)
    xs, cols, bs = [], [], []
    for b, p in enumerate(pos):
        on = sdk.clamp((lt - 0.12 * abs(b - mid)) * 3)  # switch on from the middle outward
        steady = 0.75 + 0.25 * sdk.noise(b * 3.1, lt * 0.8)
        run = 0.15 + 0.85 * sdk.wave(b / 6 - lt * 0.9) ** 3
        s["flare"][b] *= m.exp(-dt * 3)
        v = on * min(1.0, sdk.lerp(steady, run, chase) + s["flare"][b])
        xs.append(p)
        cols.append(BULBS[b % len(BULBS)])
        bs.append(v)
    idx = np.arange(n, dtype=float)
    out = _blobs(np, idx, xs, 0.9, cols, bs)
    # warm white mini-light garland between the bulbs
    warm = np.array(sdk.kelvin(2400), float)
    for i in range(n):
        if i % spacing in (0, 4) and i % 2 == 0:
            tw = 0.5 + 0.5 * sdk.noise(i * 0.7, lt * 2.0)
            out[i] += warm * 0.18 * tw * sdk.clamp(lt - 1.5)
    return out


# ----------------------------------------------------------------------------- act 3
def candy(lt, dt, dur, n, sdk, s, a):
    np = sdk.np
    idx = np.arange(n, dtype=float)
    f = (idx * 0.1 + lt * 0.6) % 1.0
    v = 0.5 + 0.5 * np.sin(2 * np.pi * f)
    white = np.clip((v - 0.5) * 5 + 0.5, 0, 1)
    out = (1 - white)[:, None] * np.array((255.0, 0.0, 0.0)) + white[:, None] * np.array((190.0, 190.0, 190.0))
    pos = (lt * 28.0) % (n + 40) - 20                       # glossy shine sweeping along
    out += np.exp(-((idx - pos) / 3.0) ** 2)[:, None] * np.array((150.0, 150.0, 150.0))
    if a.onset and a.active:
        out *= 1.15
    return out


# ----------------------------------------------------------------------------- act 4
def sleigh(lt, dt, dur, n, sdk, s, a):
    np, m, rng = sdk.np, sdk.math, s["rng"]
    if "dust" not in s:
        s["dust"] = np.zeros((n, 3))
    p = -6 + (n + 30) * lt / (dur - 1.0)                  # Rudolph's nose position
    xs, cols, bs = [], [], []
    xs.append(p + 1); cols.append((255, 0, 0)); bs.append(0.75 + 0.25 * m.sin(lt * 9))     # the red nose
    for r in range(4):                                     # reindeer, galloping (bobbing brightness)
        xs.append(p - 1.5 - r * 2.3); cols.append((110, 45, 8))
        bs.append(0.7 + 0.3 * m.sin(lt * 12 + r * 1.7))
    xs.append(p - 10.0); cols.append(GOLD); bs.append(0.35)                # harness
    for k, c in enumerate([(220, 0, 0), (255, 255, 255), (220, 0, 0)]):   # sleigh with Santa
        xs.append(p - 12 - k * 1.1); cols.append(c); bs.append(0.9 if k != 1 else 0.6)
    xs.append(p - 15.5); cols.append(GOLD); bs.append(0.6)               # runner curl
    idx = np.arange(n, dtype=float)
    # stardust shed behind the sleigh, plus jingle sparkles on onsets
    s["dust"] *= m.exp(-dt * 1.4)
    sparks = 3 + (6 if (a.onset and a.active) else 0)
    for _ in range(sparks):
        j = int(p - 16 - rng.random() * 8)
        if 0 <= j < n and rng.random() < 0.6:
            s["dust"][j] = np.maximum(s["dust"][j], (255, 200, 90) if rng.random() < 0.7 else (220, 230, 255))
    out = _night(np, n, lt, sdk, s)
    out += s["dust"] * 0.8
    out += _blobs(np, idx, xs, 0.7, cols, bs)
    return out


# ----------------------------------------------------------------------------- act 5
def finale(lt, dt, dur, n, sdk, s, a):
    np, m, rng = sdk.np, sdk.math, s["rng"]
    idx = np.arange(n, dtype=float)
    c = (n - 1) / 2
    if "buf" not in s:
        s["buf"] = np.zeros((n, 3))
        s["parts"] = []
        s["burst"] = False
    s["buf"] *= m.exp(-dt * 5)
    out = np.zeros((n, 3))
    if lt < 3.0:                                           # two golden comets race to the middle
        x = c * sdk.ease_in(lt / 3.0)
        s["buf"] = np.maximum(s["buf"], _blobs(np, idx, [x, n - 1 - x], 0.8, [GOLD, GOLD], [1, 1]))
    elif not s["burst"]:                                   # ... and burst
        s["burst"] = True
        pal = [(255, 20, 0), (0, 220, 40), GOLD, (255, 255, 255)]
        for _ in range(36):
            s["parts"].append([c, rng.uniform(-38, 38), pal[rng.randrange(4)], rng.uniform(0, 6.3)])
        s["flash"] = 1.0
    age = lt - 3.0
    if s["burst"]:
        for q in s["parts"]:
            q[1] *= m.exp(-dt * 1.6)
            q[0] += q[1] * dt
        life = m.exp(-age * 0.8)
        bs = [life * (0.6 + 0.4 * m.sin(lt * 14 + q[3])) for q in s["parts"]]
        out += _blobs(np, idx, [q[0] for q in s["parts"]], 0.6, [q[2] for q in s["parts"]], bs)
        s["flash"] = s.get("flash", 0) * m.exp(-dt * 6)
        out += _blobs(np, idx, [c], 6.0, [(255, 240, 200)], [s["flash"]])
    if age > 2.5:                                          # candle-warm glow and a shining star
        warm = sdk.clamp((age - 2.5) / 3.0)
        flick = 0.85 + 0.15 * np.array([sdk.noise(i * 0.4, lt * 3) for i in range(n)])
        out += (flick * 0.3 * warm)[:, None] * np.array(sdk.kelvin(2300), float)
        glow = warm * (0.75 + 0.25 * sdk.wave(lt * 0.5))
        out += _blobs(np, idx, [c], 2.2, [(255, 190, 60)], [glow])
        if rng.random() < 0.25 * warm:
            j = int(c + rng.uniform(-6, 6))
            s["buf"][j] = np.maximum(s["buf"][j], (255, 230, 160))
    return out + s["buf"]


ACTS = {"snow": snow, "tree": tree, "candy": candy, "sleigh": sleigh, "finale": finale}


# ----------------------------------------------------------------------------- director
def setup(sdk):
    sdk.state.update(acts={}, seed=0)


def _run(name, inst, lt, dt, dur, n, sdk, a):
    """Render one act instance; a new instance (next loop) gets fresh state."""
    st = sdk.state
    s = st["acts"].get(name)
    if s is None or s["inst"] != inst:
        st["seed"] += 1
        s = {"inst": inst, "rng": sdk.rand(st["seed"])}
        st["acts"][name] = s
    return ACTS[name](lt, dt, dur, n, sdk, s, a)


def render(t, dt, n, sdk, params):
    np, a = sdk.np, sdk.audio
    pace = max(0.1, params["pace"])
    t, dt = t * pace, dt * pace
    durs = dict(SCENES)
    if params["scene"] in ACTS:
        name = params["scene"]
        dur = durs[name]
        out = _run(name, int(t // dur), t % dur, dt, dur, n, sdk, a)
        return np.clip(out, 0, 255).astype(np.uint8)

    # acts overlap by FADE seconds; the loop wraps so the finale fades into snowfall
    starts, acc = [], 0.0
    for _, d in SCENES:
        starts.append(acc)
        acc += d - FADE
    loop = acc
    ct = t % loop
    live = []
    for (name, d), s0 in zip(SCENES, starts):
        for shift in (0.0, loop):
            lt = ct + shift - s0
            if 0 <= lt < d and t - lt >= -1e-9:
                live.append((lt, name, d, int((t - lt) // loop)))
    live.sort(reverse=True)                                # oldest act first
    out = _run(live[0][1], live[0][3], live[0][0], dt, live[0][2], n, sdk, a)
    if len(live) > 1:
        lt, name, d, inst = live[1]
        w = sdk.ease_in_out(lt / FADE)
        out = out * (1 - w) + _run(name, inst, lt, dt, d, n, sdk, a) * w
    return np.clip(out, 0, 255).astype(np.uint8)

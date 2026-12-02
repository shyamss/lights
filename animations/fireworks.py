META = {
    "name": "fireworks",
    "audio": True,
    "description": "Fireworks over a dark night sky: dim rockets climb with short spark trails, then burst in a "
                   "bright flash that throws coloured sparks both ways; the sparks slow, flicker and cool to "
                   "orange embers as they fade. Music beats launch the bursts; in silence a show runs by itself",
}
PARAMS = {
    "rate": 1.0,       # how often fireworks go up
    "spread": 1.0,     # how far the sparks fly
    "embers": 1.0,     # how long the sparks linger
    "trail": 0.15,     # spark trail length, seconds
}

# burst colour pairs (main, accent)
COLOURS = [((255, 30, 20), (255, 170, 40)),     # red / gold
           ((255, 170, 30), (255, 230, 140)),   # gold / pale gold
           ((30, 255, 60), (180, 255, 80)),     # green / lime
           ((40, 80, 255), (150, 60, 255)),     # blue / violet
           ((255, 40, 150), (255, 120, 200)),   # pink / rose
           ((40, 200, 255), (200, 240, 255))]   # cyan / ice
EMBER = (255, 110, 10)
MAX_SPARKS = 160


def setup(sdk):
    np = sdk.np
    rng = np.random.default_rng(2026)
    sdk.state.update(
        rng=rng, rockets=[], self_beat=0.6, cooldown=0.0, last_col=-1,
        x=np.zeros(0), v=np.zeros(0), age=np.zeros(0), life=np.ones(0), col=np.zeros((0, 3)),
        flicker=np.zeros(0), trail=np.zeros((sdk.n, 3)), flash=[],
    )


def _launch(st, rng, n):
    if len(st["rockets"]) >= 2:
        return
    target = float(rng.uniform(0.25, 0.75) * (n - 1))
    start = float(rng.choice((0.0, n - 1.0)))                 # rockets rise from either end
    st["rockets"].append({"x": start, "target": target, "dur": float(rng.uniform(0.45, 0.8)), "t": 0.0,
                          "start": start})


def _burst(st, rng, x, spread, embers):
    k =int(rng.integers(0, len(COLOURS)))
    if k == st["last_col"]:
        k = (k + 1) % len(COLOURS)
    st["last_col"] = k
    main, accent = COLOURS[k]
    m = 22
    sign = rng.choice((-1.0, 1.0), m)
    speed = rng.uniform(6, 42, m) * spread
    life = rng.uniform(1.1, 2.2, m) * embers
    cols = [main if rng.random() < 0.7 else accent for _ in range(m)]
    st["new"] = (x, sign * speed, life, cols, rng.uniform(5, 14, m))
    st["flash"].append([x, 1.0])


def render(t, dt, n, sdk, params):
    st, a, np, m = sdk.state, sdk.audio, sdk.np, sdk.math
    rng = st["rng"]
    idx = np.arange(n, dtype=float)
    rate = max(0.1, params["rate"])

    # launches: on the beat with music (not every beat if they come fast), else a built-in show
    st["cooldown"] -= dt
    if a.active and a.level > 0.02:
        go = a.beat and st["cooldown"] <= 0 and rng.random() < 0.75
    else:
        st["self_beat"] += dt * 1.0 * rate * float(rng.uniform(0.5, 1.5))
        go = st["self_beat"] >= 1
        st["self_beat"] %= 1
    if go:
        _launch(st, rng, n)
        st["cooldown"] = 0.35 / rate

    out = np.zeros((n, 3))
    head = np.zeros((n, 3))

    # --- rockets: dim warm sparks easing toward their burst point --------------------------------
    keep = []
    for r in st["rockets"]:
        r["t"] += dt
        u = min(1.0, r["t"] / r["dur"])
        r["x"] = r["start"] + (r["target"] - r["start"]) * (1 - (1 - u) ** 2)   # decelerating climb
        if u >= 1:
            _burst(st, rng, r["x"], params["spread"], max(0.2, params["embers"]))
            x0, v0, l0, c0, f0 = st.pop("new")
            st["x"] = np.concatenate([st["x"], np.full(len(v0), x0)])
            st["v"] = np.concatenate([st["v"], v0])
            st["age"] = np.concatenate([st["age"], np.zeros(len(v0))])
            st["life"] = np.concatenate([st["life"], l0])
            st["col"] = np.concatenate([st["col"], np.array(c0, float)])
            st["flicker"] = np.concatenate([st["flicker"], f0])
            continue
        keep.append(r)
        b = np.clip(1 - np.abs(idx - r["x"]), 0, 1) * (0.55 + 0.15 * rng.random())
        head += b[:, None] * np.array((255.0, 170.0, 80.0))
    st["rockets"] = keep

    # --- sparks: fly out, drag slows them, then they flicker and cool to embers -----------------
    if len(st["x"]) > MAX_SPARKS:
        cut = len(st["x"]) - MAX_SPARKS
        for key in ("x", "v", "age", "life", "col", "flicker"):
            st[key] = st[key][cut:]
    st["age"] = st["age"] + dt
    alive = st["age"] < st["life"]
    for key in ("x", "v", "age", "life", "col", "flicker"):
        st[key] = st[key][alive]
    if len(st["x"]):
        st["v"] = st["v"] * m.exp(-dt * 2.2)
        st["x"] = st["x"] + st["v"] * dt
        u = st["age"] / st["life"]                                       # 0 fresh .. 1 gone
        bright = (1 - u) ** 1.1
        late = np.clip((u - 0.45) / 0.55, 0, 1)                           # flicker + cooling phase
        flick = 1 - late * 0.8 * (np.sin(st["age"] * st["flicker"] * 6.28) > 0.3)
        hot = np.clip(1 - st["age"] / 0.12, 0, 1)[:, None]                # white-hot first instant
        col = st["col"] * (1 - late[:, None]) + np.array(EMBER, float) * late[:, None]
        col = col + (np.array((255.0, 240.0, 200.0)) - col) * hot * 0.7
        val = (bright * flick)[:, None] * col
        # spread each spark over its two nearest pixels for smooth motion
        inside = (st["x"] >= 0) & (st["x"] <= n - 1)
        x, val = st["x"][inside], val[inside]
        i0 = np.floor(x).astype(int)
        f = (x - i0)[:, None]
        i1 = np.minimum(i0 + 1, n - 1)
        np.add.at(head, i0, val * (1 - f))
        np.add.at(head, i1, val * f)

    # --- burst flash: a brief bright bloom at the centre -----------------------------------------
    for fl in st["flash"]:
        w = np.exp(-((idx - fl[0]) / (1.5 + 2.5 * (1 - fl[1]))) ** 2) * fl[1] ** 2
        head += w[:, None] * np.array((255.0, 235.0, 190.0))
        fl[1] *= m.exp(-dt * 9)
    st["flash"] = [fl for fl in st["flash"] if fl[1] > 0.02]

    st["trail"] = np.maximum(st["trail"] * m.exp(-dt / max(0.03, params["trail"])), head * 0.5)
    out = np.maximum(out + st["trail"], head)
    return np.clip(out, 0, 255).astype(np.uint8)

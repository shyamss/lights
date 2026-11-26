META = {
    "name": "psychedelia",
    "audio": True,
    "description": "Neon bricks on black: solid hard-edged blocks of color slide back and forth and knock into each "
                   "other; every beat kicks each brick to a new random speed and direction and makes it flare; "
                   "thin light tracers zip across with short crisp tails; every few bars the bricks switch to a "
                   "new color scheme",
}
PARAMS = {
    "energy": 1.0,      # overall motion speed multiplier
    "bricks": 5,        # number of sliding bricks
    "tracers": 1.0,     # how many tracers launch per beat
    "tail": 0.12,       # tracer tail length, seconds (short = crisp)
    "bars": 4,          # bars between color-scheme changes
}

SCHEMES = [
    [(255, 0, 140), (120, 0, 255), (0, 200, 255), (255, 120, 0)],      # neon rave
    [(255, 40, 0), (255, 170, 0), (255, 0, 90), (200, 0, 255)],        # lava
    [(0, 255, 120), (0, 110, 255), (170, 0, 255), (0, 255, 255)],      # aurora
    [(255, 0, 255), (0, 255, 60), (255, 230, 0), (0, 80, 255)],        # acid
    [(255, 60, 140), (255, 180, 60), (80, 200, 255), (180, 90, 255)],  # candy
    [(255, 0, 0), (0, 40, 255), (255, 0, 200), (0, 200, 255)],         # police disco
]
TRACER = (255, 255, 255)


def setup(sdk):
    sdk.state.update(rng=sdk.rand(11), bricks=[], scheme=0, beats=0, self_beat=0.0,
                     tracers=[], tail=sdk.np.zeros((sdk.n, 3)))


def _make_bricks(st, n, count, energy):
    rng = st["rng"]
    slot = n / count
    st["bricks"] = [{"x": k * slot + rng.uniform(0, slot * 0.3), "len": rng.randint(5, 11),
                     "v": rng.choice((-1, 1)) * rng.uniform(5, 20) * energy, "want": 0.0,
                     "c": k % 4, "flare": 0.0} for k in range(count)]
    for b in st["bricks"]:
        b["want"] = b["v"]


def _cover(np, idx, lo, hi):
    """Per-pixel coverage of the span [lo, hi): crisp edges that still move smoothly."""
    return np.clip(np.minimum(idx + 1, hi) - np.maximum(idx, lo), 0, 1)


def render(t, dt, n, sdk, params):
    st, a, np, m = sdk.state, sdk.audio, sdk.np, sdk.math
    rng = st["rng"]
    energy = max(0.1, params["energy"])
    count = max(1, min(12, int(params["bricks"])))
    if len(st["bricks"]) != count:
        _make_bricks(st, n, count, energy)
    live = a.active and a.level > 0.02

    # --- pulse: real beats, or a built-in 124 BPM groove in silence -----------------------------
    if live:
        beat = a.beat
    else:
        st["self_beat"] += dt * 124 / 60
        beat = st["self_beat"] >= 1
        st["self_beat"] %= 1

    if beat:
        st["beats"] += 1
        for b in st["bricks"]:
            b["want"] = rng.choice((4, 10, 18, 30, 50)) * energy * rng.choice((-1, 1))
            b["flare"] = 1.0
        for _ in range(int(round(params["tracers"] * rng.choice((1, 1, 2))))):
            d = rng.choice((-1, 1))
            st["tracers"].append([0.0 if d > 0 else n - 1.0, d * rng.uniform(70, 140) * energy])
        if st["beats"] % (4 * max(1, int(params["bars"]))) == 0:
            st["scheme"] = (st["scheme"] + rng.randrange(1, len(SCHEMES))) % len(SCHEMES)
    if live and a.onset and rng.random() < 0.2 and len(st["tracers"]) < 6:
        d = rng.choice((-1, 1))
        st["tracers"].append([rng.uniform(0, n - 1), d * rng.uniform(90, 160) * energy])

    # --- move bricks: ease to new speed, bounce off walls and off each other --------------------
    bricks = st["bricks"]
    for b in bricks:
        b["v"] += (b["want"] - b["v"]) * min(1.0, dt * 8)
        b["x"] += b["v"] * dt
        b["flare"] *= m.exp(-dt * 7)
        if b["x"] < 0:
            b["x"], b["v"], b["want"] = 0.0, abs(b["v"]), abs(b["want"])
        elif b["x"] + b["len"] > n:
            b["x"], b["v"], b["want"] = n - b["len"], -abs(b["v"]), -abs(b["want"])
    bricks.sort(key=lambda b: b["x"])
    for left, right in zip(bricks, bricks[1:]):
        overlap = left["x"] + left["len"] + 1 - right["x"]        # keep at least a 1-pixel black gap
        if overlap > 0:
            left["x"] -= overlap / 2
            right["x"] += overlap / 2
            left["v"], right["v"] = right["v"], left["v"]          # elastic knock
            left["want"], right["want"] = -abs(left["want"]), abs(right["want"])

    idx = np.arange(n, dtype=float)
    scheme = SCHEMES[st["scheme"]]
    out = np.zeros((n, 3))
    for b in bricks:
        cov = _cover(np, idx, b["x"], b["x"] + b["len"])
        col = np.array(scheme[b["c"]], float) * (0.55 + 0.45 * b["flare"])
        out = np.maximum(out, cov[:, None] * col)

    # --- tracers: single bright pixels with short crisp tails, passing over the bricks ----------
    head = np.zeros((n, 3))
    keep = []
    for tr in st["tracers"]:
        tr[0] += tr[1] * dt
        if 0 <= tr[0] <= n - 1:
            keep.append(tr)
            head += _cover(np, idx, tr[0] - 0.5, tr[0] + 0.5)[:, None] * np.array(TRACER, float)
    st["tracers"] = keep
    st["tail"] = np.maximum(st["tail"] * m.exp(-dt / max(0.02, params["tail"])), head * 0.6)
    out = np.maximum(out, st["tail"])
    out = np.maximum(out, head)

    return np.clip(out, 0, 255).astype(np.uint8)

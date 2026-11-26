META = {
    "name": "fireflies",
    "audio": True,
    "description": "Fireflies chase each other through a velvet night sky: runners wander and dart, "
                   "chasers pursue with glowing trails; faint stars twinkle; beats make them flash in sync",
}
PARAMS = {
    "pairs": 3,          # runner/chaser pairs (1..6)
    "speed": 7.0,        # cruising speed, pixels per second
    "trail": 0.45,       # afterglow length, seconds
    "blink": 1.0,        # how much fireflies blink (0 = steady glow)
    "sky": 0.0,          # velvet sky brightness (0 = black)
}

FLY_COLORS = [(170, 255, 30), (255, 210, 40), (120, 255, 80), (220, 255, 60)]
SKY_DEEP = (3, 0, 12)
SKY_VELVET = (18, 3, 42)


def _wrap(d, n):
    return (d + n / 2) % n - n / 2


def _spawn(st, pairs, n):
    rng = st["rng"]
    flies = []
    for p in range(pairs):
        x = rng.random() * n
        heading = 1 if p % 2 == 0 else -1
        color = FLY_COLORS[p % len(FLY_COLORS)]
        flies.append(dict(x=x, v=0.0, runner=True, heading=heading, seed=p * 13.7, dart=0.0,
                          period=rng.uniform(1.6, 2.8), phase=rng.random(), color=color))
        flies.append(dict(x=(x - heading * rng.uniform(6, 14)) % n, v=0.0, runner=False,
                          prey=len(flies) - 1, seed=p * 13.7 + 6.1,
                          period=rng.uniform(1.6, 2.8), phase=rng.random(), color=color))
    st["flies"], st["pairs"] = flies, pairs


def setup(sdk):
    rng = sdk.rand(7)
    sdk.state.update(
        rng=rng, flies=[], pairs=0, flash=0.0,
        glow=sdk.np.zeros((sdk.n, 3)),
        stars=[(rng.randrange(sdk.n), rng.random()) for _ in range(9)],
    )


def render(t, dt, n, sdk, params):
    st, a, np, m = sdk.state, sdk.audio, sdk.np, sdk.math
    pairs = int(sdk.clamp(params["pairs"], 1, 6))
    if pairs != st["pairs"]:
        _spawn(st, pairs, n)
    flies = st["flies"]
    speed = max(0.5, params["speed"])
    ease = min(1.0, dt * 2.5)

    # --- movement: runners wander (and sometimes turn around), chasers pursue ---------------
    for f in flies:
        if f["runner"]:
            turn = 1 if sdk.noise(f["seed"] + 40, t * 0.04) > 0.42 else -1
            want = f["heading"] * turn * speed * (0.4 + 1.2 * sdk.noise(f["seed"], t * 0.3))
            want += f["dart"] * speed * 2.5
            f["dart"] *= m.exp(-dt * 2.0)
            f["v"] += (want - f["v"]) * ease
        else:
            prey = flies[f["prey"]]
            d = _wrap(prey["x"] - f["x"], n)
            jitter = (sdk.noise(f["seed"], t * 0.5) - 0.5) * speed
            want = max(-1.5 * speed, min(1.5 * speed, d * 1.1)) + jitter
            f["v"] += (want - f["v"]) * min(1.0, dt * 3.0)
            if abs(d) < 2.0 and abs(prey["dart"]) < 0.2:      # caught up: prey darts away
                prey["dart"] = 1.0 if d > 0 else -1.0
        f["x"] = (f["x"] + f["v"] * dt) % n

    # --- light: blinking bodies + afterglow --------------------------------------------------
    if a.beat and a.active:
        st["flash"] = 1.0
    st["flash"] *= m.exp(-dt * 4.0)
    idx = np.arange(n)
    new = np.zeros((n, 3))
    for f in flies:
        pulse = sdk.wave(t / f["period"] + f["phase"])
        b = 1.0 - params["blink"] * (0.82 - 0.82 * pulse ** 3)
        partner = flies[f["prey"]] if not f["runner"] else None
        if partner is not None:                                # excited glow when close
            b = max(b, 0.9 * sdk.clamp(1 - abs(_wrap(partner["x"] - f["x"], n)) / 8))
        b = max(b, 0.85 * st["flash"])
        dist = np.abs(_wrap(idx - f["x"], n))
        blob = np.exp(-(dist / 0.85) ** 2) * b
        new += blob[:, None] * np.array(f["color"], dtype=float)
    keep = m.exp(-dt / max(0.05, params["trail"]))
    st["glow"] = np.maximum(st["glow"] * keep, np.minimum(new, 255.0))

    # --- velvet sky with faint twinkling stars ---------------------------------------------
    sky = np.zeros((n, 3))
    for i in range(n):
        v = sdk.noise(i * 0.06, t * 0.05)
        sky[i] = sdk.blend(SKY_DEEP, SKY_VELVET, v)
    sky *= params["sky"]
    for i, s in st["stars"]:
        tw = 0.5 + 0.5 * m.sin(t * (0.6 + 1.4 * s) + s * 20.0)
        sky[i] += np.array((22.0, 22.0, 34.0)) * tw * tw * params["sky"]

    return np.clip(sky + st["glow"], 0, 255).astype(np.uint8)

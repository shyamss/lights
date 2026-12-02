META = {
    "name": "dreamtime_by_the_fire",
    "description": "Sleepy honey-gold coals breathe in slow, dark folds while violet-blue dream wisps curl between them and a few tiny embers drift quietly away.",
    "audio": False,
}
PARAMS = {
    "pace": 1.0,       # Speed of the slow breathing and drifting motion.
    "warmth": 1.0,     # Brightness of the honey-gold fire and copper coals.
    "dream": 0.65,     # Brightness of the violet-blue wisps between the coals.
    "embers": 0.7,     # Frequency of gently drifting embers (0 disables launches).
}


def setup(sdk):
    np = sdk.np
    sdk.state.update(
        clock=0.0, rng=np.random.default_rng(127), launch=0.4,
        sparks=[], trail=np.zeros((sdk.n, 3)),
        stops=np.array([0.0, 0.18, 0.4, 0.65, 0.85, 1.0]),
        colors=np.array([(0, 0, 0), (36, 2, 0), (120, 22, 0),
                         (230, 120, 3), (255, 177, 30), (255, 213, 105)], float),
    )


def render(t, dt, n, sdk, params):
    st, np, m = sdk.state, sdk.np, sdk.math
    step = min(0.1, max(0.0, dt)) * max(0.05, min(3.0, params["pace"]))
    st["clock"] += step
    clock = st["clock"]
    idx = np.arange(n, dtype=float)
    x = (idx + 0.5) / n

    # Three slow folds span the whole string, so the scene reaches every
    # branch without assuming which end of the wire is at the tree's top.
    fold = np.sin(x * 6 * m.pi - clock * 0.24
                  + 0.34 * np.sin(x * 11 + clock * 0.17))
    tongues = np.clip(0.30 + 0.72 * fold
                      + 0.10 * np.sin(x * 43 + clock * 0.47), 0, 1) ** 1.65
    breathing = 0.78 + 0.16 * m.sin(clock * 0.39) + 0.06 * m.sin(clock * 0.71)
    grain = 0.5 + 0.5 * np.sin(x * 51 + clock * 0.31)
    heat = np.clip(0.075 + 0.045 * grain + tongues * (0.57 + 0.20 * breathing), 0, 1)
    out = np.stack([np.interp(heat, st["stops"], st["colors"][:, c])
                    for c in range(3)], axis=1) * max(0.0, min(2.0, params["warmth"]))

    # Cool dreams occupy the dark troughs rather than desaturating the fire.
    ribbon = np.clip(0.5 + 0.5 * np.sin(x * 6 * m.pi - clock * 0.24 + 2.8
                                      + 0.45 * np.sin(x * 9 - clock * 0.14)), 0, 1) ** 4
    ribbon *= (1 - tongues) ** 3
    violet = 0.5 + 0.5 * np.sin(x * 8 + clock * 0.13)
    cool = np.stack((22 + 31 * violet, 8 + 14 * (1 - violet), 68 + 30 * (1 - violet)), axis=1)
    out += ribbon[:, None] * cool * max(0.0, min(2.0, params["dream"]))

    rng = st["rng"]
    rate = max(0.0, min(3.0, params["embers"]))
    st["launch"] -= step * rate
    if rate > 0 and st["launch"] <= 0 and len(st["sparks"]) < 4:
        # Launch from a warm crest rather than from the blue gaps.
        source = int(rng.integers(n))
        source = int(np.argmax(tongues)) if tongues[source] < 0.4 else source
        st["sparks"].append({"x": float(source), "age": 0.0,
                             "v": float(rng.choice((-1, 1))) * n * float(rng.uniform(0.025, 0.045)),
                             "life": float(rng.uniform(2.5, 4.0))})
        st["launch"] = float(rng.uniform(1.1, 2.4))
    head = np.zeros((n, 3))
    alive = []
    for spark in st["sparks"]:
        spark["age"] += step
        spark["x"] += spark["v"] * step
        age = spark["age"] / spark["life"]
        if age >= 1 or spark["x"] < -1 or spark["x"] > n:
            continue
        alive.append(spark)
        light = min(1.0, spark["age"] / 0.45) * (1 - age) ** 1.3
        cover = np.clip(np.minimum(idx + 1, spark["x"] + 0.7)
                        - np.maximum(idx, spark["x"] - 0.4), 0, 1)
        head += cover[:, None] * np.array((255, 190, 72)) * light
    st["sparks"] = alive
    st["trail"] = np.maximum(st["trail"] * m.exp(-step / 0.18), head * 0.20)
    return np.clip(out + head + st["trail"], 0, 255).astype(np.uint8)

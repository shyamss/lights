META = {
    "name": "starry_hearth",
    "description": "A glowing hearth billows in copper and honey-gold, with dark folds between the flames and tiny starry embers tossed outward into the night.",
    "audio": False,
}
PARAMS = {
    "pace": 1.0,       # Speed of the billowing flames and rising embers.
    "glow": 1.0,       # Brightness of the warm coal bed and flames.
    "embers": 1.0,     # Ember launch rate (0 disables new embers).
    "billow": 1.0,     # Depth of the slow breathing swells.
}


def setup(sdk):
    np = sdk.np
    sdk.state.update(
        rng=np.random.default_rng(81), clock=0.0, launch=0.2,
        sparks=[], trail=np.zeros((sdk.n, 3)),
        stops=np.array([0.0, 0.18, 0.4, 0.65, 0.85, 1.0]),
        colors=np.array([(0, 0, 0), (42, 3, 0), (160, 28, 0),
                         (255, 130, 3), (255, 185, 32), (255, 225, 130)], float),
    )


def render(t, dt, n, sdk, params):
    np, m, st = sdk.np, sdk.math, sdk.state
    rng = st["rng"]
    step = min(0.1, max(0.0, dt)) * max(0.05, min(4.0, params["pace"]))
    st["clock"] += step
    clock = st["clock"]
    idx = np.arange(n, dtype=float)
    x = (idx + 0.5) / n
    distance = np.abs(x - 0.5)

    # Three broad tongues lean and fold; deep troughs keep the hearth from
    # becoming a uniform orange wash. The outer quarters are open night.
    swell = 0.5 + 0.5 * m.sin(clock * 0.86 + 0.5 * m.sin(clock * 0.31))
    depth = max(0.0, min(2.0, params["billow"]))
    reach = 0.30 + 0.035 * depth * swell
    edge = np.clip((reach - distance) / 0.065, 0, 1)
    fold = (0.66 * np.sin(x * 25 - clock * 1.5 + 0.8 * np.sin(x * 9 + clock * 0.5))
            + 0.34 * np.sin(x * 43 + clock * 2.1))
    tongues = np.clip(0.48 + fold * 0.78, 0, 1) ** 1.6
    coals = (0.11 + 0.07 * (0.5 + 0.5 * np.sin(x * 57 + clock * 0.7)))
    heat = edge * (coals + tongues * (0.61 + 0.17 * depth * swell))
    heat += edge * tongues * 0.045 * np.sin(x * 92 - clock * 6.2)
    heat = np.clip(heat, 0, 1)
    out = np.stack([np.interp(heat, st["stops"], st["colors"][:, c])
                    for c in range(3)], axis=1) * max(0.0, min(2.0, params["glow"]))

    # A few crisp sparks lift from either shoulder of the fire. Each travels
    # into darkness, cools from gold to copper, and gives a final tiny twinkle.
    st["launch"] -= step * max(0.0, min(3.0, params["embers"]))
    if st["launch"] <= 0 and len(st["sparks"]) < 7:
        direction = -1 if rng.random() < 0.5 else 1
        st["sparks"].append({
            "x": n * (0.5 + direction * float(rng.uniform(0.14, 0.23))),
            "v": direction * n * float(rng.uniform(0.09, 0.16)),
            "age": 0.0, "life": float(rng.uniform(1.5, 2.7)),
            "phase": float(rng.uniform(0, 6.28)),
        })
        st["launch"] = float(rng.uniform(0.35, 0.8))
    head = np.zeros((n, 3))
    alive = []
    for spark in st["sparks"]:
        spark["age"] += step
        spark["x"] += spark["v"] * step
        spark["v"] *= m.exp(-step * 0.24)
        age = spark["age"] / spark["life"]
        if age >= 1 or spark["x"] < -1 or spark["x"] > n:
            continue
        alive.append(spark)
        twinkle = 0.65 + 0.35 * m.sin(spark["age"] * 15 + spark["phase"]) ** 4
        light = (1 - age) ** 0.65 * twinkle
        cover = np.clip(np.minimum(idx + 1, spark["x"] + 0.8)
                        - np.maximum(idx, spark["x"] - 0.4), 0, 1)
        color = np.array((255, 235 - 90 * age, 190 * (1 - age) ** 2))
        head += cover[:, None] * color * light
    st["sparks"] = alive
    st["trail"] = np.maximum(st["trail"] * m.exp(-step / 0.10), head * 0.25)
    return np.clip(out + head + st["trail"], 0, 255).astype(np.uint8)

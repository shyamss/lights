META = {
    "name": "beat_runner",
    "audio": True,
    "description": "One light runner on pure black: every beat it picks a new random speed and direction, "
                   "bouncing off the ends with a short tail, while its color drifts slowly around the rainbow",
}
PARAMS = {
    "energy": 1.0,        # speed multiplier
    "size": 3,            # runner length in pixels
    "tail": 0.25,         # tail length, seconds
    "color_speed": 0.03,  # rainbow turns per second (0.03 = one full cycle every ~33 s)
}

SPEEDS = (8, 15, 25, 40, 60, 90)   # pixels per second


def setup(sdk):
    sdk.state.update(rng=sdk.rand(3), x=sdk.n / 2, v=25.0, want=25.0, self_beat=0.0,
                     tail=sdk.np.zeros((sdk.n, 3)))


def render(t, dt, n, sdk, params):
    st, a, np, m = sdk.state, sdk.audio, sdk.np, sdk.math
    rng = st["rng"]

    # beat: real music, or a built-in 120 BPM pulse in silence
    if a.active and a.level > 0.02:
        beat = a.beat
    else:
        st["self_beat"] += dt * 2.0
        beat = st["self_beat"] >= 1
        st["self_beat"] %= 1
    if beat:
        direction = -1 if rng.random() < 0.6 else 1                # usually reverse
        st["want"] = direction * (1 if st["v"] >= 0 else -1) * rng.choice(SPEEDS) * params["energy"]

    # quick ease into the new velocity (snappy but not a teleport), bounce off the ends
    st["v"] += (st["want"] - st["v"]) * min(1.0, dt * 12)
    size = max(1.0, float(params["size"]))
    st["x"] += st["v"] * dt
    if st["x"] < 0:
        st["x"], st["v"], st["want"] = 0.0, abs(st["v"]), abs(st["want"])
    elif st["x"] > n - size:
        st["x"], st["v"], st["want"] = n - size, -abs(st["v"]), -abs(st["want"])

    # crisp runner: exact pixel coverage so it moves smoothly without blur
    idx = np.arange(n, dtype=float)
    cover = np.clip(np.minimum(idx + 1, st["x"] + size) - np.maximum(idx, st["x"]), 0, 1)
    color = np.array(sdk.hsv(t * params["color_speed"]), dtype=float)
    head = cover[:, None] * color
    st["tail"] = np.maximum(st["tail"] * m.exp(-dt / max(0.02, params["tail"])), head * 0.5)
    return np.clip(np.maximum(st["tail"], head), 0, 255).astype(np.uint8)

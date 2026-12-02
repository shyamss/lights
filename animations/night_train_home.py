META = {"name": "night_train_home", "audio": False,
        "description": "Three honey-lit carriage windows glide through midnight-blue hills, disappear into a tunnel of branches, and emerge farther down the line."}
PARAMS = {
    "pace": 1.0,       # Train speed, one circuit in 52 seconds at 1.
    "lantern": 1.0,    # Warmth of the carriage lights against the hills.
}


def setup(sdk):
    np = sdk.np
    sdk.state.update(x=(np.arange(sdk.n) + 0.5) / sdk.n, journey=0.2)


def render(t, dt, n, sdk, params):
    np, st = sdk.np, sdk.state
    x = st["x"]
    st["journey"] = (st["journey"] + dt * sdk.clamp(params["pace"], 0.1, 3) / 52) % 1
    hills = (0.5 + 0.5 * np.cos(x * 17 + 0.45 * np.sin(x * 9 + t * 0.045))) ** 2
    night = np.array((2, 3, 9)) + hills[:, None] * np.array((12, 21, 38))
    # Trees cast a stationary shadow; each window slips into it in turn.
    tunnel = 1 - np.exp(-((x - 0.63) / 0.078) ** 4)
    for offset, intensity in [(0.0, 1.0), (0.055, 0.77), (0.11, 0.62)]:
        distance = np.abs((x - st["journey"] + offset + 0.5) % 1 - 0.5)
        window = np.clip((0.016 - distance) * n + 0.5, 0, 1)
        halo = np.exp(-(distance / 0.029) ** 2)
        light = (window * 0.72 + halo * 0.28) * intensity * tunnel
        night += light[:, None] * np.array((174, 100, 25)) * sdk.clamp(params["lantern"], 0, 1.5)
    return np.clip(night, 0, 255).astype(np.uint8)

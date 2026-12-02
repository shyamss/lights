META = {"name": "magnesium_sparklers", "audio": False,
        "description": "Pinpricks of magnesium white crackle across the branches, cooling through pale gold into copper."}
PARAMS = {
    "rate": 65.0,    # New sparks per second across the string.
    "decay": 0.07,   # Seconds for a spark to lose most of its glow.
}


def setup(sdk):
    sdk.state.update(rng=sdk.np.random.default_rng(43), heat=sdk.np.zeros(sdk.n))


def render(t, dt, n, sdk, params):
    np, state = sdk.np, sdk.state
    heat, rng = state["heat"], state["rng"]
    decay = sdk.clamp(params["decay"], 0.025, 0.16)
    heat *= sdk.math.exp(-dt / decay)
    count = min(n, rng.poisson(sdk.clamp(params["rate"], 0, 150) * min(dt, 0.1)))
    if count:
        heat[rng.integers(n, size=count)] = rng.uniform(0.9, 1.0, count)
    # Blue and green fade first, leaving a brief copper afterimage.
    return np.stack((245 * heat, 242 * heat ** 1.8, 255 * heat ** 3.1), axis=1).astype(np.uint8)

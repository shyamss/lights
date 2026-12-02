META = {
    "name": "lamplight_one_by_one",
    "description": "From a dark tree, one random bulb lights each second and slowly fades like a warm lamp. Rare blue-white bulbs glow a little longer.",
    "audio": False,
}
PARAMS = {
    "fade_seconds": 60.0,  # Time for a warm bulb to fade. Blue-white lasts 30% longer.
    "glow": 1.0,           # Overall brightness.
}


def setup(sdk):
    np = sdk.np
    rng = np.random.default_rng(53)
    sdk.state.update(
        rng=rng, last_second=0, blue_at=int(rng.integers(30, 61)),
        lit_at=np.full(sdk.n, -np.inf), blue=np.zeros(sdk.n, dtype=bool),
        warm_color=np.array((232, 148, 58)), blue_color=np.array((166, 205, 244)),
    )


def render(t, dt, n, sdk, params):
    np, state = sdk.np, sdk.state
    fade = sdk.clamp(params["fade_seconds"], 5.0, 180.0)
    blue, lit_at = state["blue"], state["lit_at"]
    second = int(t)
    if second > state["last_second"]:
        ages = t - lit_at
        unused = np.flatnonzero(ages >= np.where(blue, fade * 1.3, fade))
        # At very long fade settings, recycle the oldest lamp if all are lit.
        bulb = state["rng"].choice(unused) if unused.size else np.argmax(ages)
        blue[bulb] = second >= state["blue_at"]
        if blue[bulb]:
            state["blue_at"] = second + int(state["rng"].integers(30, 61))
        lit_at[bulb] = t
        state["last_second"] = second

    lifetime = np.where(blue, fade * 1.3, fade)
    light = np.clip(1 - (t - lit_at) / lifetime, 0, 1) ** 1.3
    colors = np.where(blue[:, None], state["blue_color"], state["warm_color"])
    return np.clip(colors * light[:, None] * sdk.clamp(params["glow"], 0, 1.5), 0, 255).astype(np.uint8)

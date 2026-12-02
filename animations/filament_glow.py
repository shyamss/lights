META = {
    "name": "filament_glow",
    "description": "Staggered pulses roll through scattered bulbs, with rose, lilac, mint, and peach tints that warm to honey yellow at the peaks.",
    "audio": False,
}
PARAMS = {
    "seconds": 4.0,  # Time for each group's rise, and again for its fall.
    "glow": 1.0,     # Overall brightness of the filaments.
}


def setup(sdk):
    np = sdk.np
    state = sdk.state
    rng = np.random.default_rng(146)
    group_count = min(4, sdk.n)
    group_size = max(1, min(sdk.n // group_count, round(sdk.n * 0.20)))
    pixels = rng.choice(sdk.n, group_count * group_size, replace=False)
    state["rng"] = rng
    state["groups"] = pixels.reshape(group_count, group_size)
    state["ages"] = np.arange(group_count - 1, -1, -1)
    state["phase"] = 0.0
    state["available"] = np.ones(sdk.n, dtype=bool)
    state["base"] = np.array((5, 2, 0), dtype=float)
    gold = np.array((210, 136, 64), dtype=float)
    pastels = np.array([(255, 130, 175), (171, 163, 252),
                        (145, 242, 186), (255, 190, 123)], dtype=float)
    accents = pastels[rng.integers(len(pastels), size=sdk.n)]
    blend = rng.uniform(0.46, 0.65, size=(sdk.n, 1))
    state["lift"] = gold + (accents - gold) * blend
    state["crest"] = np.array((230, 174, 21), dtype=float)
    state["warmup"] = np.array((1.0, 1.28, 1.65))


def render(t, dt, n, sdk, params):
    np, state = sdk.np, sdk.state
    groups = state["groups"]
    duration = 2 * sdk.clamp(params["seconds"], 2.0, 30.0)
    phase = state["phase"] + min(0.1, max(0.0, dt)) * len(groups) / duration
    if phase >= 1:
        # Replace only the group that has faded out. The others keep moving
        # through their pulses, including the ones still on their way up.
        available = state["available"]
        available[:] = True
        available[groups[1:]] = False
        candidates = np.flatnonzero(available)
        groups[:-1] = groups[1:]
        groups[-1] = state["rng"].choice(candidates, groups.shape[1], replace=False)
        phase -= 1
    state["phase"] = phase

    progress = (state["ages"] + phase) / len(groups)
    pulse = np.sin(np.pi * progress) ** 3
    # Red leads as the filament heats, with more green and blue near the peak.
    frame = np.tile(state["base"], (n, 1))
    lift = pulse[:, None, None] ** state["warmup"]
    # Keep the pastel on the rise and fall, then warm the brightest moments.
    crest_mix = 0.82 * pulse[:, None, None] ** 6
    tint = state["lift"][groups]
    frame[groups] += (tint + (state["crest"] - tint) * crest_mix) * lift
    return np.clip(frame * sdk.clamp(params["glow"], 0, 1.6), 0, 255).astype(np.uint8)

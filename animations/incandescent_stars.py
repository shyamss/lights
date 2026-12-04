"""Quiet, stationary filament stars in dim amber, honey and soft gold."""
META = {
    "name": "incandescent_stars",
    "audio": False,
    "description": "Dim incandescent stars twinkle independently in soft amber, honey and golden tones, each at its own brightness and unhurried pace.",
}
PARAMS = {"glow": 0.40, "pace": 0.8, "density": 0.58}


def setup(sdk):
    np = sdk.np
    stars = []
    for index, branch in enumerate(sdk.branches.values()):
        rng = np.random.default_rng(221 + index * 97)
        count = branch.n
        rank = rng.random(count)
        rank[int(rng.integers(count))] = 0.0
        stars.append({
            "name": branch.name,
            "rank": rank,
            "phase": rng.uniform(0, 2 * np.pi, count),
            "period": rng.uniform(6, 16, count),
            "base": rng.uniform(0.010, 0.050, count),
            "lift": 0.28 * rng.uniform(0.15, 1.0, count) ** 1.7,
            "tone": rng.beta(1.35, 1.35, count),
            "drift": rng.uniform(35, 85, count),
            "offset": rng.uniform(0, 2 * np.pi, count),
        })
    sdk.state["stars"] = stars


def render(t, dt, n, sdk, params):
    np = sdk.np
    out = sdk.canvas()
    clock = t * sdk.clamp(params["pace"], 0.1, 2.0)
    glow = sdk.clamp(params["glow"], 0, 1)
    density = sdk.clamp(params["density"], 0, 1)
    arrival = sdk.ease_in_out(sdk.clamp(t / 3.0))
    amber = np.array((255, 148, 10), float)
    honey = np.array((255, 169, 24), float)
    gold = np.array((255, 185, 40), float)
    for stars in sdk.state["stars"]:
        # Fixed points, independent periods and brightness: no traveling chase
        # or synchronized whole-tree breath. Peaks have rounded filament warmth.
        envelope = (0.5 + 0.5 * np.sin(clock * 2 * np.pi / stars["period"] + stars["phase"])) ** 2
        slow = 0.90 + 0.10 * np.sin(clock * 2 * np.pi / stars["drift"] + stars["offset"])
        level = (stars["base"] + stars["lift"] * envelope * slow) * glow * arrival
        level *= stars["rank"] < density
        heat = np.clip(stars["tone"] + 0.14 * envelope - 0.05, 0, 1)
        warm_mix = np.clip(heat * 2, 0, 1)[:, None]
        gold_mix = np.clip(heat * 2 - 1, 0, 1)[:, None]
        colors = amber + (honey - amber) * warm_mix
        colors += (gold - honey) * gold_mix
        sdk.branch(stars["name"]).paint(out, colors * level[:, None])
    return np.clip(out, 0, 255)

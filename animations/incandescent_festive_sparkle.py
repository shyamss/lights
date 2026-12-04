META = {
    "name": "incandescent_festive_sparkle",
    "description": "Incandescent festive sparkle: independent honey-gold twinkles warm from amber to buttery tips, leave soft filament afterglows, and occasionally gather into a little traveling train of sparks against dark gaps.",
    "audio": False,
}
PARAMS = {"glow": 0.40, "pace": 0.8, "density": 0.58, "sparkle": 1.0}


def setup(sdk):
    np = sdk.np
    branches = []
    for index, branch in enumerate(sdk.branches.values()):
        rng = np.random.default_rng(1203 + index * 97)
        rank = rng.random(branch.n)
        rank[int(rng.integers(branch.n))] = 0
        branches.append({
            "name": branch.name,
            "rank": rank,
            "phase": rng.uniform(0, 2 * np.pi, branch.n),
            "slow": rng.uniform(7, 17, branch.n),
            "period": rng.uniform(2.4, 6.5, branch.n),
            "offset": rng.uniform(0, 12, branch.n),
            "lift": rng.uniform(.35, .85, branch.n),
            "tone": rng.uniform(.1, .65, branch.n),
            "shift": index * .23,
        })
    sdk.state["festive"] = branches


def render(t, dt, n, sdk, params):
    np = sdk.np
    out = sdk.canvas()
    clock = max(0, t) * sdk.clamp(params["pace"], .1, 2)
    glow = sdk.clamp(params["glow"], 0, 1)
    density = sdk.clamp(params["density"], 0, 1)
    sparkle = sdk.clamp(params["sparkle"], 0, 2)
    arrival = sdk.ease_in_out(sdk.clamp(t / 1.8))
    amber = np.array((255, 148, 15), float)
    honey = np.array((255, 177, 40), float)
    butter = np.array((255, 204, 90), float)
    for stars in sdk.state["festive"]:
        branch = sdk.branch(stars["name"])
        idx = np.arange(branch.n, dtype=float)
        slow = (.5 + .5 * np.sin(clock * 2 * np.pi / stars["slow"] + stars["phase"])) ** 3
        age = (clock + stars["offset"]) % stars["period"]
        # Filaments warm into a rounded crest and cool through a longer amber tail.
        twinkle = (1 - np.exp(-age / .12)) ** 2 * np.exp(-age / .62) * 1.95
        level = (.018 + slow * .12 + twinkle * stars["lift"] * sparkle)
        level *= stars["rank"] < density
        heat = np.clip(stars["tone"] + twinkle * .55, 0, 1)
        color = amber + (honey - amber) * np.minimum(1, heat * 2)[:, None]
        color += (butter - honey) * np.maximum(0, heat * 2 - 1)[:, None]
        frame = color * level[:, None]
        # A brief spark train wanders through all bulbs, then leaves a quiet interval.
        cycle = clock / 22 + stars["shift"]
        phase = cycle % 1
        if phase < .30:
            progress = phase / .30
            direction = 1 if int(cycle) % 2 == 0 else -1
            head = progress * (branch.n + 8) - 4
            if direction < 0:
                head = branch.n - 1 - head
            envelope = sdk.math.sin(progress * sdk.math.pi) ** .6
            for back in range(4):
                x = head - direction * back * 2.2
                shape = np.maximum(0, 1 - np.abs(idx - x) / .95)
                frame += shape[:, None] * butter * envelope * .23 * sparkle * (.62 ** back)
        branch.paint(out, frame * glow * arrival)
    return np.clip(out, 0, 255)

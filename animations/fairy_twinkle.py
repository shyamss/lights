META = {
    "name": "fairy_twinkle",
    "description": "Classic fairy lights in warm white and gold: every bulb glows softly, and bulbs swell "
                   "and fade one by one in gentle twinkles, now and then catching a bright white-gold glint",
}
PARAMS = {
    "rate": 0.25,     # twinkles per bulb per second
    "speed": 1.0,     # how fast each twinkle swells and fades
    "base": 0.3,      # resting glow of every bulb, 0..1
    "gold": 0.45,     # share of bulbs that are gold (the rest warm white)
    "glint": 0.35,    # chance a twinkle peaks in a bright glint
}

WARM_WHITE = (255, 175, 85)
GOLD = (255, 125, 15)
GLINT = (255, 225, 170)


def setup(sdk):
    np = sdk.np
    rng = np.random.default_rng(11)
    n = sdk.n
    sdk.state.update(
        rng=rng,
        pick=rng.random(n),                    # fixed per bulb: decides warm white vs gold
        phase=np.full(n, -1.0),                # -1 idle, else 0..1 through a twinkle
        dur=np.ones(n),
        glint=np.zeros(n, dtype=bool),
        sway=rng.uniform(0, 6.283, n),         # tiny per-bulb shimmer so the rest glow is alive
    )


def render(t, dt, n, sdk, params):
    np, st = sdk.np, sdk.state
    rng = st["rng"]
    speed = max(0.1, params["speed"])
    base = min(max(params["base"], 0.0), 1.0)

    # start new twinkles on idle bulbs
    idle = st["phase"] < 0
    start = idle & (rng.random(n) < max(0.0, params["rate"]) * dt)
    st["phase"][start] = 0.0
    st["dur"][start] = rng.uniform(0.8, 1.9, int(start.sum())) / speed
    st["glint"][start] = rng.random(int(start.sum())) < params["glint"]

    # advance active twinkles
    act = st["phase"] >= 0
    st["phase"][act] += dt / st["dur"][act]
    st["phase"][st["phase"] >= 1] = -1.0

    p = st["phase"]
    env = np.where(p >= 0, np.sin(np.pi * np.clip(p, 0, 1)) ** 2, 0.0)   # smooth swell and fade
    rest = base * (0.92 + 0.08 * np.sin(t * 0.9 + st["sway"]))
    level = rest + (1 - rest) * env
    level = level ** 1.8                                                  # perceptual curve

    gold = (st["pick"] < params["gold"])[:, None]
    col = np.where(gold, np.array(GOLD, float), np.array(WARM_WHITE, float))
    out = col * level[:, None]

    g = (st["glint"] * env ** 6)[:, None]                                 # glint only at the peak
    out = out + (np.array(GLINT, float) - out) * g
    return np.clip(out, 0, 255)

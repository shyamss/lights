META = {
    "name": "beat_stars",
    "audio": True,
    "description": "A black sky of faint stars; on every beat a handful of them twinkle bright, flaring and "
                   "shimmering as they fade back down",
}
PARAMS = {
    "stars": 18,        # how many stars in the sky
    "per_beat": 4,      # stars that twinkle on each beat
    "fade": 3.0,        # how fast a twinkle fades (higher = quicker)
    "glow": 0.06,       # resting brightness of the sky's stars (0 = invisible until they twinkle)
}

# star tints: cool blue-white, white, warm white, pale gold
TINTS = [(170, 200, 255), (230, 235, 255), (255, 230, 200), (255, 210, 140)]


def setup(sdk):
    rng = sdk.rand(21)
    sdk.state.update(rng=rng, stars=[], self_beat=0.0)


def _place(st, n, count):
    rng = st["rng"]
    spots = rng.sample(range(n), min(n, count))
    st["stars"] = [{"i": i, "tint": rng.choice(TINTS), "b": 0.0, "ph": rng.random() * 6.28} for i in spots]


def render(t, dt, n, sdk, params):
    st, a, np, m = sdk.state, sdk.audio, sdk.np, sdk.math
    rng = st["rng"]
    if len(st["stars"]) != int(params["stars"]):
        _place(st, n, max(1, int(params["stars"])))

    # beat: real music, or a built-in 120 BPM pulse in silence
    if a.active and a.level > 0.02:
        beat = a.beat
    else:
        st["self_beat"] += dt * 2.0
        beat = st["self_beat"] >= 1
        st["self_beat"] %= 1
    if beat:
        for s in rng.sample(st["stars"], min(len(st["stars"]), int(params["per_beat"]))):
            s["b"] = rng.uniform(0.7, 1.0)

    out = np.zeros((n, 3))
    fade = m.exp(-dt * params["fade"])
    for s in st["stars"]:
        # shimmer while bright: a fast flicker that dies away with the twinkle
        shimmer = 1.0 - 0.35 * s["b"] * (0.5 + 0.5 * m.sin(t * 40 + s["ph"]))
        v = max(params["glow"], s["b"] * shimmer)
        col = np.array(s["tint"], float) * v
        out[s["i"]] += col
        if s["b"] > 0.3:                                   # bright stars bleed a little into neighbours
            for j in (s["i"] - 1, s["i"] + 1):
                if 0 <= j < n:
                    out[j] += col * 0.25 * s["b"]
        s["b"] *= fade
    return np.clip(out, 0, 255).astype(np.uint8)

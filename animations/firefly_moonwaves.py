META = {
    "name": "firefly_moonwaves",
    "audio": True,
    "description": "Ecstatic fireflies over calm moonlit water: slow silver-blue waves roll gently along the "
                   "strip while a swarm of warm yellow-green fireflies darts about in giddy bursts, flashing "
                   "bright with short glowing trails, each flash shimmering faintly on the water below; "
                   "music beats set off flurries of flashes while the waves stay serene",
}
PARAMS = {
    "fireflies": 7,     # how many fireflies
    "frenzy": 1.0,      # how wild their darting and flashing is
    "waves": 1.0,       # moonlit water brightness
    "trail": 0.3,       # firefly trail length, seconds
}

FLY = (190, 255, 40)          # warm yellow-green
FLY_HOT = (255, 255, 170)     # the brightest instant of a flash
WATER_LO, WATER_HI = (1, 2, 10), (28, 50, 105)   # deep night blue -> moonlit silver-blue


def setup(sdk):
    np = sdk.np
    rng = np.random.default_rng(55)
    sdk.state.update(rng=rng, flies=[], trail=np.zeros((sdk.n, 3)), shimmer=np.zeros(sdk.n),
                     ph=rng.uniform(0, 6.28, 3), self_beat=0.0)


def _spawn(rng, n):
    return {"x": float(rng.uniform(0, n - 1)), "v": float(rng.normal(0, 15)), "glow": 0.0,
            "next": float(rng.uniform(0.2, 1.5)), "dart": 0.0}


def render(t, dt, n, sdk, params):
    st, a, np, m = sdk.state, sdk.audio, sdk.np, sdk.math
    rng = st["rng"]
    idx = np.arange(n, dtype=float)
    frenzy = max(0.1, params["frenzy"])
    count = max(1, min(20, int(params["fireflies"])))
    while len(st["flies"]) < count:
        st["flies"].append(_spawn(rng, n))
    st["flies"] = st["flies"][:count]

    # beats: real music, or a relaxed built-in pulse so the swarm still gets excited in silence
    if a.active and a.level > 0.02:
        beat = a.beat
    else:
        st["self_beat"] += dt * 1.6
        beat = st["self_beat"] >= 1
        st["self_beat"] %= 1

    # --- calm water: two long, slow swells, gently brightening on their crests -----------------
    st["ph"] += np.array([0.35, -0.22, 0.15]) * dt
    w = (np.sin(idx * 0.09 + st["ph"][0]) * 0.6 + np.sin(idx * 0.05 + st["ph"][1]) * 0.4
         + 0.25 * np.sin(idx * 0.21 + st["ph"][2]))
    wave = np.clip((w + 1.25) / 2.5, 0, 1) ** 2
    lo, hi = np.array(WATER_LO, float), np.array(WATER_HI, float)
    out = (lo + (hi - lo) * wave[:, None]) * params["waves"]

    # --- ecstatic fireflies --------------------------------------------------------------------
    head = np.zeros((n, 3))
    for f in st["flies"]:
        f["next"] -= dt
        if f["next"] <= 0 or (beat and rng.random() < 0.6):
            f["glow"] = 1.0                                   # flash!
            f["dart"] = 0.25                                  # and dart off giddily
            f["v"] = float(rng.choice((-1, 1)) * rng.uniform(14, 32) * frenzy)
            f["next"] = float(rng.uniform(0.4, 1.8) / frenzy)
        # erratic flight: wobble always, fast darts right after a flash, then slow drifting
        f["v"] += float(rng.normal(0, 45 * frenzy)) * dt
        f["v"] *= m.exp(-dt * (1.5 if f["dart"] > 0 else 4.0))
        f["dart"] = max(0.0, f["dart"] - dt)
        f["x"] += f["v"] * dt
        if f["x"] < 0 or f["x"] > n - 1:
            f["x"] = min(n - 1.0, max(0.0, f["x"]))
            f["v"] = -f["v"]
        f["glow"] *= m.exp(-dt * 3.5)
        g = max(0.05, f["glow"])                             # a dim ember between flashes
        body = np.exp(-((idx - f["x"]) / 1.0) ** 2) * g * 1.3
        col = np.array(FLY, float) + (np.array(FLY_HOT, float) - np.array(FLY, float)) * f["glow"] ** 3
        head += body[:, None] * col
        # the flash shimmers on the water around it
        if f["glow"] > 0.3:
            st["shimmer"] = np.maximum(st["shimmer"], np.exp(-((idx - f["x"]) / 3.0) ** 2) * f["glow"])
    st["shimmer"] *= m.exp(-dt * 2.5)

    out += (st["shimmer"] * wave)[:, None] * np.array((35.0, 45.0, 12.0))
    st["trail"] = np.maximum(st["trail"] * m.exp(-dt / max(0.03, params["trail"])), head * 0.45)
    out = np.maximum(out + st["trail"] * 0.6, head)
    return np.clip(out, 0, 255).astype(np.uint8)

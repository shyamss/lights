META = {
    "name": "twilight_veranda",
    "audio": False,
    "description": "Twilight seen from a high veranda: the strip is the sky from the horizon (pixel 0) up to "
                   "the zenith, a warm amber afterglow melting through coral, rose and violet into deep "
                   "indigo; thin wisps of cloud drift slowly, lit pink underneath near the horizon; stars "
                   "wink on one by one in the dark upper sky, and now and then a bird glides across the glow "
                   "as a dark silhouette. The glow slowly sinks and returns in a long loop",
}
PARAMS = {
    "pace": 1.0,      # how fast clouds drift and the dusk deepens
    "glow": 1.0,      # brightness of the afterglow
    "stars": 12,      # how many stars in the dark sky
    "clouds": 1.0,    # how much cloud
    "cycle": 90.0,    # seconds for the glow to sink and come back
}

# sky height (0 = horizon, 1 = zenith) -> colour
SKY = [(0.00, (255, 135, 15)),   # amber
       (0.12, (245, 80, 30)),    # coral
       (0.28, (170, 30, 75)),    # rose
       (0.45, (80, 18, 105)),    # violet
       (0.65, (20, 10, 65)),     # indigo
       (0.85, (4, 4, 26)),
       (1.00, (1, 1, 12))]
CLOUD_LIT = (255, 110, 120)      # undersides catching the sun
STAR = (190, 200, 255)


def setup(sdk):
    np = sdk.np
    rng = np.random.default_rng(31)
    sdk.state.update(
        rng=rng, drift=0.0, dusk=0.0,
        fx=np.array([p for p, _ in SKY]), fc=np.array([c for _, c in SKY], float),
        cph=rng.uniform(0, 6.28, 3),
        star_x=rng.choice(np.arange(int(sdk.n * 0.45), sdk.n), 30, replace=False),
        star_on=rng.uniform(0.0, 1.0, 30),           # how dark the sky must be before each appears
        star_ph=rng.uniform(0, 6.28, 30), star_sp=rng.uniform(0.6, 1.8, 30),
        bird=None, next_bird=float(rng.uniform(6, 12)),
    )


def render(t, dt, n, sdk, params):
    st, np, m = sdk.state, sdk.np, sdk.math
    rng = st["rng"]
    idx = np.arange(n, dtype=float)
    h = idx / (n - 1)
    pace = max(0.05, params["pace"])

    # --- dusk deepens and lifts in a long, eased loop -------------------------------------------
    st["dusk"] += dt * pace / max(10.0, params["cycle"])
    dusk = 0.5 - 0.5 * m.cos(st["dusk"] * 2 * m.pi)         # 0 = fresh afterglow, 1 = late dusk

    # the colour bands slide down toward the horizon as it gets darker
    hs = np.clip(h * (1 + 0.9 * dusk) + 0.05 * dusk, 0, 1)
    sky = np.stack([np.interp(hs, st["fx"], st["fc"][:, c]) for c in range(3)], axis=1)
    sky *= (1 - 0.45 * dusk) * params["glow"]

    # --- clouds: thin wisps, lit pink near the horizon, dark against the upper sky --------------
    st["drift"] += dt * pace
    st["cph"] += np.array([0.09, -0.06, 0.13]) * dt * pace
    w = (np.sin(idx * 0.19 + st["cph"][0]) * 0.55 + np.sin(idx * 0.31 + st["cph"][1]) * 0.3
         + np.sin(idx * 0.53 + st["cph"][2]) * 0.15)
    cloud = np.clip(w * 2.6 - 0.4, 0, 1) ** 1.3 * params["clouds"] * (h < 0.7)
    lit = np.clip(1 - h / 0.45, 0, 1) ** 1.2 * (1 - 0.6 * dusk)    # sunlit only low in the sky
    sky = sky * (1 - cloud[:, None] * (1 - lit[:, None]) * 0.75)   # shadowed wisps up high
    sky = sky + (cloud * lit)[:, None] * np.array(CLOUD_LIT, float) * 0.7 * params["glow"]

    # --- stars wink on as the sky darkens, twinkling softly --------------------------------------
    count = max(0, min(30, int(params["stars"])))
    if count:
        darkness = np.clip((h - 0.5) / 0.4, 0, 1)
        for i in range(count):
            x = int(st["star_x"][i])
            show = np.clip((0.35 + 0.65 * dusk + darkness[x] * 0.5 - st["star_on"][i]) * 4, 0, 1)
            if show <= 0:
                continue
            tw = 0.55 + 0.45 * m.sin(t * st["star_sp"][i] + st["star_ph"][i]) ** 2
            sky[x] = np.maximum(sky[x], np.array(STAR, float) * show * tw * 0.8)

    # --- now and then a bird glides across the glow (a dark gap) --------------------------------
    st["next_bird"] -= dt
    if st["bird"] is None and st["next_bird"] <= 0:
        d = float(rng.choice((-1, 1)))
        st["bird"] = {"x": float(n * 0.45) if d < 0 else -2.0, "v": d * float(rng.uniform(3, 6))}
    if st["bird"] is not None:
        b = st["bird"]
        b["x"] += b["v"] * dt
        flap = 0.5 + 0.5 * m.sin(t * 9)
        shadow = np.clip(1.4 + 0.6 * flap - np.abs(idx - b["x"]), 0, 1)
        sky *= (1 - shadow * 0.9)[:, None]
        if b["x"] < -3 or b["x"] > n * 0.5:
            st["bird"], st["next_bird"] = None, float(rng.uniform(10, 25))

    return np.clip(sky, 0, 255).astype(np.uint8)

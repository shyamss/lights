META = {
    "name": "mead_ocean",
    "audio": True,
    "description": "An ocean of mead: slow, syrupy swells of golden honey rolling over deep amber depths, crests "
                   "catching warm candlelit glints, and tiny bubbles drifting up and winking out; with music the "
                   "swells heave a little higher on the beat",
}
PARAMS = {
    "pace": 1.0,       # how fast the swells roll (honey is slow)
    "glints": 1.0,     # sparkle on the crests
    "bubbles": 1.0,    # rising bubbles
    "depth": 1.0,      # brightness of the dark amber troughs
}

# depth -> colour: dark amber, amber, honey gold, pale gold, warm cream
MEAD = [(0.0, (14, 4, 0)), (0.3, (70, 22, 0)), (0.55, (170, 70, 3)), (0.78, (240, 140, 15)),
        (0.92, (255, 190, 60)), (1.0, (255, 225, 150))]


def setup(sdk):
    np = sdk.np
    rng = np.random.default_rng(12)
    sdk.state.update(
        rng=rng, flow=0.0, heave=0.0,
        k=np.array([0.11, 0.17, 0.26, 0.41]), w=np.array([0.55, -0.38, 0.75, -0.5]),
        amp=np.array([1.0, 0.7, 0.4, 0.25]), ph=rng.uniform(0, 6.28, 4),
        glint_ph=rng.uniform(0, 6.28, sdk.n), glint_sp=rng.uniform(0.8, 2.2, sdk.n),
        bubbles=[],                  # [x, life, max]
        fx=np.array([p for p, _ in MEAD]), fc=np.array([c for _, c in MEAD], dtype=float),
    )


def render(t, dt, n, sdk, params):
    st, a, np, m = sdk.state, sdk.audio, sdk.np, sdk.math
    rng = st["rng"]
    idx = np.arange(n, dtype=float)
    live = a.active and a.level > 0.02

    # music makes the swells heave; eased so it stays syrupy
    if live and a.beat:
        st["heave"] = min(1.0, st["heave"] + 0.35)
    st["heave"] *= m.exp(-dt * 0.9)

    # --- swells: a few slow waves rolling both ways, sharpened into crests ----------------------
    st["ph"] += st["w"] * dt * params["pace"] * (1 + 0.5 * st["heave"])
    s = (np.sin(np.outer(idx, st["k"]) + st["ph"]) * st["amp"]).sum(axis=1) / st["amp"].sum()   # -1..1
    swell = (s + 1) / 2
    crest = swell ** 3                                     # honey piles up into thick, bright crests
    level = 0.06 * params["depth"] + 0.5 * swell + 0.35 * crest + 0.12 * st["heave"] * crest

    # --- glints: warm sparkles only near the crests ------------------------------------------
    tw = np.clip(np.sin(st["glint_ph"] + t * st["glint_sp"]), 0, 1) ** 12
    level = level + tw * crest * 0.35 * params["glints"]

    level = np.clip(level, 0, 1)
    out = np.stack([np.interp(level, st["fx"], st["fc"][:, c]) for c in range(3)], axis=1)

    # --- bubbles: tiny pale specks that fade in, drift a little, and wink out ------------------
    if rng.random() < 1.6 * dt * params["bubbles"] and len(st["bubbles"]) < 10:
        x = float(rng.uniform(0, n - 1))
        st["bubbles"].append([x, 0.0, float(rng.uniform(1.2, 2.8)), float(rng.uniform(-1.5, 1.5))])
    keep = []
    for b in st["bubbles"]:
        b[1] += dt
        if b[1] >= b[2]:
            continue
        keep.append(b)
        b[0] += b[3] * dt
        u = b[1] / b[2]
        v = m.sin(u * m.pi) ** 2                          # fade in, then wink out
        if u > 0.9:                                        # tiny pop at the end
            v += (u - 0.9) * 6
        w = np.exp(-((idx - b[0]) / 0.7) ** 2) * v
        out += w[:, None] * np.array((255.0, 235.0, 180.0)) * 0.55
    st["bubbles"] = keep

    return np.clip(out, 0, 255).astype(np.uint8)

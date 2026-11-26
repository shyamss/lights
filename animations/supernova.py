META = {
    "name": "supernova",
    "audio": True,
    "description": "Deep space: a slowly drifting violet/teal nebula, twinkling stars and a warm galactic core "
                   "that breathes with the bass; every beat detonates a supernova whose white-hot core flashes, "
                   "shockwave races outward cooling from blue-white to magenta to red, and leaves a glowing remnant",
}
PARAMS = {
    "intensity": 1.0,   # supernova brightness
    "size": 1.0,        # how far shockwaves travel
    "nebula": 1.0,      # background nebula/core brightness (0 = black space)
    "every": 2,         # detonate on every Nth beat; the beats in between pulse the galactic core
    "idle_rate": 0.4,   # spontaneous supernovae per second when there is no music
}

# shock/remnant colour as the gas cools: white-hot -> blue-white -> cyan -> magenta -> ember red
COOLING = [(0.0, (255, 255, 255)), (0.15, (170, 210, 255)), (0.35, (60, 170, 255)),
           (0.6, (200, 40, 210)), (0.85, (170, 10, 60)), (1.0, (60, 0, 20))]
NEB_A, NEB_B, NEB_C = (2, 0, 9), (13, 2, 24), (0, 9, 15)
LIFE = 5.5


def _cool(x, sdk):
    x = sdk.clamp(x)
    for (p0, c0), (p1, c1) in zip(COOLING, COOLING[1:]):
        if x <= p1:
            return sdk.blend(c0, c1, (x - p0) / (p1 - p0))
    return COOLING[-1][1]


def setup(sdk):
    rng = sdk.rand(42)
    sdk.state.update(
        rng=rng, novae=[], beats=0, pulse=0.0,
        stars=[(rng.randrange(sdk.n), rng.random(), 0.0) for _ in range(14)],
    )


def _detonate(st, n, strength):
    rng = st["rng"]
    st["novae"].append({"x": rng.uniform(4, n - 5), "age": 0.0, "s": strength,
                        "late": rng.uniform(0.85, 1.15)})          # per-star cooling variety
    st["novae"] = st["novae"][-8:]


def render(t, dt, n, sdk, params):
    st, a, np, m = sdk.state, sdk.audio, sdk.np, sdk.math
    rng = st["rng"]
    live = a.active and a.level > 0.02

    # --- triggers: beats detonate; onsets make stars flare; idle novae in silence --------------
    if live and a.beat:
        st["beats"] += 1
        if st["beats"] % max(1, int(params["every"])) == 0:
            _detonate(st, n, 0.55 + 0.45 * a.bass)
        else:
            st["pulse"] = 1.0
    elif not live and rng.random() < params["idle_rate"] * dt:
        _detonate(st, n, rng.uniform(0.5, 1.0))
    stars = st["stars"]
    if live and a.onset and stars:
        k = rng.randrange(len(stars))
        i, ph, _ = stars[k]
        stars[k] = (i, ph, 1.0)

    idx = np.arange(n, dtype=float)
    c = (n - 1) / 2

    # --- background: drifting nebula, galactic core, stars ---------------------------------
    out = np.zeros((n, 3))
    neb = params["nebula"]
    if neb > 0:
        for i in range(n):
            u = sdk.noise(i * 0.05 + t * 0.03, t * 0.02)
            v = sdk.noise(i * 0.13 - t * 0.05 + 30, 0.5)
            col = sdk.blend(NEB_A, NEB_B, u)
            out[i] = sdk.blend(col, NEB_C, v * 0.6)
        st["pulse"] *= m.exp(-dt * 4)
        core = np.exp(-((idx - c) / (n * 0.13)) ** 2) * (0.7 + 0.5 * (a.bass if live else 0.2) + 1.5 * st["pulse"])
        arms = 0.6 + 0.4 * np.cos(np.abs(idx - c) * 0.35 - t * 0.4)   # spiral arms winding outward
        out += (core * arms)[:, None] * np.array((34.0, 24.0, 12.0))
        out *= neb
    new_stars = []
    for i, ph, flare in stars:
        tw = 0.5 + 0.5 * m.sin(t * (0.7 + 1.6 * ph) + ph * 40)
        out[i] += np.array((50.0, 50.0, 70.0)) * tw ** 3 + np.array((200.0, 220.0, 255.0)) * flare
        new_stars.append((i, ph, flare * m.exp(-dt * 5)))
    st["stars"] = new_stars

    # --- supernovae ------------------------------------------------------------------------
    keep = []
    gain = params["intensity"]
    for nv in st["novae"]:
        nv["age"] += dt
        age, s, x = nv["age"], nv["s"], nv["x"]
        if age > LIFE:
            continue
        keep.append(nv)
        d = np.abs(idx - x)
        cool = age / (2.6 * nv["late"])
        # 1) white-hot core flash
        core = np.exp(-(d / (0.8 + age * 3)) ** 2) * m.exp(-age * 5) * s
        out += core[:, None] * np.array((255.0, 250.0, 240.0)) * gain
        # 2) shockwave: two fronts racing outward, decelerating and cooling
        r = (8 + 22 * s) * params["size"] * (1 - m.exp(-age * 1.8))
        width = 1.0 + age * 1.1
        ring = np.exp(-((d - r) / width) ** 2) * m.exp(-age * 0.75) * s
        out += ring[:, None] * np.array(_cool(cool, sdk), float) * gain
        # 3) remnant: a lumpy glowing cloud inside the shell, fading slowly
        if r > 1:
            inside = np.clip(1 - d / r, 0, 1) ** 1.5
            lumps = 0.6 + 0.4 * np.cos(d * 1.3 + x - t * 0.8)
            rem = inside * lumps * 0.35 * s * m.exp(-age * 0.55) * sdk.clamp(age * 2)
            out += rem[:, None] * np.array(_cool(min(1.0, cool + 0.35), sdk), float) * gain
    st["novae"] = keep

    return np.clip(out, 0, 255).astype(np.uint8)

META = {
    "name": "fireplace",
    "audio": True,
    "description": "A cozy fireplace: a bed of glowing embers with flames licking and flickering along the hearth "
                   "in deep red, orange and gold; the music breathes into the fire, each beat loosely swelling "
                   "the flames in a lazy wave that rolls along the hearth before settling, with an occasional "
                   "crackling spark",
}
PARAMS = {
    "response": 1.0,    # how much the beats swell the flames (0 = plain fire)
    "flicker": 1.0,     # fast flame flicker amount
    "embers": 1.0,      # brightness of the ember bed
    "sparks": 1.0,      # crackle sparks
}

# heat 0..1 -> color: black, deep red, red-orange, orange, gold, pale yellow
FIRE = [(0.0, (0, 0, 0)), (0.2, (60, 2, 0)), (0.4, (170, 20, 0)), (0.6, (255, 70, 0)),
        (0.8, (255, 150, 10)), (1.0, (255, 220, 120))]


def setup(sdk):
    np = sdk.np
    rng = np.random.default_rng(4)
    n = sdk.n
    sdk.state.update(
        rng=rng, self_beat=0.0,
        k=rng.uniform(0.08, 0.35, 5), w=rng.uniform(0.4, 1.6, 5) * rng.choice((-1, 1), 5),
        ph=rng.uniform(0, 6.28, 5),
        flick=np.zeros(n), swell=0.0, swell_target=0.0, wave_x=n / 2, wave_dir=1.0,
        sparks=np.zeros(n),
    )
    fx = np.array([p for p, _ in FIRE])
    fc = np.array([c for _, c in FIRE], dtype=float)
    sdk.state.update(fx=fx, fc=fc)


def render(t, dt, n, sdk, params):
    st, a, np, m = sdk.state, sdk.audio, sdk.np, sdk.math
    rng = st["rng"]
    idx = np.arange(n, dtype=float)

    # beat: real music, or a lazy built-in 90 BPM breath in silence
    if a.active and a.level > 0.02:
        beat, onset = a.beat, a.onset
    else:
        st["self_beat"] += dt * 1.5
        beat, onset = st["self_beat"] >= 1, False
        st["self_beat"] %= 1

    # loose response: beats raise a target, the swell drifts toward it, everything relaxes slowly
    if beat:
        st["swell_target"] = min(1.0, st["swell_target"] + 0.45)
        st["wave_x"] = rng.uniform(0, n)                      # the swell starts somewhere new
        st["wave_dir"] = rng.choice((-1.0, 1.0))
    st["swell_target"] *= m.exp(-dt * 1.4)
    st["swell"] += (st["swell_target"] - st["swell"]) * min(1.0, dt * 3.0)
    swell = st["swell"] * params["response"]
    st["wave_x"] += st["wave_dir"] * 18 * dt                  # the swell rolls along the hearth

    # 1) slow licking flames: interfering waves drifting both ways; they move faster when swollen
    st["ph"] += st["w"] * dt * (1 + 1.2 * swell)
    licks = np.sin(np.outer(idx, st["k"]) + st["ph"]).mean(axis=1)         # -1..1
    # 2) fast flicker: smoothed per-pixel noise
    st["flick"] += (rng.normal(0, 1, n) - st["flick"]) * min(1.0, dt * 14)
    flick = np.convolve(st["flick"], np.array([1, 2, 3, 2, 1]) / 9.0, mode="same")   # flickers come in tongues
    # 3) beat swell: a broad hump of extra heat rolling along
    hump = np.exp(-((idx - st["wave_x"]) / (n * 0.3)) ** 2) * swell

    tongues = np.clip(licks * 1.7 + 0.5, 0, 1) ** 1.5          # distinct flames with dark gaps
    heat = (0.17 * params["embers"] + 0.55 * tongues + 0.16 * params["flicker"] * flick
            + 0.3 * hump * (0.4 + tongues))
    # sparks: crackles pop bright gold and fade
    if (onset and rng.random() < 0.3) or rng.random() < 0.6 * dt:
        st["sparks"][rng.integers(n)] = params["sparks"]
    st["sparks"] *= m.exp(-dt * 8)
    heat = np.clip(np.maximum(heat, st["sparks"]), 0, 1)

    # palette lookup per channel
    out = np.stack([np.interp(heat, st["fx"], st["fc"][:, c]) for c in range(3)], axis=1)
    return np.clip(out, 0, 255).astype(np.uint8)

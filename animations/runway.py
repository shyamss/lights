META = {
    "name": "runway",
    "audio": True,
    "description": "Glitzy fashion-show runway: a soft pink and champagne runway glow that pulses with the beat, "
                   "a warm white spotlight that struts down the runway in step with the music, pauses at the end "
                   "to pose under a burst of camera flashes, then walks back; occasional paparazzi flashes and "
                   "gold glitter twinkle on the beats",
}
PARAMS = {
    "pulse": 1.0,       # how strongly the runway glow pulses on the beat
    "flashes": 1.0,     # camera flash amount
    "glitter": 1.0,     # gold glitter amount
    "walk_beats": 16,   # beats to walk the full runway
}

PINK, BLUSH, GOLD = (255, 15, 110), (255, 80, 150), (255, 160, 70)
SPOT, FLASH = (255, 225, 200), (255, 255, 255)


def setup(sdk):
    n = sdk.n
    sdk.state.update(rng=sdk.rand(9), self_beat=0.0, kick=0.0, beats=0,
                     pos=0.0, target=0.0, dir=1, pose=0, flashes=[], glitter=sdk.np.zeros(n))


def render(t, dt, n, sdk, params):
    st, a, np, m = sdk.state, sdk.audio, sdk.np, sdk.math
    rng = st["rng"]
    idx = np.arange(n, dtype=float)

    # beat: real music, or a built-in 118 BPM strut in silence
    if a.active and a.level > 0.02:
        beat = a.beat
    else:
        st["self_beat"] += dt * 118 / 60
        beat = st["self_beat"] >= 1
        st["self_beat"] %= 1

    end = n - 4.0
    if beat:
        st["beats"] += 1
        st["kick"] = 1.0
        # the walk: one step per beat; at the end of the runway, pose for 4 beats, then turn around
        if st["pose"] > 0:
            st["pose"] -= 1
            if st["pose"] == 0:
                st["dir"] = -st["dir"]
        else:
            step = end / max(4, int(params["walk_beats"]))
            st["target"] = min(end, max(3.0, st["target"] + st["dir"] * step))
            if st["target"] in (end, 3.0):
                st["pose"] = 4
                if st["target"] == end:                     # camera flash burst at the pose
                    for _ in range(int(6 * params["flashes"])):
                        st["flashes"].append([rng.uniform(n * 0.55, n - 1), rng.uniform(-0.3, 0.0)])
        # a couple of paparazzi flashes and some gold glitter on each beat
        if rng.random() < 0.5 * params["flashes"]:
            st["flashes"].append([rng.uniform(0, n - 1), 0.0])
        for _ in range(int(3 * params["glitter"])):
            st["glitter"][rng.randrange(n)] = 1.0
    st["kick"] *= m.exp(-dt * 4)

    # the spotlight glides each step like a stride: quick, then settling
    st["pos"] += (st["target"] - st["pos"]) * min(1.0, dt * 6)

    # 1) runway glow: pink in the middle fading to blush at the edges, pulsing on the beat
    edge = np.abs(idx - (n - 1) / 2) / (n / 2)
    base = np.array(PINK, float) * (1 - edge[:, None]) + np.array(BLUSH, float) * edge[:, None]
    shimmer = 0.85 + 0.15 * np.sin(idx * 0.4 - t * 2.0)       # slow sheen rolling down the runway
    out = base * (0.12 + 0.18 * params["pulse"] * st["kick"]) * shimmer[:, None]

    # 2) spotlight with a warm halo
    d = idx - st["pos"]
    out += np.exp(-(d / 2.0) ** 2)[:, None] * np.array(SPOT, float) * 0.85
    out += np.exp(-(d / 7.0) ** 2)[:, None] * np.array(GOLD, float) * 0.18

    # 3) gold glitter: crisp single-pixel twinkles that fade
    st["glitter"] *= m.exp(-dt * 5)
    out += st["glitter"][:, None] * np.array(GOLD, float)

    # 4) camera flashes: very short white pops (staggered starts for the burst)
    keep = []
    for f in st["flashes"]:
        f[1] += dt
        if f[1] > 0.18:
            continue
        keep.append(f)
        if f[1] >= 0:
            v = m.exp(-f[1] * 25)
            out += np.exp(-((idx - f[0]) / 1.2) ** 2)[:, None] * np.array(FLASH, float) * v
    st["flashes"] = keep[-16:]

    return np.clip(out, 0, 255).astype(np.uint8)

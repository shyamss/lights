META = {
    "name": "clair_de_lune",
    "audio": False,
    "description": "Moonlight on still water, after Debussy: a deep indigo night, a pale moon drifting slowly "
                   "along the strip with a soft halo, its silver glitter path trembling on the water below; "
                   "flowing arpeggio ripples of lavender and silver roll across in unhurried rubato, and the "
                   "whole scene swells and settles in long breathing phrases; a single neon butterfly flutters "
                   "through the moonlight, wings opening and closing, leaving a faint glowing trail",
}
PARAMS = {
    "pace": 1.0,        # overall tempo of the piece (lower = dreamier)
    "glitter": 1.0,     # moonlight sparkle on the water
    "ripples": 1.0,     # arpeggio wave brightness
    "night": 0.35,      # background sky/water brightness
    "butterfly": 1.0,   # neon butterfly brightness (0 = hidden)
    "trail": 1.0,       # how long its faint trail lingers, seconds
    "color_seconds": 6.0,  # how long the butterfly holds each neon color
}

NIGHT_A, NIGHT_B = (2, 3, 16), (6, 4, 22)          # indigo -> violet
SILVER, LAVENDER, MOON = (170, 190, 255), (120, 90, 210), (255, 240, 205)
BODY = (255, 220, 255)
# neon (wing, tip) pairs the butterfly cycles through: pink, green, orange, cyan, purple, yellow
NEON = [((255, 0, 170), (0, 230, 255)), ((40, 255, 20), (255, 255, 60)), ((255, 130, 0), (255, 0, 120)),
        ((0, 230, 255), (180, 0, 255)), ((170, 0, 255), (255, 0, 170)), ((255, 230, 0), (40, 255, 20))]


def setup(sdk):
    np = sdk.np
    rng = np.random.default_rng(7)
    sdk.state.update(
        glit_phase=rng.uniform(0, 6.283, sdk.n),
        glit_speed=rng.uniform(1.2, 3.5, sdk.n),
        ripples=[],          # [pos, dir, age, speed, hue_mix, width]
        next_ripple=0.5,
        rng=rng, clock=0.0,
        bx=sdk.n * 0.3, bv=0.0, btarget=sdk.n * 0.6, brest=0.0, flap=0.0,
        btrail=np.zeros((sdk.n, 3)),
    )


def _neon(t, hold, np, m):
    """Hold each neon color, then glide to the next over the last third of the hold."""
    k = t / max(0.5, hold)
    i, f = int(k) % len(NEON), k - int(k)
    mix = 0.0 if f < 0.67 else 0.5 - 0.5 * m.cos((f - 0.67) / 0.33 * m.pi)
    a, b = NEON[i], NEON[(i + 1) % len(NEON)]
    return [np.array(a[j], float) * (1 - mix) + np.array(b[j], float) * mix for j in (0, 1)]


def _butterfly(st, t, dt, n, np, m, rng, idx, pace, wing, edge):
    """Flutter toward a wandering target with jittery bursts; sometimes alight and rest."""
    if st["brest"] > 0:
        st["brest"] -= dt
        st["bv"] *= m.exp(-dt * 6)
        flap_hz = 1.2                                       # slow, lazy flaps while resting
    else:
        if abs(st["btarget"] - st["bx"]) < 2 or rng.random() < 0.15 * dt:
            st["btarget"] = rng.uniform(3, n - 4)
            if rng.random() < 0.3:
                st["brest"] = rng.uniform(1.5, 4.0)       # alight for a moment
        want = 14.0 * pace * (1 if st["btarget"] > st["bx"] else -1)
        st["bv"] += (want - st["bv"]) * min(1.0, dt * 2.5)
        st["bv"] += rng.normal(0, 40) * dt                   # erratic flutter
        flap_hz = 6.0
    st["bx"] = min(n - 2.0, max(1.0, st["bx"] + st["bv"] * dt))
    st["flap"] += dt * flap_hz * 2 * m.pi
    open_ = 0.5 + 0.5 * m.sin(st["flap"])                  # 0 = wings closed, 1 = spread
    x = st["bx"]
    d = np.abs(idx - x)
    span = 0.6 + 2.6 * open_
    wings = np.exp(-((d - span * 0.6) / (0.5 + 0.6 * open_)) ** 2) * (0.35 + 0.65 * open_)
    tips = np.exp(-((d - span) / 0.6) ** 2) * open_
    body = np.exp(-(d / 0.6) ** 2)
    return (wings[:, None] * wing + tips[:, None] * edge
            + body[:, None] * np.array(BODY, float) * 0.7)


def render(t, dt, n, sdk, params):
    st, np, m = sdk.state, sdk.np, sdk.math
    rng = st["rng"]
    pace = max(0.1, params["pace"])
    # rubato: the piece's clock speeds up and slows down gently, like a pianist breathing
    st["clock"] += dt * pace * (0.75 + 0.25 * m.sin(t * 0.21 * pace))
    c = st["clock"]
    idx = np.arange(n, dtype=float)
    u = idx / max(1, n - 1)

    # long phrase swell (~24 s) shared by everything
    swell = 0.65 + 0.35 * (0.5 - 0.5 * m.cos(c * 0.26))

    # --- night: slow indigo/violet drift ------------------------------------------------------
    drift = 0.5 + 0.5 * np.sin(u * 5.0 + c * 0.11) * np.sin(u * 2.3 - c * 0.07)
    out = (np.array(NIGHT_A) + (np.array(NIGHT_B) - np.array(NIGHT_A)) * drift[:, None]) * params["night"]

    # --- moon: wanders slowly across the strip and back ---------------------------------------
    mx = (0.5 + 0.38 * m.sin(c * 0.045)) * (n - 1)
    d = idx - mx
    halo = np.exp(-(d / (n * 0.16)) ** 2) * 0.15 + np.exp(-(d / 3.0) ** 2) * 0.9
    out += halo[:, None] * np.array(MOON, float) * 0.55 * swell

    # --- glitter path: trembling silver sparkles, densest under the moon ---------------------
    path = np.exp(-(d / (n * 0.22)) ** 2)
    tw = np.sin(st["glit_phase"] + t * st["glit_speed"] * pace)
    sparkle = np.clip(tw, 0, 1) ** 6 * path
    out += sparkle[:, None] * np.array(SILVER, float) * 0.9 * params["glitter"] * swell

    # --- arpeggio ripples: wave packets that roll outward from the moon ----------------------
    st["next_ripple"] -= dt * pace
    if st["next_ripple"] <= 0:
        # arpeggios come in little runs of 2-4 notes, then a pause
        run = int(rng.integers(2, 5))
        for k in range(run):
            st["ripples"].append([mx, float(rng.choice((-1, 1))), -k * 0.28, rng.uniform(9, 15),
                                  rng.random(), rng.uniform(2.5, 5.0)])
        st["next_ripple"] = rng.uniform(2.0, 4.5)
    keep = []
    for r in st["ripples"]:
        r[2] += dt * pace
        pos, direction, age, speed, mix, width = r
        if age > 6.0:
            continue
        keep.append(r)
        if age < 0:
            continue
        x = pos + direction * speed * age
        env = m.sin(min(1.0, age / 0.6) * m.pi / 2) * m.exp(-age * 0.45)
        w = np.exp(-((idx - x) / width) ** 2) * env
        col = np.array(SILVER, float) * (1 - mix) + np.array(LAVENDER, float) * mix
        out += w[:, None] * col * 0.6 * params["ripples"]
    st["ripples"] = keep[-24:]

    # --- neon butterfly with a faint trail ----------------------------------------------------
    if params["butterfly"] > 0:
        wing, edge = _neon(t, params["color_seconds"], np, m)
        fly = _butterfly(st, t, dt, n, np, m, rng, idx, pace, wing, edge) * params["butterfly"]
        fade = m.exp(-dt / max(0.05, params["trail"]))
        st["btrail"] = np.maximum(st["btrail"] * fade, fly * 0.22)
        out = np.maximum(out + st["btrail"], fly)

    return np.clip(out, 0, 255).astype(np.uint8)

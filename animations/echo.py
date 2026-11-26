META = {
    "name": "echo",
    "audio": True,
    "description": "Hyper-sensitive sound ripples: every sound is painted at the center and travels outward "
                   "to both ends, so the strip shows the last few seconds of sound; color = timbre "
                   "(bass warm red/magenta, voice green/cyan, hiss/snaps blue/violet); sharp sounds flash white "
                   "and throw sparks; a faint heartbeat glow in silence",
}
PARAMS = {
    "sensitivity": 2.5,   # boost for quiet sounds (1 = linear)
    "speed": 45.0,        # how fast echoes travel outward, pixels per second
    "reach": 0.4,         # brightness an echo still has when it reaches the ends (0..1)
    "sparks": 1.0,        # onset spark amount
}

LOW, MID, HIGH = (255, 20, 70), (20, 255, 120), (60, 60, 255)


def setup(sdk):
    half = (sdk.n + 1) // 2
    sdk.state.update(
        buf=sdk.np.zeros((half, 3)),   # index 0 = center, grows outward
        acc=0.0, peak=sdk.np.zeros(3), flash=0.0,
        sparks=sdk.Trail(sdk.n), rng=sdk.rand(3),
    )


def render(t, dt, n, sdk, params):
    st, a, np, m = sdk.state, sdk.audio, sdk.np, sdk.math
    buf = st["buf"]
    half = len(buf)
    live = a.active and a.level > 0.0

    # --- what are we hearing right now? ------------------------------------------------------
    b = a.bands
    low, mid, high = max(b[0], b[1], b[2]), max(b[3], b[4]), max(b[5], b[6], b[7])
    loud = a.level ** (1.0 / max(0.5, params["sensitivity"])) if live else 0.0   # boost quiet sounds
    total = low + mid + high
    if total > 1e-6:
        mix = np.array(LOW) * (low / total) + np.array(MID) * (mid / total) + np.array(HIGH) * (high / total)
        # saturate the mix so it stays vivid, then scale by loudness
        mix = mix * (255.0 / max(1.0, mix.max()))
        color = mix * loud
    else:
        color = np.zeros(3)
    # keep the loudest color since the last step so short sounds are never missed between steps
    st["peak"] = np.maximum(st["peak"], color)

    # --- travel outward ------------------------------------------------------------------------
    st["acc"] += params["speed"] * dt
    steps = int(st["acc"])
    if steps:
        st["acc"] -= steps
        keep = sdk.clamp(params["reach"], 0.01, 1.0) ** (1.0 / half)
        for _ in range(min(steps, half)):
            buf[1:] = buf[:-1] * keep
            buf[0] = st["peak"]
        st["peak"] = np.zeros(3)
    else:
        buf[0] = np.maximum(buf[0], st["peak"])

    # --- sharp sounds: white flash at the center + sparks flying out --------------------------
    sparks, rng = st["sparks"], st["rng"]
    sparks.fade(m.exp(-dt * 6.0))
    if live and a.onset and a.level > 0.15:
        st["flash"] = 0.4 + 0.6 * a.level
        c = (n - 1) / 2
        for _ in range(int(params["sparks"] * (1 + 5 * a.level))):
            j = int(c + rng.gauss(0, n * 0.18))
            if 0 <= j < n:
                sparks.add(j, (150, 150, 200))
    st["flash"] *= m.exp(-dt * 10.0)

    # --- mirror the echo buffer around the center ----------------------------------------------
    out = np.zeros((n, 3))
    left = buf[::-1]                                # far-left .. center
    out[:half] = left
    out[n - half:] = np.maximum(out[n - half:], buf)
    idx = np.arange(n, dtype=float)
    center = (n - 1) / 2
    d = np.abs(idx - center)
    out += (np.exp(-(d / 2.0) ** 2) * 200 * st["flash"])[:, None]
    out += np.array(sparks.pixels(), dtype=float)

    # --- silence: a faint heartbeat at the center so you know it's listening --------------------
    if out.max() < 12:
        beat = sdk.wave(t * 0.8) ** 8
        out += (np.exp(-(d / 3.0) ** 2) * (6 + 24 * beat))[:, None] * np.array((0.6, 0.2, 1.0))

    return np.clip(out, 0, 255).astype(np.uint8)

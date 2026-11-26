META = {
    "name": "barber_pole",
    "audio": True,
    "description": "Barber pole stripes (red, white, blue) that hold still and snap forward one stripe on every beat",
}
PARAMS = {
    "stripe": 4,       # stripe width in pixels
    "snap": 0.12,      # seconds the shift takes (0 = instant jump)
}

COLORS = [(255, 0, 0), (150, 150, 150), (0, 40, 255)]   # white toned down so it doesn't wash out


def setup(sdk):
    sdk.state.update(target=0.0, pos=0.0, self_beat=0.0)


def render(t, dt, n, sdk, params):
    st, a, np = sdk.state, sdk.audio, sdk.np
    w = max(1, int(params["stripe"]))

    # beat: real music, or a built-in 120 BPM pulse in silence
    if a.active and a.level > 0.02:
        beat = a.beat
    else:
        st["self_beat"] += dt * 2.0
        beat = st["self_beat"] >= 1
        st["self_beat"] %= 1
    if beat:
        st["target"] += w

    # slide toward the target quickly, then hold
    snap = params["snap"]
    step = w * dt / snap if snap > 0 else 1e9
    st["pos"] = min(st["target"], st["pos"] + step)
    period = w * len(COLORS)
    st["target"] %= period * 1000
    if st["pos"] > st["target"]:
        st["pos"] = st["target"]

    # crisp stripes with one anti-aliased edge pixel while moving
    x = (np.arange(n, dtype=float) - st["pos"]) % period
    k = (x // w).astype(int)
    f = np.clip(x - k * w, 0, 1)[:, None]             # fraction into the stripe's first pixel
    P = np.array(COLORS, dtype=float)
    return np.clip(P[k] * f + P[(k - 1) % len(COLORS)] * (1 - f), 0, 255).astype(np.uint8)

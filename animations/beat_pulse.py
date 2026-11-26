META = {"name": "beat_pulse", "audio": True,
        "description": "Flashes outward from the center on every beat; hue steps each beat, bass sets the glow"}
PARAMS = {"decay": 6.0, "hue_step": 0.11}


def setup(sdk):
    sdk.state.update(hue=0.0, pulse=0.0, radius=0.0)


def render(t, dt, n, sdk, params):
    st, a = sdk.state, sdk.audio
    if a.beat:
        st["pulse"], st["radius"] = 1.0, 0.0
        st["hue"] = (st["hue"] + params["hue_step"]) % 1.0
    st["pulse"] *= sdk.math.exp(-params["decay"] * dt)
    st["radius"] = min(1.0, st["radius"] + dt * 2.5)
    center = (n - 1) / 2
    out = []
    for i in range(n):
        d = abs(i - center) / center                     # 0 at center, 1 at the ends
        ring = sdk.clamp(1 - abs(d - st["radius"]) * 5)  # expanding ring
        glow = 0.12 + 0.5 * a.bass
        v = sdk.clamp(max(ring * st["pulse"], glow * (1 - d * 0.6)))
        out.append(sdk.hsv(st["hue"] + d * 0.08, 1.0, v))
    return out

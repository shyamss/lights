META = {"name": "ocean", "description": "Slow layered ocean waves with sparkling crests"}
PARAMS = {"speed": 0.25}


def render(t, dt, n, sdk, params):
    s = params["speed"]
    out = []
    for i in range(n):
        x = i / n
        w = 0.55 * sdk.wave(x * 2.0 - t * s) + 0.45 * sdk.noise(i * 0.08, t * s * 2)
        c = sdk.palette("ocean", w * 0.9, wrap=False)
        if w > 0.82:
            c = sdk.blend(c, (220, 255, 255), (w - 0.82) * 4)
        out.append(c)
    return out

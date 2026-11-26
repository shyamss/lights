META = {"name": "spectrum_bars", "audio": True,
        "description": "Eight frequency bands as bars: bass at the start of the string, treble at the end"}
PARAMS = {"floor": 0.05}


def render(t, dt, n, sdk, params):
    bands = sdk.audio.bands
    seg = n / len(bands)
    out = []
    for i in range(n):
        b = min(len(bands) - 1, int(i / seg))
        pos = (i - b * seg) / seg                      # 0..1 within this band's segment
        lit = pos < bands[b]
        hue = 0.0 + 0.75 * b / (len(bands) - 1)        # red (bass) -> violet (treble)
        v = 1.0 if lit else params["floor"]
        if sdk.audio.beat and b == 0:
            v = 1.0
        out.append(sdk.hsv(hue, 1.0, v))
    return out

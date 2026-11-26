META = {"name": "breathe", "description": "Whole string slowly breathes in a warm amber"}
PARAMS = {"rate": 0.3, "hue": 0.07}


def render(t, dt, n, sdk, params):
    v = 0.08 + 0.92 * sdk.ease_in_out(sdk.wave(t * params["rate"]))
    return [sdk.hsv(params["hue"], 0.9, v)] * n

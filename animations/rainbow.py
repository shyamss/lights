META = {"name": "rainbow", "description": "Smooth rainbow scrolling along the string"}
PARAMS = {"speed": 0.2, "spread": 1.0}


def render(t, dt, n, sdk, params):
    return [sdk.hsv(i / n * params["spread"] + t * params["speed"]) for i in range(n)]

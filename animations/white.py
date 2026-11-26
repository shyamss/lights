META = {"name": "white", "description": "Solid white at a chosen color temperature"}
PARAMS = {"kelvin": 6500, "level": 1.0}


def render(t, dt, n, sdk, params):
    return [sdk.scale(sdk.kelvin(params["kelvin"]), params["level"])] * n

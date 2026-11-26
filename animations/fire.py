META = {"name": "fire", "description": "Flickering flames using noise and the fire palette"}
PARAMS = {"speed": 1.6, "scale": 0.12, "heat": 1.0}


def render(t, dt, n, sdk, params):
    out = []
    for i in range(n):
        x = sdk.noise(i * params["scale"], t * params["speed"])
        flick = sdk.noise(i * 0.9 + 100, t * 6.0)
        heat = sdk.clamp((0.25 + 0.75 * x) * (0.7 + 0.3 * flick) * params["heat"])
        out.append(sdk.palette("fire", heat, wrap=False))
    return out

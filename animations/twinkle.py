META = {"name": "twinkle", "description": "Random warm and cool stars twinkle and fade on a dim blue sky"}
PARAMS = {"rate": 0.8, "fade": 0.93}


def setup(sdk):
    sdk.state["trail"] = sdk.Trail(sdk.n)
    sdk.state["rng"] = sdk.rand(7)


def render(t, dt, n, sdk, params):
    trail, rng = sdk.state["trail"], sdk.state["rng"]
    trail.fade(params["fade"])
    for i in sdk.sparkle(n, params["rate"], rng):
        trail.set(i, sdk.kelvin(rng.choice([2700, 4000, 9000])))
    sky = (0, 2, 10)
    return [sdk.add(sky, p) for p in trail.pixels()]

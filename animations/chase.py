META = {"name": "chase", "description": "A comet with a fading tail runs along the string, slowly changing color"}
PARAMS = {"speed": 30.0, "tail": 0.85}


def setup(sdk):
    sdk.state["trail"] = sdk.Trail(sdk.n)


def render(t, dt, n, sdk, params):
    trail = sdk.state["trail"]
    trail.fade(params["tail"])
    trail.set(int(t * params["speed"]) % n, sdk.hsv(t * 0.05))
    return trail.pixels()

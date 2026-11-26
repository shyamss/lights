META = {"name": "rgb_check", "description": "Cycles red, green, blue each second (wiring and color-order check)"}


def render(t, dt, n, sdk, params):
    return [[(255, 0, 0), (0, 255, 0), (0, 0, 255)][int(t) % 3]] * n

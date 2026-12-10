META = {
    "name": "naattai_opening",
    "description": "Brass and coral arcs open into a quiet indigo field, following V. Shankaranarayanan's Naattai ālāp from the Saraga collection.",
    "audio": False,
}
PARAMS = {"glow": 0.78}
LIGHT_SCORE = [
    {"start_s": 0, "name": "Invocation"},
    {"start_s": 14, "name": "Expansion"},
    {"start_s": 30, "name": "Return"},
]


def render(t, dt, n, sdk, params):
    np = sdk.np
    phase = 2 * np.pi * (t % 42) / 42
    x = (np.arange(n) + 0.5) / n
    opening = (1 - np.cos(phase)) * 0.5
    center = 0.5 + 0.14 * np.sin(phase)
    distance = np.abs(x - center)
    rib = np.exp(-((distance - (0.04 + 0.28 * opening)) / 0.047) ** 2)
    halo = np.exp(-((distance - (0.14 + 0.29 * opening)) / 0.135) ** 2)
    veil = (0.5 + 0.5 * np.cos(x * 19 - phase)) ** 3
    brass = np.array((187, 115, 35)) + opening * np.array((11, -33, 19))
    out = rib[:, None] * brass
    out += (halo * (1 - 0.65 * rib))[:, None] * np.array((59, 22, 44))
    out += veil[:, None] * np.array((8, 13, 32))
    return np.clip(out * sdk.clamp(params["glow"], 0, 1.5), 0, 255).astype(np.uint8)

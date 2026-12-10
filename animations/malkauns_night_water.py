META = {
    "name": "malkauns_night_water",
    "description": "Deep sapphire and violet reflections drift apart and settle, accompanying Satyasheel Deshpande's unmetered Malkauns ālāp from the Saraga collection.",
    "audio": False,
}
PARAMS = {"glow": 0.74}
LIGHT_SCORE = [
    {"start_s": 0, "name": "Low register"},
    {"start_s": 21, "name": "Reflection"},
    {"start_s": 51, "name": "Settling"},
]


def render(t, dt, n, sdk, params):
    np = sdk.np
    phase = 2 * np.pi * (t % 64) / 64
    x = (np.arange(n) + 0.5) / n
    depth = (1 - np.cos(phase)) * 0.5
    violet_center = 0.49 + 0.40 * np.sin(phase - 0.63)
    sapphire_center = 0.51 - 0.39 * np.sin(phase + 0.37)
    violet = np.exp(-((x - violet_center) / (0.085 + 0.06 * depth)) ** 2)
    sapphire = np.exp(-((x - sapphire_center) / 0.13) ** 2)
    ripples = 0.69 + 0.31 * (0.5 + 0.5 * np.cos(2 * np.pi * 5 * x - 2 * phase)) ** 4
    out = (sapphire * ripples * (1 - 0.55 * violet))[:, None] * np.array((14, 48, 116))
    out += violet[:, None] * (np.array((73, 28, 94)) + depth * np.array((35, 2, 17)))
    glint = np.exp(-((x - violet_center + 0.035) / 0.033) ** 2) * depth ** 3
    out += glint[:, None] * np.array((70, 41, 31))
    return np.clip(out * sdk.clamp(params["glow"], 0, 1.5), 0, 255).astype(np.uint8)

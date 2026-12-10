META = {
    "name": "bhairavi_lamplight",
    "description": "Slow pools of amber and rose gather across the tree as a Carnatic Bhairavi melody rises and settles over a steady drone.",
    "audio": False,
}
PARAMS = {"glow": 0.82}
MUSICAL_CONTEXT = {"raga": "Carnatic Bhairavi", "duration": 72, "tonic": "C",
                   "meter": "free melody over a recurring six-second drone figure"}
LIGHT_SCORE = [
    {"start_s": 0, "intent": "Low amber gathers in a few pools around the opening Sa–Ga–Ri–Ga phrase."},
    {"start_s": 24, "intent": "A rose-colored reflection moves up the strip as the melody reaches upper Sa."},
    {"start_s": 48, "intent": "The reflection recedes into warm copper as the melody settles back to Sa."},
]


def render(t, dt, n, sdk, params):
    np = sdk.np
    time = t % 72
    phase = 2 * np.pi * time / 72
    x = (np.arange(n) + 0.5) / n
    # Opening and return stay narrow. The upper register opens the whole field.
    opening = ((1 - np.cos(phase)) * 0.5) ** 1.6
    center = 0.50 + 0.37 * np.sin(phase - 0.7)
    reflection = 0.52 - 0.38 * np.sin(phase + 0.28)
    width = 0.09 + 0.08 * opening
    pool = np.exp(-((x - center) / width) ** 2)
    echo = np.exp(-((x - reflection) / (width + 0.025)) ** 2)
    grain = 0.52 + 0.48 * np.sin(np.pi * (x * 4 - time / 18)) ** 4

    # The low drone pluck gently opens the amber pool every six seconds.
    drone = 0.84 + 0.16 * np.cos(2 * np.pi * (time - 0.45) / 6)
    ember = np.array((173, 88, 21)) + opening * np.array((-41, -25, 47))
    reflected = np.array((89, 37, 28)) + opening * np.array((12, 25, 84))
    frame = (pool * grain * drone)[:, None] * ember
    frame += (echo * (1 - 0.28 * pool))[:, None] * reflected * 0.67
    return np.clip(frame * sdk.clamp(params["glow"], 0, 1.5), 0, 255).astype(np.uint8)

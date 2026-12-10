META = {
    "name": "mohanam_morning_light",
    "description": "Soft gold reflections open into pale apricot and cool jade, then gather like petals as a simple Carnatic Mohanam melody returns home.",
    "audio": False,
}
PARAMS = {"glow": 0.82}
MUSICAL_CONTEXT = {"raga": "Carnatic Mohanam", "duration": 60, "tonic": "C",
                   "meter": "free melody over a recurring six-second drone figure"}
LIGHT_SCORE = [
    {"start_s": 0, "intent": "A seed of gold breathes at the center as the refrain opens."},
    {"start_s": 24, "intent": "The two halves unfold toward jade as the melody touches upper Sa."},
    {"start_s": 48, "intent": "The petals gather and settle back to the opening gold."},
]


def render(t, dt, n, sdk, params):
    np = sdk.np
    time = t % 60
    phase = 2 * np.pi * time / 60
    x = (np.arange(n) + 0.5) / n
    opening = (1 - np.cos(phase)) * 0.5
    sway = 0.075 * np.sin(2 * phase)
    spacing = 0.08 + 0.30 * opening
    width = 0.055 + 0.057 * opening
    distance = x - 0.5 - sway
    gold_petal = np.exp(-((distance + spacing) / width) ** 2)
    jade_petal = np.exp(-((distance - spacing) / (width * 1.18)) ** 2)
    center = np.exp(-(distance / 0.085) ** 2) * (1 - opening)
    breath = 0.86 + 0.14 * np.cos(2 * np.pi * (time - 0.2) / 6)
    gold = np.array((155, 90, 28)) + opening * np.array((5, 14, 25))
    jade = np.array((135, 82, 32)) + opening * np.array((-73, 33, 49))
    frame = gold_petal[:, None] * gold * breath
    frame += jade_petal[:, None] * jade * (0.86 + 0.14 * np.cos(phase))
    frame += center[:, None] * np.array((41, 20, 7))
    return np.clip(frame * sdk.clamp(params["glow"], 0, 1.5), 0, 255).astype(np.uint8)

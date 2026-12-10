META = {
    "name": "brass_and_indigo",
    "description": "A brass arch unfolds for Naattai, then gives way to slowly circling indigo reflections for Malkauns.",
    "audio": False,
}
PARAMS = {"glow": 0.80}
MUSICAL_CONTEXT = {"duration": 96, "tonic": "C", "form": "Naattai and Malkauns in separate unmetered movements"}
LIGHT_SCORE = [
    {"start_s": 0, "name": "Naattai"},
    {"start_s": 48, "name": "Malkauns"},
]


def render(t, dt, n, sdk, params):
    np = sdk.np
    x = (np.arange(n) + 0.5) / n
    time = t % 96
    local = time % 48
    phase = local / 48
    opening = np.sin(np.pi * phase) ** 2
    # A common quiet Sa bridges the movements while their colors recede.
    envelope = sdk.ease_in_out(min(1, local / 3, (48 - local) / 3))
    base = np.exp(-((x - 0.5) / 0.22) ** 2)[:, None] * np.array((11, 5, 13))
    if time < 48:
        center = 0.5 + 0.11 * np.sin(2 * np.pi * phase)
        radius = 0.045 + 0.32 * opening
        distance = np.abs(x - center)
        arch = np.exp(-((distance - radius) / 0.042) ** 2)
        coral = np.exp(-((distance - radius - 0.085) / 0.095) ** 2)
        # Short paired gestures catch the first, answered and returning Ri turns.
        turn = max(np.exp(-((local - cue) / 0.42) ** 2) for cue in (1.05, 12.85, 36.55))
        frame = arch[:, None] * np.array((149 + 52 * turn, 83 + 37 * turn, 26))
        frame += (coral * (1 - 0.6 * arch))[:, None] * np.array((83, 25, 35))
    else:
        violet_pos = 0.5 + 0.40 * np.sin(2 * np.pi * phase - 0.45)
        indigo_pos = 0.5 - 0.39 * np.sin(2 * np.pi * phase + 0.25)
        violet = np.exp(-((x - violet_pos) / (0.085 + 0.08 * opening)) ** 2)
        indigo = np.exp(-((x - indigo_pos) / 0.115) ** 2)
        reflection = np.exp(-((x - violet_pos - 0.04) / 0.038) ** 2)
        # The broadest reflections coincide with the two sustained Ma arrivals.
        on_ma = max(np.exp(-((local - cue) / 2.0) ** 2) for cue in (16.3, 32.4))
        frame = (indigo * (1 - 0.6 * violet))[:, None] * np.array((18, 49, 117))
        frame += violet[:, None] * np.array((81, 28, 109))
        frame += (on_ma * reflection)[:, None] * np.array((44, 34, 31))
    return np.clip((base + frame * envelope) * sdk.clamp(params["glow"], 0, 1.5), 0, 255).astype(np.uint8)

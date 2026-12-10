META = {
    "name": "stillwater_lullaby",
    "description": "Soft gold drifts across indigo water, opens into celadon and lilac reflections, then folds gently back into the opening.",
    "audio": False,
}
PARAMS = {"glow": 0.78}
MUSICAL_CONTEXT = {"tempo_bpm": 60, "duration": 64, "meter": "4/4"}
LIGHT_SCORE = [
    {"start_s": 0, "intent": "Gold touches an indigo field as the felt keys introduce the motif."},
    {"start_s": 16, "intent": "Two cool reflections cross as the harmony leaves home."},
    {"start_s": 32, "intent": "The melody returns higher, echoed by a wider opening in the light."},
    {"start_s": 48, "intent": "Outer reflections settle toward amber and indigo as the cadence returns."},
]


def render(t, dt, n, sdk, params):
    np = sdk.np
    x = (np.arange(n) + 0.5) / n
    time = t % 64
    cycle = time / 64
    angle = 2 * np.pi * cycle

    # Offset counter-travel keeps the dark spaces moving as the harmony changes.
    center_a = 0.5 + 0.43 * np.sin(2 * angle - 0.65)
    center_b = 0.5 - 0.41 * np.sin(2 * angle + 0.4)
    opening = (1 - np.cos(angle)) * 0.5
    width = 0.095 + 0.065 * opening
    left_fold = np.exp(-((x - center_a) / width) ** 2)
    right_fold = np.exp(-((x - center_b) / (width * 1.22)) ** 2)
    folds = np.maximum(left_fold, right_fold)
    fine = 0.74 + 0.26 * np.sin(2 * np.pi * x * 3 - 3 * angle) ** 4

    palettes = ((24, 39, 106), (25, 89, 106), (76, 55, 116), (45, 53, 91))
    section = int(time / 16)
    blend = (time % 16) / 16
    blend = blend * blend * (3 - 2 * blend)
    color = np.array(palettes[section], float)
    color += (np.array(palettes[(section + 1) % 4]) - color) * blend
    frame = color * (0.04 + 0.84 * folds * fine)[:, None]

    # A slow reflection crosses the strip over each eight-beat phrase.
    phrase = time % 8 / 8
    paragraph = int(time / 8)
    position = phrase if paragraph % 2 == 0 else 1 - phrase
    light = np.sin(np.pi * phrase) ** 2
    reflection = np.exp(-((x - position) / (0.035 + 0.025 * opening)) ** 2)
    beat = 0.92 + 0.08 * np.cos(2 * np.pi * (time - 0.18))
    gold = np.array((180, 112, 51)) * (1 - 0.35 * opening)
    gold += np.array((36, 66, 82)) * opening
    frame += gold * (0.8 * light * reflection * beat)[:, None]
    return np.clip(frame * sdk.clamp(params["glow"], 0, 1.5), 0, 255).astype(np.uint8)

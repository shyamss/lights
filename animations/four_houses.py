META = {
    "name": "four_houses",
    "description": "Four enchanted house banners in scarlet and gold, green and silver, blue and bronze, and yellow and black; drifting scarf stripes gather together, then each house fills the tree in turn with quiet magical glints.",
    "audio": False,
}
PARAMS = {
    "house": "auto",     # auto, all, gryffindor, slytherin, ravenclaw, hufflepuff.
    "seconds": 12.0,     # Duration of each scene in auto mode (five scenes per cycle).
    "pace": 1.0,         # Speed of the slowly drifting scarf stripes.
    "sparkle": 0.7,      # Strength of the sparse magical glints (0 disables them).
}


def setup(sdk):
    np = sdk.np
    sdk.state.update(
        clock=0.0, drift=0.0,
        primary=np.array([(220, 5, 15), (0, 185, 48), (10, 48, 235), (255, 195, 0)], float),
        accent=np.array([(255, 175, 12), (130, 155, 145), (195, 112, 28), (0, 0, 0)], float),
        star_x=np.array([0.08, 0.43, 0.89]) * sdk.n,
        star_phase=np.array([0.1, 2.3, 4.5]),
    )


def render(t, dt, n, sdk, params):
    st, np, m = sdk.state, sdk.np, sdk.math
    step = min(0.1, max(0.0, dt))
    st["clock"] += step
    st["drift"] += step * max(0.0, min(4.0, params["pace"])) * n * 0.022
    clock = st["clock"]
    idx = np.arange(n, dtype=float)
    span = max(4.0, params["seconds"])
    selected = params["house"]
    names = ["gryffindor", "slytherin", "ravenclaw", "hufflepuff"]
    fade = 1.0
    if selected in names:
        scene = names.index(selected) + 1
    elif selected == "all":
        scene = 0
    else:
        scene = int(clock / span) % 5
        into = clock % span
        # Fade through darkness rather than mixing the four palettes to brown.
        fade = min(1.0, into / 0.65, (span - into) / 0.65)
        fade = fade * fade * (3 - 2 * fade)

    if scene == 0:
        house = np.minimum(3, (idx * 4 / n).astype(int))
        local = idx - house * n / 4
        # Narrow dark seams keep adjacent house banners distinct.
        seam = np.clip(np.minimum(local + 0.5, n / 4 - local - 0.5), 0, 1)
    else:
        house = np.full(n, scene - 1, dtype=int)
        local = idx
        seam = np.ones(n)

    period = max(4.0, n * 0.16)
    phase = (local + st["drift"]) % period
    # Exact pixel coverage preserves crisp, smooth-moving scarf stripes.
    gold_start, gold_end = period * 0.63, period * 0.88
    accent_cover = np.clip(np.minimum(phase + 1, gold_end)
                           - np.maximum(phase, gold_start), 0, 1)
    primary_cover = np.clip(np.minimum(phase + 1, gold_start - 0.5) - phase, 0, 1)
    out = (st["primary"][house] * primary_cover[:, None]
           + st["accent"][house] * accent_cover[:, None])
    breath = 0.84 + 0.16 * np.sin(local * 0.13 - clock * 0.65) ** 2
    out *= (breath * seam)[:, None]

    # Three scattered, brief candle-like glints; no music is needed.
    strength = max(0.0, min(2.0, params["sparkle"]))
    for k in range(3):
        age = (clock * 0.42 + st["star_phase"][k]) % 3.0
        pulse = max(0.0, 1 - abs(age - 0.35) / 0.35) ** 2
        position = (st["star_x"][k] + n * 0.025 * m.sin(clock * 0.23 + k)) % n
        cover = np.clip(np.minimum(idx + 1, position + 0.7)
                        - np.maximum(idx, position - 0.4), 0, 1)
        out += cover[:, None] * np.array((150, 140, 100)) * pulse * strength
    return np.clip(out * fade, 0, 255).astype(np.uint8)

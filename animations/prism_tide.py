META = {
    "name": "prism_tide",
    "audio": True,
    "description": "Soothing mirrored equalizer that perpetually shimmers; bass glows at the center, "
                   "treble at the ends; gentle ripples on beats; themes rotate cool, surreal, hot, spectral",
}
PARAMS = {
    "theme": "auto",          # auto | cool | surreal | hot | spectral
    "theme_seconds": 40.0,    # time on each theme in auto mode
    "fade_seconds": 8.0,      # crossfade between themes
    "shimmer": 0.3,           # depth of the perpetual shimmer (0..1)
    "sensitivity": 1.0,       # how strongly the music drives brightness
    "release": 1.6,           # how slowly bands settle after a peak (seconds-ish)
}

THEMES = ["cool", "surreal", "hot", "spectral"]
# palettes: (position 0..1, (r, g, b)); low energy -> high energy
STOPS = {
    "cool": [(0.0, (4, 6, 40)), (0.35, (10, 40, 140)), (0.65, (0, 150, 170)), (0.85, (90, 220, 230)), (1.0, (220, 250, 255))],
    "surreal": [(0.0, (20, 0, 40)), (0.3, (110, 20, 170)), (0.55, (230, 40, 160)), (0.8, (90, 240, 190)), (1.0, (240, 220, 255))],
    "hot": [(0.0, (30, 0, 0)), (0.35, (150, 10, 0)), (0.6, (255, 70, 0)), (0.85, (255, 170, 20)), (1.0, (255, 240, 170))],
}


def _sample(stops, x, sdk):
    x = sdk.clamp(x)
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        if x <= p1:
            return sdk.blend(c0, c1, (x - p0) / (p1 - p0))
    return stops[-1][1]


def _theme_color(theme, energy, pos, t, sdk):
    """energy 0..1 picks brightness along the palette; pos 0..1 (center -> ends) adds variety."""
    if theme == "spectral":
        hue = 0.02 + 0.78 * pos + 0.03 * sdk.math.sin(t * 0.3)      # red at center -> violet at ends
        return sdk.hsv(hue, 1.0 - 0.35 * energy * energy, 0.25 + 0.75 * energy)
    if theme == "surreal":
        energy = sdk.clamp(energy + 0.12 * sdk.wave(pos * 1.5 - t * 0.07))  # iridescent drift
    return _sample(STOPS[theme], energy, sdk)


def setup(sdk):
    sdk.state.update(
        bands=[0.0] * 8,
        ripples=[],                 # list of [age_seconds, strength]
        sparks=sdk.Trail(sdk.n),
        rng=sdk.rand(11),
    )


def render(t, dt, n, sdk, params):
    st, a = sdk.state, sdk.audio
    m = sdk.math

    # --- band energies: smoothed, with a dreamy noise "ghost" equalizer in silence -----------
    live = a.active and a.level > 0.02
    release = m.exp(-dt / max(0.1, params["release"]))
    for b in range(8):
        ghost = 0.18 + 0.22 * sdk.noise(b * 1.7, t * 0.25)
        target = a.bands[b] * params["sensitivity"] if live else ghost
        cur = st["bands"][b]
        # quick but soft attack, slow release
        st["bands"][b] = cur + (target - cur) * 0.35 if target > cur else max(target, cur * release)

    # --- beat ripples and onset sparkles -----------------------------------------------------
    if a.beat and live:
        st["ripples"].append([0.0, 0.5 + 0.5 * a.bass])
    st["ripples"] = [[age + dt, s] for age, s in st["ripples"] if age < 2.5]
    sparks, rng = st["sparks"], st["rng"]
    sparks.fade(m.exp(-dt * 3.0))
    if (a.onset and live) or rng.random() < 0.06:          # occasional sparkle even in silence
        i = rng.randrange(n)
        sparks.add(i, (60, 60, 70))

    # --- theme rotation ------------------------------------------------------------------------
    if params["theme"] in THEMES:
        theme_a, theme_b, mix = params["theme"], params["theme"], 0.0
    else:
        span = max(1.0, params["theme_seconds"])
        idx = int(t // span)
        into = t - idx * span
        fade = min(params["fade_seconds"], span * 0.9)
        theme_a = THEMES[idx % 4]
        theme_b = THEMES[(idx + 1) % 4]
        mix = sdk.ease_in_out((into - (span - fade)) / fade) if into > span - fade else 0.0

    # --- render: mirrored around the center ---------------------------------------------------
    center = (n - 1) / 2
    spark_px = sparks.pixels()
    bands = st["bands"]
    out = []
    for i in range(n):
        pos = abs(i - center) / center                    # 0 center (bass) .. 1 ends (treble)
        f = pos * 7
        k = min(6, int(f))
        e = bands[k] + (bands[k + 1] - bands[k]) * sdk.ease_in_out(f - k)   # smooth across bands
        # perpetual shimmer: two slow noise layers drifting in opposite directions
        sh = 0.5 * sdk.noise(i * 0.35, t * 0.9) + 0.5 * sdk.noise(i * 0.11 + 50, -t * 0.4)
        e *= 1.0 - params["shimmer"] + params["shimmer"] * 2 * sh
        for age, s in st["ripples"]:                       # soft rings rolling outward
            d = abs(pos - age * 0.6)
            if d < 0.15:
                e += s * (1 - d / 0.15) * (1 - age / 2.5) * 0.35
        e = sdk.clamp(0.06 + 0.94 * e)
        c = _theme_color(theme_a, e, pos, t, sdk)
        if mix > 0:
            c = sdk.blend(c, _theme_color(theme_b, e, pos, t, sdk), mix)
        out.append(sdk.add(c, spark_px[i]))
    return out

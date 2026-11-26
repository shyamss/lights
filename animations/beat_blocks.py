META = {
    "name": "beat_blocks",
    "audio": True,
    "description": "Pure black until a beat lands: each beat slams a bold block of color into the next quarter "
                   "of the strip (counting 1-2-3-4 across it), with a crisp attack and fast fade back to black; "
                   "the downbeat lights brighter and the color changes every bar",
}
PARAMS = {
    "trigger": "beat",   # beat = tracked tempo beats | kick = actual bass hits | both
    "segments": 4,       # blocks per bar (4 = one per beat in 4/4)
    "decay": 7.0,        # how fast a block fades to black (higher = snappier)
    "gap": 2,            # black pixels between blocks
}

COLORS = [(255, 0, 40), (0, 220, 255), (255, 0, 200), (255, 150, 0), (40, 60, 255), (0, 255, 90)]


def setup(sdk):
    sdk.state.update(count=0, hits=[], last_hit=-1.0)


def _hit(st, t, strength):
    if t - st["last_hit"] < 0.18:          # never double-fire on one drum hit
        return
    st["last_hit"] = t
    st["hits"].append([st["count"], 1.0, strength])
    st["count"] += 1
    st["hits"] = st["hits"][-8:]


def render(t, dt, n, sdk, params):
    st, a, np, m = sdk.state, sdk.audio, sdk.np, sdk.math
    live = a.active and a.level > 0.0
    mode = params["trigger"]
    if live:
        kick = a.onset and a.bass > 0.45
        if (mode in ("beat", "both") and a.beat) or (mode in ("kick", "both") and kick):
            _hit(st, t, 0.6 + 0.4 * max(a.bass, a.level))

    segs = max(1, int(params["segments"]))
    gap = max(0, int(params["gap"]))
    seg_len = n / segs
    out = np.zeros((n, 3))
    idx = np.arange(n, dtype=float)
    fade = m.exp(-params["decay"] * dt)
    keep = []
    for h in st["hits"]:
        count, life, strength = h
        if life < 0.02:
            continue
        keep.append(h)
        k = count % segs
        bar = count // segs
        color = np.array(COLORS[bar % len(COLORS)], dtype=float)
        downbeat = k == 0
        v = life * strength * (1.0 if downbeat else 0.8)
        lo, hi = k * seg_len + gap / 2, (k + 1) * seg_len - gap / 2
        # crisp block; brief white-hot core right at the attack
        inside = (idx >= lo) & (idx < hi)
        block = inside[:, None] * color * v
        attack = max(0.0, life - 0.75) * 4                  # first ~40 ms
        block += inside[:, None] * np.array((255.0, 255.0, 255.0)) * attack * 0.5
        out = np.maximum(out, block)
        if downbeat:                                        # faint whole-bar pulse on the "1"
            out = np.maximum(out, color * 0.12 * life ** 2)
        h[1] = life * fade
    st["hits"] = keep
    return np.clip(out, 0, 255).astype(np.uint8)

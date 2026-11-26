META = {
    "name": "cat_and_mouse",
    "audio": False,
    "description": "A cartoon chase through the house: a big blue-gray cat with heavy inertia chases a quick "
                   "orange mouse through four rooms; the mouse jukes past, the cat skids, and when the mouse "
                   "dives into its hole at the start of the strip the cat smacks into the wall and sees stars",
}
PARAMS = {
    "speed": 1.0,          # overall chase speed multiplier
    "chase_seconds": 12.0, # how long each chase lasts before the mouse heads for its hole
    "house": 0.6,          # brightness of the room colors (0 = dark house)
    "trail": 0.25,         # speed-line afterglow, seconds
}

CAT = (80, 100, 170)
CAT_NOSE = (230, 230, 240)
MOUSE = (240, 120, 20)
STAR = (255, 220, 60)
# rooms from the mouse hole outward: kitchen, living room, hallway, bedroom (fraction of strip, tint)
ROOMS = [(0.30, (16, 9, 2)), (0.55, (3, 11, 8)), (0.80, (9, 4, 11)), (1.00, (2, 5, 15))]


def setup(sdk):
    n = sdk.n
    sdk.state.update(
        phase="peek", timer=0.0, chase_t=0.0, juke_cd=2.0,
        cat_x=n * 0.6, cat_v=0.0, mouse_x=1.0, mouse_dir=1, mouse_seen=True,
        flash=0.0, skid=0.0,
        glow=sdk.np.zeros((n, 3)), rng=sdk.rand(5),
    )


def _blob(np, idx, x, width, color, b):
    w = np.exp(-((idx - x) / width) ** 2) * b
    return w[:, None] * np.array(color, dtype=float)


def render(t, dt, n, sdk, params):
    st, np, m = sdk.state, sdk.np, sdk.math
    rng = st["rng"]
    k = max(0.2, params["speed"]) * n / 100.0
    mouse_speed, cat_top, cat_acc = 24.0 * k, 19.0 * k, 32.0 * k
    hole, wall = 0.8, 2.6
    st["timer"] += dt

    # ---------------- story state machine ----------------
    phase = st["phase"]
    if phase in ("chase", "home"):
        st["chase_t"] += dt
        mx, cx = st["mouse_x"], st["cat_x"]
        if phase == "chase":
            st["juke_cd"] -= dt
            # juke: dart back between the cat's legs when it gets close
            if st["juke_cd"] <= 0 and abs(cx - mx) < 10 and rng.random() < 0.15:
                st["mouse_dir"] = -1 if cx < mx else 1   # toward and past the cat
                st["juke_cd"] = rng.uniform(1.5, 3.5)
            if mx > n - 4:
                st["mouse_dir"] = -1
            elif mx < 6:
                st["mouse_dir"] = 1
            if st["chase_t"] > params["chase_seconds"]:
                st["phase"], st["mouse_dir"] = "home", -1
        st["mouse_x"] = max(hole, min(n - 1.0, mx + st["mouse_dir"] * mouse_speed * dt))
        if st["phase"] == "home" and st["mouse_x"] <= hole:
            st["mouse_seen"] = False                       # safe in the hole

        # the cat: heavy, accelerates toward the mouse (or the hole), skids when reversing
        target = st["mouse_x"] if st["mouse_seen"] else 0.0
        want = cat_top if target > cx else -cat_top
        dv = want - st["cat_v"]
        step = max(-cat_acc * dt, min(cat_acc * dt, dv))
        if st["cat_v"] * want < 0:
            st["skid"] = 1.0
        st["cat_v"] += step
        st["cat_x"] = cx + st["cat_v"] * dt
        if st["cat_x"] >= n - 1:
            st["cat_x"], st["cat_v"] = n - 1.0, 0.0
        if not st["mouse_seen"] and st["cat_x"] <= wall:   # SMACK
            st["cat_x"], st["cat_v"] = wall, 0.0
            st["phase"], st["timer"], st["flash"] = "bonk", 0.0, 1.0
    elif phase == "bonk":
        if st["timer"] > 3.0:
            st["phase"], st["timer"] = "peek", 0.0
            st["mouse_x"], st["mouse_seen"] = hole, True
    elif phase == "peek":
        # mouse peeks out of the hole while the dazed cat drifts back, then the chase restarts
        st["cat_x"] = min(st["cat_x"] + 4.0 * k * dt, n * 0.25)
        if st["timer"] > 1.6:
            st["phase"], st["timer"], st["chase_t"] = "chase", 0.0, 0.0
            st["mouse_dir"], st["cat_v"], st["juke_cd"] = 1, 0.0, 2.0
    st["flash"] *= m.exp(-dt * 5.0)
    st["skid"] *= m.exp(-dt * 6.0)

    # ---------------- draw ----------------
    idx = np.arange(n, dtype=float)
    new = np.zeros((n, 3))
    cx, mx = st["cat_x"], st["mouse_x"]
    dazed = st["phase"] == "bonk"
    # cat: wide body, white nose on the leading side (squashed flat and dim when dazed)
    if dazed:
        new += _blob(np, idx, cx + 0.8, 1.2, CAT, 0.55)
        for s in range(3):                                  # stars circling the cat's head
            ang = t * 7.0 + s * 2.094
            if m.sin(ang) > -0.3:                           # behind the head = hidden
                new += _blob(np, idx, cx + 1.5 + 3.0 * m.cos(ang), 0.5, STAR, 0.9)
    else:
        face = 1.0 if st["cat_v"] >= 0 else -1.0
        new += _blob(np, idx, cx, 2.0, CAT, 1.0)
        new += _blob(np, idx, cx + face * 2.4, 0.55, CAT_NOSE, 0.8)
        if st["skid"] > 0.05:                               # skid sparks at the cat's feet
            for _ in range(2):
                j = int(cx - face * rng.uniform(1, 4))
                if 0 <= j < n and rng.random() < st["skid"]:
                    new[j] += np.array((255, 160, 60)) * st["skid"]
    # mouse: small, bright, quick; peeking = blinking in the hole
    if st["mouse_seen"]:
        b = 0.5 + 0.5 * sdk.pulse(t * 3.0) if st["phase"] == "peek" else 1.0
        new += _blob(np, idx, mx, 0.7, MOUSE, b)
    keep = m.exp(-dt / max(0.03, params["trail"]))
    st["glow"] = np.maximum(st["glow"] * keep, np.minimum(new, 255.0))

    # house: dim rooms with dark doorways; the smack shakes the kitchen lights
    house = np.zeros((n, 3))
    start = 0
    for frac, tint in ROOMS:
        end = int(round(frac * n))
        house[start:end] = tint
        if end < n:
            house[end - 1] = (0, 0, 0)                     # doorway
        start = end
    house *= params["house"]
    house[0] = (1, 0, 0)                                   # the mouse hole
    if st["flash"] > 0.01:
        k_end = int(ROOMS[0][0] * n)
        shake = 0.6 + 0.4 * m.sin(t * 60)
        house[:k_end] += np.array((90.0, 80.0, 60.0)) * st["flash"] * shake

    return np.clip(house + st["glow"], 0, 255).astype(np.uint8)

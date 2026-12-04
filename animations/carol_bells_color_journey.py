import numpy as np

META = {"name": "carol_bells_color_journey", "audio": False,
        "description": "Carol of the Bells: a cinematic color journey through candlelit blue, ruby, coral, opal, scarlet and violet"}
PARAMS = {"glow": 1.0}
MUSICAL_CONTEXT = {"bpm": 132, "meter": "3/4", "key": "D minor", "bars": 112,
                   "duration": 158.72727083333334, "final_chord_beat": 333,
                   "cue_units": "quarter-note beats", "reactivity": "authored musical score"}
LIGHT_SCORE = [
    {"start": 0, "end": 24, "scene": "awakening", "relation": "articulated celesta footsteps reveal a feathered green-gold color field"},
    {"start": 24, "end": 72, "scene": "resonance", "relation": "ostinato advances standing-wave nodes; harmony turns emerald into olive and bronze"},
    {"start": 72, "end": 120, "scene": "tide", "relation": "violin opens broad color tides with persistent decaying gold trails"},
    {"start": 120, "end": 168, "scene": "interference", "relation": "suspended middle unfolds slow interference fringes with local note-led ripples"},
    {"start": 168, "end": 216, "scene": "refraction", "relation": "crescendo opens curved refracted fans with melody-driven color and width"},
    {"start": 216, "end": 288, "scene": "living_glass", "relation": "broad harmonic color waves, deep-bell ripples and moving dark apertures converge"},
    {"start": 288, "end": 349.2, "scene": "afterimage", "relation": "phrase gaps drain a final color tide; last chord diffuses into five warm embers"},
]
# A recurring harmonic cycle changes the color relationship every two bars.
# Greens / olives / gold / bronze / candlelight; no cyan-magenta passage.
HARMONIES = [
    ((6,155,33),(233,164,29),(132,85,16)),
    ((56,142,22),(217,173,57),(152,107,23)),
    ((27,125,20),(208,133,26),(151,82,14)),
    ((9,101,25),(239,164,30),(146,89,16)),
    ((11,156,41),(197,146,40),(120,78,15)),
    ((7,169,35),(242,178,36),(150,103,20)),
    ((66,139,20),(223,146,27),(169,96,16)),
    ((8,113,27),(230,163,37),(132,83,16)),
]
MELODY_CUES = [(0.0, 65), (1.0, 64), (1.5, 65), (2.0, 62), (3.0, 65), (4.0, 64), (4.5, 65), (5.0, 62), (6.0, 65), (7.0, 64), (7.5, 65), (8.0, 62), (9.0, 65), (10.0, 64), (10.5, 65), (11.0, 62), (12.0, 77), (13.0, 76), (13.5, 77), (14.0, 74), (15.0, 77), (16.0, 76), (16.5, 77), (17.0, 74), (18.0, 77), (19.0, 76), (19.5, 77), (20.0, 74), (21.0, 77), (22.0, 76), (22.5, 77), (23.0, 74), (24.0, 65), (24.0, 77), (25.0, 64), (25.0, 76), (25.5, 65), (25.5, 77), (26.0, 62), (26.0, 74), (27.0, 65), (27.0, 77), (28.0, 64), (28.0, 76), (28.5, 65), (28.5, 77), (29.0, 62), (29.0, 74), (30.0, 65), (30.0, 77), (31.0, 64), (31.0, 76), (31.5, 65), (31.5, 77), (32.0, 62), (32.0, 74), (33.0, 65), (33.0, 77), (34.0, 64), (34.0, 76), (34.5, 65), (34.5, 77), (35.0, 62), (35.0, 74), (36.0, 65), (36.0, 77), (37.0, 64), (37.0, 76), (37.5, 65), (37.5, 77), (38.0, 62), (38.0, 74), (39.0, 65), (39.0, 77), (40.0, 64), (40.0, 76), (40.5, 65), (40.5, 77), (41.0, 62), (41.0, 74), (42.0, 65), (42.0, 77), (43.0, 64), (43.0, 76), (43.5, 65), (43.5, 77), (44.0, 62), (44.0, 74), (45.0, 65), (45.0, 77), (46.0, 64), (46.0, 76), (46.5, 65), (46.5, 77), (47.0, 62), (47.0, 74), (48.0, 65), (48.0, 77), (49.0, 64), (49.0, 76), (49.5, 65), (49.5, 77), (50.0, 62), (50.0, 74), (51.0, 65), (51.0, 77), (52.0, 64), (52.0, 76), (52.5, 65), (52.5, 77), (53.0, 62), (53.0, 74), (54.0, 65), (54.0, 77), (55.0, 64), (55.0, 76), (55.5, 65), (55.5, 77), (56.0, 62), (56.0, 74), (57.0, 65), (57.0, 77), (58.0, 64), (58.0, 76), (58.5, 65), (58.5, 77), (59.0, 62), (59.0, 74), (60.0, 65), (60.0, 77), (61.0, 64), (61.0, 76), (61.5, 65), (61.5, 77), (62.0, 62), (62.0, 74), (63.0, 65), (63.0, 77), (64.0, 64), (64.0, 76), (64.5, 65), (64.5, 77), (65.0, 62), (65.0, 74), (66.0, 65), (66.0, 77), (67.0, 64), (67.0, 76), (67.5, 65), (67.5, 77), (68.0, 62), (68.0, 74), (69.0, 65), (69.0, 77), (70.0, 64), (70.0, 76), (70.5, 65), (70.5, 77), (71.0, 62), (71.0, 74), (72.0, 81), (73.0, 79), (73.5, 81), (74.0, 77), (75.0, 81), (76.0, 79), (76.5, 81), (77.0, 77), (78.0, 82), (79.0, 81), (79.5, 79), (80.0, 77), (81.0, 81), (82.0, 79), (82.5, 76), (83.0, 73), (84.0, 86), (85.0, 86), (85.5, 86), (86.0, 84), (86.5, 82), (87.0, 81), (88.0, 81), (88.5, 81), (89.0, 79), (89.5, 77), (90.0, 79), (91.0, 79), (91.5, 79), (92.0, 81), (92.5, 79), (93.0, 76), (94.0, 76), (94.5, 76), (95.0, 73), (95.5, 73), (96.0, 81), (97.0, 79), (97.5, 81), (98.0, 77), (99.0, 81), (100.0, 79), (100.5, 81), (101.0, 77), (102.0, 82), (103.0, 81), (103.5, 79), (104.0, 77), (105.0, 81), (106.0, 79), (106.5, 76), (107.0, 73), (108.0, 86), (109.0, 86), (109.5, 86), (110.0, 84), (110.5, 82), (111.0, 81), (112.0, 81), (112.5, 81), (113.0, 79), (113.5, 77), (114.0, 79), (115.0, 79), (115.5, 79), (116.0, 81), (116.5, 79), (117.0, 76), (118.0, 76), (118.5, 76), (119.0, 73), (119.5, 73), (120.0, 65), (121.0, 64), (121.5, 65), (122.0, 62), (123.0, 65), (124.0, 64), (124.5, 65), (125.0, 62), (126.0, 65), (127.0, 64), (127.5, 65), (128.0, 62), (129.0, 65), (130.0, 64), (130.5, 65), (131.0, 62), (132.0, 65), (133.0, 64), (133.5, 65), (134.0, 62), (135.0, 65), (136.0, 64), (136.5, 65), (137.0, 62), (138.0, 65), (139.0, 64), (139.5, 65), (140.0, 62), (141.0, 65), (142.0, 64), (142.5, 65), (143.0, 62), (144.0, 65), (145.0, 64), (145.5, 65), (146.0, 62), (147.0, 65), (148.0, 64), (148.5, 65), (149.0, 62), (150.0, 65), (151.0, 64), (151.5, 65), (152.0, 62), (153.0, 65), (154.0, 64), (154.5, 65), (155.0, 62), (156.0, 65), (157.0, 64), (157.5, 65), (158.0, 62), (159.0, 65), (160.0, 64), (160.5, 65), (161.0, 62), (162.0, 65), (163.0, 64), (163.5, 65), (164.0, 62), (165.0, 65), (166.0, 64), (166.5, 65), (167.0, 62), (168.0, 65), (169.0, 64), (169.5, 65), (170.0, 62), (171.0, 65), (172.0, 64), (172.5, 65), (173.0, 62), (174.0, 65), (175.0, 64), (175.5, 65), (176.0, 62), (177.0, 65), (178.0, 64), (178.5, 65), (179.0, 62), (180.0, 65), (181.0, 64), (181.5, 65), (182.0, 62), (183.0, 65), (184.0, 64), (184.5, 65), (185.0, 62), (186.0, 65), (187.0, 64), (187.5, 65), (188.0, 62), (189.0, 65), (190.0, 64), (190.5, 65), (191.0, 62), (192.0, 65), (193.0, 64), (193.5, 65), (194.0, 62), (195.0, 65), (196.0, 64), (196.5, 65), (197.0, 62), (198.0, 65), (199.0, 64), (199.5, 65), (200.0, 62), (201.0, 65), (202.0, 64), (202.5, 65), (203.0, 62), (204.0, 65), (205.0, 64), (205.5, 65), (206.0, 62), (207.0, 65), (208.0, 64), (208.5, 65), (209.0, 62), (210.0, 65), (211.0, 64), (211.5, 65), (212.0, 62), (213.0, 65), (214.0, 64), (214.5, 65), (215.0, 62), (216.0, 81), (217.0, 79), (217.5, 81), (218.0, 77), (219.0, 81), (220.0, 79), (220.5, 81), (221.0, 77), (222.0, 82), (223.0, 81), (223.5, 79), (224.0, 77), (225.0, 81), (226.0, 79), (226.5, 76), (227.0, 73), (228.0, 86), (229.0, 86), (229.5, 86), (230.0, 84), (230.5, 82), (231.0, 81), (232.0, 81), (232.5, 81), (233.0, 79), (233.5, 77), (234.0, 79), (235.0, 79), (235.5, 79), (236.0, 81), (236.5, 79), (237.0, 76), (238.0, 76), (238.5, 76), (239.0, 73), (239.5, 73), (240.0, 81), (241.0, 79), (241.5, 81), (242.0, 77), (243.0, 81), (244.0, 79), (244.5, 81), (245.0, 77), (246.0, 82), (247.0, 81), (247.5, 79), (248.0, 77), (249.0, 81), (250.0, 79), (250.5, 76), (251.0, 73), (252.0, 86), (253.0, 86), (253.5, 86), (254.0, 84), (254.5, 82), (255.0, 81), (256.0, 81), (256.5, 81), (257.0, 79), (257.5, 77), (258.0, 79), (259.0, 79), (259.5, 79), (260.0, 81), (260.5, 79), (261.0, 76), (262.0, 76), (262.5, 76), (263.0, 73), (263.5, 73), (264.0, 81), (265.0, 79), (265.5, 81), (266.0, 77), (267.0, 81), (268.0, 79), (268.5, 81), (269.0, 77), (270.0, 82), (271.0, 81), (271.5, 79), (272.0, 77), (273.0, 81), (274.0, 79), (274.5, 76), (275.0, 73), (276.0, 86), (277.0, 86), (277.5, 86), (278.0, 84), (278.5, 82), (279.0, 81), (280.0, 81), (280.5, 81), (281.0, 79), (281.5, 77), (282.0, 79), (283.0, 79), (283.5, 79), (284.0, 81), (284.5, 79), (285.0, 76), (286.0, 76), (286.5, 76), (287.0, 73), (287.5, 73), (288.0, 77), (289.0, 76), (289.5, 77), (290.0, 74), (291.0, 77), (292.0, 76), (292.5, 77), (293.0, 74), (294.0, 77), (295.0, 76), (295.5, 77), (296.0, 74), (300.0, 77), (301.0, 76), (301.5, 77), (302.0, 74), (303.0, 77), (304.0, 76), (304.5, 77), (305.0, 74), (306.0, 77), (307.0, 76), (307.5, 77), (308.0, 74), (312.0, 77), (313.0, 76), (313.5, 77), (314.0, 74), (315.0, 77), (316.0, 76), (316.5, 77), (317.0, 74), (318.0, 77), (319.0, 76), (319.5, 77), (320.0, 74), (324.0, 77), (325.0, 76), (325.5, 77), (326.0, 74), (327.0, 77), (328.0, 76), (328.5, 77), (329.0, 74), (330.0, 77), (331.0, 76), (331.5, 77), (332.0, 74), (333.0, 74)]

def smooth(v):
    v = np.clip(v, 0, 1)
    return v*v*(3-2*v)


def onset_index(b,right=True):
    # Binary search the literal cue list without allocating a large array on
    # every color/motion lookup. Right/left semantics match searchsorted.
    low=0
    high=len(MELODY_CUES)
    while low<high:
        middle=(low+high)//2
        at=MELODY_CUES[middle][0]
        if at<b or (right and at==b):
            low=middle+1
        else:
            high=middle
    return low


def note_state(b):
    i = max(0,onset_index(b+1e-7)-1)
    at,pitch = MELODY_CUES[i]
    previous = MELODY_CUES[max(0,i-1)][1]
    # Color is a phrase-wide expressive change, never a fixed note/pixel map.
    tone = {2: .08, 4: .43, 5: .78, 7: .26, 9: .93, 10: .56, 0: .35, 1: .6}
    a,bias = tone.get(previous%12,.5),tone.get(pitch%12,.5)
    k = smooth((b-at)/.32)
    return i, b-at, a*(1-k)+bias*k


def palette(b):
    index = int(max(0,b)//6)%8
    k = smooth((b%6)/1.1)
    colors = np.array(HARMONIES[(index-1)%8],float)*(1-k)+np.array(HARMONIES[index],float)*k
    # Continuous within-phrase register development, drawn from actual lead cues.
    _,_,tone = note_state(b)
    warmth = .13 + tone*.24
    colors[0] = colors[0]*(1-warmth)+colors[2]*warmth
    if 120<=b<168:
        colors *= .80
    return colors


def feather(x,center,width):
    return np.exp(-((x-center)/max(width,.0001))**4)


def color_field(x,colors,mix):
    mix = np.clip(mix,0,1)[:,None]
    return np.array(colors[0])*(1-mix)+np.array(colors[1])*mix


def layer(out,shape,color,amount=1):
    candidate=np.clip(shape,0,1)[:,None]*color*amount
    # Smooth blend near crossings, retain dynamic range and whole-color identity.
    old=np.max(out,axis=1)
    new=np.max(candidate,axis=1)
    mix=smooth((new-old+9)/18)[:,None]
    out[:]=out*(1-mix)+candidate*mix


def attack(b):
    p = b % 3
    times = [0, 1, 1.5, 2]
    # Upper development's five-note bars.
    bar = int(b // 3)
    if (24 <= bar < 40 or 72 <= bar < 96) and bar % 8 >= 4:
        times = [0, 1, 1.5, 2, 2.5]
    last = 0
    step = 0
    for i, at in enumerate(times):
        if p >= at:
            last, step = at, i
    age = p - last
    extra = 0
    for start, end in ((24, 40), (72, 96)):
        count = max(0, min(bar, end) - start)
        extra += (count // 8) * 4 + max(0, count % 8 - 4)
    travel = (bar * 4 + extra + step + smooth(age / .22))
    return travel, np.exp(-age / .22), age


def scene(index,b,x,n,colors):
    out=np.zeros((n,3))
    travel,hit,age=attack(b)
    cue,elapsed,tone=note_state(b)
    path=1-abs((travel/15)%2-1)
    beat=b%3
    down=np.exp(-beat/.38)
    # The wave phase accelerates at the same authored note positions as before.
    phase=travel*.32
    flow=.5+.5*np.sin(x*6.283-phase*.43)
    chroma=color_field(x,colors,.12+.7*flow+.16*tone)
    if index==0:
        # Articulation on a continuous pool of light, rather than outlined gates.
        reveal=smooth(b/18)
        shape=feather(x,path,.055+.11*reveal)
        layer(out,shape,chroma,.28+.25*reveal)
        layer(out,feather(x,path,max(.012,1/n)),colors[1],.63+.26*hit)
        for j in range(3):
            center=.16+j*.34+.035*np.sin(b*.17+j)
            layer(out,feather(x,center,.035),colors[0],.22*reveal)
    elif index==1:
        # Resonance: standing and traveling waves have different velocities.
        a=np.sin(x*9.425-phase*.24)**2
        c=np.sin(x*6.283+phase*.17)**2
        shape=(a*c)**.65
        layer(out,shape,chroma,.61)
        radius=.04+beat*.12
        ripple=feather(x,.5-radius,.022)+feather(x,.5+radius,.022)
        layer(out,ripple,colors[1],.65*down)
        layer(out,feather(x,path,.014),colors[1],.45*hit)
    elif index==2:
        # A broad legato color tide: no rectangular edge or repeated gate.
        tide=(.5+.5*np.sin(x*12.566-phase*.46))**1.7
        layer(out,tide,chroma,.69)
        # Previous attacks leave actual decaying spatial afterimages.
        for j in range(4):
            k=cue-j
            if k>=0:
                at,pitch=MELODY_CUES[k]
                since=b-at
                if 0<=since<3:
                    center=(k*.117+since*.11)%1
                    trail=feather(x,center,.025+.035*since)
                    layer(out,trail,colors[1] if j%2==0 else colors[2],.78*np.exp(-since/1.1))
    elif index==3:
        # Slow interference makes color islands appear, join and dissolve.
        a=.5+.5*np.sin(x*15.708+b*.13)
        c=.5+.5*np.sin(x*18.85-b*.11)
        shape=(a*c)**1.25
        layer(out,shape,chroma,.52)
        center=.5+.38*np.sin(b*.13)
        radius=elapsed*.16
        ripple=np.exp(-((np.abs(x-center)-radius)/.038)**2)
        layer(out,ripple,colors[1],.44*np.exp(-elapsed/.7))
    elif index==4:
        growth=smooth((b-168)/48)
        # Curved fans and refraction; continuous widths replace hard moving blocks.
        curvature=x*x*12.566
        fold=.5+.5*np.cos(curvature-phase*.33)
        envelope=np.sin(np.pi*x)**.45
        shape=fold**(2.3-growth)*envelope
        layer(out,shape,chroma,.55+.25*growth)
        for side in (-1,1):
            center=.5+side*(.06+.36*abs(np.sin(phase*.13)))
            layer(out,feather(x,center,.025+.04*growth),colors[1],.58)
        layer(out,feather(x,path,.015),colors[2],.45*hit)
    elif index==5:
        # Harmony is the flowing glass itself: luminous bands change internal hue.
        primary=.5+.5*np.sin(x*18.85-phase*.48)
        secondary=.5+.5*np.cos(x*12.566+phase*.19)
        shape=primary**1.35*(.38+.62*secondary)
        blend=.12+.76*(.5+.5*np.sin(x*9.425+phase*.21+tone*1.5))
        layer(out,shape,color_field(x,colors,blend),.90)
        q=b%12
        radius=q*.13
        ring=np.exp(-((np.abs(x-.5)-radius)/(.025+.01*q))**2)
        layer(out,ring,(204,154,53),.8*np.exp(-q/1.25))
        # A crisp foreground landing retains rhythmic articulation in the fluid field.
        layer(out,feather(x,path,.014),colors[1],.69*hit)
        aperture=1-.94*feather(x,(b*.044)%1,.055)
        out*=aperture[:,None]
    else:
        if b<333:
            gate=1-smooth((b%12-8.6)/1.2)
            tide=(.5+.5*np.sin(x*6.283-phase*.28))**2
            layer(out,tide,chroma,.37*gate)
            layer(out,feather(x,path,.035),colors[1],(.42+.22*hit)*gate)
        else:
            since=b-333
            radius=.055+.055*min(since,5)
            for j in range(5):
                layer(out,feather(x,.5+(j-2)*radius,.016+.003*since),
                      (202,151,60) if j%2==0 else colors[0],np.exp(-since/3.7))
    return out


def motion_render(t,dt,n,sdk,params):
    b=max(0,t*2.2)
    if t>=MUSICAL_CONTEXT['duration']:
        return np.zeros((n,3),np.uint8)
    x=np.linspace(0,1,n)
    colors=palette(b)
    boundaries=[0,24,72,120,168,216,288]
    index=0
    for j in range(1,len(boundaries)):
        if b>=boundaries[j]:
            index=j
    out=scene(index,b,x,n,colors)
    if index>0 and b<boundaries[index]+3:
        k=smooth((b-boundaries[index])/3)
        out=scene(index-1,b,x,n,colors)*(1-k)+out*k
    fade=min(1,t/.9,max(0,(MUSICAL_CONTEXT['duration']-t)/4))
    return np.clip(out*fade*params.get('glow',1),0,255).astype(np.uint8)


# Authored color moods follow actual lead entrances, eight-bar phrases, high runs,
# suspended middle, three large returns, and the final tonic chord.
COLOR_SCORE = [
    {'beat': 0, 'mood': 'Distant bells', 'colors': [(13, 33, 174), (240, 162, 38), (136, 159, 243)], 'lch': [(0.36871401, 0.21524042, -1.64432528), (0.77074595, 0.15499229, 1.26181498), (0.71941852, 0.12542978, -1.54761616)]},
    {'beat': 12, 'mood': 'First light', 'colors': [(4, 138, 74), (248, 162, 32), (221, 94, 33)], 'lch': [(0.55598732, 0.1406966, 2.67849016), (0.7798334, 0.1617682, 1.21981853), (0.63461366, 0.17356815, 0.74182447)]},
    {'beat': 24, 'mood': 'Emerald mechanism', 'colors': [(5, 167, 57), (239, 181, 38), (159, 18, 43)], 'lch': [(0.63451732, 0.19039043, 2.55549013), (0.80520157, 0.1567771, 1.46169227), (0.45191241, 0.17110244, 0.3475492)]},
    {'beat': 48, 'mood': 'Copper and peacock', 'colors': [(5, 133, 171), (232, 112, 29), (155, 42, 195)], 'lch': [(0.57533838, 0.1100576, -2.32188915), (0.67639734, 0.17149685, 0.85258835), (0.5307123, 0.2277751, -0.78332125)]},
    {'beat': 72, 'mood': 'Coral over ultramarine', 'colors': [(27, 40, 211), (244, 94, 76), (243, 189, 52)], 'lch': [(0.42546841, 0.24863614, -1.62083561), (0.67396407, 0.18773012, 0.51756897), (0.82547623, 0.15486738, 1.4918119)]},
    {'beat': 84, 'mood': 'High violin: ruby and opal', 'colors': [(151, 14, 47), (144, 191, 226), (230, 154, 51)], 'lch': [(0.43510171, 0.16595625, 0.29028614), (0.78371629, 0.07055763, -2.07715467), (0.74528656, 0.14403751, 1.21433177)]},
    {'beat': 96, 'mood': 'Second violin phrase: saffron and cobalt', 'colors': [(19, 71, 216), (248, 176, 21), (103, 24, 183)], 'lch': [(0.47363085, 0.22662358, -1.67505494), (0.80494374, 0.16417397, 1.36741087), (0.43988217, 0.21909639, -1.07122161)]},
    {'beat': 108, 'mood': 'Descending answer', 'colors': [(113, 29, 173), (220, 89, 40), (11, 162, 108)], 'lch': [(0.4470612, 0.20783333, -0.95380604), (0.62684558, 0.17520729, 0.68628344), (0.62960388, 0.13922327, 2.80181627)]},
    {'beat': 120, 'mood': 'Suspended indigo', 'colors': [(42, 33, 144), (143, 168, 186), (193, 129, 63)], 'lch': [(0.34726358, 0.17221188, -1.46322295), (0.71855273, 0.03826673, -2.10500418), (0.6563145, 0.11378617, 1.12090282)]},
    {'beat': 144, 'mood': 'Opal recollection', 'colors': [(22, 133, 117), (168, 132, 194), (232, 178, 115)], 'lch': [(0.55500621, 0.09574626, 3.14033419), (0.66986161, 0.09769957, -0.86550136), (0.79950447, 0.10185685, 1.21835832)]},
    {'beat': 168, 'mood': 'Copper rising', 'colors': [(3, 151, 71), (230, 113, 25), (175, 22, 38)], 'lch': [(0.59180003, 0.16012972, 2.62758779), (0.67488008, 0.1697185, 0.8768562), (0.48411558, 0.18373581, 0.41200224)]},
    {'beat': 192, 'mood': 'Scarlet tension', 'colors': [(29, 43, 183), (229, 36, 28), (249, 173, 26)], 'lch': [(0.39755341, 0.21369299, -1.60395811), (0.59161838, 0.22502249, 0.50450178), (0.80066296, 0.16335293, 1.32746144)]},
    {'beat': 216, 'mood': 'First return: ruby glass', 'colors': [(8, 157, 68), (232, 28, 53), (239, 189, 93)], 'lch': [(0.60839893, 0.16960774, 2.60094289), (0.59546041, 0.22913332, 0.40733876), (0.82482457, 0.12706922, 1.4256877)]},
    {'beat': 240, 'mood': 'Second return: cobalt fire', 'colors': [(19, 58, 216), (248, 116, 30), (155, 190, 224)], 'lch': [(0.45272976, 0.24009533, -1.65592118), (0.70517822, 0.18370003, 0.82616958), (0.78761485, 0.06160117, -1.95717586)]},
    {'beat': 264, 'mood': 'Last ascent: violet and sunlight', 'colors': [(104, 25, 203), (246, 184, 34), (100, 193, 36)], 'lch': [(0.46084613, 0.2374755, -1.14482655), (0.81819503, 0.16141996, 1.44498557), (0.72531, 0.20312426, 2.37673815)]},
    {'beat': 276, 'mood': 'Crowning phrase', 'colors': [(169, 32, 76), (239, 160, 36), (50, 135, 223)], 'lch': [(0.48633312, 0.17255361, 0.14410398), (0.76585936, 0.15518925, 1.2515914), (0.61631716, 0.15569272, -1.87614651)]},
    {'beat': 288, 'mood': 'Receding azure', 'colors': [(9, 100, 164), (234, 150, 63), (137, 79, 182)], 'lch': [(0.49029882, 0.1270552, -1.961712), (0.74376997, 0.1417752, 1.10079934), (0.54119438, 0.16170923, -0.90957685)]},
    {'beat': 312, 'mood': 'Remembered emerald', 'colors': [(10, 129, 73), (218, 151, 53), (130, 72, 145)], 'lch': [(0.53092326, 0.12898197, 2.70147983), (0.72597106, 0.13547778, 1.261587), (0.5006008, 0.12821212, -0.71366002)]},
    {'beat': 333, 'mood': 'Final chord: pearl and ember', 'colors': [(31, 111, 137), (235, 181, 110), (167, 58, 31)], 'lch': [(0.50659078, 0.08444479, -2.36688449), (0.80756168, 0.10855286, 1.27126011), (0.50059795, 0.14899014, 0.60930761)]},
]


def lch_blend(a,b,k):
    a=np.array(a,float)
    b=np.array(b,float)
    angle=(b[...,2]-a[...,2]+np.pi)%(2*np.pi)-np.pi
    k=np.array(k)
    return np.stack((a[...,0]*(1-k)+b[...,0]*k,
                     a[...,1]*(1-k)+b[...,1]*k,
                     a[...,2]+angle*k),axis=-1)


def color_tone(b):
    # Octave doublings share an onset; the previous color cue must come from
    # the preceding onset rather than the other note in that doubling.
    i=max(0,onset_index(b+1e-7)-1)
    at,pitch=MELODY_CUES[i]
    previous=max(0,onset_index(at,False)-1)
    tone={2:.08,4:.43,5:.78,7:.26,9:.93,10:.56,0:.35,1:.6}
    a=tone.get(MELODY_CUES[previous][1]%12,.5)
    target=tone.get(pitch%12,.5)
    k=smooth((b-at)/.32)
    return a*(1-k)+target*k


def expressive_palette(b):
    index=0
    for j in range(1,len(COLOR_SCORE)):
        if b>=COLOR_SCORE[j]['beat']:
            index=j
    target=np.array(COLOR_SCORE[index]['lch'])
    if index>0:
        k=smooth((b-COLOR_SCORE[index]['beat'])/3)
        target=lch_blend(COLOR_SCORE[index-1]['lch'],target,k)
    # The same four-note motif colors differently in each emotional setting.
    # A small bounded hue/chroma inflection evolves on the actual melodic cues.
    tone=color_tone(b)
    target[:,2]+=(tone-.5)*.35
    target[:,1]*=.88+.24*tone
    return target


def lch_to_rgb(lch):
    light=lch[...,0]
    a=lch[...,1]*np.cos(lch[...,2])
    b=lch[...,1]*np.sin(lch[...,2])
    l=(light+.3963377774*a+.2158037573*b)**3
    m=(light-.1055613458*a-.0638541728*b)**3
    s=(light-.0894841775*a-1.291485548*b)**3
    rgb=np.stack((4.0767416621*l-3.3077115913*m+.2309699292*s,
                  -1.2684380046*l+2.6097574011*m-.3413193965*s,
                  -.0041960863*l-.7034186147*m+1.707614701*s),axis=-1)
    rgb=np.maximum(rgb,0)
    rgb=np.where(rgb<=.0031308,12.92*rgb,1.055*np.power(rgb,1/2.4)-.055)
    # Normalize chromaticity separately from the approved intensity envelope.
    return np.clip(rgb/np.maximum(np.max(rgb,axis=-1,keepdims=True),1e-9),0,1)


def render(t,dt,n,sdk,params):
    motion=motion_render(t,dt,n,sdk,params)
    intensity=np.max(motion,axis=1).astype(float)
    if not np.any(intensity):
        return motion
    b=max(0,t*2.2)
    x=np.linspace(0,1,n)
    travel,_,_=attack(b)
    _,_,tone=note_state(b)
    # Existing field/head contrast carries hue roles, not fixed instrument regions.
    role=np.clip((motion[:,0].astype(float)/(motion[:,1].astype(float)+1)-.20)/1.35,0,1)
    drift=.5+.5*np.sin(x*6.283+travel*.067+tone*.7)
    position=np.clip(role*.67+drift*.33,0,1)
    palette=expressive_palette(b)
    # Three chromatic voices with angular interpolation: complementary colors
    # pass through saturated intermediate hues instead of a grey/brown midpoint.
    first=lch_blend(palette[0],palette[1],smooth(np.minimum(position*2,1)))
    second=lch_blend(palette[1],palette[2],smooth(np.maximum(position*2-1,0)))
    lch=np.where((position<=.5)[:,None],first,second)
    rgb=lch_to_rgb(lch)
    return np.rint(rgb*intensity[:,None]).astype(np.uint8)

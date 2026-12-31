"""Marine mammals: dolphins, whales, seals, sea lions, the walrus, the manatee, the sea otter. Pilot: the common
bottlenose dolphin.

The body is one moulded surface, like the fish generator's: a loft through cross-sections read off the model sheet
(the side view gives the back and belly, the top view the width), a beak lofted on its own and joined with a small
blend so the crease between the melon and the beak stays crisp, fins and flippers as thick plates with round rims,
and a mouth line, a chin and a blowhole on the head. A species preset (SHAPES) holds those numbers in model-sheet
pixels: the side view with x to the right and y down, the way a picture is read, and the top view's half widths.
The plan's length then scales them, so the plan's size wins.

Every model sheet shows its animal as a toy resting on a table, so a swimmer's belly and tail lie on the floor and
its tail stock droops. The plan's pose is a body straight and level in the water, so a preset's stations behind the
dorsal fin are not traced off the side view: they are the body lifted level, the back and belly running in long,
nearly straight lines from the deepest point into a thick tail stock that flows into the flukes, as the sheet's back
does. Parts there (the dorsal fin, the colour lines) are given on that level body.

Parts of the smooth union never lie almost on top of each other: where two surfaces nearly coincide, the union
flips between them and ripples (on the first build the beak and the melon's lower sides did, along the mouth, and
the ripples read as teeth). Each part either stands clearly proud of its neighbour or sits clearly inside it.

Countershading is painted by the angle round the body's axis rather than by height alone: each boundary is drawn as
a line on the side view, turned into an angle from the belly at every station, and cut crisply into the mesh. So a
pale throat is a bib between the flippers seen from the front, and a line on the flank, seen from the side.

Bones: root, spine.1-N (the body, front to back, from behind the head to the flukes; spine.1 is the only bone that
moves as well as turns), head (forward from the front of spine.1 to the tip of the beak), jaw, flukes, flipper.L/R
(hinged where the flipper leaves the body). Seals, sea lions, the walrus and the sea otter will add neck bones,
arm bones above flipper.L/R and hind flippers; whales and the manatee use the dolphin's set.
Clips: Swim (an up-and-down beat, loop), Idle (hovering, loop), Breach (a leap; dolphins, the orca, the humpback).

All coordinates are animal space (x the animal's left, y up, z forward), metres.
"""
import math
import os
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

from common import anim, materials, patterns, render, rig, shapes, util
from common import outline as outline_kit
from common.loft import fin, loft, pchip
from common.refine import refine
from common.rig import Chain
from common.sheets import find_views
from common.shapes import ellipsoid
from common.util import FPS, bl, log

OUTLINE_DEFAULT = False          # decided at Gate 1 (2026-12-31): no toon outline on any model
CLIPS = {"Swim": 1.0, "Idle": 4.0, "Breach": 3.0}
GAITS = {"Swim"}                 # a swim cycle can't start in the rest pose: it closes on itself instead
LOOPS = {"Swim", "Idle"}
STROUHAL = 0.27                  # toothed whales cruise at St 0.2-0.3, mean 0.27 (Rohr and Fish 2004)
GRAVITY = 9.81
# the model sheet's views, left to right: name, turntable angle (the animal faces the camera at 0), camera elevation;
# the marine mammals' sheets draw the top view head up
VIEWS = [("side", -90.0, 0.0), ("front", 0.0, 0.0), ("top", 180.0, 89.9), ("three-quarter", -38.0, 6.0)]

# ---------------------------------------------------------------- species shape presets
# Side-view pixels (x right = toward the tail, y down) of the model sheet, for an animal whose plan length (tip of
# the beak to the notch of the flukes) is `length` pixels. `centre` becomes the origin.
# `top` maps the top view onto the side view: a top-view row y_t lies at side-view x = x0 + (y_t - tip) * k, and its
# half widths are scaled by wk (the front view, drawn at the side view's scale, is that much wider than the top
# view). Body stations are (x, top, bottom) with the width read from the top view, or (x, top, bottom, half width)
# where the top view's outline belongs to something else (the beak, the flukes).

SHAPES = {
    "bottlenose-dolphin": dict(
        length=399.0, centre=(238.0, 396.0),
        grid=2.2, body_tris=6400, outline_tris=3000, outline_t=1.2, sigma=3.0, blend=16.0,
        top=dict(tip=200.0, x0=29.0, k=1.0445, wk=1.08,
                 widths=[(200, 7), (205, 16), (210, 20), (215, 24), (220, 26), (225, 28.5), (230, 30.5), (235, 32),
                         (240, 33.5), (245, 35.5), (250, 42), (255, 47), (260, 52), (265, 55.5), (270, 59),
                         (280, 64.5), (290, 69), (300, 73), (305, 75.5), (310, 77), (315, 78.5), (320, 79.5),
                         (330, 81), (340, 81.5), (350, 82.5), (360, 82.5), (370, 82), (380, 81), (390, 79.5),
                         (400, 78), (410, 76.5), (420, 74.5), (430, 71.5), (440, 68.5), (450, 65.5), (460, 61.5),
                         (470, 57), (480, 52), (490, 47), (500, 42), (510, 37), (520, 31), (530, 27)]),
        # the melon's front sits inside the beak below the crease (narrower, its bottom above the beak's) until the
        # throat takes over behind the mouth corner; deepest just behind the eyes and flippers; behind x = 220 the
        # back and belly are straight lines (the toy's tail lifted level) into a thick tail stock, which ends inside
        # the flukes' plate, centred on it, so its flat end never shows
        body=[(64, 410, 436, 8), (68, 397, 441, 20), (72, 384, 445, 28), (76, 372, 448, 34), (80, 362, 450, 38),
              (85, 353, 452, 44), (90, 344, 455, 51), (96, 338, 462.3, 57), (102, 333, 465, 61), (110, 326, 469),
              (120, 321, 474), (130, 317, 479), (140, 313, 484), (150, 311, 489), (165, 309, 496), (180, 308, 501),
              (200, 309, 504), (220, 311, 503), (240, 319.4, 494.6), (270, 332.1, 481.9), (300, 344.8, 469.2),
              (330, 357.4, 456.6), (360, 370.1, 443.9), (380, 378.6, 435.4, 26), (395, 384.9, 429.1, 20),
              (405, 392, 422, 14), (413, 398, 416, 9), (420, 403, 413, 5)],
        egg=0.05,
        # the beak: its own loft, joined to the melon with a small blend so the crease shows all round
        beak=[(24.5, 428.5, 431.5, 1.5), (25.5, 426, 434, 4), (27, 423, 436.2, 7), (29, 419, 438.2, 9.5),
              (32, 414, 440.6, 13), (35, 409.5, 442.8, 17), (40, 405, 446, 22), (45, 403, 448, 25.5),
              (50, 401, 450, 28), (60, 398, 452, 32.5), (70, 395, 455, 37), (80, 393, 457, 42.5), (88, 392, 459, 45),
              (96, 393, 456.5, 42), (104, 397, 453, 35)],
        beak_egg=0.12, crease=4.5,
        beak_tip=(28, 428),
        # spine joints on the body's axis, front to back (more of them in the tail stock, which does the bending)
        spine=[(150, 403), (195, 406), (240, 407), (280, 407), (315, 407), (345, 407), (370, 407), (392, 408)],
        fluke_tip=(442, 409),
        # the chin sits well inside the lower jaw and adds nothing to the surface: it only carries the jaw's weights
        jaw=((90, 440), (30, 438)), chin=dict(at=(54, 439), r=(13, 4, 19)),
        # the mouth line, tip to corner: a thin dark line, the dark upper beak above it and the pale lower jaw below
        mouth=dict(line=[(26, 427), (31, 427.6), (40, 428.6), (50, 429.8), (60, 431.0), (70, 432.0), (78, 432.3),
                         (85, 431.2), (91, 427.8)], width=1.6),
        blowhole=dict(x=128, r=(8.0, 5.0, 4.5)),       # a painted oval: a dimple this small came out faceted
        # sink: how deep the eye's centre sits under the surface (in radii); it looks along the surface normal plus
        # tilt, and is pushed that way by `push` radii
        eye=dict(at=(118, 411), r=15.5, sink=0.45, tilt=(0, 0.08, 0.32), push=0.2, highlight=(0.35, 0.6, 0.7),
                 cap=0.2),
        dorsal=dict(outline=[(212, 320), (218, 306), (225, 300), (235, 291), (250, 283), (265, 279), (280, 277),
                             (295, 277.5), (305, 279), (315, 282), (313, 287), (306, 292), (300, 299), (296, 309),
                             (293, 320), (292, 330), (295, 345), (260, 334), (230, 326)],
                    # the sheet's fin turned with the level body's back (degrees, rear down) about its leading root,
                    # and moved by `shift` px to sit on it
                    turn=5.0, pivot=(218, 306), shift=(0, 4.8),
                    core=8.5, edge=3.6, depth=14, k=6.0),
        # flukes: their top-view outline (half width from the midline, top-view row), left half from the root
        # round the tip to the notch; mirrored for the right
        flukes=dict(y=409, outline=[(0, 522), (14, 527), (25, 535), (32.5, 540), (40, 545), (47, 550), (53, 555),
                                    (57, 560), (61, 565), (64, 570), (66.5, 576), (68.5, 583), (69, 590), (68, 596),
                                    (65, 600.5), (61, 602), (55, 601), (40, 596.5), (22, 592.5), (9, 589.5),
                                    (3, 586), (0, 584.5)],
                    core=6.5, edge=2.8, depth=16, k=5.0),
        # flippers: base (x, y) and how far out from the midline (inside the body); direction (out, up, forward);
        # `face`: roughly which way the flat upper side faces (out, up, forward); outline (along, across) in the
        # flipper's own plane, across pointing back
        flipper=dict(base=(190, 462), out=66, dir=(49, -50, -26), face=(0.7, 0.7, 0.0),
                     outline=[(-12, -30), (6, -28), (24, -22), (42, -13), (58, -3), (70, 7), (76, 14), (74, 20),
                              (62, 22), (44, 24), (24, 27), (6, 30), (-12, 29)],
                     core=7.0, edge=3.2, depth=12, k=4.0),
        # countershading: lines on the side view from the mouth corner back; in front of the corner both follow the
        # mouth line. Dark above `dark`, pale below `pale`, light grey between. The dark line runs along the tail
        # stock's middle and drops off its underside at the flukes; the pale belly runs out before the tail stock.
        dark=[(100, 423), (110, 421), (120, 417), (130, 410), (140, 404), (160, 399), (190, 397), (230, 397),
              (260, 396), (285, 398), (305, 400), (330, 404), (350, 406), (370, 408), (385, 415), (395, 428),
              (403, 445)],
        pale=[(100, 430), (110, 433), (125, 440), (140, 452), (160, 465), (190, 478), (230, 485), (260, 480),
              (285, 471), (305, 462), (320, 458), (335, 458)],
        line_hex="#1d2126",               # the mouth line and the blowhole
        # swimming: the midline's heave envelope, (s, half the heave) in body lengths with s from the beak tip to
        # the fluke tips: least just behind the head, rising through the tail stock, and nearly level across the
        # flukes, so they tilt most mid-stroke rather than at the bottom of it; the body wave's length (body
        # lengths); how much of the heave and the pitching the front takes back as recoil (0-1); the flippers'
        # small steering moves (radians)
        swim=dict(h=[(0.0, 0.012), (0.25, 0.004), (0.5, 0.010), (0.65, 0.022), (0.75, 0.040), (0.85, 0.070),
                     (0.92, 0.088), (1.0, 0.098)], wavelength=1.0, recoil=(1.0, 0.6), flipper=(0.15, 0.05)),
        idle=dict(h=0.3, period=2.0, yaw=0.08, roll=0.14, bob=0.012),
        breach=dict(speed=5.0, exit=(0.85, 0.35, 5.0), dip=(0.35, -0.30), under=(2.35, -0.55), beat=0.42,
                    h=1.15),
        fin_limits={"flipper": dict(sweep=(-0.3, 0.75), lift=(-0.28, 0.22), feather=(-0.3, 0.3))},
    ),
}


def preset(plan):
    S = SHAPES[plan["id"]]
    return S, plan["size"]["length_m"] / S["length"]


# ---------------------------------------------------------------- the design: parts, bones, zones

class Design:
    pass


def design(plan):
    S, s = preset(plan)
    CX, CY = S["centre"]

    def P(x, y, out=0.0):
        """Model-sheet side-view pixels (and pixels out from the midline) -> animal space, metres."""
        return np.array([out, CY - y, CX - x], float) * s

    top = S["top"]

    def width(x):
        """Half width (px) at side-view x, read off the top view."""
        yt = top["tip"] + (x - top["x0"]) / top["k"]
        w = np.array(top["widths"], float)
        return float(np.interp(yt, w[:, 0], w[:, 1])) * top["wk"]

    def side_x(yt):
        return top["x0"] + (yt - top["tip"]) * top["k"]

    def station(st):
        x, t, b = st[:3]
        w = st[3] if len(st) > 3 else width(x)
        return ((CX - x) * s, (CY - t) * s, (CY - b) * s, w * s)

    d = Design()
    d.S, d.s, d.P = S, s, P
    spine = [f"spine.{i + 1}" for i in range(len(S["spine"]) - 1)]
    d.spine = spine
    joints = [P(*j) for j in S["spine"]]
    d.joints = joints
    tip = P(*S["beak_tip"])
    ftip = P(*S["fluke_tip"])
    d.beak_tip, d.fluke_tip = tip, ftip

    # bones -----------------------------------------------------------------
    bones = [dict(name="root", head=(0, 0, 0), tail=(0, 0, 10 * s), up=(0, 1, 0))]
    for i, name in enumerate(spine):
        bones.append(dict(name=name, head=joints[i], tail=joints[i + 1], parent=spine[i - 1] if i else "root",
                          connect=i > 0))
    bones += [dict(name="head", head=joints[0], tail=tip, parent=spine[0]),
              dict(name="jaw", head=P(*S["jaw"][0]), tail=P(*S["jaw"][1]), parent="head"),
              dict(name="flukes", head=joints[-1], tail=ftip, parent=spine[-1], connect=True)]

    # shape parts -----------------------------------------------------------
    chain = Chain([tip] + joints, ["head"] + spine, S["blend"] * s)
    body_st = [station(st) for st in S["body"]]
    beak_st = [station(st) for st in S["beak"]]
    body = loft("body", body_st, egg=S["egg"], bind=chain)
    beak = loft("beak", beak_st, egg=S["beak_egg"], k=S["crease"] * s, bind={"head": 1})
    c = S["chin"]
    chin = ellipsoid("chin", P(*c["at"]), np.array(c["r"], float) * s, bind={"jaw": 1})
    d.body_parts = [body, beak, chin]
    parts = [body, beak, chin]
    d.fins = []

    # dorsal fin: in the midline plane, its root riding the spine chain; turned and moved onto the level body's back
    f = S["dorsal"]
    a = math.radians(f["turn"])
    (px, py), (ox, oy) = f["pivot"], f["shift"]
    fx = [px + ox + (x - px) * math.cos(a) - (y - py) * math.sin(a) for x, y in f["outline"]]
    fy = [py + oy + (x - px) * math.sin(a) + (y - py) * math.cos(a) for x, y in f["outline"]]
    outline = [((CX - x) * s, (CY - y) * s) for x, y in zip(fx, fy)]
    dorsal = fin("dorsal", (0, 0, 0), (0, 0, 1), (0, 1, 0), outline, core=f["core"] * s, edge=f["edge"] * s,
                 depth=f["depth"] * s, k=f["k"] * s, bind=chain)
    d.fins.append(dorsal)
    parts.append(dorsal.part)

    # flukes: one horizontal plate (left half from the top view, mirrored), riding the last spine bone in front of
    # the fluke joint and the flukes bone behind it
    f = S["flukes"]
    half = [(u * top["wk"] * s, (CX - side_x(yt)) * s) for u, yt in f["outline"]]
    outline = half + [(-u, z) for u, z in half[::-1][1:-1]]
    yf = (CY - f["y"]) * s
    flukes = fin("flukes", (0, yf, 0), (1, 0, 0), (0, 0, 1), outline, core=f["core"] * s, edge=f["edge"] * s,
                 depth=f["depth"] * s, smooth=160, k=f["k"] * s,
                 bind=Chain([joints[-2], joints[-1], ftip], [spine[-1], "flukes"], S["blend"] * s))
    d.fins.append(flukes)
    parts.append(flukes.part)
    d.fluke_notch_z = (CX - side_x(f["outline"][-1][1])) * s

    # flippers: the left one from the preset, the right one mirrored. Each is hinged where its axis leaves the body.
    f = S["flipper"]
    u = np.array(f["dir"], float)
    u /= np.linalg.norm(u)
    n0 = np.array(f["face"], float)
    nrm = n0 - u * (n0 @ u)
    nrm /= np.linalg.norm(nrm)
    v = np.cross(nrm, u)
    outline = [(a * s, b * s) for a, b in f["outline"]]
    length = max(a for a, _ in f["outline"]) * s
    for side, m in (("L", 1.0), ("R", -1.0)):
        M = np.array([m, 1, 1])
        o = P(*f["base"], f["out"]) * M
        bone = f"flipper.{side}"
        hinge = surface_along(d.body_parts, o, u * M)
        if side == "L":
            # the flipper's three turns, as axes for the left one: `sweep` about the body's surface normal at the
            # hinge (the root slides round the body, so the flipper swings back along it; + is back), `lift` about
            # the body's long axis (+ raises it away from the belly), `feather` about its own span (+ leading edge up)
            nh = shapes.normals(d.body_parts, hinge[None, :])[0]
            if np.cross(nh, u)[2] > 0:
                nh = -nh
            d.flipper = dict(sweep=nh, lift=np.array([0.0, 0.0, 1.0]), feather=-u, hinge=hinge)
        bones.append(dict(name=bone, head=hinge, tail=o + u * M * length, parent=spine[0]))
        fn = fin(bone, o, u * M, v * M, outline, core=f["core"] * s, edge=f["edge"] * s, depth=f["depth"] * s,
                 k=f["k"] * s, bind={bone: 1})
        d.fins.append(fn)
        parts.append(fn.part)

    # blowhole: a dark oval on top of the head
    bh = S["blowhole"]
    bh_c = surface_along(d.body_parts, P(bh["x"], 380), (0, 1, 0))
    bh_r = np.array(bh["r"], float) * s
    d.parts = parts
    d.bones = bones
    d.bone_names = [b["name"] for b in bones]
    d.chain = chain

    # colour zones (negative inside) ------------------------------------------
    # a frame round the body's axis: centre height, half height and half width at every z, from the beak and body
    # stations; a point's angle from the belly round that frame decides its colour
    fr = sorted([st for st in beak_st if st[0] > body_st[2][0]] + body_st[2:], key=lambda t: t[0])
    # along the beak the frame is centred on the mouth line, so the line keeps its height round the tip too, where
    # an angle round a thin section would drop it to the section's middle
    mo = S["mouth"]
    mz = np.array([P(x, y)[2] for x, y in mo["line"]])[::-1]
    my = np.array([P(x, y)[1] for x, y in mo["line"]])[::-1]
    blend = 30 * s                         # behind the corner, ease back to the sections' own middles
    fr = [(z, t, b, w, util.lerp((t + b) / 2, float(np.interp(z, mz, my)),
                                 float(util.smoothstep(mz[0] - blend, mz[0], z)))) for z, t, b, w in fr]
    fz = np.array([t[0] for t in fr])
    fyc = np.array([t[4] for t in fr])
    fa = np.array([max(t[1] - c, c - t[2]) for t, c in zip(fr, fyc)])
    fw = np.array([t[3] for t in fr])

    def frame_at(z):
        return np.interp(z, fz, fyc), np.interp(z, fz, fa), np.interp(z, fz, fw)

    def angle(p):
        yc, a, w = frame_at(p[:, 2])
        return np.arctan2(np.abs(p[:, 0]) / w, -(p[:, 1] - yc) / a)

    def boundary(line):
        """A side-view line as (its angle from the belly at every z, its height at every z), both interpolated."""
        zs, th, ys = [], [], []
        for x, y in line:
            p = P(x, y)
            yc, a, _ = frame_at(np.array([p[2]]))
            zs.append(p[2])
            ys.append(p[1])
            th.append(float(np.arccos(np.clip(-(p[1] - yc[0]) / a[0], -1, 1))))
        o = np.argsort(zs)
        zs, th, ys = np.array(zs)[o], np.array(th)[o], np.array(ys)[o]
        return (lambda z: pchip(zs, th, np.clip(z, zs[0], zs[-1])),
                lambda z: pchip(zs, ys, np.clip(z, zs[0], zs[-1])))

    # the mouth is painted, not carved: a groove as fine as the mouth line is finer than the mesh, and came out as
    # jagged facets that looked like teeth
    dark_line = boundary(mo["line"] + S["dark"])
    pale_line = boundary([(x, y + mo["width"]) for x, y in mo["line"]] + S["pale"])
    z_corner = P(*mo["line"][-1])[2]

    def on_body(p):
        """Negative where the surface belongs to the body rather than to a fin or a flipper."""
        fins_d = np.min([f.part.fn(p) for f in d.fins], 0)
        return shapes.field(d.body_parts, p) - fins_d

    def zone(line):
        """Below a boundary line. Along the beak, where the frame is centred on the mouth line, the boundary is a
        plain height: an angle round a thin section jumps from 0 to 180 degrees straight ahead of its axis, which
        broke the mouth line at the tip of the beak."""
        th, yb = line

        def fn(p):
            z = p[:, 2]
            _, a, w = frame_at(z)
            by_angle = (angle(p) - th(z)) * (a + w) / 2
            by_height = p[:, 1] - yb(z)
            f = util.lerp(by_angle, by_height, util.smoothstep(mz[0] - blend, mz[0], z))
            return np.maximum(f, on_body(p))
        return fn

    bh_paint = ellipsoid("blowhole.paint", bh_c, bh_r)

    def mouth(p):
        return np.maximum(zone(dark_line)(p), z_corner - p[:, 2])

    hexes = [c["hex"] for c in plan["colours"]]
    # zones in painting order: (name, field, material name, colour); material 0 is colours[0], the dark back
    d.zones = [("light", zone(dark_line), "light", hexes[1]), ("mouth", mouth, "line", S["line_hex"]),
               ("pale", zone(pale_line), "pale", hexes[2]), ("blowhole", bh_paint.fn, "line", S["line_hex"])]
    d.angle, d.dark_line, d.pale_line, d.frame_at = angle, dark_line, pale_line, frame_at
    d.stations = body_st
    return d


def surface_along(parts, p, direction, reach=None):
    """Where the body's surface is met going from p (inside it) along `direction` (found by bisection), so a part
    placed from the side view lands exactly where the side view shows it."""
    p = np.asarray(p, float)
    u = np.asarray(direction, float)
    u = u / np.linalg.norm(u)
    lo, hi = 0.0, 0.1 if reach is None else reach
    while shapes.field(parts, (p + u * hi)[None, :])[0] < 0:
        hi *= 2
    for _ in range(40):
        mid = (lo + hi) / 2
        if shapes.field(parts, (p + u * mid)[None, :])[0] < 0:
            lo = mid
        else:
            hi = mid
    return p + u * (lo + hi) / 2


# ---------------------------------------------------------------- build

class Model:
    pass


def build(plan, with_outline=False):
    t0 = time.time()
    d = design(plan)
    S, s = d.S, d.s
    sid = plan["id"]
    coll = bpy.data.collections.new(sid)
    bpy.context.scene.collection.children.link(coll)

    # body surface
    V, F = shapes.body_mesh(d.parts, S["grid"] * s, S["body_tris"])
    Vsurf, Fsurf = V.copy(), F.copy()
    Mi = np.zeros(len(F), dtype=np.int64)
    onto = lambda q: shapes.project(d.parts, q, 2)                  # noqa: E731
    mat_names = ["body"]
    mat_hex = [plan["colours"][0]["hex"]]
    for name, fn, mat, h in d.zones:
        if mat not in mat_names:
            mat_names.append(mat)
            mat_hex.append(h)
        # a boundary's angle field bends where the frame changes from station to station: refine where it crosses
        V, F, Mi = refine(V, F, Mi, fn, onto, min_len=0.8 * s, tol=0.4 * s)
        V, F, Mi = patterns.paint(V, F, Mi, fn(V), mat_names.index(mat), project=onto)
        log(f"painted {name}: {len(F)} triangles")
    N = shapes.normals(d.parts, V)

    # eyes: inserted glossy domes with a painted highlight, mirrored so each catches the light from above and ahead
    e = S["eye"]
    eyes_V, eyes_F, eyes_N, eyes_M = [], [], [], []
    base = len(mat_names)
    for side in (1, -1):
        surf = surface_along(d.body_parts, d.P(*e["at"]), (1, 0, 0)) * np.array([side, 1, 1])
        ns = shapes.normals(d.parts, surf[None, :])[0]
        n = ns + np.array(e.get("tilt", (0, 0, 0)), float) * np.array([side, 1, 1])
        n /= np.linalg.norm(n)
        c = surf - ns * e["r"] * s * e["sink"] + (n - ns) * e["r"] * s * e.get("push", 0.0)
        hl = np.array(e["highlight"], float) * np.array([side, 1, 1])
        hl /= np.linalg.norm(hl)
        Ve, Fe, Ne = shapes.dome(c, e["r"] * s, n, rings=12, segments=30, extent=2.5)
        Me = np.full(len(Fe), base)
        Ve, Fe, Me = patterns.paint(Ve, Fe, Me, math.cos(e["cap"]) - ((Ve - c) / (e["r"] * s)) @ hl, base + 1)
        Ne = np.concatenate([Ne, (Ve[len(Ne):] - c) / (e["r"] * s)])
        eyes_F.append(Fe + len(V) + sum(len(v) for v in eyes_V))
        eyes_V.append(Ve)
        eyes_N.append(Ne / np.linalg.norm(Ne, axis=1, keepdims=True))
        eyes_M.append(Me)
    V_all = np.concatenate([V] + eyes_V)
    F_all = np.concatenate([F] + eyes_F)
    M_all = np.concatenate([Mi] + eyes_M)
    N_all = np.concatenate([N] + eyes_N)
    mats = [materials.vinyl(f"{sid}.{name}", h) for name, h in zip(mat_names, mat_hex)]
    mats += [materials.eye(f"{sid}.eye"), materials.vinyl(f"{sid}.eye.highlight", "#ffffff")]
    body = shapes.mesh_object(f"{sid}.body", V_all, F_all, M_all, N_all, mats, coll)

    # rig and skin
    arm = rig.make_armature(sid, d.bones, coll)
    W = rig.skin(d.parts, V, d.bone_names, S["sigma"] * s)
    We = np.zeros((len(V_all) - len(V), len(d.bone_names)))
    We[:, d.bone_names.index("head")] = 1
    m = Model()
    m.weights = rig.bind(body, arm, np.concatenate([W, We]), d.bone_names)
    meshes = [body]
    shell_obj = None
    if with_outline:
        Vo, Fo, Vs = outline_kit.shell(Vsurf, Fsurf, lambda q: shapes.normals(d.parts, q), S["outline_t"] * s,
                                       S["outline_tris"])
        omat = materials.outline(f"{sid}.outline")
        shell_obj = shapes.mesh_object(f"{sid}.outline", Vo, Fo, np.zeros(len(Fo), int),
                                       -shapes.normals(d.parts, Vs), [omat], coll)
        rig.bind(shell_obj, arm, rig.skin(d.parts, Vs, d.bone_names, S["sigma"] * s), d.bone_names)
        meshes.append(shell_obj)
    log(f"mesh and rig built in {time.time() - t0:.1f} s")

    m.design, m.armature, m.body, m.outline, m.meshes = d, arm, body, shell_obj, meshes
    m.rest_V = V_all
    m.speeds = {}
    m.actions = {}
    make_clips(m)
    log(f"{sid} built in {time.time() - t0:.1f} s")
    return m


# ---------------------------------------------------------------- posing

class Poser:
    def __init__(self, arm, d):
        self.skel = anim.Skeleton(arm)
        self.d = d
        self.names = set(d.bone_names)
        # the midline the swimming wave is laid on: beak tip, the spine joints, the fluke tips (rest, animal space)
        K = [d.beak_tip] + list(d.joints) + [d.fluke_tip]
        self.K = np.array(K)
        seg = np.linalg.norm(np.diff(self.K, axis=0), axis=1)
        self.L = float(seg.sum())
        self.sK = np.concatenate([[0.0], np.cumsum(seg)]) / self.L
        # mass along the body for the recoil: cross-section area of the frame at 80 points along the midline
        ss = np.linspace(0, 1, 80)
        self.ms = ss
        zs = np.interp(ss, self.sK, self.K[:, 2])
        yc, a, w = d.frame_at(zs)
        self.mz = zs
        self.mw = a * w
        # the body's centre of mass (rest), for turning the whole body
        self.cm = np.array([0.0, float((yc * self.mw).sum() / self.mw.sum()), float((zs * self.mw).sum() / self.mw.sum())])

    def midline(self, Y, recoil=(0.0, 0.0)):
        """Bone pitches (nose down +) and spine.1's lift that lay the body on vertical displacements Y(s) (metres, a
        function of s in 0..1 along the midline). recoil (heave, pitch) takes that share of the wave's net heave and
        net pitching back out, as the front of a swimming body does."""
        ys = Y(self.ms)
        mw = self.mw
        ybar = (ys * mw).sum() / mw.sum()
        zc = (self.mz * mw).sum() / mw.sum()
        dz = self.mz - zc
        beta = ((ys - ybar) * dz * mw).sum() / (dz * dz * mw).sum()
        yk = Y(self.sK) - recoil[0] * ybar - recoil[1] * beta * (self.K[:, 2] - zc)
        P = self.K.copy()
        P[:, 1] += yk

        def turn(a, b):
            """How far a bone from point a to point b pitches nose down (rad) when the points move to P."""
            r, q = self.K[b] - self.K[a], P[b] - P[a]
            return math.atan2(r[1], r[2]) - math.atan2(q[1], q[2])

        n = len(self.d.spine)
        A = [(turn(i + 1, i + 2) + math.pi) % (2 * math.pi) - math.pi for i in range(n)]   # spine.i, absolute
        Ah = (turn(1, 0) + math.pi) % (2 * math.pi) - math.pi
        Af = (turn(n + 1, n + 2) + math.pi) % (2 * math.pi) - math.pi
        rot = {self.d.spine[0]: A[0]}
        for i in range(1, n):
            rot[self.d.spine[i]] = A[i] - A[i - 1]
        rot["head"] = Ah - A[0]
        rot["flukes"] = Af - A[-1]
        return rot, float(yk[1])

    def pose(self, rot, move=(0, 0, 0)):
        """rot: {bone: (pitch, yaw, roll)} in animal axes, or for a flipper {sweep, lift, feather} (flippers() fills
        in both; the same numbers mean the mirrored move on each side); bones the species doesn't have are skipped.
        move: spine.1 offset (animal space, metres)."""
        sk = self.skel
        b = {}
        limits = self.d.S.get("fin_limits", {})
        for name, a in rot.items():
            if name not in self.names:
                continue
            if isinstance(a, dict):
                # clamped to limits measured by sweeping the flipper against the body
                lim = limits.get(name.split(".")[0], {})
                M = np.array([-1.0, 1.0, 1.0]) if name.endswith(".R") else None
                B = Matrix.Identity(4)
                for turn in ("sweep", "lift", "feather"):
                    x = a.get(turn, 0.0)
                    if turn in lim:
                        x = min(max(x, lim[turn][0]), lim[turn][1])
                    axis = self.d.flipper[turn]
                    axis = axis if M is None else -(M * axis)
                    B = B @ sk.rot(name, axis, x)
                b[name] = B
                continue
            b[name] = sk.pyr(name, *a)
        if any(abs(x) > 0 for x in move):
            r = sk.rest["spine.1"].to_3x3()
            b["spine.1"] = Matrix.Translation(r.inverted() @ Vector(bl(move))) @ b.get("spine.1", Matrix.Identity(4))
        return b


def flippers(rot, sweep=0.0, lift=0.0, feather=0.0, right=None):
    """Pose both flippers: sweep back along the body, lift away from the belly, feather (leading edge up), radians;
    `right` (sweep, lift, feather) when the right one moves differently. Each side moves as the other's mirror."""
    rot["flipper.L"] = dict(sweep=sweep, lift=lift, feather=feather)
    r = (sweep, lift, feather) if right is None else right
    rot["flipper.R"] = dict(sweep=r[0], lift=r[1], feather=r[2])


def pulse(t, a, b, rise, fall=None):
    """0 before a, eases to 1 over `rise`, holds, eases back to 0 ending at b over `fall`."""
    fall = rise if fall is None else fall
    if t <= a or t >= b:
        return 0.0
    return min(util.ease((t - a) / rise), util.ease((b - t) / fall))


def rx(a):
    """Rotation about the animal's x axis by a (nose down +), as pyr() turns a bone."""
    c, sn = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -sn], [0, sn, c]])


def hermite(keys, t):
    """Height and vertical speed at t on the cubic Hermite curve through keys [(t, y, vy)]."""
    for (t0, y0, v0), (t1, y1, v1) in zip(keys[:-1], keys[1:]):
        if t0 <= t <= t1:
            h = t1 - t0
            u = (t - t0) / h
            h00, h10, h01, h11 = 2 * u ** 3 - 3 * u ** 2 + 1, u ** 3 - 2 * u ** 2 + u, -2 * u ** 3 + 3 * u ** 2, u ** 3 - u ** 2
            d00, d10, d01, d11 = 6 * u ** 2 - 6 * u, 3 * u ** 2 - 4 * u + 1, -6 * u ** 2 + 6 * u, 3 * u ** 2 - 2 * u
            return (h00 * y0 + h10 * h * v0 + h01 * y1 + h11 * h * v1,
                    (d00 * y0 + d10 * h * v0 + d01 * y1 + d11 * h * v1) / h)
    t_last, y_last, v_last = keys[-1]
    return y_last, v_last


def make_clips(m):
    d = m.design
    S = d.S
    po = Poser(m.armature, d)
    L = po.L
    clips = {}
    sw = S["swim"]
    hs, hv = (np.array(v, float) for v in zip(*sw["h"]))

    def H(ss):
        return L * pchip(hs, hv, np.clip(ss, 0, 1))

    k = 2 * math.pi / sw["wavelength"]

    # Swim: dolphins and whales beat their flukes up and down. A wave runs down the body, growing toward the tail
    # (the envelope of measured dolphin kinematics: least just behind the head, most at the fluke tips, which travel
    # about a fifth of the body length); the front takes the recoil, so the body's centre of mass stays level. The
    # flukes pitch a quarter beat ahead of their heave, as a working fluke does. The flippers hold close and steer.
    T = CLIPS["Swim"]
    w = 2 * math.pi / T
    fr, tips = [], []
    fa, fp = sw["flipper"]
    for f in range(int(round(T * FPS)) + 1):
        t = f / FPS
        pitches, lift = po.midline(lambda ss: H(ss) * np.sin(w * t - k * ss), sw["recoil"])
        rot = {name: (a, 0, 0) for name, a in pitches.items()}
        flippers(rot, sweep=fa, lift=-fa, feather=fp * math.sin(w * t + 1.2))      # held close, steering
        fr.append(po.pose(rot, move=(0, lift, 0)))
    clips["Swim"] = fr
    for b in fr:
        P = po.skel.fk(b)
        tips.append(po.skel.tail(P, "flukes").z)          # Blender z is up
    m.tail_amplitude = max(tips) - min(tips)
    # cruising speed from the fluke beat (Strouhal number): frequency x the fluke tips' up-and-down travel / St
    m.speeds["Swim"] = (1 / T) * m.tail_amplitude / STROUHAL

    # Idle: hovering just under the surface. Two slow, gentle fluke strokes that ease in and out, the flippers
    # sculling in turn, a slow look to each side (head turn and a roll that lifts the other eye), and a small bob.
    # Every motion is zero at both ends of the clip, so it starts and ends in the rest pose and loops smoothly.
    I = S["idle"]
    T = CLIPS["Idle"]
    wi = 2 * math.pi / I["period"]
    fr = []
    for f in range(int(round(T * FPS)) + 1):
        t = f / FPS
        env = math.sin(math.pi * t / T) ** 2
        pitches, lift = po.midline(lambda ss: env * I["h"] * H(ss) * np.sin(wi * t - k * ss), sw["recoil"])
        rot = {name: (a, 0, 0) for name, a in pitches.items()}
        look = math.sin(2 * math.pi * t / T)
        p0 = rot[d.spine[0]]
        rot[d.spine[0]] = (p0[0], 0, I["roll"] * look)
        rot["head"] = (rot["head"][0], I["yaw"] * look, 0)
        scull = 0.12 * math.sin(2 * math.pi * 2 * t / T)
        lift_f = 0.06 * math.sin(2 * math.pi * t / T * 2)
        flippers(rot, sweep=0.08 * look, lift=lift_f, feather=scull, right=(-0.08 * look, lift_f, -scull))
        bob = I["bob"] * L * math.sin(2 * math.pi * t / T * 2)
        fr.append(po.pose(rot, move=(0, lift + bob, 0)))
    clips["Idle"] = fr

    # Breach: two hard strokes from a slight dip, a steep climb, a leap clear of the water (the centre of mass flies
    # a true parabola while the body turns to follow its path, nose up on the way out, level at the top, nose down
    # on the way back in), re-entry head first, a dive under and a gentle stroke back up to the start. The animal
    # keeps moving forward at the breach speed; the clip holds it in place, like the others.
    B = S["breach"]
    T = CLIPS["Breach"]
    v = B["speed"]
    te, ye, ve = B["exit"]
    tl = te + 2 * ve / GRAVITY
    keys0 = [(0.0, 0.0, 0.0), (B["dip"][0], B["dip"][1], 0.0), (te, ye, ve)]
    keys1 = [(tl, ye, -ve), (B["under"][0], B["under"][1], 0.0), (T, 0.0, 0.0)]
    m.breach = dict(exit=te, land=tl, apex=ye + ve * ve / (2 * GRAVITY), speed=v)
    h_joint = d.joints[0]
    c = po.cm
    wb = 2 * math.pi / B["beat"]
    fr = []
    for f in range(int(round(T * FPS)) + 1):
        t = f / FPS
        if t <= te:
            y, vy = hermite(keys0, t)
        elif t < tl:
            y, vy = ye + ve * (t - te) - GRAVITY / 2 * (t - te) ** 2, ve - GRAVITY * (t - te)
        else:
            y, vy = hermite(keys1, t)
        climb = math.atan2(vy, v)                      # nose up +: the body follows its path
        # strokes: hard ones from the start, done just before the exit so the body leaves the water straight; one
        # gentle one after the dive; none in the air
        power = pulse(t, 0.0, te - 0.04, 0.12, 0.2)
        after = pulse(t, tl + 0.25, T, 0.25, 0.35) * 0.45
        env = power + after
        ph = wb * t if t <= te else wb * 0.8 * (t - tl)
        pitches, lift = po.midline(lambda ss: env * B["h"] * H(ss) * np.sin(ph - k * ss), sw["recoil"])
        rot = {name: (a, 0, 0) for name, a in pitches.items()}
        # in the air: a slight arch, the flukes trailing; the head lifts out of the water and nods in again
        air = pulse(t, te - 0.05, tl + 0.1, 0.12, 0.15)
        for i, name in enumerate(d.spine[2:], 2):
            rot[name] = (rot[name][0] - 0.02 * air, 0, 0)
        rot["flukes"] = (rot["flukes"][0] + 0.08 * air * (-vy / ve), 0, 0)
        rot["head"] = (rot["head"][0] - 0.06 * air * (vy / ve), 0, 0)
        # flippers swept back against the body for the climb and the flight, out again as it slows under water
        tuck = pulse(t, 0.25, 2.7, 0.35, 0.4)
        flippers(rot, sweep=0.6 * tuck, lift=-0.2 * tuck)
        # the whole body turns about its centre of mass to follow the path, and the centre rises and falls on it
        a_b = -climb
        R = rx(a_b)
        p1 = rot[d.spine[0]]
        rot[d.spine[0]] = (p1[0] + a_b, 0, 0)
        move = (c - h_joint) + R @ (h_joint - c) + R @ np.array([0, lift, 0]) + np.array([0, y, 0])
        fr.append(po.pose(rot, move=tuple(move)))
    clips["Breach"] = fr
    m.speeds["Breach"] = v

    for name, frames in clips.items():
        m.actions[name] = anim.write_clip(m.armature, name, frames, loop=name in LOOPS)
    log(f"Swim fluke travel {m.tail_amplitude:.3f} m, cruising speed {m.speeds['Swim']:.2f} m/s; Breach apex "
        f"{m.breach['apex']:.2f} m, {m.breach['land'] - m.breach['exit']:.2f} s in the air at {v:.1f} m/s")


# ---------------------------------------------------------------- checks

def check_spec(plan, m):
    sz = plan["size"]

    def measure(g, world, allp):
        body = next(x for x in g.skinned_meshes() if x[1].endswith(".body"))
        Mw = world[body[0]]
        Pw = body[2] @ Mw[:3, :3].T + Mw[:3, 3]
        # a cetacean's length: tip of the upper jaw to the notch between the flukes, the rearmost point on the midline
        mid = np.abs(Pw[:, 0]) < 0.004 * sz["length_m"]
        return {"length_m": (Pw[:, 2].max() - Pw[mid, 2].min(), sz["length_m"]),
                "height_m": (Pw[:, 1].max() - Pw[:, 1].min(), sz["height_m"])}

    return dict(clips=CLIPS, gaits=GAITS, measure=measure, feet=[], facing=("head", "flukes"), swimmer=True)


def extra_checks(path, m, report):
    """Checks on the exported file, every frame of every clip skinned as an engine draws it: the flippers and flukes
    never pass into the body, and Swim beats up and down (no side-to-side swing) with a wave that grows toward the
    tail."""
    from common import glbcheck
    from mathutils import kdtree
    g = glbcheck.GLB(path)
    skin = g.json["skins"][0]
    names = np.array([g.nodes[k]["name"] for k in skin["joints"]])
    ibm = g.accessor(skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
    node = next(i for i, n in enumerate(g.nodes) if "mesh" in n and n.get("name", "").endswith(".body"))
    # the body's vertices once each (its primitives may share one vertex buffer), and its triangles
    acc, P0, J, W, tris = {}, [], [], [], []
    for prim in g.json["meshes"][g.nodes[node]["mesh"]]["primitives"]:
        at = prim["attributes"]
        if at["POSITION"] not in acc:
            acc[at["POSITION"]] = sum(len(p) for p in P0)
            P0.append(g.accessor(at["POSITION"]))
            J.append(g.accessor(at["JOINTS_0"]).astype(int))
            W.append(g.accessor(at["WEIGHTS_0"]))
        tris.append(g.accessor(prim["indices"]).astype(int).reshape(-1, 3) + acc[at["POSITION"]])
    P0, J, W, tris = np.concatenate(P0), np.concatenate(J), np.concatenate(W), np.concatenate(tris)
    Ph = np.c_[P0, np.ones(len(P0))]

    def posed(trs=None):
        world = g.world(trs)
        Mj = np.stack([world[k] @ ibm[i] for i, k in enumerate(skin["joints"])])
        out = np.zeros((len(P0), 4))
        for c in range(J.shape[1]):
            out += W[:, c:c + 1] * np.einsum("nij,nj->ni", Mj[J[:, c]], Ph)
        return out[:, :3]

    dom = names[J[np.arange(len(J)), W.argmax(1)]]
    fw = np.zeros(len(J))
    for c in range(J.shape[1]):
        fw += W[:, c] * np.isin(names[J[:, c]], ["flipper.L", "flipper.R", "flukes"])
    limbs = {"flipper.L": dom == "flipper.L", "flipper.R": dom == "flipper.R", "flukes": dom == "flukes"}
    body = fw < 0.02
    s = m.design.s

    def normals(P):
        a, b, c = P[tris[:, 0]], P[tris[:, 1]], P[tris[:, 2]]
        fn = np.cross(b - a, c - a)
        N = np.zeros_like(P)
        for k in range(3):
            np.add.at(N, tris[:, k], fn)
        return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)

    def depth(P, N):
        bi = np.nonzero(body)[0]
        kd = kdtree.KDTree(len(bi))
        for k, i in enumerate(bi):
            kd.insert(P[i], k)
        kd.balance()
        out = {}
        for name, sel in limbs.items():
            worst = 0.0
            for i in np.nonzero(sel)[0]:
                _, k, dist = kd.find(P[i])
                b = bi[k]
                dd = -float(np.dot(P[i] - P[b], N[b]))
                if dd > 0 and dist < 12 * s:
                    worst = max(worst, dd)
            out[name] = worst
        return out

    P0 = posed()
    base = depth(P0, normals(P0))
    limit = 0.004 * m.design.S["length"] * s
    for name, clip in g.clips().items():
        n = int(round(clip["duration"] * FPS))
        worst = {k: (0.0, 0) for k in limbs}
        for f in range(n + 1):
            P = posed(g.pose_at(clip, f / FPS))
            for k, v in depth(P, normals(P)).items():
                if v - base[k] > worst[k][0]:
                    worst[k] = (v - base[k], f)
        bad = max(v for v, _ in worst.values())
        report.check(f"{name}: flippers and flukes stay outside the body", bad <= limit,
                     ", ".join(f"{k} {v * 1000:.1f} mm (frame {f})" for k, (v, f) in worst.items())
                     + f"; limit {limit * 1000:.0f} mm")

    # Swim: side-to-side travel against up-and-down travel, and the heave along the body from the beak to the flukes
    clip = g.clips()["Swim"]
    n = int(round(clip["duration"] * FPS))
    frames = np.array([posed(g.pose_at(clip, f / FPS)) for f in range(n)])
    trunk = body | limbs["flukes"]                     # the flippers steer a little sideways, as they should
    side = float((frames[:, trunk, 0].max(0) - frames[:, trunk, 0].min(0)).max())
    up = float((frames[:, trunk, 1].max(0) - frames[:, trunk, 1].min(0)).max())
    report.check("Swim beats up and down, not side to side", side <= 0.02 * up,
                 f"body and flukes: largest up-and-down travel {up:.3f} m, side-to-side {side * 1000:.1f} mm")
    z = P0[:, 2]
    L = z.max() - z.min()
    heave = []
    for q in np.linspace(0.02, 0.98, 9):
        sel = (np.abs(z - (z.max() - q * L)) < 0.03 * L) & body | (np.abs(z - (z.max() - q * L)) < 0.03 * L) & limbs["flukes"]
        if sel.any():
            yy = frames[:, sel, 1].mean(1)
            heave.append((q, float(yy.max() - yy.min())))
    hv = [h for _, h in heave]
    k = int(np.argmin(hv))
    grows = all(hv[i + 1] >= hv[i] - 1e-4 for i in range(k, len(hv) - 1))
    report.check("Swim wave grows toward the tail", grows and hv[-1] > 3 * hv[0],
                 "heave " + ", ".join(f"{q:.2f}L {h * 1000:.0f} mm" for q, h in heave))
    for row in report.rows[-(len(g.clips()) + 2):]:
        print(f"  {'PASS' if row[1] else 'FAIL'}  {row[0]}: {row[2]}", flush=True)
    print("  ALL PASS" if report.ok else "  SOME CHECKS FAILED", flush=True)


# ---------------------------------------------------------------- pictures

def real_outline(plan):
    """Side-view outline of a real common bottlenose dolphin (facing +z) from typical proportions of its length L
    (tip of the upper jaw to the fluke notch): beak about 0.06 L, deepest at about a third of the length and about
    0.21 L deep, dorsal fin rising about 0.08 L from the middle of the back, tail stock about 0.05 L deep at the
    flukes (Fish 1993; NOAA species drawings). Points (z, y) in metres, z = 0 at the beak tip, y = 0 on the axis."""
    L = plan["size"]["length_m"]
    top = [(0.0, 0.0), (0.01, 0.012), (0.03, 0.018), (0.055, 0.022), (0.065, 0.03), (0.075, 0.05), (0.09, 0.068),
           (0.12, 0.085), (0.17, 0.1), (0.25, 0.11), (0.33, 0.114), (0.40, 0.112), (0.44, 0.14), (0.48, 0.17),
           (0.52, 0.188), (0.555, 0.192), (0.56, 0.185), (0.545, 0.16), (0.535, 0.125), (0.545, 0.103),
           (0.60, 0.09), (0.68, 0.07), (0.76, 0.05), (0.84, 0.032), (0.89, 0.022), (0.93, 0.012), (1.0, 0.005),
           (1.03, 0.0)]
    bottom = [(1.0, -0.005), (0.93, -0.012), (0.89, -0.02), (0.82, -0.03), (0.72, -0.047), (0.62, -0.066),
              (0.52, -0.083), (0.42, -0.094), (0.32, -0.097), (0.22, -0.088), (0.14, -0.068), (0.08, -0.046),
              (0.05, -0.032), (0.02, -0.018), (0.0, -0.006), (0.0, 0.0)]
    return [(-z * L, y * L) for z, y in top + bottom]


def project_view(Vb, ang, elev):
    """Screen (right, up) coordinates in metres of Blender points Vb once the turntable has turned by `ang` degrees
    and the camera looks down by `elev` degrees."""
    a, e = math.radians(ang), math.radians(elev)
    x = Vb[:, 0] * math.cos(a) - Vb[:, 1] * math.sin(a)
    y = Vb[:, 0] * math.sin(a) + Vb[:, 1] * math.cos(a)
    return x, y * math.sin(e) + Vb[:, 2] * math.cos(e)


def render_all(plan, m, report, args):
    t0 = time.time()
    sid = plan["id"]
    out = util.ensure_dir(os.path.join(util.RENDERS, sid))
    only = set(args.only.split(",")) if args.only else {"review", "gallery"}
    V = m.rest_V
    lift = float(-V[:, 1].min())                       # the origin is mid-body: rest the animal on the studio floor
    m.armature.location = (0, 0, lift)
    Vb = util.bl_np(V) + np.array([0, 0, lift])
    H = float(V[:, 1].max() - V[:, 1].min())
    R = float(np.linalg.norm(V - V.mean(0), axis=1).max())
    q = 0.4 if args.quick else 1.0
    studio = render.Studio(m.armature, m.meshes, R, H, samples=int(48 * q))
    if m.outline is not None:
        m.outline.hide_render = True
    L = float(V[:, 2].max() - V[:, 2].min())
    picks = {"Swim": 0.25, "Idle": 1.0, "Breach": 1.05}

    def clip_box(name, f):
        """Blender-space bounds of the skinned mesh at frame f of a clip (for framing the clip tiles)."""
        render.set_clip(m.armature, m.actions[name], f)
        dg = bpy.context.evaluated_depsgraph_get()
        ev = m.body.evaluated_get(dg)
        me = ev.to_mesh()
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", co)
        ev.to_mesh_clear()
        co = co.reshape(-1, 3) + np.array([0, 0, lift])
        return co.min(0), co.max(0)

    if "review" in only:
        sheet = render.load(os.path.join(util.REFERENCE, sid, "model-sheet.jpg"))
        sh, sw = sheet.shape[:2]
        boxes = find_views(sheet, len(VIEWS))
        if boxes is None:
            boxes = render.figures(sheet)
            if len(boxes) != len(VIEWS):
                log(f"could not split the sheet into {len(VIEWS)} views: spacing them evenly")
                boxes = [(int(sw * i / len(VIEWS)), int(sh * 0.3), int(sw * (i + 1) / len(VIEWS)), int(sh * 0.75))
                         for i in range(len(VIEWS))]
        side = boxes[0]
        ppm = (side[2] - side[0]) / L
        canvas = render.blank(sw, sh, (1, 1, 1))
        notes = []
        for (name, ang, elev), b in zip(VIEWS, boxes):
            u, v = project_view(Vb, ang, elev)
            k = ppm
            if name == "top":
                k = (b[3] - b[1]) / (v.max() - v.min())
                notes.append(f"TOP VIEW AT {k / ppm * 100:.0f}% (THE SHEET DRAWS IT SMALLER)")
            ox = (b[0] + b[2]) / 2 - (u.min() + u.max()) / 2 * k
            oy = (b[1] + b[3]) / 2 + (v.min() + v.max()) / 2 * k if name == "top" else b[3] + v.min() * k
            studio.turn(ang)
            studio.ortho((sw, sh), k, elev, (ox, oy))
            x0, x1 = int(ox + u.min() * k) - 40, int(ox + u.max() * k) + 40
            y0, y1 = int(oy - v.max() * k) - 40, int(oy - v.min() * k) + 40
            box = (max(0, x0), max(0, y0), min(sw, x1), min(sh, y1))
            studio.floor.hide_render = elev > 45
            render.over(canvas, feather(studio.shoot(box), 30), box[0], box[1])
        studio.floor.hide_render = False
        studio.turn(0)

        # clip frames: the beat reads best from the side, the flippers from three-quarter
        tw = sw // (2 * len(CLIPS))
        tiles = []
        for name in CLIPS:
            f = int(round(picks[name] * FPS))
            lo, hi = clip_box(name, f)
            target = Vector(((lo + hi) / 2).tolist())
            for ang, elev in ((-90, 4), (-38, 14)):
                render.set_clip(m.armature, m.actions[name], f)
                studio.turn(ang)
                studio.floor.hide_render = True
                studio.persp((tw, tw), 0, elev, lens=60, fill=1.15, target=target)
                tiles.append((name, ang, render.flatten(studio.shoot())))
        render.set_clip(m.armature, None, 0)
        studio.floor.hide_render = False
        studio.turn(0)
        clip_row = render.blank(sw, tw + 34)
        for i, (name, ang, img) in enumerate(tiles):
            render.over(clip_row, img, i * tw, 34)
            render.text(clip_row, f"{name} {CLIPS[name]:.1f} S, {'SIDE' if ang == -90 else '3/4'}", i * tw + 10, 4, 2)
            if name in m.speeds:
                render.text(clip_row, f"{m.speeds[name]:.2f} M/S", i * tw + 10, 20, 2)

        # side silhouette over a real dolphin outline
        sil_h = 420
        ppm2 = (sil_h - 90) / max(H, L * 0.45)
        studio.turn(-90)
        zmid = (float(V[:, 2].min()) + float(V[:, 2].max())) / 2
        ox = sw * 0.5 + zmid * ppm2                     # facing left: +z is screen-left
        studio.ortho((sw, sil_h), ppm2, 0.0, (ox, sil_h - 20))
        img = studio.shoot()
        studio.turn(0)
        sil = render.blank(sw, sil_h)
        a = img[..., 3:4]
        fill = np.array([0.62, 0.70, 0.80])
        sil[..., :3] = sil[..., :3] * (1 - a) + (fill * 0.55 + img[..., :3] * 0.45) * a
        snout = float(m.design.beak_tip[2])
        axis = float(np.mean([j[1] for j in m.design.joints])) + lift
        pts = [(ox - (snout + z) * ppm2, sil_h - 20 - (y + axis) * ppm2) for z, y in real_outline(plan)]
        render.line(sil, pts, (0.75, 0.2, 0.1), 3)
        render.line(sil, [(20, sil_h - 20), (sw - 20, sil_h - 20)], (0.6, 0.6, 0.6), 1)
        render.text(sil, "SIDE SILHOUETTE (FILLED) OVER A REAL BOTTLENOSE DOLPHIN OUTLINE FROM ITS PROPORTIONS (RED)",
                    16, 10, 2)
        sz = plan["size"]
        render.text(sil, f"PLAN: LENGTH {sz['length_m']:.2f} M (BEAK TIP TO FLUKE NOTCH).  REAL: BODY ABOUT 0.21 L "
                         f"DEEP = {0.21 * sz['length_m']:.2f} M", 16, 32, 2)
        depth = body_depth(m)
        render.text(sil, f"BUILD: {report.facts.get('length_m', 0):.2f} M LONG, BODY {depth:.2f} M DEEP (CHIBI, AS THE "
                         f"SHEET DRAWS IT), TAIL LIFTED LEVEL (THE SHEET'S TOY RESTS IT DOWN)", 16, 52, 2)

        rows = [("MODEL SHEET (REFERENCE)", sheet), ("BUILD, SAME VIEWS" + (": " + ", ".join(notes) if notes else ""),
                                                     canvas)]
        title_h = 56
        heights = [title_h] + [r[1].shape[0] + 30 for r in rows] + [clip_row.shape[0] + 30, sil_h + 10]
        sheet_img = render.blank(sw, sum(heights))
        render.text(sheet_img, f"{plan['name'].upper()} ({plan['scientific_name'].upper()}) - REVIEW", 16, 12, 3)
        tris = report.facts.get("triangles", 0)
        render.text(sheet_img, f"{tris:,} TRIANGLES, {report.facts.get('bytes', 0) / 1000:.0f} KB, "
                               f"{'ALL CHECKS PASS' if report.ok else 'SOME CHECKS FAIL'}", 16, 38, 2)
        y = title_h
        for label, img in rows:
            render.text(sheet_img, label, 16, y + 8, 2)
            render.over(sheet_img, img, 0, y + 30)
            y += img.shape[0] + 30
        render.text(sheet_img, "ONE FRAME FROM EACH CLIP, FROM THE SIDE AND FROM THREE-QUARTER", 16, y + 8, 2)
        render.over(sheet_img, clip_row, 0, y + 30)
        y += clip_row.shape[0] + 30
        render.over(sheet_img, sil, 0, y)
        render.save(sheet_img, os.path.join(out, "review.jpg"), 88)
        render.save(canvas, os.path.join(out, "plain.jpg"), 90)
        log(f"review sheet {os.path.join(out, 'review.jpg')}")

    if "frames" in only:
        # contact strips for checking the motion: 8 frames of every clip, from the side and from three-quarter,
        # framed on the whole clip so the leap shows its height
        studio.scene.cycles.samples = 8
        tw = 240
        strip = render.blank(tw * 8, (tw + 20) * len(CLIPS) * 2)
        y = 0
        for name in CLIPS:
            nf = int(round(CLIPS[name] * FPS))
            boxes = [clip_box(name, f) for f in range(0, nf + 1, 3)]
            lo = np.min([b[0] for b in boxes], 0)
            hi = np.max([b[1] for b in boxes], 0)
            target = Vector(((lo + hi) / 2).tolist())
            fill = 1.1 * R / max(R, float(np.linalg.norm(hi - lo)) / 2)
            for ang, elev in ((-90, 4), (-38, 14)):
                studio.turn(ang)
                studio.floor.hide_render = True
                studio.persp((tw, tw), 0, elev, lens=60, fill=fill, target=target)
                for i in range(8):
                    f = int(round(i * nf / 8))
                    render.set_clip(m.armature, m.actions[name], f)
                    render.over(strip, render.flatten(studio.shoot()), i * tw, y + 20)
                    render.text(strip, f"{name} {f}", i * tw + 6, y + 4, 2)
                y += tw + 20
        render.set_clip(m.armature, None, 0)
        studio.floor.hide_render = False
        studio.turn(0)
        render.save(strip, os.path.join(out, "frames.jpg"), 85)
        # close-ups of the face, front and three-quarter, and the underside
        studio.scene.cycles.samples = 24
        face = render.blank(1500, 500)
        for i, (ang, elev) in enumerate(((0, 4), (-38, 8), (-90, 60))):
            studio.turn(ang)
            studio.persp((500, 500), 0, elev, lens=60, fill=1.9, target=Vector((0, -0.28 * L, lift)))
            render.over(face, render.flatten(studio.shoot()), i * 500, 0)
        studio.turn(0)
        render.save(face, os.path.join(out, "face.jpg"), 90)
        under = render.blank(1000, 500)
        for i, (ang, elev) in enumerate(((-60, -35), (150, 30))):
            studio.turn(ang)
            studio.floor.hide_render = True
            studio.persp((500, 500), 0, elev, lens=60, fill=1.1, target=Vector((0, 0, lift)))
            render.over(under, render.flatten(studio.shoot()), i * 500, 0)
        studio.floor.hide_render = False
        studio.turn(0)
        render.save(under, os.path.join(out, "under.jpg"), 90)
        log(f"contact strips {os.path.join(out, 'frames.jpg')}")

    if "gallery" in only:
        studio.scene.cycles.samples = int(96 * q)
        studio.turn(-38)
        studio.persp((1200, 1500), 0, 9, lens=80, fill=1.15, target=Vector((0, 0, lift)))
        img = render.flatten(studio.shoot())
        studio.turn(0)
        path = os.path.join(util.ROOT, plan["folder"], "screenshots", sid + ".jpg")
        render.save(img, path, 92)
        log(f"gallery picture {path}")
    m.armature.location = (0, 0, 0)
    log(f"pictures in {time.time() - t0:.1f} s")


def feather(img, width):
    """Fade the alpha of a cropped shot to nothing over `width` pixels at its edges, so the soft floor shadow
    doesn't end in a hard box."""
    h, w = img.shape[:2]
    ry = np.minimum(np.arange(h), np.arange(h)[::-1]) / width
    rx_ = np.minimum(np.arange(w), np.arange(w)[::-1]) / width
    ramp = np.clip(np.minimum(ry[:, None], rx_[None, :]), 0, 1)
    out = img.copy()
    out[..., 3] *= ramp * ramp * (3 - 2 * ramp)
    return out


def body_depth(m):
    """Deepest cross-section of the body without its fins, from the stations (metres)."""
    return max(t - b for _, t, b, _ in m.design.stations)

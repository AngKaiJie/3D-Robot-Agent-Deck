"""Bird: perching birds, birds of prey, waterbirds and flightless birds. Pilot: the pigeon (rock dove).

The body, neck and head are one moulded surface. Everything that has to fold, fan or open without stretching is a
separate rigid piece riding on its own bone, like the parts of an articulated vinyl toy: on each wing a covert paddle
(the inner wing, on the forearm) and five primary sectors (the outer wing, on the hand, which close up like a fan
when the wing folds), all cut from one wing outline so the spread wing is one shape, three tail feather groups, the upper and lower bill, and the legs. The wing is drawn spread out at the plan's real wingspan, then folded into the
rest pose by turning its bones the way a real wing folds (upper arm back, forearm forward, hand back), so the Glide pose
shows the real span and the rest pose shows the folded wing of the model sheet. A species preset (SHAPES) holds the
shape numbers read off its model sheet, in metres for the preset's own length; the plan's real sizes scale it.

Bones: root, hips, chest, neck.1-N (3-8), head, beak.upper, beak.lower, tail.1, tail.2, tail.L/R, and per side
upperarm, forearm, hand, secondaries, primaries.1-5 (wing) and thigh, shin, foot, toe (leg), .L and .R.
Clips: Idle, Walk, Peck, Fly, Glide (Hop for hopping birds and Swim for waterbirds, later).
Options planned but not written yet: membrane-wings (bats, pterosaurs: a skin membrane between the arm bones and the
body instead of the paddles) and theropod (small arms instead of wings, a long tail chain instead of the fan).
"""
import math
import os
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

from common import anim, materials, patterns, pieces, render, rig, shapes, util
from common.pieces import MIRROR, mirrored, moved, rx, ry, rz
from common.rig import Chain
from common.shapes import ellipsoid, round_cone
from common.util import FPS, bl, log

OUTLINE_DEFAULT = False          # decided at Gate 1 (2026-12-31): no toon outline on any model
CLIPS = {"Idle": 4.0, "Walk": 0.6, "Peck": 2.4, "Fly": 0.3, "Glide": 2.0}
CLOSED = {"Walk", "Fly", "Glide"}    # loops that close on themselves instead of starting and ending at rest
GROUND = {"Walk"}                    # gaits with planted feet
LOOPS = {"Idle", "Walk", "Fly", "Glide"}
# the model sheet's views, left to right: name, turntable angle (degrees; the animal faces the camera at 0); None is
# the top view with the wings spread (the Glide pose seen from above)
VIEWS = [("front", 0.0), ("side", -90.0), ("back", 180.0), ("three-quarter", -38.0), ("top", None)]
SIDES = (("L", 1.0), ("R", -1.0))
LEG = ("thigh", "shin", "foot", "toe")
C_BL = np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]])      # animal-space vector -> Blender
X, Y, Z = np.eye(3)

# ---------------------------------------------------------------- species shape presets
# Metres, read off the model sheet for a bird of total length `length` (bill tip to tail tip) and wingspan `span`;
# x is the bird's left side. Wing points are in the spread wing (laid flat at shoulder height, pointing +x).

SHAPES = {
    "pigeon": dict(
        length=0.33, span=0.65,
        palette=dict(body=0, dark=1, band=2, black=3, cere=4, legs=5),     # index into the plan's colours
        sigma=0.008, body_grid=0.0022, body_tris=3600,
        # one moulded surface: name, centre, semi-axes, pitch (+ raises the front), blend radius
        body=[("body", (0, 0.135, 0.0), (0.079, 0.088, 0.112), 0.25, 0.0),
              ("shoulders", (0, 0.17, 0.005), (0.073, 0.055, 0.085), 0.0, 0.03),
              ("breast", (0, 0.155, 0.055), (0.072, 0.068, 0.06), 0.0, 0.035),
              ("belly", (0, 0.08, 0.012), (0.068, 0.042, 0.07), 0.0, 0.03),
              ("neck", (0, 0.235, 0.03), (0.057, 0.07, 0.064), 0.0, 0.04),
              ("head", (0, 0.302, 0.03), (0.058, 0.064, 0.064), 0.0, 0.035)],
        rump=((0, 0.118, -0.06), (0, 0.10, -0.098), 0.05, 0.032),
        hips=((0, 0.125, -0.055), (0, 0.15, 0.01)),
        neck=[(0, 0.15, 0.01), (0, 0.19, 0.045), (0, 0.215, 0.046), (0, 0.24, 0.042), (0, 0.265, 0.034)],
        head=(0, 0.30, 0.085),
        beak=dict(upper=((0, 0.2975, 0.074), (0, 0.2855, 0.127), 0.0138, 0.003),
                  lower=((0, 0.2855, 0.077), (0, 0.2815, 0.118), 0.0102, 0.0024),
                  cere=((0, 0.3035, 0.093), (0.0125, 0.0072, 0.0125)), grid=0.0008, tris=(380, 160)),
        # highlight: direction (out to the eye's own side, up, forward) of the painted catch-light
        eye=dict(at=(0.046, 0.312, 0.06), r=0.02, sink=0.42, highlight=(0.6, 0.5, 0.6), cap=0.24),
        # dark hood: y above b0 + b1 z + b2 x^2; neck band: centre c0 + c1 z, half height h
        hood=(0.205, -0.3, 3.0), band=(0.24, -0.08, 0.017),
        tail=dict(base=((0, 0.112, -0.055), (0, 0.104, -0.075)),
                  centre=((0, 0.104, -0.07), (0, 0.064, -0.183), 0.025, 0.024),
                  side=((0.014, 0.099, -0.07), (0.024, 0.06, -0.172), 0.021, 0.02),
                  squash=(1.25, 0.32), band=-0.168, grid=0.0016, tris=(260, 400)),
        leg=dict(hip=(0.038, 0.115, 0.005), knee=(0.044, 0.09, 0.035), ankle=(0.045, 0.072, -0.01),
                 foot=(0.045, 0.012, -0.008), r=(0.012, 0.0115),
                 toes=[((0.047, 0.009, 0.046), 0.009), ((0.022, 0.009, 0.038), 0.0085),
                       ((0.07, 0.009, 0.037), 0.0085), ((0.045, 0.009, -0.045), 0.0085)],
                 grid=0.0014, tris=800),
        wing=dict(
            shoulder=(0.064, 0.19, 0.013), bones=(0.04, 0.055, 0.03),       # upper arm, forearm, hand
            # rest (folded) frame of each bone: its axis, and the normal the spread wing's top turns to
            fold=dict(upperarm=((0.35, -0.45, -0.82), (1, 0, 0)),
                      forearm=((0.05, 0.3, 1.0), (1, 0.28, 0)),
                      hand=((-0.04, -0.7, -1.0), (1, 0.28, 0))),
            # the spread wing seen from above, as one shape (x out from the body, z forward): the leading edge from
            # the root out to the rounded tip, then the trailing edge back. The root, hidden in the body when spread,
            # reaches further in on the trailing side: folded, that is the point at the back of the wing
            outline=[(0.05, 0.062), (0.09, 0.068), (0.13, 0.07), (0.165, 0.068), (0.215, 0.058), (0.26, 0.045),
                     (0.297, 0.028), (0.319, 0.01), (0.327, -0.008), (0.32, -0.026), (0.298, -0.04), (0.258, -0.053),
                     (0.21, -0.062), (0.165, -0.066), (0.12, -0.068), (0.07, -0.068), (0.035, -0.062),
                     (0.02, -0.048), (0.022, -0.025), (0.032, 0.025)],
            thickness=(0.0085, 0.004, 0.0035),        # half thickness at the leading edge, trailing edge and tip
            # the inner wing (on the forearm) ends in a rounded cut just past the wrist: how far past, the cut's
            # radius, and the height across the chord (z) where it reaches furthest out
            inner_cut=(0.016, 0.12, -0.01),
            # the primaries: a fan of rigid sectors about one pivot just behind the leading edge at the wrist, each
            # its own bone, so the fan closes flat when the wing folds. Boundary angles back from +x (radians); each
            # sector reaches `overlap` radians under the one before it, `drop` below the inner wing and `layer` below
            # the sector before it
            fan=dict(pivot_back=0.008, angles=(-0.15, 0.46, 0.75, 1.04, 1.33, 1.62), overlap=0.03, drop=0.004,
                     layer=0.0018),
            # scallops along the trailing edge: notches where the sectors meet the edge, and at these x along the
            # inner wing's trailing edge (radius)
            notches=(0.1, 0.135), notch_r=0.011,
            # black wing bars, painted in the rest pose: segments in the side view (z, y) and half width
            bars=[((0.042, 0.1035), (-0.067, 0.169)), ((0.004, 0.0965), (-0.082, 0.148))], bar_w=0.0052,
            grid=0.0016, tris=(520, 180)),
    ),
}


class Design:
    pass


def design(plan):
    for opt in ("membrane-wings", "theropod"):
        if opt in plan["options"]:
            raise NotImplementedError(f"{plan['id']}: the bird generator's {opt} option is planned but not written")
    if plan["id"] not in SHAPES:
        raise KeyError(f"{plan['id']}: no shape preset in plans/bird.py yet")
    S = SHAPES[plan["id"]]
    s = plan["size"]["length_m"] / S["length"]
    span = plan["size"].get("span_m") or S["span"] * s
    ws = span / (S["span"] * s)                    # extra span-wise stretch of the wings for this species
    P = lambda p: np.asarray(p, float) * s         # noqa: E731  scale a preset point
    d = Design()
    d.S, d.s, d.ws = S, s, ws
    pal = S["palette"]
    d.mat = dict(pal, bill=6, eye=7, highlight=8)

    # skeleton ---------------------------------------------------------------
    F = (0, 0, 1)
    hips = [P(p) for p in S["hips"]]
    nk = [P(p) for p in S["neck"]]                 # chest head, chest tail = neck.1 head, ..., head bone head
    d.n_neck = len(nk) - 2
    bones = [dict(name="root", head=(0, 0, 0), tail=(0, 0, 0.1 * s), up=(0, 1, 0)),
             dict(name="hips", head=hips[0], tail=hips[1], parent="root"),
             dict(name="chest", head=nk[0], tail=nk[1], parent="hips", connect=True)]
    for i in range(d.n_neck):
        bones.append(dict(name=f"neck.{i + 1}", head=nk[i + 1], tail=nk[i + 2],
                          parent="chest" if i == 0 else f"neck.{i}", connect=True, up=F))
    bk = S["beak"]
    bones += [dict(name="head", head=nk[-1], tail=P(S["head"]), parent=f"neck.{d.n_neck}", connect=True),
              dict(name="beak.upper", head=P(bk["upper"][0]), tail=P(bk["upper"][1]), parent="head"),
              dict(name="beak.lower", head=P(bk["lower"][0]), tail=P(bk["lower"][1]), parent="head")]
    tl = S["tail"]
    tb = [P(p) for p in tl["base"]]
    bones += [dict(name="tail.1", head=tb[0], tail=tb[1], parent="hips"),
              dict(name="tail.2", head=tb[1], tail=P(tl["centre"][1]), parent="tail.1", connect=True)]
    for side, sg in SIDES:
        m = np.array([sg, 1, 1])
        bones.append(dict(name=f"tail.{side}", head=P(tl["side"][0]) * m, tail=P(tl["side"][1]) * m,
                          parent="tail.1"))

    # wings: spread geometry, and the rotation of each bone that folds it (spread -> rest)
    wg = S["wing"]
    sh = P(wg["shoulder"])

    def spread(p):
        p = P(p)
        return np.array([sh[0] + (p[0] - sh[0]) * ws, p[1], p[2]])
    Lu, Lf, Lh = np.array(wg["bones"]) * s * ws
    Js = dict(upperarm=sh, forearm=sh + X * Lu, hand=sh + X * (Lu + Lf), end=sh + X * (Lu + Lf + Lh))
    fold = {b: pieces.turn_between(X, Y, *wg["fold"][b]) for b in ("upperarm", "forearm", "hand")}
    Jr = dict(upperarm=sh)
    Jr["forearm"] = sh + fold["upperarm"] @ X * Lu
    Jr["hand"] = Jr["forearm"] + fold["forearm"] @ X * Lf
    Jr["end"] = Jr["hand"] + fold["hand"] @ X * Lh
    # the spread wing's outline, and the pivot of the primary fan just behind the leading edge at the wrist. Folded,
    # each primary sector first turns forward about the pivot until its leading side lies along the wing's leading
    # edge, under the first (widest) sector, so the closed fan shows only the first; then it folds with the hand
    outline = pieces.smooth_loop([spread((x, 0.0, z))[[0, 2]] for x, z in wg["outline"]], 6)
    fan = wg["fan"]
    near = np.abs(outline[:, 0] - Js["hand"][0]) < 0.02 * s
    pivot = np.array([Js["hand"][0], outline[near, 1].max() - fan["pivot_back"] * s])
    pivot3 = np.array([pivot[0], sh[1], pivot[1]])
    fan_a = list(fan["angles"])
    lead_edge = outline[(outline[:, 0] > pivot[0] + 0.03 * s) & (outline[:, 1] > 0)]
    a_lead = float(np.min(np.arctan2(pivot[1] - lead_edge[:, 1], lead_edge[:, 0] - pivot[0])))
    mids = [(max(fan_a[0], a_lead) + fan_a[1]) / 2] + [(fan_a[i] + fan_a[i + 1]) / 2 for i in range(1, len(fan_a) - 1)]
    feathers = []
    for i, mid in enumerate(mids):
        R = fold["hand"] @ ry(-((fan_a[i] - fan["overlap"] - a_lead) if i else 0.0))
        feathers.append(dict(R=R, mid=mid, lo=fan_a[i] - (fan["overlap"] if i else 0.0), hi=fan_a[i + 1],
                             height=sh[1] - (fan["drop"] + i * fan["layer"]) * s,
                             head=Jr["hand"] + fold["hand"] @ (pivot3 - Js["hand"])))
    d.feathers = feathers
    d.wing = ["upperarm", "forearm", "hand", "secondaries"] + [f"primaries.{i + 1}" for i in range(len(feathers))]
    d.unfold = dict(upperarm=fold["upperarm"].T, forearm=fold["forearm"].T, hand=fold["hand"].T,
                    secondaries=fold["forearm"].T)
    sec_head = (Jr["forearm"] + Jr["hand"]) / 2
    wing_bones = dict(
        upperarm=(Jr["upperarm"], Jr["forearm"], "chest"), forearm=(Jr["forearm"], Jr["hand"], "upperarm"),
        hand=(Jr["hand"], Jr["end"], "forearm"),
        secondaries=(sec_head, sec_head + fold["forearm"] @ -Z * 0.06 * s, "forearm"))
    for i, fe in enumerate(feathers):
        d.unfold[f"primaries.{i + 1}"] = fe["R"].T
        u = np.array([math.cos(fe["mid"]), 0, -math.sin(fe["mid"])])
        wing_bones[f"primaries.{i + 1}"] = (fe["head"], fe["head"] + fe["R"] @ u * 0.1 * s, "hand")
    d.wing_rest = {b: (h, t) for b, (h, t, _) in wing_bones.items()}
    for side, sg in SIDES:
        m = np.array([sg, 1, 1])
        for b in d.wing:
            h, t, parent = wing_bones[b]
            bones.append(dict(name=f"{b}.{side}", head=h * m, tail=t * m,
                              parent=parent if parent == "chest" else f"{parent}.{side}",
                              connect=b in ("forearm", "hand")))
    lg = S["leg"]
    joints = [P(lg[k]) for k in ("hip", "knee", "ankle", "foot")] + [P(lg["toes"][0][0])]
    for side, sg in SIDES:
        m = np.array([sg, 1, 1])
        for i, b in enumerate(LEG):
            bones.append(dict(name=f"{b}.{side}", head=joints[i] * m, tail=joints[i + 1] * m,
                              parent="hips" if i == 0 else f"{LEG[i - 1]}.{side}", connect=i > 0,
                              up=F if i < 3 else None))
    d.bones = bones
    d.bone_names = [b["name"] for b in bones]

    # the moulded body ---------------------------------------------------------
    spine = Chain([hips[0], hips[1], nk[1]], ["hips", "chest"], 0.03 * s)
    neck_chain = Chain(nk, ["chest"] + [f"neck.{i + 1}" for i in range(d.n_neck)], 0.015 * s)
    body = []
    for name, c, r, pitch, k in S["body"]:
        axes = np.array([X, [0, math.cos(pitch), -math.sin(pitch)], [0, math.sin(pitch), math.cos(pitch)]])
        bind = {"head": 1} if name == "head" else neck_chain if name == "neck" else \
            {"hips": 1} if name == "belly" else spine
        body.append(ellipsoid(name, P(c), np.asarray(r) * s, axes=axes, k=k * s, bind=bind))
    ra, rb, r1, r2 = S["rump"]
    body.append(round_cone("rump", P(ra), P(rb), r1 * s, r2 * s, k=0.03 * s, bind={"hips": 0.6, "tail.1": 0.4}))
    d.head_part = body[[p.name for p in body].index("head")]

    def hood(p):
        x, y, z = p[:, 0] / s, p[:, 1] / s, p[:, 2] / s
        b0, b1, b2 = S["hood"]
        return (b0 + b1 * z + b2 * x * x - y) * s

    def band(p):
        y, z = p[:, 1] / s, p[:, 2] / s
        c0, c1, h = S["band"]
        return (np.abs(y - (c0 + c1 * z)) - h) * s

    groups = [dict(name="body", parts=body, grid=S["body_grid"] * s, tris=S["body_tris"], mat=pal["body"],
                   zones=[(pal["dark"], hood), (pal["band"], band)], sigma=S["sigma"] * s)]

    # wing pieces: drawn spread, moved into the rest pose by their bone's fold ---------------------------------
    def both_sides(parts, R, t, bone):
        L = [moved(p, R, t, name=p.name + ".L", bind={bone + ".L": 1}) for p in parts]
        return L + [mirrored(p, p.name[:-2] + ".R", {bone + ".R": 1}) for p in L]
    # every piece is the same flat blade (thick along the leading edge, thin at the trailing edge and the tip) cut
    # to its own part of the outline, with scallops notched into the trailing edge
    zl, zt = outline[:, 1].max(), outline[:, 1].min()
    x_tip = outline[:, 0].max()
    t_lead, t_trail, t_tip = np.array(wg["thickness"]) * s

    def half_t(x, z):
        f = np.sqrt(np.clip((z - zt) / (zl - zt), 0, 1))
        taper = np.clip((x - pivot[0]) / (x_tip - pivot[0]), 0, 1)
        return (t_trail + (t_lead - t_trail) * f) * (1 - taper) + t_tip * taper

    def edge(start, direction):
        """Where a ray from inside the outline leaves it."""
        for r in np.arange(0, 0.5 * s, 0.0005 * s):
            q = np.asarray(start) + r * np.asarray(direction)
            if pieces.polygon_distance(q[None, :], outline)[0] > 0:
                return q
        return q
    nr = wg["notch_r"] * s
    notches = []
    for ang in fan_a[1:-1]:
        u = np.array([math.cos(ang), -math.sin(ang)])
        notches.append(edge(pivot, u) + u * 0.5 * nr)
    for x in wg["notches"]:
        notches.append(edge((spread((x, 0, 0))[0], 0.0), (0, -1.0)) + np.array([0, -0.5 * nr]))

    def cut(region):
        def f(x, z):
            dd = region(x, z)
            for nx, nz in notches:
                dd = np.maximum(dd, nr - np.hypot(x - nx, z - nz))
            return dd
        return f
    off, rad, zc = wg["inner_cut"]
    cut_c = np.array([Js["hand"][0] + (off - rad) * s, zc * s])
    inner = pieces.blade("wing.inner", outline, sh[1], half_t, cut_round=0.009 * s,
                         region=cut(lambda x, z: np.hypot(x - cut_c[0], z - cut_c[1]) - rad * s))
    wing_groups = [("wing.inner", both_sides([inner], fold["forearm"], Jr["forearm"] - fold["forearm"] @ Js["forearm"],
                                             "secondaries"), wg["tris"][0])]

    def wedge(lo, hi):
        clo, slo, chi, shi = math.cos(lo), math.sin(lo), math.cos(hi), math.sin(hi)
        return lambda x, z: np.maximum(clo * (z - pivot[1]) + slo * (x - pivot[0]),
                                       -(chi * (z - pivot[1]) + shi * (x - pivot[0])))
    for i, fe in enumerate(feathers):
        part = pieces.blade(f"wing.primary.{i + 1}", outline, fe["height"], half_t, cut_round=0.004 * s,
                            region=cut(wedge(fe["lo"], fe["hi"])))
        wing_groups.append((f"wing.primary.{i + 1}", both_sides([part], fe["R"], fe["head"] - fe["R"] @ pivot3,
                                                                f"primaries.{i + 1}"), wg["tris"][1]))

    # the bars go on the outer face of the folded inner wing only
    c_rest = Jr["forearm"] + fold["forearm"] @ (np.array([(outline[:, 0].min() + Js["hand"][0]) / 2, sh[1],
                                                          (zl + zt) / 2]) - Js["forearm"])
    n_rest = fold["forearm"] @ Y

    # each bar is a straight band across the folded wing, seen from the side. Its two edges and the face are planes,
    # so the mesh is cut exactly along them (linear fields cut exactly) and the triangles between are painted
    def outer(p):
        return (p * np.c_[np.sign(p[:, 0]), np.ones((len(p), 2))] - c_rest) @ n_rest

    def across(a, b):
        a, b = np.array(a) * s, np.array(b) * s
        n = np.array([a[1] - b[1], b[0] - a[0]]) / np.linalg.norm(b - a)     # normal of the bar's line in (z, y)
        return lambda p: (p[:, [2, 1]] - a) @ n
    lines = [across(a, b) for a, b in wg["bars"]]
    w = wg["bar_w"] * s
    cuts = [lambda p: -outer(p)] + [fn for f in lines for fn in (lambda p, f=f: f(p) - w, lambda p, f=f: -f(p) - w)]

    def on_bar(c):
        return (outer(c) > 0) & np.any([np.abs(f(c)) < w for f in lines], axis=0)
    for name, parts, tris in wing_groups:
        groups.append(dict(name=name, parts=parts, grid=wg["grid"] * s, tris=tris, mat=pal["body"],
                           zones=[(pal["black"], on_bar, cuts)] if name == "wing.inner" else [],
                           sigma=S["sigma"] * s))

    # tail feather groups ----------------------------------------------------------------------------------
    a, b, r1, r2 = tl["centre"]
    centre = [round_cone("tail.centre", P(a), P(b), r1 * s, r2 * s, squash=tl["squash"], bind={"tail.2": 1})]
    a, b, r1, r2 = tl["side"]
    sides = []
    for side, sg in SIDES:
        m = np.array([sg, 1, 1])
        sides.append(round_cone(f"tail.side.{side}", P(a) * m, P(b) * m, r1 * s, r2 * s, squash=tl["squash"],
                                bind={f"tail.{side}": 1}))

    def tail_band(p):
        return p[:, 2] - tl["band"] * s
    for name, parts, tris in (("tail.centre", centre, tl["tris"][0]), ("tail.sides", sides, tl["tris"][1])):
        groups.append(dict(name=name, parts=parts, grid=tl["grid"] * s, tris=tris, mat=pal["dark"],
                           zones=[(pal["black"], tail_band)], sigma=S["sigma"] * s))

    # legs: the tarsus and the four toes (three forward, one back) -----------------------------------------------
    legs = []
    for side, sg in SIDES:
        m = np.array([sg, 1, 1])
        legs.append(round_cone(f"tarsus.{side}", P(lg["ankle"]) * m, P(lg["foot"]) * m, lg["r"][0] * s,
                               lg["r"][1] * s, bind={f"foot.{side}": 1}))
        for i, (tip, r) in enumerate(lg["toes"]):
            legs.append(round_cone(f"toe.{i + 1}.{side}", P(lg["foot"]) * m, P(tip) * m, r * s, r * 0.92 * s,
                                   k=0.006 * s, bind={f"toe.{side}": 1}))
    groups.append(dict(name="legs", parts=legs, grid=lg["grid"] * s, tris=lg["tris"], mat=pal["legs"], zones=[],
                       sigma=0.004 * s))

    # bill: upper with the cere, lower ----------------------------------------------------------------------------
    a, b, r1, r2 = bk["upper"]
    cere = ellipsoid("cere", P(bk["cere"][0]), np.asarray(bk["cere"][1]) * s, k=0.004 * s, bind={"beak.upper": 1})
    upper = [round_cone("bill.upper", P(a), P(b), r1 * s, r2 * s, squash=(0.9, 1.0), bind={"beak.upper": 1}), cere]
    a, b, r1, r2 = bk["lower"]
    lower = [round_cone("bill.lower", P(a), P(b), r1 * s, r2 * s, squash=(0.85, 0.75), bind={"beak.lower": 1})]
    groups.append(dict(name="bill.upper", parts=upper, grid=bk["grid"] * s, tris=bk["tris"][0], mat=d.mat["bill"],
                       zones=[(pal["cere"], lambda p: cere.fn(p) - 0.0015 * s)], sigma=0.003 * s))
    groups.append(dict(name="bill.lower", parts=lower, grid=bk["grid"] * s, tris=bk["tris"][1], mat=d.mat["bill"],
                       zones=[], sigma=0.003 * s))
    d.groups = groups
    d.paw_y = P(lg["foot"])[1]
    d.toe_tips = [(P(tip) - P(lg["foot"]), r * 0.92 * s) for tip, r in lg["toes"]]
    d.bill_tip = P(bk["upper"][1]) + np.array([0, 0, bk["upper"][3] * s])
    d.head_centre = P(S["body"][-1][1])
    return d


# ---------------------------------------------------------------- build

class Model:
    pass


def build(plan, with_outline=False):
    t0 = time.time()
    if with_outline:
        log("the bird generator makes no toon outline (Gate 1): ignoring --outline on")
    d = design(plan)
    S, s = d.S, d.s
    sid = plan["id"]
    coll = bpy.data.collections.new(sid)
    bpy.context.scene.collection.children.link(coll)
    names = d.bone_names
    Vs, Fs, Ms, Ns, Ws = [], [], [], [], []
    nv = 0
    for g in d.groups:
        V, F = shapes.body_mesh(g["parts"], g["grid"], g["tris"])
        M = np.full(len(F), g["mat"], dtype=np.int64)
        parts = g["parts"]
        proj = lambda q, parts=parts: shapes.project(parts, q, 2)           # noqa: E731
        for zone in g["zones"]:
            mat, fn = zone[:2]
            if len(zone) > 2:
                # a zone bounded by planes (a stripe thinner than the mesh): cut along each plane, which is exact for a
                # linear field, then paint the triangles whose centres are inside
                for cut in zone[2]:
                    V, F, M = patterns.paint(V, F, M, cut(V), g["mat"], project=proj)
                M[fn(V[F].mean(1))] = mat
            else:
                V, F, M = patterns.paint(V, F, M, fn(V), mat, project=proj)
        N = shapes.normals(parts, V)
        W = rig.skin(parts, V, names, g["sigma"])
        log(f"{g['name']}: {len(F)} triangles")
        Vs.append(V)
        Fs.append(F + nv)
        Ms.append(M)
        Ns.append(N)
        Ws.append(W)
        nv += len(V)

    # eyes: inserted glossy domes with a painted highlight
    e = S["eye"]
    head = [d.head_part]
    for side in (1, -1):
        at = np.array(e["at"]) * np.array([side, 1, 1]) * s
        surf = shapes.project(head, at[None, :], 8)[0]
        n = shapes.normals(head, surf[None, :])[0]
        c = surf - n * e["r"] * s * e["sink"]
        hl = np.array(e["highlight"], float) * np.array([side, 1, 1])
        hl /= np.linalg.norm(hl)
        Ve, Fe, Ne = shapes.dome(c, e["r"] * s, n, rings=11, segments=24, extent=2.0)
        Me = np.full(len(Fe), d.mat["eye"])
        Ve, Fe, Me = patterns.paint(Ve, Fe, Me, math.cos(e["cap"]) - ((Ve - c) / (e["r"] * s)) @ hl,
                                    d.mat["highlight"])
        Ne = np.concatenate([Ne, (Ve[len(Ne):] - c) / (e["r"] * s)])
        We = np.zeros((len(Ve), len(names)))
        We[:, names.index("head")] = 1
        Vs.append(Ve)
        Fs.append(Fe + nv)
        Ms.append(Me)
        Ns.append(Ne / np.linalg.norm(Ne, axis=1, keepdims=True))
        Ws.append(We)
        nv += len(Ve)
    V_all, F_all, M_all, N_all = (np.concatenate(a) for a in (Vs, Fs, Ms, Ns))
    hexes = [c["hex"] for c in plan["colours"]]
    keys = sorted(S["palette"], key=S["palette"].get)
    mats = [materials.vinyl(f"{sid}.{k}", hexes[S["palette"][k]]) for k in keys]
    mats += [materials.satin(f"{sid}.bill", hexes[S["palette"]["black"]]), materials.eye(f"{sid}.eye"),
             materials.vinyl(f"{sid}.eye.highlight", "#ffffff")]
    body = shapes.mesh_object(f"{sid}.body", V_all, F_all, M_all, N_all, mats, coll)
    arm = rig.make_armature(sid, d.bones, coll)
    W_bound = rig.bind(body, arm, np.concatenate(Ws), names)
    log(f"mesh and rig built in {time.time() - t0:.1f} s: {len(F_all)} triangles")

    m = Model()
    m.design, m.armature, m.body, m.outline, m.meshes = d, arm, body, None, [body]
    m.rest_V = V_all
    m.weights = W_bound
    m.planted = {"Idle": None}        # clip -> {side: frames a foot is planted}; None: both feet, every frame
    m.speeds = {}
    m.actions = {}
    make_clips(m)
    log(f"{sid} built in {time.time() - t0:.1f} s")
    return m


# ---------------------------------------------------------------- posing

def wing_rotations(d, w):
    """Rotation (animal space, relative to rest) of each left-wing bone. w: dict(kind="folded", lift) turns the folded
    wing out from the body about the shoulder; otherwise the wing is spread, then flap (up +) and sweep (back +) at the
    shoulder, elbow and wrist (back +), twist (leading edge down +), fan_s (secondaries back +) and fan_p (the primary
    fan opened further, + spreads it, - closes it)."""
    if w.get("kind") == "folded":
        R = rz(w.get("lift", 0.0))
        return {b: R for b in d.wing}
    G = d.unfold
    Qs = rz(w.get("flap", 0.0)) @ ry(w.get("sweep", 0.0))
    Qe = Qs @ ry(w.get("elbow", 0.0))
    Qw = Qe @ ry(w.get("wrist", 0.0)) @ rx(w.get("twist", 0.0))
    out = dict(upperarm=Qs @ G["upperarm"], forearm=Qe @ G["forearm"], hand=Qw @ G["hand"],
               secondaries=Qe @ ry(w.get("fan_s", 0.0)) @ G["forearm"])
    n = len(d.feathers)
    for i in range(n):
        out[f"primaries.{i + 1}"] = Qw @ ry(w.get("fan_p", 0.0) * i / max(1, n - 1)) @ G[f"primaries.{i + 1}"]
    return out


class Poser:
    def __init__(self, m):
        self.m, self.d = m, m.design
        sk = self.skel = anim.Skeleton(m.armature)
        self.rest = {}
        for side, _ in SIDES:
            up, lo, ft, toe = (f"{b}.{side}" for b in LEG)
            A, B, C = sk.rest_head(up), sk.rest_head(lo), sk.rest_head(ft)
            D, E = sk.rest_head(toe), sk.rest_tail(toe)
            ac = (C - A).normalized()
            pole = (B - A) - ac * (B - A).dot(ac)
            self.rest[side] = dict(D=D, foot=(C - D).normalized(), toe=(E - D).normalized(), pole=pole.normalized())
        self.miss = {}
        self.clip = ""
        # for keeping the body above the floor: the rest mesh, its skin weights, and which vertices are not feet
        names = m.design.bone_names
        self.Vh = np.c_[util.bl_np(m.rest_V), np.ones(len(m.rest_V))]
        self.W = m.weights
        self.used = [(j, n) for j, n in enumerate(names) if self.W[:, j].any()]
        feet = [names.index(f"{b}.{side}") for b in ("foot", "toe") for side, _ in SIDES]
        self.not_feet = ~np.isin(self.W.argmax(1), feet)

    def body(self, hips=(0, 0, 0), hips_rot=(0, 0, 0), chest=(0, 0, 0), neck=None, head=(0, 0, 0), beak=0.0,
             tail=(0, 0, 0), fan=0.0):
        sk = self.skel
        b = {}
        rest_rot = sk.rest["hips"].to_3x3()
        b["hips"] = Matrix.Translation(rest_rot.inverted() @ Vector(bl(hips))) @ sk.pyr("hips", *hips_rot)
        b["chest"] = sk.pyr("chest", *chest)
        for i, a in enumerate(neck or []):
            b[f"neck.{i + 1}"] = sk.pyr(f"neck.{i + 1}", *a)
        b["head"] = sk.pyr("head", *head)
        b["beak.lower"] = sk.pyr("beak.lower", beak)
        b["tail.1"] = sk.pyr("tail.1", *tail)
        # the side feather groups point back, so turning them out to their own side is a yaw of the other sign
        b["tail.L"] = sk.pyr("tail.L", 0, -fan, 0)
        b["tail.R"] = sk.pyr("tail.R", 0, fan, 0)
        return b

    def neck(self, k):
        """Neck pitches that move the head forward (k > 0) or back while the head keeps its angle."""
        n = self.d.n_neck
        w = np.linspace(1.0, -0.3, n)
        return [(float(k * wi), 0.0, 0.0) for wi in w], (-float(k * w.sum()), 0.0, 0.0)

    def point(self, P, bone, rest_point):
        sk = self.skel
        return P[bone] @ (sk.rest[bone].inverted() @ Vector(bl(rest_point)))

    def lowest(self, P):
        """Height (m) of the lowest point of the skinned mesh in pose P, feet left out."""
        sk = self.skel
        z = np.zeros(len(self.Vh))
        for j, name in self.used:
            M = np.array(P[name] @ sk.rest[name].inverted())
            z += self.W[:, j] * (self.Vh @ M[2])
        return float(z[self.not_feet].min())

    def solve_clear(self, body, feet=None, wings=None, floor=0.0005):
        """solve(), then lift the body (hips) just enough that no point of the mesh but the feet is below `floor`;
        planted feet stay where they are."""
        basis, P = self.solve(body, feet, wings)
        low = self.lowest(P)
        if low < floor:
            body = dict(body)
            rest_rot = self.skel.rest["hips"].to_3x3()
            body["hips"] = Matrix.Translation(rest_rot.inverted() @ Vector((0, 0, floor - low))) @ body["hips"]
            basis, P = self.solve(body, feet, wings)
        return basis, P

    def solve(self, body, feet=None, wings=None):
        sk = self.skel
        feet = feet or {}
        basis = dict(body)
        P = sk.fk(basis)
        targets = {}
        drop = 0.0
        for side, _ in SIDES:
            bones = tuple(f"{b}.{side}" for b in LEG)
            r = self.rest[side]
            f = feet.get(side, {})
            if "tuck" in f:
                targets[side] = self.point(P, "hips", f["tuck"] * np.array([1 if side == "L" else -1, 1, 1]))
                continue
            D = Vector(bl(f["at"])) if "at" in f else r["D"] + Vector(bl(f.get("d", (0, 0, 0))))
            targets[side] = D
            A = sk.frame(P, bones[0]).translation
            far = (sk.length[bones[0]] + sk.length[bones[1]]) * 0.998 + sk.length[bones[2]]
            h = A - D
            flat = h.x * h.x + h.y * h.y
            if h.length > far and far * far > flat:
                drop = max(drop, h.z - math.sqrt(far * far - flat))
        if drop > 0:
            rest_rot = sk.rest["hips"].to_3x3()
            basis["hips"] = Matrix.Translation(rest_rot.inverted() @ Vector((0, 0, -drop))) @ basis["hips"]
            P = sk.fk(basis)
        if wings:
            self.pose_wings(P, basis, wings)
        for side, _ in SIDES:
            bones = tuple(f"{b}.{side}" for b in LEG)
            r = self.rest[side]
            f = feet.get(side, {})
            flex = f.get("flex", 0.0)
            foot = Matrix.Rotation(flex, 3, Vector((1, 0, 0))) @ r["foot"]
            toe = Matrix.Rotation(flex + f.get("curl", 0.0), 3, Vector((1, 0, 0))) @ r["toe"]
            Q = P["hips"].to_3x3() @ sk.rest["hips"].to_3x3().inverted()
            if "tuck" in f:                     # tucked feet turn with the body
                foot, toe = Q @ foot, Q @ toe
            err = anim.solve_leg(sk, P, basis, bones, targets[side], foot, toe, Q @ r["pole"])
            key = f"{self.clip} {side}"
            self.miss[key] = max(self.miss.get(key, 0.0), err)
        return basis, P

    def pose_wings(self, P, basis, spec):
        sk, d = self.skel, self.d
        Dc = P["chest"].to_3x3() @ sk.rest["chest"].to_3x3().inverted()
        for side, sg in SIDES:
            w = spec.get(side, spec)
            rots = wing_rotations(d, w)
            for b in d.wing:
                R = rots[b] if sg > 0 else MIRROR @ rots[b] @ MIRROR
                name = f"{b}.{side}"
                F = sk.frame(P, name)
                target = Dc @ Matrix((C_BL @ R @ C_BL.T).tolist()) @ sk.rest[name].to_3x3()
                B = (F.to_3x3().inverted() @ target).to_4x4()
                basis[name] = B
                P[name] = F @ B


def smooth_pulse(t, a, b, ramp):
    """0 before a, eases to 1 over `ramp`, holds, eases back to 0 ending at b."""
    if t <= a or t >= b:
        return 0.0
    return min(util.ease((t - a) / ramp), util.ease((b - t) / ramp))


def bump(t, a, length):
    """A sine bump from a to a + length, peak 1."""
    return math.sin(math.pi * (t - a) / length) if a < t < a + length else 0.0


TUCK = np.array([0.04, 0.07, -0.045])            # where the foot joint tucks to in flight (preset metres)


def make_clips(m):
    po = Poser(m)
    clips = {}
    for name, fn in (("Idle", idle_frames), ("Walk", walk_frames), ("Peck", peck_frames), ("Fly", fly_frames),
                     ("Glide", glide_frames)):
        po.clip = name
        clips[name] = fn(po, m)
    log("leg reach misses over 0.5 mm: " + (", ".join(f"{k} {v * 1000:.1f}" for k, v in po.miss.items() if v > 5e-4)
                                             or "none"))
    m.reach_error = max(po.miss.values())
    for name, frames in clips.items():
        m.actions[name] = anim.write_clip(m.armature, name, frames, loop=name in LOOPS)


def idle_frames(po, m):
    """Breathing, quick looks to each side with the head tilted, a tail flick and a wing shuffle."""
    s = m.design.s
    T = CLIPS["Idle"]
    out = []
    for f in range(int(T * FPS) + 1):
        t = f / FPS
        br = math.sin(2 * math.pi * t / 2.0)
        left = smooth_pulse(t, 0.5, 1.5, 0.12)
        right = smooth_pulse(t, 1.75, 2.6, 0.12)
        yaw = 0.55 * left - 0.45 * right
        roll = 0.22 * left - 0.18 * right
        flick = bump(t, 2.85, 0.3)
        shuffle = bump(t, 3.15, 0.5)
        neck, head = po.neck(0.04 * smooth_pulse(t, 0.0, T, 0.5) * math.sin(2 * math.pi * t / 4.0))
        neck = [(a[0], yaw * 0.25, 0) for a in neck]
        body = po.body(hips=(0, 0.0015 * s * br, 0), chest=(-0.02 * br, 0, 0), neck=neck,
                       head=(head[0] + 0.05 * (left + right), yaw * 0.6, roll), tail=(-0.3 * flick, 0, 0),
                       fan=0.15 * flick)
        out.append(po.solve(body, {}, dict(kind="folded", lift=0.1 * shuffle))[0])
    return out


def walk_frames(po, m):
    """A pigeon walk: the body rolls onto each planted foot and the head bobs (held still in the world while the body
    walks under it, then thrust forward), once per step."""
    s = m.design.s
    T = CLIPS["Walk"]
    gait = anim.Gait(T, 0.25 * s, 0.62, {"L": 0.0, "R": 0.5}, 0.024 * s)
    m.speeds["Walk"] = gait.speed
    hold = 0.62                                  # fraction of each step the head holds still
    amp = gait.speed * T / 2 * hold / 2          # head travel either side of its rest spot
    out = []
    m.planted["Walk"] = {side: [] for side, _ in SIDES}
    d = m.design
    for f in range(gait.frames() + 1):
        t = f / FPS
        w = 2 * math.pi * t / T
        # head offset along z: held still in the world (moving back at walk speed), then thrust forward
        ph = (t / (T / 2) + 0.15) % 1.0
        dz = amp - 2 * amp * ph / hold if ph < hold else -amp + 2 * amp * util.ease((ph - hold) / (1 - hold))
        body_kw = dict(hips=(0, 0.004 * s * (math.cos(2 * w) - 1) / 2, 0),
                       hips_rot=(0.02 * math.sin(2 * w), 0.04 * math.sin(w), 0.05 * math.sin(w)),
                       tail=(0.08 * math.sin(2 * w + 0.5), 0, 0))
        k = solve_neck(po, body_kw, dz, s)
        neck, head = po.neck(k)
        body = po.body(neck=neck, head=(head[0], -0.04 * math.sin(w), -0.05 * math.sin(w)), **body_kw)
        feet = {}
        for side, _ in SIDES:
            dzf, dy, contact, sw = gait.foot(side, t)
            bmp = 0.0 if contact else math.sin(math.pi * sw)
            flex, curl = 0.5 * bmp, 0.35 * bmp
            if contact:
                m.planted["Walk"][side].append(f)
            else:
                # the curled toes swing down: lift the foot enough that the lowest toe clears the floor
                a = flex + curl
                low = d.paw_y + dy + min(tp[1] * math.cos(a) - tp[2] * math.sin(a) - r for tp, r in d.toe_tips)
                dy += max(0.0, 0.005 * s - low)
            feet[side] = dict(d=(0, dy, dzf), flex=flex, curl=curl)
        out.append(po.solve(body, feet)[0])
    return out


def solve_neck(po, body_kw, dz, s):
    """The neck setting k that puts the head dz (m) ahead of where it is with a straight neck in this body pose."""
    sk = po.skel

    def head_z(k):
        neck, head = po.neck(k)
        P = sk.fk(po.body(neck=neck, head=head, **body_kw))
        return -po.point(P, "head", po.d.head_centre).y      # Blender -y is animal +z
    z0 = head_z(0.0)
    lo, hi = -1.2, 1.2
    for _ in range(22):
        mid = (lo + hi) / 2
        if head_z(mid) - z0 < dz:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def peck_frames(po, m):
    """Leans forward over the planted feet, pecks the ground three times, stands up again. The body tilts under 40
    degrees and the neck reaches forward and down in front of the breast for the rest. The bow is scaled until the bill tip is 2.5 cm above the ground,
    each peck until only the bill tip touches it, and the body is lifted wherever anything else would go through."""
    d = m.design
    s = d.s
    T = CLIPS["Peck"]

    # the body leans `lean` k radians (hips and chest), the neck bends forward and down most at its base, and the
    # head turns back up a little so the bill points down and forward; a jab goes a little further along the same path
    lean, nb = 0.55, np.linspace(0.65, 0.35, d.n_neck)

    def pose(k, beak=0.0):
        return po.body(hips_rot=(0.75 * lean * k, 0, 0), chest=(0.25 * lean * k, 0, 0),
                       neck=[(float(w * k), 0, 0) for w in nb], head=(-0.5 * k, 0, 0), beak=beak,
                       tail=(-0.3 * k, 0, 0), fan=0.1 * k)

    def tip_y(body):
        _, P = po.solve_clear(body, {})
        return po.point(P, "beak.upper", d.bill_tip).z

    def bisect(fn, target, lo, hi):
        for _ in range(26):
            mid = (lo + hi) / 2
            if fn(mid) > target:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2
    k_hold = bisect(lambda k: tip_y(pose(k)), 0.025 * s, 0.0, 1.35)       # the reach falls steadily over these
    k_peck = bisect(lambda k: tip_y(pose(k)), 0.002 * s, k_hold, 1.35)
    log(f"Peck: body leans {math.degrees(lean * k_hold):.0f} degrees ({math.degrees(lean * k_peck):.0f} at each peck), "
        f"bill tip {tip_y(pose(k_peck)) * 1000:.1f} mm above the floor at each peck")
    out = []
    m.planted["Peck"] = None
    for f in range(int(T * FPS) + 1):
        t = f / FPS
        k = k_hold * smooth_pulse(t, 0.0, T, 0.5)
        jab = sum(bump(t, c, 0.2) for c in (0.62, 0.92, 1.22))
        out.append(po.solve_clear(pose(k + (k_peck - k_hold) * jab, 0.25 * jab), {})[0])
    return out


def flight_body(po, t, bob=0.0, roll=0.0, fan=0.25):
    """Level body, neck reaching forward, tail fanned a little."""
    s = po.d.s
    neck, head = po.neck(0.35)
    return po.body(hips=(0, bob * s, 0), hips_rot=(0.2, 0, roll), neck=neck, head=(head[0] - 0.15, 0, -roll * 0.8),
                   tail=(-0.15, 0, 0), fan=fan)


def fly_frames(po, m):
    """Flapping flight: full downstroke, then an upstroke with the wrist flexed and the hand swept back."""
    s = m.design.s
    T = CLIPS["Fly"]
    feet = {side: dict(tuck=TUCK * s, flex=1.5, curl=1.3) for side, _ in SIDES}
    out = []
    for f in range(int(round(T * FPS)) + 1):
        t = f / FPS
        w = 2 * math.pi * t / T
        up = max(0.0, -math.sin(w))               # 0 in the downstroke, peaks mid-upstroke
        wings = dict(flap=0.3 + 0.65 * math.cos(w), sweep=0.3 * up, elbow=-0.45 * up, wrist=0.9 * up,
                     twist=0.15 * math.sin(w) - 0.1 * up, fan_p=0.1 * up)
        out.append(po.solve(flight_body(po, t, bob=-0.006 * math.cos(w), fan=0.15), feet, wings)[0])
    return out


def glide_frames(po, m):
    """Gliding on spread wings with the tail fanned, banking gently one way and the other."""
    s = m.design.s
    T = CLIPS["Glide"]
    feet = {side: dict(tuck=TUCK * s, flex=1.5, curl=1.3) for side, _ in SIDES}
    out = []
    for f in range(int(round(T * FPS)) + 1):
        t = f / FPS
        w = 2 * math.pi * t / T
        roll = 0.1 * math.sin(w)
        lw = dict(flap=0.1 + 0.03 * math.sin(w), sweep=0.04, wrist=0.06 + 0.03 * math.sin(w), twist=0.02)
        rw = dict(flap=0.1 - 0.03 * math.sin(w), sweep=0.04, wrist=0.06 - 0.03 * math.sin(w), twist=0.02)
        out.append(po.solve(flight_body(po, t, roll=roll, fan=0.35), feet, {"L": lw, "R": rw})[0])
    return out


# ---------------------------------------------------------------- checks

def check_spec(plan, m):
    sz = plan["size"]

    def measure(g, world, allp):
        out = {"length_m": (float(allp[:, 2].max() - allp[:, 2].min()), sz["length_m"])}
        if sz.get("height_m"):
            out["height_m"] = (float(allp[:, 1].max()), sz["height_m"])
        if sz.get("span_m"):
            c = g.clips().get("Glide")
            if c:
                Pg = pieces.skinned_positions(g, g.pose_at(c, 0.0))
                out["span_m"] = (float(Pg[:, 0].max() - Pg[:, 0].min()), sz["span_m"])
        return out

    feet = [(f"toe.{side}", clip, m.speeds[clip]) for clip in GROUND for side, _ in SIDES]
    return dict(clips=CLIPS, gaits=CLOSED, measure=measure, feet=feet, facing=("head", "hips"))


def extra_checks(path, m, report):
    """The floor check (common/floorcheck.py): no vertex below the floor in any frame of any clip, and the feet on
    it while they stand: in Idle and Peck all the time, in Walk on their planted frames."""
    from common import floorcheck
    planted = {}
    for clip, frames in m.planted.items():
        planted[clip] = {f"foot.{side}": ([f"foot.{side}", f"toe.{side}"], None if frames is None else frames[side])
                         for side, _ in SIDES}
    rows = floorcheck.run(path, report, planted)
    for name, ok, detail in rows:
        print(f"  {'PASS' if ok else 'FAIL'}  {name}: {detail}", flush=True)
    print("  ALL PASS" if report.ok else "  SOME CHECKS FAILED", flush=True)


# ---------------------------------------------------------------- pictures

def real_outline(plan):
    """Side view of a real rock dove standing (facing +z), from typical proportions of its total length L (bill tip
    to tail tip). Points (z, y) in metres, z = 0 at the tail tip."""
    L = plan["size"]["length_m"]
    top = [(1.00, 0.600), (0.96, 0.625), (0.93, 0.650), (0.90, 0.685), (0.86, 0.712), (0.82, 0.715), (0.78, 0.690),
           (0.74, 0.640), (0.68, 0.580), (0.60, 0.540), (0.50, 0.500), (0.40, 0.450), (0.28, 0.380), (0.12, 0.310),
           (0.00, 0.265)]
    under = [(0.03, 0.240), (0.20, 0.270), (0.33, 0.290), (0.42, 0.250), (0.50, 0.205), (0.53, 0.150),
             (0.535, 0.060), (0.50, 0.000), (0.68, 0.000), (0.585, 0.030), (0.58, 0.150), (0.62, 0.200),
             (0.72, 0.270), (0.80, 0.360), (0.86, 0.460), (0.90, 0.540), (0.94, 0.575), (1.00, 0.600)]
    return [(z * L, y * L) for z, y in top + under]


def real_planform(plan):
    """Top view of a real rock dove gliding, from its length L and wingspan: left half (x >= 0), points (x, z) in
    metres, z = 0 at the tail tip. The caller mirrors it."""
    L, h = plan["size"]["length_m"], plan["size"]["span_m"] / 2
    wing = [(0.07, 0.640), (0.30, 0.690), (0.55, 0.665), (0.78, 0.600), (0.93, 0.530), (1.00, 0.490),
            (0.96, 0.450), (0.80, 0.420), (0.60, 0.395), (0.40, 0.370), (0.20, 0.350), (0.07, 0.380)]
    body = [(0.0, 1.0), (0.025, 0.985), (0.045, 0.95), (0.05, 0.90), (0.075, 0.82), (0.095, 0.70), (0.09, 0.50),
            (0.065, 0.38), (0.06, 0.30), (0.10, 0.02), (0.0, 0.0)]
    return [(x * h, z * L) for x, z in wing], [(x * L, z * L) for x, z in body]


def posed_vertices(m):
    """Animal-space vertices of the body as the armature is posed now."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = m.body.evaluated_get(dg)
    me = ev.to_mesh()
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    ev.to_mesh_clear()
    return util.from_bl_np(co.reshape(-1, 3))


def turned_centre(V, degrees):
    """Centre (Blender x, y) of a mesh's bounding box once the turntable has turned it by `degrees`."""
    a = math.radians(degrees)
    xb, yb = V[:, 0], -V[:, 2]
    x = xb * math.cos(a) - yb * math.sin(a)
    y = xb * math.sin(a) + yb * math.cos(a)
    return (x.min() + x.max()) / 2, (y.min() + y.max()) / 2


def render_all(plan, m, report, args):
    t0 = time.time()
    sid = plan["id"]
    out = util.ensure_dir(os.path.join(util.RENDERS, sid))
    only = set(args.only.split(",")) if args.only else {"review", "gallery"}
    V = m.rest_V
    H = float(V[:, 1].max())
    R = float(np.linalg.norm(V - V.mean(0), axis=1).max())
    q = 0.4 if args.quick else 1.0
    studio = render.Studio(m.armature, m.meshes, R, H, samples=int(48 * q))
    glide = m.actions["Glide"]

    if "review" in only:
        sheet = render.load(os.path.join(util.REFERENCE, sid, "model-sheet.jpg"))
        sh, sw = sheet.shape[:2]
        boxes = render.figures(sheet)
        if len(boxes) != len(VIEWS):
            log(f"found {len(boxes)} figures on the sheet, expected {len(VIEWS)}: spacing them evenly")
            boxes = [(int(sw * i / len(VIEWS)), 190, int(sw * (i + 1) / len(VIEWS)), 558) for i in range(len(VIEWS))]
        ppm = float(np.median([(b[3] - b[1]) for b in boxes[:4]])) / H
        elev = 5.0
        # the top view at the same scale shows the real wingspan, wider than the sheet's: it may need more room
        render.set_clip(m.armature, glide, 0)
        Vg = posed_vertices(m)
        render.set_clip(m.armature, None, 0)
        gu, gv = -Vg[:, 0], Vg[:, 2]
        prev_right = boxes[3][2] + 20
        top_cx = max((boxes[4][0] + boxes[4][2]) / 2, prev_right + (gu.max() - gu.min()) / 2 * ppm + 10)
        cw = int(max(sw, top_cx + (gu.max() - gu.min()) / 2 * ppm + 30))

        canvas = render.blank(cw, sh, (1, 1, 1))
        for (name, ang), b in zip(VIEWS, boxes):
            if ang is None:
                render.set_clip(m.armature, glide, 0)
                studio.turn(180)
                studio.floor.hide_render = True             # seen from above, the floor is all shadow
                cy = (b[1] + b[3]) / 2
                ox = top_cx - (gu.min() + gu.max()) / 2 * ppm
                oy = cy + (gv.min() + gv.max()) / 2 * ppm
                studio.ortho((cw, sh), ppm, 89.9, (ox, oy))
                x0, x1 = int(ox + gu.min() * ppm) - 30, int(ox + gu.max() * ppm) + 30
                y0, y1 = int(oy - gv.max() * ppm) - 30, int(oy - gv.min() * ppm) + 30
                box = (max(0, x0), max(0, y0), min(cw, x1), min(sh, y1))
                render.over(canvas, studio.shoot(box), box[0], box[1])
                render.set_clip(m.armature, None, 0)
                studio.floor.hide_render = False
                continue
            a = math.radians(ang)
            xb = V[:, 0] * math.cos(a) - (-V[:, 2]) * math.sin(a)
            cx = (xb.min() + xb.max()) / 2
            ox = (b[0] + b[2]) / 2 - cx * ppm
            oy = b[3]
            studio.turn(ang)
            studio.ortho((cw, sh), ppm, elev, (ox, oy))
            x0 = int(ox + xb.min() * ppm) - 30
            x1 = int(ox + xb.max() * ppm) + 30
            img = studio.shoot((max(0, x0), 40, min(cw, x1), sh - 10))
            render.over(canvas, img, max(0, x0), 40)
        studio.turn(0)
        sheet_row = render.blank(cw, sh, (1, 1, 1))
        render.over(sheet_row, sheet, 0, 0)
        rows = [("MODEL SHEET (REFERENCE)", sheet_row),
                ("BUILD, SAME VIEWS AND SCALE (TOP VIEW: GLIDE POSE, REAL WINGSPAN)", canvas)]

        # clip frames: name -> (seconds, turntable angle, elevation, fill)
        picks = {"Idle": (1.0, -38, 8, 0.95), "Walk": (0.1, -90, 6, 0.95), "Peck": (1.0, -60, 8, 0.72),
                 "Fly": (0.0, -150, 22, 0.62), "Glide": (0.5, -30, 28, 0.62)}
        tw = cw // len(CLIPS)
        tiles = []
        for name in CLIPS:
            sec, ang, el, fill = picks[name]
            render.set_clip(m.armature, m.actions[name], int(round(sec * FPS)))
            studio.turn(ang)
            Vp = posed_vertices(m)                  # frame the pose, not the rest pose (Peck leans far forward)
            cx, cy = turned_centre(Vp, ang)
            studio.persp((tw, tw), 0, el, lens=60, fill=fill,
                         target=Vector((cx, cy, (Vp[:, 1].min() + Vp[:, 1].max()) / 2)))
            tiles.append((name, render.flatten(studio.shoot())))
        render.set_clip(m.armature, None, 0)
        studio.turn(0)
        clip_row = render.blank(cw, tw + 34)
        for i, (name, img) in enumerate(tiles):
            render.over(clip_row, img, i * tw, 34)
            render.text(clip_row, f"{name} {CLIPS[name]:.1f} S", i * tw + 10, 4, 2)
            if name in m.speeds:
                render.text(clip_row, f"{m.speeds[name]:.2f} M/S", i * tw + 10, 20, 2)

        # silhouettes over a real rock dove: side (rest pose) and top (Glide pose)
        sil_h = 440
        sil = render.blank(cw, sil_h)
        L = plan["size"]["length_m"]
        half = cw // 2
        ppm2 = min((sil_h - 90) / max(H, 0.75 * L), (half - 60) / (1.25 * L))
        studio.turn(-90)
        zmin, zmax = float(V[:, 2].min()), float(V[:, 2].max())
        ox = half * 0.5 + (zmin + zmax) / 2 * ppm2              # facing left: +z is screen-left
        studio.ortho((half, sil_h), ppm2, 0.0, (ox, sil_h - 20))
        img = studio.shoot()
        studio.turn(0)
        fill = np.array([0.62, 0.72, 0.93])
        a = img[..., 3:4]
        sil[:, :half, :3] = sil[:, :half, :3] * (1 - a) + (fill * 0.55 + img[..., :3] * 0.45) * a
        pts = [(ox - (zmin + z) * ppm2, sil_h - 20 - y * ppm2) for z, y in real_outline(plan)]
        render.line(sil, pts, (0.1, 0.25, 0.6), 3)
        render.line(sil, [(20, sil_h - 20), (half - 20, sil_h - 20)], (0.6, 0.6, 0.6), 1)
        render.text(sil, "SIDE (FILLED) OVER A REAL ROCK DOVE (BLUE),", 16, 10, 2)
        render.text(sil, "FROM ITS LENGTH AND TYPICAL PROPORTIONS", 16, 28, 2)
        # top: Glide pose seen from above, head up
        sz = plan["size"]
        ppm3 = min((cw - half - 60) / (sz["span_m"] * 1.08), (sil_h - 90) / (L * 1.1))
        render.set_clip(m.armature, glide, 0)
        studio.turn(180)
        studio.floor.hide_render = True
        ctr = (half / 2, sil_h / 2 + 20)
        oxt = ctr[0] - (gu.min() + gu.max()) / 2 * ppm3
        oyt = ctr[1] + (gv.min() + gv.max()) / 2 * ppm3
        studio.ortho((cw - half, sil_h), ppm3, 89.9, (oxt, oyt))
        img = studio.shoot()
        render.set_clip(m.armature, None, 0)
        studio.floor.hide_render = False
        studio.turn(0)
        a = img[..., 3:4]
        sil[:, half:, :3] = sil[:, half:, :3] * (1 - a) + (fill * 0.55 + img[..., :3] * 0.45) * a
        wing, bodyline = real_planform(plan)
        z_tail = float(gv.min())                                   # the build's tail tip, to line the outlines up

        def tp(x, z):
            return (half + oxt - x * ppm3, oyt - (z_tail + z) * ppm3)
        for sgn in (1, -1):
            render.line(sil, [tp(sgn * x, z) for x, z in wing], (0.1, 0.25, 0.6), 3)
            render.line(sil, [tp(sgn * x, z) for x, z in bodyline], (0.1, 0.25, 0.6), 3)
        render.text(sil, "GLIDE FROM ABOVE OVER A REAL ROCK DOVE (BLUE),", half + 16, 10, 2)
        render.text(sil, "FROM ITS LENGTH AND WINGSPAN", half + 16, 28, 2)
        facts = report.facts
        render.text(sil, f"PLAN: LENGTH {sz['length_m']:.2f} M, SPAN {sz['span_m']:.2f} M.  BUILD: LENGTH "
                         f"{facts.get('length_m', 0):.3f} M, SPAN {facts.get('span_m', 0):.3f} M, STANDS "
                         f"{H:.3f} M TALL", 16, sil_h - 16, 2)

        title_h = 56
        heights = [title_h] + [r[1].shape[0] + 30 for r in rows] + [clip_row.shape[0] + 30, sil_h + 10]
        sheet_img = render.blank(cw, sum(heights))
        render.text(sheet_img, f"{plan['name'].upper()} ({plan['scientific_name'].upper()}) - REVIEW", 16, 12, 3)
        tris = facts.get("triangles", 0)
        render.text(sheet_img, f"{tris:,} TRIANGLES, {facts.get('bytes', 0) / 1000:.0f} KB, "
                               f"{'ALL CHECKS PASS' if report.ok else 'SOME CHECKS FAIL'}", 16, 38, 2)
        y = title_h
        for label, img in rows:
            render.text(sheet_img, label, 16, y + 8, 2)
            render.over(sheet_img, img, 0, y + 30)
            y += img.shape[0] + 30
        render.text(sheet_img, "ONE FRAME FROM EACH CLIP", 16, y + 8, 2)
        render.over(sheet_img, clip_row, 0, y + 30)
        y += clip_row.shape[0] + 30
        render.over(sheet_img, sil, 0, y)
        render.save(sheet_img, os.path.join(out, "review.jpg"), 88)
        render.save(canvas, os.path.join(out, "plain.jpg"), 90)
        log(f"review sheet {os.path.join(out, 'review.jpg')}")

    if "frames" in only:
        # contact strips for checking the motion: 8 frames of every clip, side and three-quarter from above
        studio.scene.cycles.samples = 8
        tw = 240
        strip = render.blank(tw * 8, (tw + 20) * len(CLIPS) * 2)
        y = 0
        for name in CLIPS:
            n = int(round(CLIPS[name] * FPS))
            fill = 0.5 if name in ("Fly", "Glide") else 0.8
            for ang, el in ((-90, 4), (-38, 20)):
                studio.turn(ang)
                studio.persp((tw, tw), 0, el, lens=60, fill=fill, target_z=H * 0.45)
                for i in range(8):
                    f = int(round(i * n / 8))
                    render.set_clip(m.armature, m.actions[name], f)
                    render.over(strip, render.flatten(studio.shoot()), i * tw, y + 20)
                    render.text(strip, f"{name} {f}", i * tw + 6, y + 4, 2)
                y += tw + 20
        render.set_clip(m.armature, None, 0)
        studio.turn(0)
        render.save(strip, os.path.join(out, "frames.jpg"), 85)
        log(f"contact strips {os.path.join(out, 'frames.jpg')}")

    if "gallery" in only:
        studio.scene.cycles.samples = int(96 * q)
        studio.turn(-38)
        cx, cy = turned_centre(V, -38)
        studio.persp((1200, 1500), 0, 9, lens=80, fill=1.2, target=Vector((cx, cy, H * 0.45)))
        img = render.flatten(studio.shoot())
        studio.turn(0)
        path = os.path.join(util.ROOT, plan["folder"], "screenshots", sid + ".jpg")
        render.save(img, path, 92)
        log(f"gallery picture {path}")
    log(f"pictures in {time.time() - t0:.1f} s")

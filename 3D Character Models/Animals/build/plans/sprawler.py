"""Sprawler: lizards, crocodiles, salamanders, axolotls; turtles with the shell option. Pilots: the green iguana and the
green sea turtle.

A sprawler holds its legs out to the sides: the upper arm and thigh stick out sideways from the body, the elbows and
knees are out and up, and the forearms and shins come down to feet planted flat. It walks with diagonal pairs of legs
while its trunk bends from side to side in a standing wave (the shoulders and hips turn in opposite directions, which
lengthens each stride), and its tail follows that wave.

The body is built as separately meshed groups joined into one skinned mesh, so pieces that overlap never fuse:
  - lizards: the smooth body (trunk, neck, head, jaw, dewlap, legs and tail), the four feet with their long toes (on a
    finer grid), and the dorsal crest (soft spines, each rigid on the bone under its base);
  - turtles (option `shell`): the shell (carapace and plastron, rigid, with grooves between the scutes), the head and
    neck, the tail, and four flippers (flat paddles drawn spread out, then moved into the rest pose).
A species preset (SHAPES) holds metres read off its model sheet for an animal of the preset's `length` (snout-vent
length, or carapace length for turtles); the plan's real sizes then scale it, so the sizes in the plan win.

Bones: root, hips, spine.1 ... spine.N (N by preset: 4 for the iguana, 0 for turtles, whose spine is fused to the shell),
chest, neck.1, neck.2, head, jaw, dewlap (lizards that have one), tail.1 ... tail.K; per leg upperarm, forearm,
frontfoot, fronttoe (front) and thigh, shin, hindfoot, hindtoe (hind), .L and .R. A turtle's flipper uses the same four
bones: the upper bone inside the shell, the forearm at the root, the foot bone along the paddle and the toe bone at its tip.
Clips: Idle, Walk, Look; Run for animals without a shell; Swim for swimmers (option `swimmer`). A turtle's Walk is its
land crawl.
"""
import math
import os
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

from common import anim, materials, patterns, pieces, render, rig, shapes, util
from common.loft import fin, loft
from common.refine import refine
from common.rig import Chain
from common.shapes import ellipsoid, round_cone, tube
from common.util import FPS, bl, log

OUTLINE_DEFAULT = False          # decided at Gate 1 (2026-12-31): no toon outline on any model
SIDES = (("L", 1.0), ("R", -1.0))
LEG_BONES = {"F": ("upperarm", "forearm", "frontfoot", "fronttoe"), "H": ("thigh", "shin", "hindfoot", "hindtoe")}
LEGS = {f"{side}{k}": (tuple(f"{b}.{side}" for b in LEG_BONES[k]), "chest" if k == "F" else "hips")
        for side, _ in SIDES for k in "FH"}
PAIRS = (("LF", "RH"), ("RF", "LH"))         # diagonal pairs

# ---------------------------------------------------------------- species shape presets
# Metres, for an animal of snout-vent (or carapace) length `length`; x is the animal's left, z forward, y up; the
# origin is on the floor under the middle of the trunk.

SHAPES = {
    "green-iguana": dict(
        kind="lizard", length=0.36, spine_bones=4, tail_bones=10,
        grid=0.0026, body_tris=4150, feet_grid=0.0011, feet_tris=1950, crest_grid=0.0010, crest_tris=520,
        sigma=0.010,
        # the trunk chain, back to front: hips (pelvis centre), spine.1 ... spine.N, chest (shoulders), neck base
        spine=[(0, 0.060, -0.100), (0, 0.064, -0.070), (0, 0.068, -0.040), (0, 0.072, -0.010), (0, 0.077, 0.020),
               (0, 0.085, 0.050), (0, 0.112, 0.074)],
        neck=[(0, 0.112, 0.074), (0, 0.152, 0.090), (0, 0.188, 0.106)],
        head=((0, 0.188, 0.106), (0, 0.192, 0.222)),
        jaw=((0, 0.168, 0.118), (0, 0.160, 0.215)),
        dewlap=((0, 0.140, 0.165), (0, 0.072, 0.138)),
        # trunk cross-sections (z, top, bottom, half width)
        trunk=[(-0.152, 0.074, 0.036, 0.028), (-0.125, 0.086, 0.029, 0.035), (-0.095, 0.097, 0.024, 0.043),
               (-0.045, 0.106, 0.021, 0.049), (0.000, 0.113, 0.022, 0.051), (0.040, 0.124, 0.027, 0.050),
               (0.075, 0.148, 0.040, 0.046), (0.105, 0.180, 0.070, 0.040)],
        skull=((0, 0.204, 0.150), (0.054, 0.047, 0.068)),
        snout=((0, 0.197, 0.178), (0, 0.187, 0.196), 0.044, 0.026),
        jowl=((0.034, 0.163, 0.128), (0.030, 0.036, 0.042)),
        chin=((0, 0.164, 0.168), (0.044, 0.023, 0.052)),
        throat=((0, 0.138, 0.110), (0.036, 0.034, 0.044)),
        neck_r=((0, 0.140, 0.090), (0.047, 0.058, 0.050)),
        # the dewlap: a thin fold of throat skin, its top edge along the underside of the jaw and throat from just
        # behind the chin back to the chest, its lower edge one curve, deepest about halfway back, running into the
        # chest; (z, y) round its outline, the root inside the throat
        dewlap_outline=[(0.192, 0.152), (0.186, 0.132), (0.176, 0.102), (0.162, 0.073), (0.145, 0.053),
                        (0.125, 0.042), (0.104, 0.040), (0.085, 0.042), (0.068, 0.040), (0.052, 0.036),
                        (0.046, 0.062), (0.070, 0.085), (0.100, 0.108), (0.135, 0.130), (0.170, 0.148)],
        dewlap_root=(0.45, 0.020),                  # the pale throat colour covers this part of it, measured down from
        #                                             the throat, and this far (m) out from the jaw and throat
        eye=dict(at=(0.050, 0.214, 0.162), r=0.028, sink=0.42, highlight=(-0.25, 0.55, 0.8), cap=0.24),
        cheek=dict(at=(0.050, 0.147, 0.122), r=0.0215, h=0.0045, rim=0.0004, skirt=0.003, rings=3, segments=40),
        #                                           the big round subtympanic scale: a smooth lens on the jowl
        ear=dict(at=(0.046, 0.188, 0.106), r=0.009),                 # the eardrum behind the eye, painted
        # legs (left side): shoulder/hip, elbow/knee, wrist/ankle, toe base (the paw), toe tip; radii along the limb
        front=[(0.040, 0.085, 0.055), (0.102, 0.080, 0.046), (0.108, 0.021, 0.070), (0.114, 0.0085, 0.098),
               (0.120, 0.0050, 0.131)],
        hind=[(0.036, 0.062, -0.095), (0.111, 0.069, -0.081), (0.127, 0.022, -0.113), (0.148, 0.0085, -0.091),
              (0.176, 0.0050, -0.058)],
        front_r=(0.022, 0.0185, 0.017, 0.0135), hind_r=(0.026, 0.021, 0.019, 0.015),
        palm=(0.0145, 0.0125, (1.45, 0.62)),        # palm radius at the wrist and the toe base, squash (across, up)
        # toes: angle from the toe bone's direction (degrees, + toward the outside), length (m), base offset across
        # the palm (m, + outside)
        front_toes=[(-58, 0.023, -0.0105), (-27, 0.033, -0.0055), (0, 0.039, 0.0), (25, 0.037, 0.0055),
                    (52, 0.026, 0.0100)],
        hind_toes=[(-46, 0.020, -0.011), (-20, 0.031, -0.0058), (2, 0.040, 0.0), (24, 0.049, 0.0058),
                   (80, 0.026, 0.0072)],
        toe_r=(0.0056, 0.0037), toe_tip=0.0046,
        tail_rest=0.0035,                           # clearance of the tail over the floor where it lies on it
        tail_r=(0.030, 0.0022),                     # tail radius at the vent and the tip
        tail_lift=0.30,                             # length over which the tail comes down from the vent to the floor
        vent=(0, 0.052, -0.136),
        crest=dict(z=(0.098, -0.200), n=17, height=((0.080, 0.040), (0.02, 0.030), (-0.10, 0.014), (-0.200, 0.006)),
                   rake=0.72, r=(0.0085, 0.0026), squash=0.30, sink=0.005),
        tail_bands=dict(start=0.075, period=0.104, width=0.050, tip=0.955),
        body_bands=dict(z=(0.010, -0.034, -0.078), width=0.018, low=0.060, slant=0.35),
        belly=[(-0.150, 0.040), (-0.10, 0.042), (0.0, 0.046), (0.05, 0.060), (0.09, 0.095), (0.13, 0.140),
               (0.16, 0.150), (0.20, 0.166), (0.235, 0.176)],
        palette=dict(body=0, belly=1, band=2, crest=3, cheek=4),
        # gaits: the front feet stand a little behind their rest spot on average (`fore`), where the arm reaches best
        walk=dict(period=0.9, speed=0.22, duty=0.65, lift=0.020, girdle=(0.27, 0.23), fore=-0.018, hind=1 / 27),
        run=dict(period=0.4, speed=0.85, duty=0.42, lift=0.030, girdle=(0.34, 0.30), fore=-0.020, hind=-0.08),
    ),
    "sea-turtle": dict(
        kind="turtle", length=0.95, spine_bones=0, tail_bones=2,
        shell_grid=0.0055, shell_tris=1100, head_grid=0.0045, head_tris=1000, flipper_grid=0.0035,
        flipper_tris=(300, 210), sigma=0.02,
        spine=[(0, 0.150, -0.250), (0, 0.150, 0.100), (0, 0.165, 0.330)],
        neck=[(0, 0.165, 0.330), (0, 0.208, 0.440), (0, 0.262, 0.520)],
        head=((0, 0.262, 0.520), (0, 0.280, 0.800)),
        jaw=((0, 0.222, 0.600), (0, 0.212, 0.790)),
        tail=[(0, 0.115, -0.385), (0, 0.092, -0.455), (0, 0.078, -0.512)],
        tail_r=(0.045, 0.032, 0.010),
        # shell planform half width (z, hw), dome top (z, y), the margin's height (z, y)
        plan_hw=[(-0.475, 0.020), (-0.445, 0.115), (-0.370, 0.232), (-0.230, 0.330), (-0.070, 0.378),
                 (0.080, 0.384), (0.220, 0.356), (0.340, 0.284), (0.420, 0.186), (0.462, 0.080), (0.475, 0.020)],
        dome=[(-0.475, 0.165), (-0.380, 0.275), (-0.220, 0.385), (-0.020, 0.432), (0.170, 0.425),
              (0.330, 0.365), (0.475, 0.245)],
        rim=[(-0.475, 0.125), (-0.400, 0.150), (-0.300, 0.155), (-0.200, 0.135), (-0.100, 0.115), (0.000, 0.118), (0.150, 0.170),
             (0.250, 0.245), (0.380, 0.245), (0.475, 0.225)],
        lip=0.022,
        plastron=dict(z=(-0.360, 0.355), scale=0.84, top=0.150, bottom=-0.040, egg=-0.22, flat=0.0, round=0.065),
        # scutes: Voronoi seeds of the vertebral (z) and costal (x, z) plates, and of the marginals: this far in from
        # the edge, this many down each side (the first on the midline); groove (depth, half width), seam width (m)
        vertebrals=[0.300, 0.135, -0.035, -0.200, -0.345],
        costals=dict(x=0.215, z=[0.222, 0.052, -0.118, -0.272]),
        marginal_inset=0.030, marginals=9, groove=(0.0045, 0.012), seam=0.0085,
        streaks=dict(rays=2, width=(0.044, 0.011), r0=0.0, edge=0.018),
        skull=((0, 0.307, 0.640), (0.155, 0.132, 0.158)),
        snout=((0, 0.291, 0.705), (0, 0.271, 0.762), 0.098, 0.064),
        cheek=((0.090, 0.245, 0.610), (0.075, 0.075, 0.085)),
        chin=((0, 0.217, 0.690), (0.100, 0.048, 0.095)),
        throat=((0, 0.205, 0.555), (0.110, 0.068, 0.095)),
        neck_tube=([(0, 0.170, 0.300), (0, 0.212, 0.440), (0, 0.262, 0.525)], [0.100, 0.096, 0.090]),
        eye=dict(at=(0.122, 0.327, 0.708), r=0.052, sink=0.40, highlight=(-0.25, 0.6, 0.75), cap=0.24,
                 ring=0.020),
        pale_line=((0.700, 0.241), 0.30),           # the pale lower jaw and throat: below this line (z, y), slope
        # head scales: Voronoi seeds (left side and midline) in metres relative to the skull centre
        head_scales=[(0.000, 0.118, 0.110), (0.042, 0.128, 0.058), (0.000, 0.138, -0.015), (0.068, 0.118, -0.060),
                     (0.000, 0.112, -0.115), (0.108, 0.096, 0.015), (0.140, 0.035, -0.055), (0.120, 0.060, -0.130),
                     (0.060, 0.075, 0.150), (0.125, -0.020, 0.075), (0.050, 0.080, -0.165)],
        scale_line=0.0115,
        # flippers (left side): shoulder/hip (in the shell), root, wrist, paw, tip
        front=[(0.300, 0.152, 0.250), (0.338, 0.146, 0.238), (0.458, 0.108, 0.165), (0.606, 0.060, 0.050),
               (0.744, 0.012, -0.060)],
        hind=[(0.160, 0.100, -0.250), (0.272, 0.058, -0.262), (0.300, 0.052, -0.392), (0.334, 0.031, -0.472),
              (0.366, 0.0080, -0.550)],
        # paddle outlines (along the flipper from its root, across: + toward the leading edge), in units of the
        # paddle's length; half thickness at the leading and trailing edge (m)
        front_blade=dict(length=0.50, root=0.035, outline=[
            (0.00, 0.075), (0.12, 0.105), (0.30, 0.128), (0.52, 0.122), (0.72, 0.090), (0.88, 0.048), (0.97, 0.016),
            (1.00, 0.000), (0.95, -0.030), (0.82, -0.070), (0.62, -0.118), (0.42, -0.152), (0.24, -0.140),
            (0.10, -0.092), (0.00, -0.070)], thick=(0.020, 0.009), arm=(0.050, 0.040), cells=0.072, tilt=0.42),
        hind_blade=dict(length=0.24, root=0.030, outline=[
            (0.00, 0.080), (0.20, 0.150), (0.45, 0.205), (0.70, 0.215), (0.88, 0.180), (0.98, 0.110), (1.00, 0.020),
            (0.95, -0.070), (0.80, -0.150), (0.58, -0.205), (0.35, -0.200), (0.15, -0.140), (0.00, -0.080)],
            thick=(0.016, 0.008), arm=(0.044, 0.036), cells=0.058, tilt=0.30),
        rim_band=0.012,
        palette=dict(shell=0, streak=1, skin=2, line=3, pale=4),
        walk=dict(period=2.4, speed=0.080, duty=0.5, lift=0.06, hind=(0.0, 0.30)),   # hind: where its push starts, and
                                                                            # for what part of the front's
        swim=dict(period=1.8, speed=0.55),
    ),
}


def preset(plan):
    S = SHAPES[plan["id"]]
    return S, plan["size"]["length_m"] / S["length"]


def clip_lengths(plan):
    S, _ = preset(plan)
    out = {"Idle": 4.0, "Walk": S["walk"]["period"]}
    if "shell" not in plan["options"]:
        out["Run"] = S["run"]["period"]
    out["Look"] = 3.0
    if "swimmer" in plan["options"]:
        out["Swim"] = S["swim"]["period"]
    return out


def gait_clips(plan):
    return {c for c in ("Walk", "Run", "Swim") if c in clip_lengths(plan)}


# ---------------------------------------------------------------- small helpers

def resample(points, n):
    """n points evenly spaced by arc length along a polyline."""
    pts = np.array(points, float)
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])
    out = []
    for t in np.linspace(0, cum[-1], n):
        i = min(int(np.searchsorted(cum, t, side="right") - 1), len(seg) - 1)
        u = (t - cum[i]) / seg[i]
        out.append(pts[i] + (pts[i + 1] - pts[i]) * u)
    return out


def surface_down(parts, x, z, y_hi, y_lo=0.0):
    """Height of the body's top surface above (x, z): bisection down a vertical line on the field."""
    lo, hi = y_lo, y_hi
    for _ in range(40):
        mid = (lo + hi) / 2
        if shapes.field(parts, np.array([[x, mid, z]]))[0] > 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def voronoi(q, seeds):
    """Nearest seed index and distance to the nearest cell wall (bisector of the two nearest seeds) for points q."""
    D = np.linalg.norm(q[:, None, :] - seeds[None, :, :], axis=2)
    order = np.argsort(D, axis=1)
    i1, i2 = order[:, 0], order[:, 1]
    d1, d2 = D[np.arange(len(q)), i1], D[np.arange(len(q)), i2]
    gap = np.linalg.norm(seeds[i1] - seeds[i2], axis=1)
    return i1, (d2 * d2 - d1 * d1) / (2 * np.maximum(gap, 1e-9))


def first_harmonic(fn, period, n=120):
    """The first Fourier harmonic of a periodic function, as a function of time."""
    ts = np.arange(n) * period / n
    v = np.array([fn(t) for t in ts])
    w = 2 * math.pi * ts / period
    a, b = 2 * np.mean(v * np.cos(w)), 2 * np.mean(v * np.sin(w))
    return lambda t: a * math.cos(2 * math.pi * t / period) + b * math.sin(2 * math.pi * t / period)


def smooth_pulse(t, a, b, ramp):
    """0 before a, eases to 1 over `ramp`, holds, eases back to 0 ending at b."""
    if t <= a or t >= b:
        return 0.0
    return min(util.ease((t - a) / ramp), util.ease((b - t) / ramp))


# ---------------------------------------------------------------- the design: bones, mesh groups, zones

class Design:
    pass


def design(plan):
    S, s = preset(plan)
    d = Design()
    d.S, d.s = S, s
    d.kind = S["kind"]
    d.shell = "shell" in plan["options"]
    P = lambda p: np.asarray(p, float) * s                              # noqa: E731
    d.P = P
    sp = [P(p) for p in S["spine"]]
    nk = [P(p) for p in S["neck"]]
    hd = [P(p) for p in S["head"]]
    jw = [P(p) for p in S["jaw"]]
    F = (0, 0, 1)

    # bones -----------------------------------------------------------------
    trunk = ["hips"] + [f"spine.{i + 1}" for i in range(S["spine_bones"])] + ["chest"]
    d.trunk = trunk
    bones = [dict(name="root", head=(0, 0, 0), tail=(0, 0, 0.1 * s), up=(0, 1, 0))]
    for i, name in enumerate(trunk):
        bones.append(dict(name=name, head=sp[i], tail=sp[i + 1], parent="root" if i == 0 else trunk[i - 1],
                          connect=i > 0))
    bones += [dict(name="neck.1", head=nk[0], tail=nk[1], parent="chest", up=F),
              dict(name="neck.2", head=nk[1], tail=nk[2], parent="neck.1", connect=True, up=F),
              dict(name="head", head=hd[0], tail=hd[1], parent="neck.2", connect=True),
              dict(name="jaw", head=jw[0], tail=jw[1], parent="head")]
    if "dewlap" in S:
        bones.append(dict(name="dewlap", head=P(S["dewlap"][0]), tail=P(S["dewlap"][1]), parent="head", up=F))
    # tail bones evenly along the tail curve
    if d.kind == "lizard":
        tail_pts, tail_r = lizard_tail(S, s, plan["size"]["tail_m"])
    else:
        tail_pts, tail_r = [P(p) for p in S["tail"]], [r * s for r in S["tail_r"]]
    d.tail_pts, d.tail_r = tail_pts, tail_r
    K = S["tail_bones"]
    tj = resample(tail_pts, K + 1)
    d.tail_joints = tj
    d.tail_names = [f"tail.{i + 1}" for i in range(K)]
    for i in range(K):
        bones.append(dict(name=f"tail.{i + 1}", head=tj[i], tail=tj[i + 1], parent="hips" if i == 0 else f"tail.{i}",
                          connect=i > 0))
    legs = {}
    for side, sx in SIDES:
        m = lambda p, sx=sx: np.asarray(p, float) * np.array([sx, 1, 1]) * s      # noqa: E731
        for key in "FH":
            J = [m(p) for p in S["front" if key == "F" else "hind"]]
            if S["kind"] == "turtle":
                Jl = flipper_on_floor(S, s, [P(p) for p in S["front" if key == "F" else "hind"]], key)
                J = [q * np.array([sx, 1, 1]) for q in Jl]
            nm = [f"{b}.{side}" for b in LEG_BONES[key]]
            legs[side + key] = (J, nm)
            parent = "chest" if key == "F" else "hips"
            for i in range(4):
                up = (0, 1, 0) if i < 2 else None
                bones.append(dict(name=nm[i], head=J[i], tail=J[i + 1], parent=parent if i == 0 else nm[i - 1],
                                  connect=i > 0, up=up))
    d.bones = bones
    d.bone_names = [b["name"] for b in bones]
    d.legs = legs
    if d.kind == "lizard":
        lizard_groups(plan, d)
    else:
        turtle_groups(plan, d)
    return d


# ---------------------------------------------------------------- lizards

def lizard_tail(S, s, Lt):
    """The tail's centre line from the vent, Lt metres long, coming down to lie just above the floor, and its radius
    at each point."""
    vent = np.asarray(S["vent"], float) * s
    r0, r1 = S["tail_r"][0] * s, S["tail_r"][1] * s
    n = 80
    u = np.linspace(0, 1, n)
    r = r1 + (r0 - r1) * (1 - u) ** 1.05
    clear = S["tail_rest"] * s
    lift = util.smoothstep(S["tail_lift"] * s / Lt, 0.0, u)
    y = r + clear + (vent[1] - r0 - clear) * lift
    # z by arc length: each step of the curve is Lt / (n - 1) long
    ds = Lt / (n - 1)
    pts = [vent.copy()]
    for i in range(1, n):
        dy = y[i] - y[i - 1]
        dz = math.sqrt(max(ds * ds - dy * dy, 1e-12))
        pts.append(np.array([0.0, y[i], pts[-1][2] - dz]))
    return pts, list(r)


def lizard_groups(plan, d):
    S, s, P = d.S, d.s, d.P
    names = d.bone_names
    pal = S["palette"]
    sp = [P(p) for p in S["spine"]]
    nk = [P(p) for p in S["neck"]]
    trunk_chain = Chain(sp, d.trunk, 0.03 * s)
    neck_chain = Chain([sp[-2]] + nk, ["chest", "neck.1", "neck.2"], 0.03 * s)
    tail_chain = Chain([sp[0] + P((0, 0, -0.01))] + d.tail_joints, ["hips"] + d.tail_names, 0.04 * s)

    core = [loft("trunk", [(z * s, t * s, b * s, w * s) for z, t, b, w in S["trunk"]], egg=0.12, bind=trunk_chain)]
    c, r = S["neck_r"]
    core.append(ellipsoid("neck", P(c), P(r), k=0.035 * s, bind=neck_chain))
    c, r = S["throat"]
    core.append(ellipsoid("throat", P(c), P(r), k=0.03 * s, bind=neck_chain))
    c, r = S["skull"]
    skull = ellipsoid("skull", P(c), P(r), k=0.03 * s, bind={"head": 1})
    core.append(skull)
    a, b, r1, r2 = S["snout"]
    core.append(round_cone("snout", P(a), P(b), r1 * s, r2 * s, squash=(1.0, 0.86), k=0.025 * s, bind={"head": 1}))
    c, r = S["chin"]
    core.append(ellipsoid("chin", P(c), P(r), k=0.012 * s, bind={"jaw": 1}))
    for side, sx in SIDES:
        c, r = S["jowl"]
        core.append(ellipsoid(f"jowl.{side}", P(c) * np.array([sx, 1, 1]), P(r), k=0.025 * s, bind={"head": 1}))
    # where the cheek scales sit: their lenses are meshed on their own in build(), so they come out round and smooth
    cheeks = []
    for side, sx in SIDES:
        at = P(S["cheek"]["at"]) * np.array([sx, 1, 1])
        surf = shapes.project(core, at[None, :], 10)[0]
        cheeks.append((surf, shapes.normals(core, surf[None, :])[0]))
    # the dewlap's back half rides the chest, its front half the dewlap bone, which swings it out in the display
    dew = fin("dewlap", (0, 0, 0), (0, 0, 1), (0, 1, 0), [(z * s, y * s) for z, y in S["dewlap_outline"]],
              core=0.0065 * s, edge=0.0034 * s, depth=0.016 * s, k=0.016 * s,
              bind=Chain([P((0, 0.072, 0.058)), P((0, 0.058, 0.112)), P((0, 0.146, 0.186))], ["chest", "dewlap"],
                         0.025 * s))
    legs = []
    for side, sx in SIDES:
        for key in "FH":
            J, nm = d.legs[side + key]
            rr = [v * s for v in S["front_r" if key == "F" else "hind_r"]]
            # the upper limb starts inside the trunk; the lower limb ends inside the palm
            a0 = J[0] + (J[0] - J[1]) * 0.15
            legs.append(tube(f"leg.{side}{key}", [a0, J[1], J[2] + (J[3] - J[2]) * 0.2], [rr[0], rr[1], rr[2]],
                             k=0.016 * s, k_inner=0.006 * s, bind=Chain(J, nm, 0.014 * s)))
            # elbow / knee knob, so the joint reads
            legs.append(ellipsoid(f"knob.{side}{key}", J[1], (rr[1] * 1.08,) * 3, k=0.008 * s,
                                  bind=Chain(J, nm, 0.012 * s)))
    tail = tube("tail", [sp[0] + P((0, 0.0, -0.02))] + d.tail_pts, [S["tail_r"][0] * s * 1.05] + d.tail_r,
                k=0.03 * s, bind=tail_chain)
    parts = core + [dew.part] + legs + [tail]
    d.core, d.leg_parts, d.dewlap_part, d.tail_part = core, legs, dew.part, tail
    d.head_parts = [skull] + [p for p in core if p.bind == {"head": 1}]
    d.cheeks = cheeks

    # colour zones (negative inside) -------------------------------------------
    belly_z = np.array([b[0] for b in S["belly"]]) * s
    belly_y = np.array([b[1] for b in S["belly"]]) * s

    # the dewlap's root: the part of it nearest the throat, from the throat's underside down `dewlap_root` of the way
    # to its lower edge, takes the throat's colour, so it reads as a fold of the throat
    dz_ = np.linspace(0.04, 0.20, 65) * s
    poly = np.array([(z * s, y * s) for z, y in S["dewlap_outline"]])
    root_y = []
    for z in dz_:
        ys = np.linspace(0.0, 0.25 * s, 251)
        q = np.stack([np.zeros_like(ys), ys, np.full_like(ys, z)], 1)
        inside = np.nonzero(shapes.field(core, q) < 0)[0]
        flap = np.nonzero(pieces.polygon_distance(np.stack([np.full_like(ys, z), ys], 1), poly) < 0)[0]
        if len(inside) and len(flap) and ys[flap[0]] < ys[inside[0]]:
            under, lower = ys[inside[0]], ys[flap[0]]
            root_y.append(under - S["dewlap_root"][0] * (under - lower))
        else:
            root_y.append(-1.0)
    root_y = np.array(root_y)

    def belly(p):
        dc = shapes.field(core, p)
        dl = shapes.field(legs, p)
        dd = dew.part.fn(p)
        dt = tail.fn(p)
        line = p[:, 1] - np.interp(p[:, 2], belly_z, belly_y)
        return patterns.intersect(line, dc - dl + 0.002 * s, dc - dd + 0.0015 * s, dc - dt + 0.004 * s,
                                  -(p[:, 2] - belly_z[0]))

    jaw_throat = [q for q in core if q.name in ("throat", "chin", "skull", "snout", "jowl.L", "jowl.R")]

    def dewlap_root(p):
        dc = shapes.field(core, p)
        dd = dew.part.fn(p)
        down = np.interp(p[:, 2], dz_, root_y, left=-1.0, right=-1.0) - p[:, 1]     # below the throat line
        out = shapes.field(jaw_throat, p) - S["dewlap_root"][1] * s                   # out from the jaw and throat
        return np.maximum(np.minimum(down, out), dd - dc - 0.003 * s)     # overlapping the throat's zone at the seam

    def dewlap_rim(p):
        # its front and lower rim, seen edge-on from the front, takes the throat's colour too, so from the front the
        # dewlap reads as a pale keel of the throat; its flat sides stay green
        nx = np.abs(shapes.normals([dew.part], p)[:, 0])
        return np.maximum(nx - 0.6, dew.part.fn(p) - shapes.field(core, p) - 0.002 * s)

    TL = float(np.sum(np.linalg.norm(np.diff(np.array(d.tail_pts), axis=0), axis=1)))
    tchain = Chain(d.tail_pts, ["t"] * (len(d.tail_pts) - 1), 0.01)
    tb = S["tail_bands"]

    bb = S["body_bands"]

    def ear(p):
        out = np.full(len(p), 1.0)
        e = S["ear"]
        for sx in (1, -1):
            at = P(e["at"]) * np.array([sx, 1, 1])
            out = np.minimum(out, np.linalg.norm(p - at, axis=1) - e["r"] * s)
        return out

    def proj_body(q):
        return shapes.project(parts, q, 2)

    # the bands are cut exactly along both edges (band()), so they stay crisp on the coarse tail and trunk
    on_tail = lambda p: p[:, 2] < d.tail_pts[0][2] - 0.01 * s                        # noqa: E731
    tail_zones = [band(lambda p, c=c: (tchain.arc(p) / TL - c) * TL, on_tail, tb["width"] * TL, pal["band"])
                  for c in np.arange(tb["start"], tb["tip"] - tb["width"], tb["period"])]
    tail_zones.append((pal["band"], lambda p: np.maximum((tb["tip"] - tchain.arc(p) / TL) * TL, on_tail(p) * -2.0 + 1.0)))
    trunk_top = lambda p: np.interp(p[:, 2], [t[0] * s for t in S["trunk"]], [t[1] * s for t in S["trunk"]])  # noqa: E731

    def on_back(p):
        dc = shapes.field(core, p)
        return ((p[:, 1] > bb["low"] * s) & (dc < shapes.field(legs, p) - 0.002 * s) & (dc < tail.fn(p) - 0.002 * s)
                & (dc < dew.part.fn(p)))

    body_band_zones = [band(lambda p, zc=zc: p[:, 2] - (zc * s - bb["slant"] * (trunk_top(p) - p[:, 1])), on_back,
                            bb["width"] * s, len(plan["colours"])) for zc in bb["z"]]       # the "faint" colour
    body_zones = ([(pal["belly"], belly), (pal["belly"], dewlap_root, dict(min_len=0.003 * s, tol=0.001 * s)),
                   (pal["belly"], dewlap_rim, dict(min_len=0.002 * s))]
                  + tail_zones + body_band_zones + [(pal["cheek"], ear)])

    # feet: palms and long toes, meshed finer than the body -----------------------
    feet = []
    for side, sx in SIDES:
        for key in "FH":
            J, nm = d.legs[side + key]
            feet += foot_parts(S, s, J, nm, sx, key, f"{side}{key}")
    d.foot_parts = feet

    # the dorsal crest: soft spines, each rigid on the bone under its base ----------
    cr = S["crest"]
    zs = np.linspace(cr["z"][0], cr["z"][1], cr["n"]) * s
    hz = np.array([h[0] for h in cr["height"]])[::-1] * s
    hh = np.array([h[1] for h in cr["height"]])[::-1] * s
    # the dorsal line, back to front, and the bone of each stretch of it
    axis_pts = np.array([d.tail_joints[2], d.tail_joints[1], d.tail_joints[0]] + sp + nk[1:])
    axis_names = ["tail.2", "tail.1", "hips"] + d.trunk + ["neck.1", "neck.2"]
    crest = []
    body_only = core + [tail]
    for i, z in enumerate(zs):
        y0 = surface_down(body_only, 0.0, z, 0.4 * s)
        h = float(np.interp(z, hz, hh))
        base = np.array([0.0, y0 - cr["sink"] * s, z])
        rake = cr["rake"]
        tip = base + np.array([0.0, math.cos(rake), -math.sin(rake)]) * (h + cr["sink"] * s)
        # the bone whose stretch of the dorsal line the base sits over
        seg = int(np.clip(np.searchsorted(axis_pts[:, 2], z) - 1, 0, len(axis_names) - 1))
        bone = axis_names[seg]
        r0 = cr["r"][0] * s * (0.55 + 0.45 * h / hh.max())
        crest.append(round_cone(f"crest.{i}", base, tip, r0, cr["r"][1] * s, squash=(cr["squash"], 1.0),
                                ref=(0, 0, 1), bind={bone: 1}))
    d.crest = crest

    d.groups = [
        dict(name="body", parts=parts, grid=S["grid"] * s, tris=S["body_tris"], mat=pal["body"], zones=body_zones,
             sigma=S["sigma"] * s, project=proj_body),
        dict(name="feet", parts=feet, grid=S["feet_grid"] * s, tris=S["feet_tris"], mat=pal["body"], zones=[],
             sigma=0.004 * s),
        dict(name="crest", parts=crest, grid=S["crest_grid"] * s, tris=S["crest_tris"], mat=pal["crest"], zones=[],
             sigma=0.002 * s),
    ]
    d.eye_parts = core
    d.colours = dict(faint=mix(plan["colours"][pal["body"]]["hex"], plan["colours"][pal["band"]]["hex"], 0.55))


def lens(parts, centre, normal, radius, height, rim, skirt, rings, segments):
    """A round, smooth scale on a curved surface: a disc of `rings` rings of `segments` points laid on the surface
    round `centre`, lifted along the axis by a lens profile (`height` in the middle, `rim` at the edge, so the edge
    clears the coarser body mesh under it and stays a true circle), with a skirt `skirt` deep from the edge down into
    the body to close the gap. Returns V, F, N (the face's normals smoothed from its faces, the skirt's radial)."""
    uvw = shapes.frame(normal, (0, 1, 0))
    pts, rad = [np.asarray(centre, float)], [0.0]
    for k in range(1, rings + 1):
        r = radius * k / rings
        for j in range(segments):
            a = 2 * math.pi * j / segments
            pts.append(centre + (uvw[0] * math.cos(a) + uvw[1] * math.sin(a)) * r)
            rad.append(r)
    pts, rad = np.array(pts), np.array(rad)
    # onto the surface straight along the axis (not to the nearest point, which slides into creases)
    lo, hi = np.full(len(pts), -0.5 * radius), np.full(len(pts), 0.5 * radius)
    for _ in range(30):
        mid = (lo + hi) / 2
        out = shapes.field(parts, pts + normal * mid[:, None]) > 0
        hi, lo = np.where(out, mid, hi), np.where(out, lo, mid)
    V = pts + normal * ((lo + hi) / 2 + height * (1 - (rad / radius) ** 2) + rim)[:, None]
    F = [(0, 1 + j, 1 + (j + 1) % segments) for j in range(segments)]
    for k in range(rings - 1):
        for j in range(segments):
            a, b = 1 + k * segments + j, 1 + k * segments + (j + 1) % segments
            F += [(a, a + segments, b + segments), (a, b + segments, b)]
    F = np.array(F, dtype=np.int64)
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    if (fn @ normal).sum() < 0:
        F, fn = F[:, ::-1].copy(), -fn
    N = np.zeros_like(V)
    for i in range(3):
        np.add.at(N, F[:, i], fn)
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    # the skirt: the edge ring again (with its own, radial normals) and a ring `skirt` below it, inside the body
    edge = V[-segments:]
    out = edge - centre
    out -= np.outer(out @ normal, normal)
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    n0 = len(V)
    V = np.concatenate([V, edge, edge - normal * skirt])
    N = np.concatenate([N, out, out])
    S = []
    for j in range(segments):
        a, b = n0 + j, n0 + (j + 1) % segments
        S += [(a, a + segments, b + segments), (a, b + segments, b)]
    S = np.array(S, dtype=np.int64)
    sn = np.cross(V[S[:, 1]] - V[S[:, 0]], V[S[:, 2]] - V[S[:, 0]])
    if (np.einsum("ij,ij->i", sn, N[S[:, 0]])).sum() < 0:
        S = S[:, ::-1].copy()
    return V, np.concatenate([F, S]), N


def mix(a, b, t):
    ca, cb = util.hex_rgb(a), util.hex_rgb(b)
    return "#" + "".join(f"{int(round((x + (y - x) * t) * 255)):02x}" for x, y in zip(ca, cb))


def foot_parts(S, s, J, nm, sx, key, tag):
    """A palm from the wrist to the toe bases and five long toes fanned out from it, flat on the floor."""
    wrist, paw, tip = J[2], J[3], J[4]
    r_w, r_p, sq = S["palm"]
    # the palm rides on the foot bone alone, so a planted foot never moves with the forearm or shin above it
    parts = [round_cone(f"palm.{tag}", wrist + (wrist - paw) * 0.15, paw, r_w * s, r_p * s, squash=sq, ref=(0, 1, 0),
                        k=0.0, bind={nm[2]: 1})]
    toe_dir = (tip - paw) * np.array([1, 0, 1])
    toe_dir /= np.linalg.norm(toe_dir)
    across = np.cross([0, 1.0, 0], toe_dir) * sx         # level, square to the toes, toward the animal's outside
    r0, r1 = S["toe_r"][0] * s, S["toe_r"][1] * s
    for i, (ang, length, off) in enumerate(S["front_toes" if key == "F" else "hind_toes"]):
        a = math.radians(ang)
        dirn = toe_dir * math.cos(a) + across * math.sin(a)
        base = paw + across * off * s + dirn * 0.002 * s
        base[1] = r0 + 0.0003 * s
        end = base + dirn * length * s
        end[1] = r1 + 0.0004 * s
        parts.append(round_cone(f"toe.{tag}.{i}", base, end, r0, r1, k=0.004 * s, bind={nm[3]: 1}))
        tipc = end + dirn * 0.0012 * s
        rt = S["toe_tip"] * s
        tipc[1] = rt * 0.82 + 0.0003 * s
        parts.append(ellipsoid(f"toepad.{tag}.{i}", tipc, (rt, rt * 0.82, rt * 1.15),
                               axes=pieces.frame(dirn, (0, 1, 0)).T[[2, 1, 0]], k=0.003 * s, bind={nm[3]: 1}))
    return parts


# ---------------------------------------------------------------- turtles

def turtle_groups(plan, d):
    S, s, P = d.S, d.s, d.P
    pal = S["palette"]
    sp = [P(p) for p in S["spine"]]
    nk = [P(p) for p in S["neck"]]

    # the shell ------------------------------------------------------------------
    hz = np.array([v[0] for v in S["plan_hw"]]) * s
    hw = np.array([v[1] for v in S["plan_hw"]]) * s
    tz = np.array([v[0] for v in S["dome"]]) * s
    ty = np.array([v[1] for v in S["dome"]]) * s
    rz = np.array([v[0] for v in S["rim"]]) * s
    ry = np.array([v[1] for v in S["rim"]]) * s
    zs = np.linspace(hz[0], hz[-1], 41)
    top = np.interp(zs, tz, ty)
    rim = np.interp(zs, rz, ry)
    width = np.interp(zs, hz, hw)
    from common.loft import pchip
    width = np.maximum(pchip(hz, hw, zs), 0.004 * s)
    stations = [(z, t, 2 * r - t, w) for z, t, r, w in zip(zs, top, rim, width)]
    dome0 = loft("carapace", stations)
    lip = S["lip"] * s
    # the planform outline (for the marginal ring) and the scute seeds
    outline = np.array([(w, z) for z, w in zip(zs, width)] + [(-w, z) for z, w in zip(zs[::-1], width[::-1])])
    out_dist = pieces.distance_grid(outline, cells=400)
    seeds = [(0.0, z * s) for z in S["vertebrals"]]
    for z in S["costals"]["z"]:
        x = float(np.interp(z * s, hz, hw)) * S["costals"]["x"] / 0.33
        seeds += [(x, z * s), (-x, z * s)]
    seeds = np.array(seeds)
    # marginal seeds evenly round the ring's middle line, symmetric
    ring = outline_offset(zs, width, S["marginal_inset"] * s)
    ring = np.concatenate([[(0.0, ring[0][1] + 0.0)], ring, [(0.0, ring[-1][1])]])
    nm = S["marginals"]
    msd = []
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(ring, axis=0), axis=1))])
    for k in range(nm):
        t = k / (nm - 0.5) * L[-1]            # one nuchal plate on the midline at the front, a pair at the back
        i = min(int(np.searchsorted(L, t, side="right") - 1), len(ring) - 2)
        u = (t - L[i]) / (L[i + 1] - L[i])
        q = ring[i] + (ring[i + 1] - ring[i]) * u
        msd += [(q[0], q[1])] + ([(-q[0], q[1])] if q[0] > 1e-4 else [])
    msd = np.array(msd)
    gd, gw = S["groove"][0] * s, S["groove"][1] * s

    plates = np.concatenate([seeds, msd])         # the vertebral and costal plates, then the ring of marginals

    def seams(q2):
        """Distance (top view) to the nearest seam between scutes: the walls of one Voronoi of all the plates, so the
        marginals' inner edge is a ring of straight seams, as on a real shell."""
        _, wall = voronoi(q2, plates)
        return wall, out_dist(q2)

    def dome_fn(p):
        f = dome0.fn(p)
        q2 = p[:, [0, 2]]
        dist, dout = seams(q2)
        x = np.clip(dist / gw, 0, 1)
        bump = (1 - x * x) ** 2 * (dout < -0.012 * s)
        cut = (np.interp(p[:, 2], rz, ry) - lip) - p[:, 1]
        return shapes.smax(f + gd * bump, cut, 0.012 * s)

    lo, hi = dome0.bbox
    dome = shapes.Part("carapace", dome_fn, ((lo[0], float(ry.min()) - lip - 0.02, lo[2]), hi), bind={"chest": 1})
    # the shading follows the smooth dome, not the shallow grooves: on a coarse mesh the grooves' normals would make
    # the glossy shell look faceted; the painted seams mark the plates
    smooth = shapes.Part("carapace", lambda p: shapes.smax(dome0.fn(p), (np.interp(p[:, 2], rz, ry) - lip) - p[:, 1],
                                                            0.012 * s), dome.bbox)
    pl = S["plastron"]
    pzs = np.linspace(pl["z"][0], pl["z"][1], 25) * s
    pw = np.maximum(pchip(hz, hw, pzs) * pl["scale"], 0.004 * s)
    plast0 = loft("plastron", [(z, pl["top"] * s, pl["bottom"] * s, w) for z, w in zip(pzs, pw)], egg=pl["egg"])

    def plast_fn(p):
        return shapes.smax(plast0.fn(p), pl["flat"] * s - p[:, 1], pl["round"] * s)
    lo, hi = plast0.bbox
    plast = shapes.Part("plastron", plast_fn, ((lo[0], 0.0, lo[2]), hi), k=0.012 * s, bind={"chest": 1})
    shell = [dome, plast]
    d.shell_parts = shell

    st = S["streaks"]
    cells = seeds

    def streaks(p):
        q2 = p[:, [0, 2]]
        i, wall = voronoi(q2, plates)
        c = plates[i]
        rel = q2 - c
        r = np.linalg.norm(rel, axis=1)
        ang = np.arctan2(rel[:, 0], rel[:, 1])
        n = st["rays"]
        phase = (ang / (2 * np.pi) * n + 0.25 + 0.5 * (i % 2)) % 1.0
        lateral = np.abs(phase - 0.5) / n * 2 * np.pi * r
        R = r + wall
        width = st["width"][0] * s + (st["width"][1] * s - st["width"][0] * s) * np.clip(r / np.maximum(R, 1e-6), 0, 1)
        f = patterns.intersect(lateral - width / 2, st["r0"] * s - r, st["edge"] * s - wall,
                               np.where(i < len(cells), -1.0, 1.0), dome.fn(p) - plast.fn(p) + 0.003 * s)
        return f

    def plastron_zone(p):
        return plast.fn(p) - dome.fn(p)

    def on_dome(p):
        q2 = p[:, [0, 2]]
        return (out_dist(q2) < -0.008 * s) & (dome.fn(p) < plast.fn(p))

    top = lambda p: p[:, [0, 2]]                                         # noqa: E731
    sw = S["seam"] * s
    seam_zones = [voronoi_lines(top, plates, on_dome, sw, pal["skin"])]

    # head, neck and tail ------------------------------------------------------------
    neck_chain = Chain([sp[-2]] + nk, ["chest", "neck.1", "neck.2"], 0.05 * s)
    c, r = S["skull"]
    skull = ellipsoid("skull", P(c), P(r), bind={"head": 1})
    a, b, r1, r2 = S["snout"]
    snout = round_cone("snout", P(a), P(b), r1 * s, r2 * s, squash=(1.0, 0.85), k=0.05 * s, bind={"head": 1})
    head = [skull, snout]
    for side, sx in SIDES:
        c, r = S["cheek"]
        head.append(ellipsoid(f"cheek.{side}", P(c) * np.array([sx, 1, 1]), P(r), k=0.05 * s, bind={"head": 1}))
    c, r = S["chin"]
    head.append(ellipsoid("chin", P(c), P(r), k=0.03 * s, bind={"jaw": 1}))
    c, r = S["throat"]
    head.append(ellipsoid("throat", P(c), P(r), k=0.05 * s, bind=neck_chain))
    pts, rr = S["neck_tube"]
    head.append(tube("neck", [P(p) for p in pts], [v * s for v in rr], k=0.05 * s, bind=neck_chain))
    tail = tube("tail", d.tail_pts, d.tail_r, k=0.0,
                bind=Chain([sp[0]] + d.tail_joints, ["hips"] + d.tail_names, 0.03 * s))
    soft = head + [tail]
    d.head_parts = head[:-2]
    d.skull_centre = P(S["skull"][0])
    eye = S["eye"]
    eyes = []
    for sx in (1, -1):
        at = P(eye["at"]) * np.array([sx, 1, 1])
        surf = shapes.project(head, at[None, :], 10)[0]
        eyes.append(surf)
    d.eye_centres = eyes
    scl = np.array(S["head_scales"]) * s
    seeds3 = np.concatenate([scl, scl[scl[:, 0] > 1e-6] * np.array([-1, 1, 1])]) + d.skull_centre
    (pz0, py0), slope = S["pale_line"]

    def pale_head(p):
        line = p[:, 1] - (py0 * s + slope * (p[:, 2] - pz0 * s))
        return np.maximum(line, -(p[:, 2] - (d.tail_pts[0][2] + 0.05 * s)))

    def eye_ring(p):
        out = np.full(len(p), 1.0)
        for e in eyes:
            out = np.minimum(out, np.linalg.norm(p - e, axis=1) - (eye["r"] + eye["ring"]) * s)
        return out

    def head_region(p):
        return (pale_head(p) > 0.0) & (p[:, 2] > P(S["neck"][1])[2] + 0.02 * s) & (eye_ring(p) > 0.0)

    # flippers -------------------------------------------------------------------------
    flippers = []
    for side, sx in SIDES:
        for key in "FH":
            J, nm = d.legs[side + key]
            flippers.append(flipper_group(S, s, J, nm, sx, key, f"{side}{key}", pal))
    d.flippers = flippers

    d.groups = [
        dict(name="shell", parts=shell, normal_parts=[smooth, plast], grid=S["shell_grid"] * s, tris=S["shell_tris"],
             mat=pal["shell"],
             zones=[(pal["pale"], plastron_zone), (pal["streak"], streaks, dict(min_len=0.008 * s))] + seam_zones,
             sigma=S["sigma"] * s),
        dict(name="head", parts=soft, grid=S["head_grid"] * s, tris=S["head_tris"], mat=pal["skin"],
             zones=[(pal["pale"], pale_head), (pal["line"], eye_ring),
                    voronoi_lines(lambda p: p, seeds3, head_region, S["scale_line"] * s, pal["line"])],
             sigma=S["sigma"] * s),
    ] + flippers
    d.eye_parts = head
    d.colours = {}


def outline_offset(zs, width, inset):
    """The left half of the planform's outline (top view, (x, z)) moved inward by `inset`, from the front to the
    back."""
    pts = np.stack([width, zs], 1)[::-1]
    tan = np.gradient(pts, axis=0)
    tan /= np.linalg.norm(tan, axis=1, keepdims=True)
    inward = np.stack([-tan[:, 1], tan[:, 0]], 1)
    inward *= np.sign(-inward[:, :1] + 1e-9)            # pointing to -x, into the shell
    q = pts + inward * inset
    keep = q[:, 0] > 0.0
    return q[keep]


def paddle(S, s, Jl, key):
    """A left flipper's paddle: its outline in its own plane (x along it from the root, z across with + the leading
    edge), its half thickness, and the rotation and shift that move it into the rest pose along the joints Jl: local x
    from the root to the tip, the top face tilted toward the leading edge by the preset's `tilt` (so the paddle shows
    its face from the front and side, as on the model sheet)."""
    B = S["front_blade" if key == "F" else "hind_blade"]
    L = float(np.linalg.norm(np.asarray(Jl[4]) - np.asarray(Jl[1]))) - B["root"] * s     # its tip ends on the toe tip
    out = pieces.smooth_loop(np.array([(a * L, c * L) for a, c in B["outline"]]), 6)
    th_le, th_te = B["thick"][0] * s, B["thick"][1] * s
    cmin, cmax = out[:, 1].min(), out[:, 1].max()

    def half(x, z):
        u = np.clip((z - cmin) / (cmax - cmin), 0, 1)
        taper = 1 - 0.45 * np.clip(x / L, 0, 1)
        return (th_te + (th_le - th_te) * u ** 1.6) * taper

    root = np.asarray(Jl[1], float)
    axis = np.asarray(Jl[4], float) - root
    axis /= np.linalg.norm(axis)
    normal = np.array([0, 1.0, 0]) - axis * axis[1]
    normal /= np.linalg.norm(normal)
    lead = np.cross(axis, normal)
    normal = normal * math.cos(B["tilt"]) + lead * math.sin(B["tilt"])
    R = pieces.turn_between((1, 0, 0), (0, 1, 0), axis, normal)
    t = root + axis * B["root"] * s
    return dict(B=B, L=L, out=out, half=half, R=R, t=t, axis=axis, cmin=cmin, cmax=cmax)


def flipper_on_floor(S, s, Jl, key):
    """The flipper's joints (left side) shifted up or down, all but the shoulder, so the paddle's lowest point rests
    on the floor."""
    f = paddle(S, s, Jl, key)
    lo, hi = f["out"].min(0), f["out"].max(0)
    X, Z = np.meshgrid(np.linspace(lo[0], hi[0], 120), np.linspace(lo[1], hi[1], 60), indexing="ij")
    q = np.stack([X.ravel(), Z.ravel()], 1)
    h = f["half"](q[:, 0], q[:, 1])
    q, h = q[pieces.polygon_distance(q, f["out"]) < -0.9 * h], h[pieces.polygon_distance(q, f["out"]) < -0.9 * h]
    bottom = np.stack([q[:, 0], -h, q[:, 1]], 1) @ f["R"].T + f["t"]
    dy = 0.0006 * s - float(bottom[:, 1].min())
    return [np.asarray(Jl[0], float)] + [np.asarray(j, float) + np.array([0, dy, 0]) for j in Jl[1:]]


def flipper_group(S, s, J, nm, sx, key, tag, pal):
    """A flat paddle drawn spread out in its own plane, with a round root, moved into the rest pose along the
    flipper's bones; the right one is the left mirrored."""
    Jl = [np.asarray(p, float) * np.array([sx, 1, 1]) for p in J]       # the left-side joints
    f = paddle(S, s, Jl, key)
    B, L, out, R, t, axis = f["B"], f["L"], f["out"], f["R"], f["t"], f["axis"]
    cmin, cmax = f["cmin"], f["cmax"]
    root = Jl[1]
    blade = pieces.blade(f"blade.{tag}", out, 0.0, f["half"])
    moved = pieces.moved(blade, R, t)
    arm = round_cone(f"arm.{tag}", Jl[0], root + axis * 0.06 * s, B["arm"][0] * s, B["arm"][1] * s, k=0.0,
                     squash=(1.0, 0.62), ref=tuple(R[:, 1]))
    arm_moved = arm
    Jc = [Jl[0], Jl[1], Jl[2], Jl[3], Jl[4]]
    chain = Chain(Jc, [n.replace(f".{'R' if sx < 0 else 'L'}", ".L") for n in nm], 0.035 * s)
    parts_l = [shapes.Part(arm_moved.name, arm_moved.fn, arm_moved.bbox, bind=chain),
               shapes.Part(moved.name, moved.fn, moved.bbox, k=0.03 * s, bind=chain)]
    local = lambda p: (p - t) @ R                                         # noqa: E731
    dist2 = pieces.distance_grid(out, cells=300)
    # scale seeds: a jittered grid inside the outline
    cell = B["cells"] * s
    rng = np.random.default_rng(7 if key == "F" else 11)
    seeds = []
    for i, x in enumerate(np.arange(0.05 * L, L, cell * 0.86)):
        for z in np.arange(cmin, cmax, cell):
            q = np.array([x + rng.uniform(-0.15, 0.15) * cell, z + (i % 2) * cell / 2 + rng.uniform(-0.15, 0.15) * cell])
            if dist2(q[None, :])[0] < -cell * 0.25:
                seeds.append(q)
    seeds = np.array(seeds)
    rim = S["rim_band"] * s

    def pale(p):
        q = local(p)
        return np.maximum(q[:, 1], -(q[:, 0] + 0.03 * s))

    def region(p):
        q = local(p)
        return (q[:, 1] > 0.0) & (q[:, 0] > 0.02 * s)

    def edge(p):
        q = local(p)
        return np.maximum(-(dist2(q[:, [0, 2]]) + rim), 0.03 * L - q[:, 0])

    if sx < 0:
        parts = [pieces.mirrored(pp, pp.name.replace(".L", ".R"), chain_mirror(pp.bind, sx)) for pp in parts_l]
        mloc = lambda f: (lambda p: f(p * np.array([-1.0, 1, 1])))          # noqa: E731
        zones = [(pal["pale"], mloc(pale)),
                 voronoi_lines(lambda p: local(p * np.array([-1.0, 1, 1]))[:, [0, 2]], seeds, mloc(region),
                               S["scale_line"] * s, pal["line"]),
                 (pal["line"], mloc(edge), dict(min_len=0.007 * s))]
    else:
        parts = parts_l
        zones = [(pal["pale"], pale),
                 voronoi_lines(lambda p: local(p)[:, [0, 2]], seeds, region, S["scale_line"] * s, pal["line"]),
                 (pal["line"], edge, dict(min_len=0.007 * s))]
    tris = S["flipper_tris"][0 if key == "F" else 1]
    return dict(name=f"flipper.{tag}", parts=parts, grid=S["flipper_grid"] * s, tris=tris, mat=pal["skin"],
                zones=zones, sigma=S["sigma"] * s * 0.6)


def chain_mirror(chain, sx):
    """The left flipper's Chain moved to the right side (x mirrored, bones renamed)."""
    return Chain(np.asarray(chain.joints) * np.array([-1.0, 1, 1]), [b.replace(".L", ".R") for b in chain.bones],
                 chain.blend)


def split_at(V, F, M, edges, points):
    """Split the given edges ((a, b) vertex pairs, a < b) at the given points, keeping the mesh conforming (as
    refine.split does at midpoints). M: material per triangle, carried to the pieces."""
    n = len(V)
    key = edges[:, 0] * (n + 1) + edges[:, 1]
    order = np.argsort(key)
    key, points = key[order], points[order]
    V2 = np.concatenate([V, points])

    def mid(a, b):
        k = np.minimum(a, b) * (n + 1) + np.maximum(a, b)
        i = np.minimum(np.searchsorted(key, k), len(key) - 1)
        return np.where(key[i] == k, n + i, -1)

    a, b, c = F[:, 0], F[:, 1], F[:, 2]
    mab, mbc, mca = mid(a, b), mid(b, c), mid(c, a)
    flags = (mab >= 0).astype(int) + (mbc >= 0) + (mca >= 0)
    out_F, out_M = [F[flags == 0]], [M[flags == 0]]
    for sel, (x, y, z, mm) in (((flags == 1) & (mab >= 0), (a, b, c, mab)),
                              ((flags == 1) & (mbc >= 0), (b, c, a, mbc)),
                              ((flags == 1) & (mca >= 0), (c, a, b, mca))):
        x, y, z, mm = x[sel], y[sel], z[sel], mm[sel]
        out_F += [np.stack([x, mm, z], 1), np.stack([mm, y, z], 1)]
        out_M += [M[sel]] * 2
    for sel, (x, y, z, m1, m2) in (((flags == 2) & (mca < 0), (a, b, c, mab, mbc)),
                                  ((flags == 2) & (mab < 0), (b, c, a, mbc, mca)),
                                  ((flags == 2) & (mbc < 0), (c, a, b, mca, mab))):
        x, y, z, m1, m2 = x[sel], y[sel], z[sel], m1[sel], m2[sel]
        # cut along m1-m2 (the line), then split the quad on its shorter diagonal
        d1 = np.linalg.norm(V2[x] - V2[m2], axis=1) <= np.linalg.norm(V2[m1] - V2[z], axis=1)
        out_F += [np.stack([m1, y, m2], 1),
                  np.where(d1[:, None], np.stack([x, m1, m2], 1), np.stack([x, m1, z], 1)),
                  np.where(d1[:, None], np.stack([x, m2, z], 1), np.stack([m1, m2, z], 1))]
        out_M += [M[sel]] * 3
    sel = flags == 3
    x, y, z, m1, m2, m3 = a[sel], b[sel], c[sel], mab[sel], mbc[sel], mca[sel]
    out_F += [np.stack([x, m1, m3], 1), np.stack([m1, y, m2], 1), np.stack([m3, m2, z], 1),
              np.stack([m1, m2, m3], 1)]
    out_M += [M[sel]] * 4
    return V2, np.concatenate(out_F), np.concatenate(out_M)


def edges_of(F):
    return np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1), axis=0)


def cut(V, F, M, f, project, keep=None):
    """Cut the mesh exactly along the zero line of a field linear along each edge (f: values at V), where the
    crossing point passes keep(points) (all of them if None). The materials are kept: colour afterwards."""
    E = edges_of(F)
    fa, fb = f[E[:, 0]], f[E[:, 1]]
    sel = (np.sign(fa) != np.sign(fb)) & (np.abs(fa - fb) > 1e-12)
    E, fa, fb = E[sel], fa[sel], fb[sel]
    t = np.clip(fa / (fa - fb), 0.02, 0.98)[:, None]
    pts = V[E[:, 0]] + (V[E[:, 1]] - V[E[:, 0]]) * t
    if keep is not None and len(E):
        ok = keep(pts)
        E, pts = E[ok], pts[ok]
    if not len(E):
        return V, F, M
    return split_at(V, F, M, E, project(pts))


def voronoi_lines(coords, seeds, region, width, mat):
    """A zone painter: lines `width` wide along the walls between the Voronoi cells of `seeds` (points in the space
    coords(points) maps the surface into, linearly), where region(points) holds. Each wall's two edges are cut
    exactly (a wall between two seeds is a plane, so the cut is linear along every edge), then the triangles whose
    centres lie within the line are painted. Narrow lines cost only the triangles they cross."""
    seeds = np.asarray(seeds, float)

    def paint_lines(V, F, M, project):
        start = len(F)
        # neighbouring cells: seeds whose midpoint is nearer to them than to any other seed (the Gabriel graph)
        pairs = []
        for i in range(len(seeds)):
            for j in range(i + 1, len(seeds)):
                mid = (seeds[i] + seeds[j]) / 2
                d = np.linalg.norm(seeds - mid, axis=1)
                if d.min() >= d[i] - 1e-9:
                    pairs.append((i, j))
        def on_wall(i, j):
            """Points on the stretch of the i-j wall's band that is really there: in cell i or j, in the region."""
            def ok(pts):
                # the two nearest seeds are i and j: the point lies beside this wall, not across the cell from it
                q = coords(pts)
                o = np.argsort(np.linalg.norm(q[:, None, :] - seeds[None, :, :], axis=2), axis=1)[:, :2]
                return np.isin(o[:, 0], [i, j]) & np.isin(o[:, 1], [i, j]) & region(pts)
            return ok

        for i, j in pairs:
            si, sj = seeds[i], seeds[j]
            gap = np.linalg.norm(si - sj)
            for side in (1, -1):
                q = coords(V)
                g = (np.sum((q - sj) ** 2, 1) - np.sum((q - si) ** 2, 1)) / (2 * gap)    # + on i's side
                V, F, M = cut(V, F, M, g - side * width / 2, project, keep=on_wall(i, j))
        cen = V[F].mean(1)
        _, wall = voronoi(coords(cen), seeds)
        M = M.copy()
        M[(wall < width / 2) & region(cen)] = mat
        log(f"lines along {len(pairs)} cell walls: {start} -> {len(F)} triangles")
        return V, F, M
    return paint_lines


def band(field, region, width, mat):
    """A zone painter: a line `width` wide along the zero line of a smooth field (a distance), where region(points)
    holds, both edges cut exactly, then the triangles whose centres lie within it painted."""
    def paint_band(V, F, M, project):
        start = len(F)
        for side in (1, -1):
            V, F, M = cut(V, F, M, field(V) - side * width / 2, project, keep=region)
        cen = V[F].mean(1)
        M = M.copy()
        M[(np.abs(field(cen)) < width / 2) & region(cen)] = mat
        log(f"band: {start} -> {len(F)} triangles")
        return V, F, M
    return paint_band


# ---------------------------------------------------------------- build

class Model:
    pass


def material_index(plan, d, key):
    """A zone's material: an index into the plan's colours, or the name of an extra colour (after them)."""
    if isinstance(key, str):
        return len(plan["colours"]) + list(d.colours).index(key)
    return key


def build(plan, with_outline=False):
    t0 = time.time()
    if with_outline:
        log("the sprawler generator makes no toon outline (Gate 1): ignoring --outline on")
    d = design(plan)
    S, s = d.S, d.s
    sid = plan["id"]
    coll = bpy.data.collections.new(sid)
    bpy.context.scene.collection.children.link(coll)
    names = d.bone_names
    Vs, Fs, Ms, Ns, Ws = [], [], [], [], []
    nv = 0
    d.group_ranges = {}
    for g in d.groups:
        parts = g["parts"]
        V, F = shapes.body_mesh(parts, g["grid"], g["tris"])
        M = np.full(len(F), material_index(plan, d, g["mat"]), dtype=np.int64)
        proj = g.get("project") or (lambda q, parts=parts: shapes.project(parts, q, 2))
        for zone in g["zones"]:
            if callable(zone):
                V, F, M = zone(V, F, M, proj)
                continue
            mat, fn = zone[:2]
            opt = zone[2] if len(zone) > 2 else None
            if opt is not None:
                V, F, M = refine(V, F, M, fn, proj, min_len=opt.get("min_len", 0.0), tol=opt.get("tol"))
            V, F, M = patterns.paint(V, F, M, fn(V), material_index(plan, d, mat), project=proj)
        N = shapes.normals(g.get("normal_parts", parts), V)
        W = rig.skin(parts, V, names, g["sigma"])
        log(f"{g['name']}: {len(F)} triangles")
        d.group_ranges[g["name"]] = (nv, nv + len(V))
        Vs.append(V)
        Fs.append(F + nv)
        Ms.append(M)
        Ns.append(N)
        Ws.append(W)
        nv += len(V)

    # eyes: inserted glossy domes with a painted highlight
    e = S["eye"]
    n_mats = len(plan["colours"]) + len(d.colours)
    for side in (1, -1):
        at = np.array(e["at"]) * np.array([side, 1, 1]) * s
        surf = shapes.project(d.eye_parts, at[None, :], 10)[0]
        n = shapes.normals(d.eye_parts, surf[None, :])[0]
        r = e["r"] * s
        c = surf - n * r * e["sink"]
        hl = np.array(e["highlight"], float) * np.array([side, 1, 1])
        hl /= np.linalg.norm(hl)
        Ve, Fe, Ne = shapes.dome(c, r, n, rings=8, segments=18, extent=2.0)
        Me = np.full(len(Fe), n_mats)
        Ve, Fe, Me = patterns.paint(Ve, Fe, Me, math.cos(e["cap"]) - ((Ve - c) / r) @ hl, n_mats + 1)
        Ne = np.concatenate([Ne, (Ve[len(Ne):] - c) / r])
        We = np.zeros((len(Ve), len(names)))
        We[:, names.index("head")] = 1
        Vs.append(Ve)
        Fs.append(Fe + nv)
        Ms.append(Me)
        Ns.append(Ne / np.linalg.norm(Ne, axis=1, keepdims=True))
        Ws.append(We)
        nv += len(Ve)
    if d.kind == "lizard":
        c = S["cheek"]
        for surf, n in d.cheeks:
            Vl, Fl, Nl = lens(d.core, surf, n, c["r"] * s, c["h"] * s, c["rim"] * s, c["skirt"] * s, c["rings"],
                              c["segments"])
            Wl = np.zeros((len(Vl), len(names)))
            Wl[:, names.index("head")] = 1
            Vs.append(Vl)
            Fs.append(Fl + nv)
            Ms.append(np.full(len(Fl), S["palette"]["cheek"]))
            Ns.append(Nl)
            Ws.append(Wl)
            nv += len(Vl)
    V_all, F_all, M_all, N_all = (np.concatenate(a) for a in (Vs, Fs, Ms, Ns))
    hexes = [c["hex"] for c in plan["colours"]]
    keys = sorted(S["palette"], key=S["palette"].get)
    mats = [materials.vinyl(f"{sid}.{k}", hexes[S["palette"][k]]) for k in keys]
    mats += [materials.vinyl(f"{sid}.{k}", h) for k, h in d.colours.items()]
    mats += [materials.eye(f"{sid}.eye"), materials.vinyl(f"{sid}.eye.highlight", "#ffffff")]
    body = shapes.mesh_object(f"{sid}.body", V_all, F_all, M_all, N_all, mats, coll)
    arm = rig.make_armature(sid, d.bones, coll)
    W_bound = rig.bind(body, arm, np.concatenate(Ws), names)
    log(f"mesh and rig built in {time.time() - t0:.1f} s: {len(F_all)} triangles")

    m = Model()
    m.design, m.armature, m.body, m.outline, m.meshes = d, arm, body, None, [body]
    m.rest_V = V_all
    m.weights = W_bound
    m.plan = plan
    m.clips = clip_lengths(plan)
    m.planted = {}        # clip -> {leg: frames planted (None: every frame)}
    m.speeds = {}
    m.actions = {}
    make_clips(m)
    log(f"{sid} built in {time.time() - t0:.1f} s")
    return m


# ---------------------------------------------------------------- posing

class Poser:
    def __init__(self, m):
        self.m, self.d = m, m.design
        sk = self.skel = anim.Skeleton(m.armature)
        self.rest = {}
        for leg, (bones, parent) in LEGS.items():
            up, lo, ft, toe = bones
            A, B, C = sk.rest_head(up), sk.rest_head(lo), sk.rest_head(ft)
            D, E = sk.rest_head(toe), sk.rest_tail(toe)
            ac = (C - A).normalized()
            pole = (B - A) - ac * (B - A).dot(ac)
            if leg[1] in self.d.S.get("poles", {}):
                pole = Vector(bl(self.d.S["poles"][leg[1]]))
            self.rest[leg] = dict(D=D, foot=(C - D).normalized(), toe=(E - D).normalized(), pole=pole.normalized(),
                                  parent=parent)
        self.miss = {}
        self.clip = ""

    def body(self, hips=(0, 0, 0), hips_rot=(0, 0, 0), trunk=(), neck=((0, 0, 0), (0, 0, 0)), head=(0, 0, 0),
             jaw=0.0, dewlap=0.0, tail=()):
        """Bases for the body bones. hips: translation (animal axes, m); rotations are (pitch, yaw, roll) with nose
        down, to the left and left side down positive; trunk: one per bone after hips (spine.1 ... chest)."""
        sk = self.skel
        b = {}
        rest_rot = sk.rest["hips"].to_3x3()
        b["hips"] = Matrix.Translation(rest_rot.inverted() @ Vector(bl(hips))) @ sk.pyr("hips", *hips_rot)
        for name, a in zip(self.d.trunk[1:], trunk):
            b[name] = sk.pyr(name, *a)
        for name, a in zip(["neck.1", "neck.2"], neck):
            b[name] = sk.pyr(name, *a)
        b["head"] = sk.pyr("head", *head)
        b["jaw"] = sk.pyr("jaw", jaw)
        if "dewlap" in sk.rest:
            b["dewlap"] = sk.pyr("dewlap", -dewlap)
        for name, a in zip(self.d.tail_names, tail):
            b[name] = sk.pyr(name, *a)
        return b

    def solve(self, body, feet):
        """Pose the legs. feet[leg]: dict(d=(dx, dy, dz) from the rest paw | at=(x, y, z), flex (heel lift, rad),
        curl (toes, rad), yaw (about the vertical, rad)), or dict(fk={bone: basis}) for legs posed directly."""
        sk = self.skel
        basis = dict(body)
        P = sk.fk(basis)
        up = Vector((0, 0, 1))
        for leg, (bones, parent) in LEGS.items():
            f = feet.get(leg, {})
            if "fk" in f:
                basis.update(f["fk"])
                continue
            r = self.rest[leg]
            D = Vector(bl(f["at"])) if "at" in f else r["D"] + Vector(bl(f.get("d", (0, 0, 0))))
            toe_h = Vector((r["toe"].x, r["toe"].y, 0)).normalized()
            ax = up.cross(toe_h).normalized()
            Y = Matrix.Rotation(f.get("yaw", 0.0), 3, up)
            flex = f.get("flex", 0.0)
            Rf = Y @ Matrix.Rotation(flex, 3, ax)
            Rt = Y @ Matrix.Rotation(f.get("toe", flex + f.get("curl", 0.0)), 3, ax)
            Q = P[parent].to_3x3() @ sk.rest[parent].to_3x3().inverted()
            err = anim.solve_leg(sk, P, basis, bones, D, Rf @ r["foot"], Rt @ r["toe"], Q @ r["pole"])
            # the leg IK aims the foot and toe bones with the least twist, so they inherit the forearm's roll: a wide
            # flat foot would tip onto its edge. Give them their own orientation instead (keeping the IK's axis).
            for bone, Rw in ((bones[2], Rf), (bones[3], Rt)):
                Fm = sk.frame(P, bone)
                got = (P[bone].to_3x3() @ Vector((0.0, 1.0, 0.0))).normalized()
                want = Rw @ sk.rest[bone].to_3x3()
                R = (want @ Vector((0.0, 1.0, 0.0))).normalized().rotation_difference(got).to_matrix() @ want
                basis[bone] = Fm.inverted() @ (Matrix.Translation(Fm.translation) @ R.to_4x4())
                P[bone] = Fm @ basis[bone]
            key = f"{self.clip} {leg}"
            self.miss[key] = max(self.miss.get(key, 0.0), err)
        P = sk.fk(basis)
        return basis, P

    def point(self, P, bone, rest_point):
        """Where a rest-pose point (animal space) carried by `bone` is in pose P (Blender vector)."""
        sk = self.skel
        return P[bone] @ (sk.rest[bone].inverted() @ Vector(bl(rest_point)))

    def skinned(self, P):
        """The skinned mesh in pose P (Blender axes), with the bound weights."""
        sk, m = self.skel, self.m
        Vb = util.bl_np(m.rest_V)
        out = np.zeros_like(Vb)
        for j, n in enumerate(self.d.bone_names):
            idx = np.nonzero(m.weights[:, j] > 0)[0]
            if len(idx):
                Mx = np.array(P[n] @ sk.rest[n].inverted())
                out[idx] += m.weights[idx, j:j + 1] * (Vb[idx] @ Mx[:3, :3].T + Mx[:3, 3])
        return out


def make_clips(m):
    po = Poser(m)
    clips = {}
    if m.design.kind == "lizard":
        makers = dict(Idle=lizard_idle, Walk=lambda po, m: lizard_gait(po, m, "Walk"),
                      Run=lambda po, m: lizard_gait(po, m, "Run"), Look=lizard_look)
    else:
        makers = dict(Idle=turtle_idle, Walk=turtle_crawl, Look=turtle_look, Swim=turtle_swim)
    for name in m.clips:
        po.clip = name
        clips[name] = makers[name](po, m)
    log("leg reach misses over 0.5 mm: " + (", ".join(f"{k} {v * 1000:.1f}" for k, v in po.miss.items() if v > 5e-4)
                                             or "none"))
    m.reach_error = max(po.miss.values()) if po.miss else 0.0
    m.frames = clips
    loops = {"Idle"} | gait_clips(m.plan)
    for name, frames in clips.items():
        m.actions[name] = anim.write_clip(m.armature, name, frames, loop=name in loops)


# ---------------------------------------------------------------- lizard clips

def trunk_wave(d, chest_yaw, pelvis_yaw, pitch=0.0):
    """Per-bone (pitch, yaw, roll) for the bones after hips, bending the trunk evenly from the pelvis's yaw to the
    shoulders' (a standing wave with its nodes at the girdles)."""
    n = len(d.trunk) - 1
    return [(pitch / n, (chest_yaw - pelvis_yaw) / n, 0.0) for _ in range(n)]


def tail_follow(d, history, t, lag, gain, pitch=None):
    """Tail bone rotations for a wave that travels back from the pelvis: tail bone i points the way the pelvis did
    i * lag seconds earlier (times gain[i]); history(t) is the pelvis's yaw."""
    out = []
    prev = history(t)
    for i in range(len(d.tail_names)):
        want = gain[i] * history(t - (i + 1) * lag)
        p = pitch[i] if pitch is not None else 0.0
        out.append((p, want - prev, 0.0))
        prev = want
    return out


def lizard_gait(po, m, name):
    d = m.design
    S, s = d.S, d.s
    G = S["walk" if name == "Walk" else "run"]
    T, duty = G["period"], G["duty"]
    U = G["speed"] * s
    hind = G["hind"]            # the hind foot of each diagonal pair lands this fraction of a cycle before its fore
    gait = anim.Gait(T, U, duty, {"LF": 0.0, "RH": hind, "RF": 0.5, "LH": 0.5 + hind}, G["lift"] * s)
    m.speeds[name] = U
    half = gait.stride * duty / 2
    fore = first_harmonic(lambda t: (gait.foot("LF", t)[0] - gait.foot("RF", t)[0]) / (2 * half), T)
    back = first_harmonic(lambda t: (gait.foot("RH", t)[0] - gait.foot("LH", t)[0]) / (2 * half), T)
    Ac, Ap = G["girdle"]
    pelvis = lambda t: Ap * back(t)                                   # noqa: E731
    run = name == "Run"
    n = gait.frames()
    out = []
    planted = {leg: set() for leg in LEGS}
    K = len(d.tail_names)
    gain = [1.10 - 0.30 * i / (K - 1) for i in range(K)]
    tail_pitch = [(0.10 if i == 0 else 0.04 if i < 3 else -0.02) if run else 0.0 for i in range(K)]
    for f in range(n + 1):
        t = f / FPS
        w = 2 * math.pi * t / T
        cy, py = -Ac * fore(t), pelvis(t)
        feet = {}
        for leg in LEGS:
            dz, dy, contact, sw = gait.foot(leg, t)
            bump = 0.0 if contact else math.sin(math.pi * sw)
            if contact:
                planted[leg].add(f)
            # swinging, the heel lifts first and the long toes are carried tipped a little up
            feet[leg] = dict(d=(0, dy, dz + (G["fore"] * s if leg[1] == "F" else 0.0)), flex=0.45 * bump,
                             toe=-0.30 * bump)
        bob = (0.0035 if run else 0.0025) * s * (1 - math.cos(2 * w)) / 2
        body = po.body(hips=(0, bob, 0), hips_rot=(0.0, py, 0.0), trunk=trunk_wave(d, cy, py),
                       neck=((0.0, -0.40 * cy, 0.0), (0.03 * math.sin(2 * w) if run else 0.0, -0.35 * cy, 0.0)),
                       head=(-0.02 * math.sin(2 * w), -0.12 * cy, 0.0),
                       tail=tail_follow(d, pelvis, t, T * (0.06 if run else 0.075), gain, tail_pitch))
        out.append(po.solve(body, feet)[0])
    m.planted[name] = planted
    return out


def lizard_idle(po, m):
    """Breathing, a few looks, the head-bob display with the dewlap spread, a slow sway of the tail tip."""
    d = m.design
    s = d.s
    T = m.clips["Idle"]
    K = len(d.tail_names)
    n = int(round(T * FPS))
    out = []
    for f in range(n + 1):
        t = f / FPS
        br = 0.5 - 0.5 * math.cos(2 * math.pi * t / 2.0)              # breathing, two breaths
        env = smooth_pulse(t, 0.0, T, 0.6)
        disp = smooth_pulse(t, 1.55, 2.75, 0.18)                       # the display: dewlap out, three bobs
        bobs = math.sin(2 * math.pi * (t - 1.7) / 0.32) if 1.7 <= t <= 2.66 else 0.0
        bob = disp * 0.055 * bobs
        look = env * 0.16 * math.sin(2 * math.pi * t / 4.0)
        tail = [(0.02 * disp if i == 0 else 0.0, env * 0.06 * math.sin(2 * math.pi * (t / 4.0 - 0.08 * i)) * (i / K) ** 1.5,
                 0.0) for i in range(K)]                               # tail.1 lifts as the hips tip back: it stays lying
        body = po.body(hips=(0, 0.0012 * s * br + 0.006 * s * disp, 0), hips_rot=(-0.02 * disp, 0, 0),
                       trunk=[(-0.006 * br, 0, 0)] * (len(d.trunk) - 1),
                       neck=((-0.05 * disp + bob * 0.4, 0.45 * look, 0.0), (bob * 0.6, 0.35 * look, 0.0)),
                       head=(0.5 * bob - 0.03 * disp, 0.2 * look, 0.04 * look), dewlap=0.42 * disp, tail=tail)
        out.append(po.solve(body, {})[0])
    m.planted["Idle"] = {leg: None for leg in LEGS}
    return out


def lizard_look(po, m):
    d = m.design
    T = m.clips["Look"]
    K = len(d.tail_names)
    n = int(round(T * FPS))
    out = []
    for f in range(n + 1):
        t = f / FPS
        left = smooth_pulse(t, 0.0, 1.4, 0.45)
        right = smooth_pulse(t, 1.4, 3.0, 0.5)
        yaw = 0.55 * left - 0.55 * right
        env = smooth_pulse(t, 0.0, T, 0.4)
        tail = [(0.0, env * 0.05 * math.sin(2 * math.pi * (t / 3.0 - 0.07 * i)) * (i / K) ** 1.4, 0.0) for i in range(K)]
        nt = len(d.trunk) - 1
        body = po.body(trunk=[(0, 0.10 * yaw / nt, 0)] * nt,
                       neck=((-0.06 * max(left, right), 0.30 * yaw, 0), (0.02 * max(left, right), 0.30 * yaw, 0)),
                       head=(0.02 * max(left, right), 0.30 * yaw, 0.10 * yaw), tail=tail)
        out.append(po.solve(body, {})[0])
    m.planted["Look"] = {leg: None for leg in LEGS}
    return out


# ---------------------------------------------------------------- turtle clips

def turtle_idle(po, m):
    """Resting on the plastron: two slow breaths that lift the head, a look about, the flippers settle."""
    d = m.design
    s = d.s
    T = m.clips["Idle"]
    n = int(round(T * FPS))
    out = []
    for f in range(n + 1):
        t = f / FPS
        br = 0.5 - 0.5 * math.cos(2 * math.pi * t / 2.0)
        env = smooth_pulse(t, 0.0, T, 0.6)
        look = env * 0.18 * math.sin(2 * math.pi * t / 4.0)
        body = po.body(hips=(0, 0.002 * s * br, 0), neck=((-0.04 * br, 0.4 * look, 0), (0.02 * br, 0.4 * look, 0)),
                       head=(0.02 * br, 0.2 * look, 0.05 * look), jaw=0.05 * smooth_pulse(t, 2.4, 3.2, 0.2))
        out.append(po.solve(body, {})[0])
    m.planted["Idle"] = {leg: None for leg in LEGS}
    return out


def turtle_look(po, m):
    """Looks to its left, then its right. A sea turtle cannot pull its head into the shell: it only draws its neck
    back a little between the two looks."""
    T = m.clips["Look"]
    n = int(round(T * FPS))
    out = []
    for f in range(n + 1):
        t = f / FPS
        left = smooth_pulse(t, 0.0, 1.3, 0.4)
        right = smooth_pulse(t, 1.7, 3.0, 0.4)
        pull = smooth_pulse(t, 0.9, 2.1, 0.35)
        yaw = 0.42 * left - 0.42 * right
        # pulling back: the neck folds down at its base and up again, so the head stays level
        body = po.body(neck=((0.22 * pull, 0.5 * yaw, 0), (-0.30 * pull, 0.5 * yaw, 0)),
                       head=(0.08 * pull, 0.25 * yaw, 0.06 * yaw))
        out.append(po.solve(body, {})[0])
    m.planted["Look"] = {leg: None for leg in LEGS}
    return out


def turtle_crawl(po, m):
    """The green turtle's crawl on land: both front flippers reach forward together and plant, then pull the body
    forward in a surge while both hind flippers push; the body rests on its plastron while the flippers come
    forward again. Planted flippers move back at exactly the ground speed."""
    d = m.design
    S, s = d.S, d.s
    G = S["walk"]
    T, duty = G["period"], G["duty"]
    U = G["speed"] * s
    m.speeds["Walk"] = U
    Tp = T * duty                                   # the push
    H = U * T * (1 - duty) / 2                      # the body's surge either side of its mean, along z
    n = int(round(T * FPS))
    out = []
    planted = {leg: set() for leg in LEGS}

    def surge(t):
        """The body's offset along z: in the world it speeds up and slows down again during the push and stands still
        on its plastron during the recovery."""
        if t <= Tp:
            return -H + 2 * H * (t / Tp - math.sin(2 * math.pi * t / Tp) / (2 * math.pi))
        return H - 2 * H * (t - Tp) / (T - Tp)

    for f in range(n + 1):
        t = f / FPS
        h = surge(t)
        push = t <= Tp
        k = math.sin(math.pi * t / Tp) ** 2 if push else 0.0
        feet = {}
        for leg in LEGS:
            # the front flippers reach forward and pull back to their rest spots over the whole push; the short hind
            # flippers push from just ahead of theirs during the first part of it
            front = leg[1] == "F"
            te = Tp if front else G["hind"][1] * Tp
            start = U * T - H if front else G["hind"][0] * s - H          # where it plants (model frame, from rest)
            if t <= te:
                # planted: moving back at U in the model frame
                feet[leg] = dict(d=(0, 0, start - U * t))
                planted[leg].add(f)
            else:
                # coming forward again relative to the body, from where it lifted to where it plants next
                sw = (t - te) / (T - te)
                e = util.ease(sw)
                lifted, plants = start - U * te - surge(te), start - surge(0.0)
                dz = lifted + (plants - lifted) * e + h
                lift = G["lift"] * s * (0.9 if front else 0.2) * math.sin(math.pi * sw) ** (0.5 if front else 0.3)
                dx = (0.04 if leg[1] == "F" else 0.015) * s * math.sin(math.pi * sw) * (1 if leg[0] == "L" else -1)
                feet[leg] = dict(d=(dx, lift, dz), flex=-0.25 * math.sin(math.pi * sw) if leg[1] == "F" else 0.0)
        body = po.body(hips=(0, 0.016 * s * k, h), hips_rot=(-0.05 * k, 0, 0),
                       neck=((-0.06 * k, 0, 0), (0.02 * k, 0, 0)), head=(0.05 * k, 0, 0))
        out.append(po.solve(body, feet)[0])
    m.planted["Walk"] = planted
    return out


def turtle_swim(po, m):
    """The flying stroke: both front flippers beat down and back with the leading edge pitched down, then up and
    forward pitched up, the tips tracing a figure of eight; the hind flippers trail as rudders and steer with small
    strokes. Swim holds the turtle high enough that the bottom of the downstroke clears the floor."""
    d = m.design
    S, s = d.S, d.s
    sk = po.skel
    T = S["swim"]["period"]
    m.speeds["Swim"] = S["swim"]["speed"] * s
    n = int(round(T * FPS))

    def flipper_axis(leg):
        bones = LEGS[leg][0]
        a, b = sk.rest_head(bones[1]), sk.rest_tail(bones[3])
        return Vector(util.from_bl(b - a)).normalized()

    axes = {leg: flipper_axis(leg) for leg in LEGS}

    def pose(t, lift):
        w = 2 * math.pi * t / T
        feet = {}
        for leg, (bones, _) in LEGS.items():
            sx = 1 if leg[0] == "L" else -1
            ax = axes[leg]
            if leg[1] == "F":
                flap = 0.15 + 0.58 * math.cos(w)                    # + up from rest: top of the upstroke at t = 0
                fwd = 0.30 + 0.22 * math.cos(w - 0.5)               # swept forward from rest: most at the top
                twist = 0.55 * math.sin(w)                          # leading edge down on the downstroke
                fk = {bones[0]: sk.rot(bones[0], (0, 0, 1), sx * flap) @ sk.rot(bones[0], (0, 1, 0), -sx * fwd)
                      @ sk.rot(bones[0], tuple(ax), sx * twist),
                      bones[1]: sk.rot(bones[1], (0, 0, 1), sx * 0.10 * math.cos(w - 0.6)),
                      bones[2]: sk.rot(bones[2], (0, 0, 1), sx * 0.12 * math.cos(w - 0.9)),
                      bones[3]: sk.rot(bones[3], (0, 0, 1), sx * 0.14 * math.cos(w - 1.2))}
            else:
                steer = 0.07 * math.sin(w) * sx                     # the rudders: a small yaw, left and right in turn
                fk = {bones[0]: sk.rot(bones[0], (0, 0, 1), sx * (0.02 + 0.05 * math.cos(w + 0.8)))
                      @ sk.rot(bones[0], (0, 1, 0), sx * 0.04 + steer),
                      bones[2]: sk.rot(bones[2], (0, 0, 1), sx * 0.08 * math.cos(w + 0.2))}
            feet[leg] = dict(fk=fk)
        body = po.body(hips=(0, lift + 0.010 * s * math.cos(w + 0.3), 0), hips_rot=(0.035 * math.sin(w), 0, 0),
                       neck=((-0.06 - 0.02 * math.sin(w), 0, 0), (0.02, 0, 0)), head=(0.03 - 0.015 * math.sin(w), 0, 0))
        return body, feet

    # ride high enough that the lowest point of the downstroke stays 5 mm over the floor
    low = min(float(po.skinned(po.solve(*pose(f / FPS, 0.0))[1])[:, 2].min()) for f in range(0, n + 1, 2))
    lift = max(0.0, 0.005 * s - low)
    m.swim_lift = lift
    out = []
    for f in range(n + 1):
        body, feet = pose(f / FPS, lift)
        out.append(po.solve(body, feet)[0])
    return out


# ---------------------------------------------------------------- checks

def check_spec(plan, m):
    sz = plan["size"]
    d = m.design

    def measure(g, world, allp):
        body = next(x for x in g.skinned_meshes() if x[1].endswith(".body"))
        Mw = world[body[0]]
        Pw = body[2] @ Mw[:3, :3].T + Mw[:3, 3]
        names = [g.nodes[k]["name"] for k in g.json["skins"][0]["joints"]]
        dom = np.array(names)[body[3][np.arange(len(body[3])), body[4].argmax(1)]]
        pos = {g.nodes[i]["name"]: world[i][:3, 3] for i in range(len(g.nodes)) if "name" in g.nodes[i]}
        out = {}
        if d.shell:
            shell = Pw[dom == "chest"]
            out["length_m"] = (float(shell[:, 2].max() - shell[:, 2].min()), sz["length_m"])
        else:
            out["length_m"] = (float(Pw[:, 2].max() - pos["tail.1"][2]), sz["length_m"])
        if sz.get("tail_m"):
            tj = [pos[n] for n in d.tail_names]
            last = Pw[dom == d.tail_names[-1]]
            far = last[np.linalg.norm(last - tj[-1], axis=1).argmax()]
            tail = sum(np.linalg.norm(b - a) for a, b in zip(tj[:-1], tj[1:])) + np.linalg.norm(far - tj[-1])
            out["tail_m"] = (float(tail), sz["tail_m"])
        if sz.get("height_m"):
            out["height_m"] = (float(allp[:, 1].max()), sz["height_m"])
        return out

    feet = [(LEGS[leg][0][3], clip, m.speeds[clip]) for clip in ("Walk", "Run") if clip in m.clips for leg in LEGS]
    return dict(clips=m.clips, gaits=gait_clips(plan), measure=measure, feet=feet, facing=("head", "hips"))


def extra_checks(path, m, report):
    """The floor check (common/floorcheck.py): no vertex below the floor in any frame of any clip, and every foot on
    it while it stands (all the time in Idle and Look, on its planted frames in Walk and Run). Then nothing passes
    through the body: for turtles, no flipper, neck or head vertex goes into the shell in any frame beyond where it
    already is at rest; for lizards, the tail keeps clear of the hind legs and each hind foot clear of the front foot
    on its side."""
    from common import floorcheck
    planted = {}
    for clip, legs in m.planted.items():
        planted[clip] = {leg: (list(LEGS[leg][0][2:]), None if frames is None else sorted(frames))
                         for leg, frames in legs.items()}
    rows = floorcheck.run(path, report, planted)
    if m.design.shell:
        rows += shell_clash(path, m, report)
    else:
        rows += lizard_clash(m, report)
    for name, ok, detail in rows:
        print(f"  {'PASS' if ok else 'FAIL'}  {name}: {detail}", flush=True)
    print("  ALL PASS" if report.ok else "  SOME CHECKS FAILED", flush=True)


def shell_clash(path, m, report, limit=0.004):
    """Skins every frame of every clip from the .glb and measures how deep any flipper or head vertex that shows at
    rest goes into the shell's own shape (in the shell's frame). A flipper's root sits inside the shell and is left
    out."""
    from common.glbcheck import FPS as GFPS, GLB
    g = GLB(path)
    names = [g.nodes[k]["name"] for k in g.json["skins"][0]["joints"]]
    meshes = [x for x in g.skinned_meshes() if x[3] is not None]
    J = np.concatenate([x[3] for x in meshes])
    W = np.concatenate([x[4] for x in meshes])
    dom = np.array(names)[J[np.arange(len(J)), W.argmax(1)]]
    # the neck may slide back under the carapace's front edge (that is how a turtle draws its head in); the head,
    # jaw and flippers may not enter the shell
    movers = ~np.isin(dom, ["chest", "hips", "root", "neck.1", "neck.2"] + m.design.tail_names)
    chest = g.node_index("chest")
    shell = m.design.shell_parts
    R0 = g.world()[chest]
    rest = pieces.skinned_positions(g)[movers]
    f0 = shapes.field(shell, rest)
    outside = f0 > -0.001                     # what shows at rest; the flipper roots inside the shell don't
    start = len(report.rows)
    for name, clip in g.clips().items():
        n = int(round(clip["duration"] * GFPS))
        worst = (0.0, 0, "")
        for f in range(n + 1):
            trs = g.pose_at(clip, f / GFPS)
            P = pieces.skinned_positions(g, trs)[movers]
            Mc = g.world(trs)[chest]
            Q = (np.c_[P, np.ones(len(P))] @ (R0 @ np.linalg.inv(Mc)).T)[:, :3]
            fv = shapes.field(shell, Q)
            deeper = np.where(outside, -fv, 0.0)        # how far inside the shell a visible point goes
            i = int(deeper.argmax())
            if deeper[i] > worst[0]:
                worst = (float(deeper[i]), f, str(dom[movers][i]))
        report.check(f"{name}: nothing passes through the shell", worst[0] <= limit,
                     f"deepest {worst[0] * 1000:.1f} mm into it" + (f" ({worst[2]} at {worst[1] / GFPS:.2f} s)"
                                                                     if worst[0] > 0 else "") +
                     f"; limit {limit * 1000:.0f} mm")
    return report.rows[start:]


def lizard_clash(m, report):
    """Clearance between capsules round the tail and the hind legs, and between each hind foot and the front foot
    on its side, in every frame of every clip (posed by FK from the keyed bases)."""
    d = m.design
    sk = anim.Skeleton(m.armature)
    s = d.s
    tail_r = np.interp(np.linspace(0, 1, len(d.tail_names) + 1), np.linspace(0, 1, len(d.tail_r)), d.tail_r)
    start = len(report.rows)
    for name, frames in m.frames.items():
        worst_tail, worst_feet = (1e9, 0, ""), (1e9, 0, "")
        for f, basis in enumerate(frames):
            P = sk.fk(basis)
            tail = [(np.array(sk.head(P, b)), np.array(sk.tail(P, b)), tail_r[i + 1])
                    for i, b in enumerate(d.tail_names) if i >= 1]
            for side, _ in SIDES:
                hb = LEGS[side + "H"][0]
                fb = LEGS[side + "F"][0]
                hind = [(np.array(sk.head(P, hb[1])), np.array(sk.head(P, hb[2])), 0.016 * s),
                        (np.array(sk.head(P, hb[2])), np.array(sk.tail(P, hb[3])), 0.018 * s)]
                fore = (np.array(sk.head(P, fb[2])), np.array(sk.tail(P, fb[3])), 0.017 * s)
                for a, b, r in tail:
                    for c, e, q in hind:
                        gap = seg_dist(a, b, c, e) - r - q
                        if gap < worst_tail[0]:
                            worst_tail = (gap, f, side)
                gap = seg_dist(*hind[1][:2], *fore[:2]) - hind[1][2] - fore[2]
                if gap < worst_feet[0]:
                    worst_feet = (gap, f, side)
        report.check(f"{name}: the tail keeps clear of the hind legs", worst_tail[0] > 0,
                     f"closest {worst_tail[0] * 1000:.0f} mm ({worst_tail[2]} at {worst_tail[1] / FPS:.2f} s)")
        report.check(f"{name}: hind feet keep clear of the front feet", worst_feet[0] > 0,
                     f"closest {worst_feet[0] * 1000:.0f} mm ({worst_feet[2]} at {worst_feet[1] / FPS:.2f} s)")
    return report.rows[start:]


def seg_dist(a, b, c, e):
    """Closest distance between segments a-b and c-e (Blender vectors or arrays)."""
    a, b, c, e = (np.asarray(v, float) for v in (a, b, c, e))
    best = np.inf
    for t in np.linspace(0, 1, 9):
        p = a + (b - a) * t
        ce = e - c
        u = np.clip((p - c) @ ce / max(ce @ ce, 1e-12), 0, 1)
        best = min(best, float(np.linalg.norm(p - (c + ce * u))))
    return best


# ---------------------------------------------------------------- pictures

SHEET_BOXES = {
    "green-iguana": [(20, 295, 315, 520), (295, 300, 832, 520), (668, 258, 1002, 492), (978, 296, 1362, 526)],
    "sea-turtle": [(25, 326, 392, 532), (352, 326, 716, 536), (700, 186, 1022, 560), (1030, 330, 1362, 536)],
}


def views(plan, d):
    top = -90.0 if d.kind == "lizard" else 180.0
    return [("front", 0.0, 4.0), ("side", -90.0, 4.0), ("top", top, 89.9), ("three-quarter", -38.0, 8.0)]


def project_view(Vb, ang, elev):
    """Screen (right, up) coordinates in metres of Blender points Vb once the turntable has turned by `ang` degrees
    and the camera looks down by `elev` degrees."""
    a, e = math.radians(ang), math.radians(elev)
    x = Vb[:, 0] * math.cos(a) - Vb[:, 1] * math.sin(a)
    y = Vb[:, 0] * math.sin(a) + Vb[:, 1] * math.cos(a)
    return x, y * math.sin(e) + Vb[:, 2] * math.cos(e)


def real_outline(plan):
    """Side view of a real green iguana (facing +z) from its snout-vent length L and tail length: proportions of an
    adult, points (z, y) in metres with z = 0 at the vent."""
    L, Tl = plan["size"]["length_m"], plan["size"]["tail_m"]
    body = [(1.00, 0.075), (0.985, 0.100), (0.95, 0.125), (0.90, 0.150), (0.84, 0.165), (0.79, 0.170), (0.76, 0.190),
            (0.73, 0.235), (0.68, 0.225), (0.60, 0.215), (0.45, 0.200), (0.30, 0.185), (0.15, 0.165), (0.0, 0.135)]
    tail_top = [(-0.10, 0.11), (-0.25, 0.075), (-0.45, 0.050), (-0.70, 0.032), (-1.0, 0.012)]
    tail_bot = [(-0.95, 0.0), (-0.40, 0.004), (-0.15, 0.015), (0.0, 0.040)]
    under = [(0.10, 0.045), (0.13, 0.0), (0.27, 0.0), (0.22, 0.040), (0.45, 0.038), (0.62, 0.045), (0.64, 0.0),
             (0.76, 0.0), (0.74, 0.050), (0.80, 0.060), (0.86, 0.035), (0.92, 0.045), (0.97, 0.060), (1.00, 0.075)]
    return ([(z * L, y * L) for z, y in body] + [(z * Tl, y * L) for z, y in tail_top + tail_bot] +
            [(z * L, y * L) for z, y in under])


def real_planform(plan):
    """Top view of a real green sea turtle (facing +z) from its carapace length L: the carapace (straight width
    0.78 L), head, front flippers about 0.45 L long and short hind flippers. Points (x, z) in metres, z = 0 at the
    carapace's middle; one closed outline for the whole animal, left half mirrored."""
    L = plan["size"]["length_m"]
    left = [(0.0, 0.70), (0.06, 0.69), (0.09, 0.64), (0.085, 0.57), (0.11, 0.50), (0.22, 0.43), (0.34, 0.33),
            (0.62, 0.10), (0.78, -0.05), (0.80, -0.10), (0.72, -0.08), (0.42, 0.06), (0.39, 0.00), (0.37, -0.18),
            (0.31, -0.33), (0.40, -0.45), (0.42, -0.56), (0.33, -0.58), (0.22, -0.48), (0.12, -0.50), (0.04, -0.57),
            (0.0, -0.60)]
    half = [(x * L, z * L) for x, z in left]
    return half + [(-x, z) for x, z in half[::-1]]


def render_all(plan, m, report, args):
    t0 = time.time()
    sid = plan["id"]
    d = m.design
    out = util.ensure_dir(os.path.join(util.RENDERS, sid))
    only = set(args.only.split(",")) if args.only else {"review", "gallery"}
    V = m.rest_V
    Vb = util.bl_np(V)
    H = float(V[:, 1].max())
    R = float(np.linalg.norm(V - V.mean(0), axis=1).max())
    q = 0.4 if args.quick else 1.0
    studio = render.Studio(m.armature, m.meshes, R, H, samples=int(48 * q))
    VIEWS = views(plan, d)
    clip_names = list(m.clips)
    # a lizard's long tail makes the whole animal mostly tail: close views frame the head and body (the tail runs on
    # out of the picture), whole views frame everything about the middle of its bounding box
    body = V[V[:, 2] > d.tail_pts[0][2] - 0.08 * d.s] if d.kind == "lizard" else V
    R_body = float(np.linalg.norm(body - body.mean(0), axis=1).max())

    def aim(ang, part, lift=0.0, up=0.4):
        cx, cy = turned_centre(part, ang)
        return Vector((cx, cy, H * up + lift))

    if "review" in only:
        sheet = render.load(os.path.join(util.REFERENCE, sid, "model-sheet.jpg"))
        sh, sw = sheet.shape[:2]
        boxes = SHEET_BOXES[sid]
        ppm = (boxes[1][3] - boxes[1][1]) / H
        # lay the views out at the sheet's scale, left to right, each where the sheet has it or just right of the last
        place, x_end = [], 0
        for (name, ang, elev), b in zip(VIEWS, boxes):
            u, v = project_view(Vb, ang, elev)
            w = (u.max() - u.min()) * ppm
            x0 = max(b[0], x_end + 20)
            place.append((x0, w, u, v))
            x_end = x0 + w
        cw = int(max(sw, x_end + 30))
        canvas = render.blank(cw, sh, (1, 1, 1))
        for (name, ang, elev), b, (x0, w, u, v) in zip(VIEWS, boxes, place):
            ox = x0 - u.min() * ppm
            oy = (b[1] + b[3]) / 2 + (v.min() + v.max()) / 2 * ppm if name == "top" else b[3] + v.min() * ppm
            studio.turn(ang)
            studio.ortho((cw, sh), ppm, elev, (ox, oy))
            box = (max(0, int(x0) - 30), max(0, int(oy - v.max() * ppm) - 30), min(cw, int(x0 + w) + 30),
                   min(sh, int(oy - v.min() * ppm) + 30))
            studio.floor.hide_render = elev > 45
            render.over(canvas, feather(studio.shoot(box), 24), box[0], box[1])
        studio.floor.hide_render = False
        studio.turn(0)

        # one frame from each clip, from the side and from three-quarter (from above for the swim)
        picks = {"Idle": 2.05, "Walk": 0.25, "Run": 0.12, "Look": 0.7, "Swim": 0.45}
        tw = cw // (2 * len(clip_names))
        tiles = []
        for name in clip_names:
            for ang, elev in ((-90, 6), (-38, 22)):
                render.set_clip(m.armature, m.actions[name], int(round(picks[name] * FPS)))
                studio.turn(ang)
                lift = getattr(m, "swim_lift", 0.0) if name == "Swim" else 0.0
                studio.persp((tw, tw), 0, elev, lens=60, fill=1.1 * R / R_body, target=aim(ang, body, lift))
                tiles.append((name, ang, render.flatten(studio.shoot())))
        render.set_clip(m.armature, None, 0)
        studio.turn(0)
        clip_row = render.blank(cw, tw + 34)
        for i, (name, ang, img) in enumerate(tiles):
            render.over(clip_row, img, i * tw, 34)
            render.text(clip_row, f"{name} {m.clips[name]:.1f} S, {'SIDE' if ang == -90 else '3/4'}", i * tw + 8, 4, 2)
            if name in m.speeds:
                render.text(clip_row, f"{m.speeds[name]:.2f} M/S", i * tw + 8, 20, 2)

        # silhouette over a real animal's outline from its measurements
        sil_h = 440
        sil = render.blank(cw, sil_h)
        if d.kind == "lizard":
            span = float(V[:, 2].max() - V[:, 2].min())
            ppm2 = min((cw - 120) / span, (sil_h - 90) / H)
            studio.turn(-90)
            zmid = (float(V[:, 2].min()) + float(V[:, 2].max())) / 2
            ox = cw * 0.5 + zmid * ppm2
            studio.ortho((cw, sil_h), ppm2, 0.0, (ox, sil_h - 30))
            img = studio.shoot()
            vent = float(d.tail_pts[0][2])
            pts = [(ox - (vent + z) * ppm2, sil_h - 30 - y * ppm2) for z, y in real_outline(plan)]
            label = "SIDE SILHOUETTE (FILLED) OVER A REAL GREEN IGUANA OUTLINE FROM ITS MEASUREMENTS (BLUE)"
        else:
            span = float(max(V[:, 2].max() - V[:, 2].min(), V[:, 0].max() - V[:, 0].min()))
            ppm2 = (sil_h - 70) / float(V[:, 2].max() - V[:, 2].min())
            studio.turn(180)
            studio.floor.hide_render = True
            ox = cw * 0.5
            zc = (float(V[:, 2].min()) + float(V[:, 2].max())) / 2
            oy = 50 + (sil_h - 70) / 2 + zc * ppm2
            studio.ortho((cw, sil_h), ppm2, 89.9, (ox, oy))
            img = studio.shoot()
            studio.floor.hide_render = False
            pts = [(ox + x * ppm2, oy - z * ppm2) for x, z in real_planform(plan)]
            pts.append(pts[0])
            label = "TOP SILHOUETTE (FILLED) OVER A REAL GREEN SEA TURTLE OUTLINE FROM ITS MEASUREMENTS (BLUE)"
        studio.turn(0)
        a = img[..., 3:4]
        fill = np.array([0.93, 0.62, 0.48])
        sil[..., :3] = sil[..., :3] * (1 - a) + (fill * 0.55 + img[..., :3] * 0.45) * a
        render.line(sil, pts, (0.1, 0.25, 0.6), 3)
        if d.kind == "lizard":
            render.line(sil, [(20, sil_h - 30), (cw - 20, sil_h - 30)], (0.6, 0.6, 0.6), 1)
        render.text(sil, label, 16, 10, 2)
        sz = plan["size"]
        facts = ", ".join(f"{k.split('_')[0].upper()} {report.facts[k]:.3f} M" for k in ("length_m", "tail_m")
                          if k in report.facts)
        render.text(sil, f"PLAN: {'SNOUT-VENT' if d.kind == 'lizard' else 'CARAPACE'} {sz['length_m']:.2f} M" +
                    (f", TAIL {sz['tail_m']:.2f} M" if sz.get("tail_m") else "") + f".  BUILD: {facts}", 16, 32, 2)

        rows = [("MODEL SHEET (REFERENCE)", sheet), ("BUILD, SAME VIEWS AND SCALE", canvas)]
        title_h = 56
        heights = [title_h] + [r[1].shape[0] + 30 for r in rows] + [clip_row.shape[0] + 30, sil_h + 10]
        sheet_img = render.blank(cw, sum(heights))
        render.text(sheet_img, f"{plan['name'].upper()} ({plan['scientific_name'].upper()}) - REVIEW", 16, 12, 3)
        render.text(sheet_img, f"{report.facts.get('triangles', 0):,} TRIANGLES, {report.facts.get('bytes', 0) / 1000:.0f}"
                               f" KB, {'ALL CHECKS PASS' if report.ok else 'SOME CHECKS FAIL'}", 16, 38, 2)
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
        # contact strips for checking the motion: 8 frames of every clip, from the side, three-quarter and above
        studio.scene.cycles.samples = 8
        tw = 240
        strip = render.blank(tw * 8, (tw + 20) * len(clip_names) * 3)
        y = 0
        for name in clip_names:
            nf = int(round(m.clips[name] * FPS))
            lift = getattr(m, "swim_lift", 0.0) if name == "Swim" else 0.0
            for ang, elev in ((-90, 4), (-38, 18), (-90 if d.kind == "lizard" else 180, 89.9)):
                studio.turn(ang)
                studio.floor.hide_render = elev > 45
                whole = elev > 45                          # from above, the whole animal: the body wave and tail
                studio.persp((tw, tw), 0, elev, lens=60, fill=(1.1 if whole else 1.05 * R / R_body),
                             target=aim(ang, V if whole else body, lift, 0.0 if whole else 0.4))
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
        log(f"contact strips {os.path.join(out, 'frames.jpg')}")

    if "gallery" in only:
        studio.scene.cycles.samples = int(96 * q)
        ang = -28 if d.kind == "lizard" else -38
        studio.turn(ang)
        studio.persp((1200, 1500), 0, 16 if d.kind == "lizard" else 10, lens=80,
                     fill=0.62 * R / R_body if d.kind == "lizard" else 1.05, target=aim(ang, body, 0.0, 0.45))
        img = render.flatten(studio.shoot())
        studio.turn(0)
        path = os.path.join(util.ROOT, plan["folder"], "screenshots", sid + ".jpg")
        render.save(img, path, 92)
        log(f"gallery picture {path}")
    log(f"pictures in {time.time() - t0:.1f} s")


def turned_centre(V, degrees):
    """Centre (Blender x, y) of a rest mesh's bounding box once the turntable has turned it by `degrees`."""
    a = math.radians(degrees)
    xb, yb = V[:, 0], -V[:, 2]
    x = xb * math.cos(a) - yb * math.sin(a)
    y = xb * math.sin(a) + yb * math.cos(a)
    return (x.min() + x.max()) / 2, (y.min() + y.max()) / 2


def feather(img, width):
    """Fade the alpha of a cropped shot to nothing over `width` pixels at its edges, so the soft floor shadow
    doesn't end in a hard box."""
    h, w = img.shape[:2]
    ry_ = np.minimum(np.arange(h), np.arange(h)[::-1]) / width
    rx_ = np.minimum(np.arange(w), np.arange(w)[::-1]) / width
    ramp = np.clip(np.minimum(ry_[:, None], rx_[None, :]), 0, 1)
    out = img.copy()
    out[..., 3] *= ramp * ramp * (3 - 2 * ramp)
    return out

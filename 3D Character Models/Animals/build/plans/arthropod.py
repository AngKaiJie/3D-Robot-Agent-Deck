"""Arthropod: insects (6 legs), spiders and scorpions (8), crabs, lobsters and shrimp (10). Pilots: the honeybee, the
garden spider and the crab.

Built as an articulated flexi toy. The body segments (head, thorax, abdomen; cephalothorax; carapace) are smooth
moulded pieces (common.shapes); legs, antennae, palps, fangs, claws, the stinger and the wings are rounded beads
(common.beads). Every piece rides fully on one bone (rig.bind_rigid), so nothing stretches or needs weights.

A species preset (SHAPES) holds the shapes read off its model sheet, in units of the animal's body length (the plan's
length_m), with the head toward +z and x the animal's left; the plan's real length scales it. Body segments are
lists of ellipsoids and round cones; chains (antennae, palps, fangs, mandibles, eyestalks, claws, stingers, tails)
are joints plus radii; legs are joints from the body out to the toe tip, 3 or 4 bones each, any number of pairs.
Optional parts follow the plan's options: wings and Fly for `winged`, the stinger and Sting for `stinger`, the claws
and Pinch for `pincers`; animals with neither stinger nor pincers Bite.

Bones: root; the hub, the only bone that moves as well as turns (insects: thorax; spiders: cephalothorax; crabs and
lobsters: carapace); head, abdomen; leg.<n>.coxa/femur/tibia/tarsus.L/R with n = 1 at the front (3-bone legs drop
the coxa); antenna.<i>, mandible, palp.<i>, fang, eyestalk, arm.1, arm.2, claw, finger, forewing, hindwing (.L/.R);
stinger.
Clips: Idle, Walk (tripod or wave gait, forward or sideways), Fly, Sting, Pinch, Bite.
"""
import math
import os
import time

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

from common import anim, beads, glbcheck, materials, patterns, posecheck, render, rig, shapes, util
from common.patterns import zigzag
from common.util import FPS, bl, log

OUTLINE_DEFAULT = False          # decided at Gate 1 (2026-12-31): no toon outline on any model
CLIP_SECONDS = {"Idle": 4.0, "Fly": 0.8, "Sting": 2.0, "Pinch": 2.0, "Bite": 2.0}
GAITS = {"Walk", "Fly"}          # loops that close on themselves rather than starting and ending at rest
LOOPS = {"Idle", "Walk", "Fly"}
FLAP_FRAMES = 2                  # one wingbeat in frames: up on one frame, down on the next, so it reads as a blur
WING_ALPHA = 0.7                 # insect wings are clear panes, seen from both sides: glTF alpha blending
FLOOR_LIMIT = 0.003              # the gate's floor rule: no vertex below -3 mm (tightened to 1% of size when smaller)
LEG_BONES = ("coxa", "femur", "tibia", "tarsus")
HIGHLIGHT = (-0.35, 0.5, 0.8)    # toward the key light, for the painted eye highlights
# Blender's glTF exporter keeps only the first and last key of a track that moves less than 0.1 mm, so on a small
# animal the hub either moves clearly more than that in a clip or not at all (its legs are solved against it)
MIN_HUB_MOVE = 2.5e-4
CLASH_DEPTH = 0.02               # how far (body lengths) a piece may sink into a body segment it clears at rest


# ---------------------------------------------------------------- shape, zone and outline helpers for the presets

def E(c, r, k=0.0, pitch=0.0, op="union"):
    """Ellipsoid at c with semi-axes r; pitch: degrees its +z end turns down."""
    return dict(kind="ellipsoid", c=c, r=r, k=k, pitch=pitch, op=op)


def C(a, b, r1, r2, k=0.0, squash=None, op="union"):
    """Round cone from a (radius r1) to b (radius r2)."""
    return dict(kind="cone", a=a, b=b, r1=r1, r2=r2, k=k, squash=squash, op=op)


def PL(p, n, k=0.0, op="subtract"):
    """The half-space on the far side of the plane through p from its normal n: subtracted, it cuts a segment in
    two (each piece keeps the side n points to)."""
    return dict(kind="plane", p=p, n=n, k=k, op=op)


def bands(a, b, centres, half_width, mat, base):
    """Stripes across the axis a -> b, centred at fractions `centres` along it, as zone list entries. Each stripe is
    two flat cuts (stripe colour from its front edge on, then the base colour again from its back edge on), so the
    edges stay straight however narrow the stripe is next to the mesh's triangles."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.linalg.norm(b - a)
    ax = (b - a) / L
    out = []
    for c in sorted(centres):
        for edge, m in ((c - half_width, mat), (c + half_width, base)):
            out.append((m, lambda p, e=edge: e - ((p - a) @ ax) / L))
    return out


def below_zone(y0, slope_z=0.0, curve_x=0.0):
    """Everything below a gently curved level: the pale underside of a shell or an abdomen."""
    def fn(p):
        return p[:, 1] - (y0 + slope_z * p[:, 2] + curve_x * p[:, 0] ** 2)
    return fn


def tilted(p, tilt):
    """Points seen in a frame pitched forward by `tilt` = (degrees, pivot): what faces up and forward at that angle
    counts as the top, so markings laid out from above wrap over the front of a round body."""
    if not tilt:
        return p
    a, c = math.radians(tilt[0]), np.asarray(tilt[1], float)
    q = p - c
    up, fwd = np.array([0, math.cos(a), math.sin(a)]), np.array([0, -math.sin(a), math.cos(a)])
    return np.stack([q[:, 0], q @ up, q @ fwd], 1) + c


def untilted(q, tilt):
    if not tilt:
        return q
    a, c = math.radians(tilt[0]), np.asarray(tilt[1], float)
    r = q - c
    up, fwd = np.array([0, math.cos(a), math.sin(a)]), np.array([0, -math.sin(a), math.cos(a)])
    return c + r[:, :1] * np.array([1.0, 0, 0]) + r[:, 1:2] * up + r[:, 2:3] * fwd


def leaf_zone(z_rear, z_front, width, y_min, teeth=3, depth=0.03, power=0.7, tilt=None):
    """A leaf seen from above, pointed at both ends with scalloped sides (the garden spider's folium)."""
    def fn(p):
        p = tilted(p, tilt)
        x, y, z = p[:, 0], p[:, 1], p[:, 2]
        s = np.clip((z - z_rear) / (z_front - z_rear), 0, 1)
        w = width * np.sin(np.pi * s ** 0.8) ** power
        w = w + np.where(s < 0.8, zigzag(s, teeth, depth) * np.sin(np.pi * s), 0.0)
        d = np.abs(x) - w
        d = np.where((z < z_rear) | (z > z_front), 1.0, d)
        return np.maximum(d, y_min - y)
    return fn


def ellipse(c, r, n=40, power=2.0):
    """A closed outline (superellipse) for the real-animal outlines: centre c, semi-axes r, in the picture plane."""
    a = np.linspace(0, 2 * math.pi, n + 1)
    co, si = np.cos(a), np.sin(a)
    x = np.sign(co) * np.abs(co) ** (2 / power)
    y = np.sign(si) * np.abs(si) ** (2 / power)
    return [(c[0] + r[0] * u, c[1] + r[1] * v) for u, v in zip(x, y)]


def _spider_dots():
    """The garden spider's white cross: a row of dots and dashes down the middle, a bar of dashes across it and four
    diagonal dots, laid out from above (in the abdomen's tilted frame)."""
    dots = [((0, -0.298), (0.027, 0.027)), ((0, -0.255), (0.027, 0.027)), ((0, -0.21), (0.028, 0.028)),
            ((0, -0.155), (0.055, 0.027)), ((0, -0.098), (0.032, 0.032)), ((0, -0.05), (0.028, 0.028)),
            ((0, -0.004), (0.027, 0.027)), ((0, 0.042), (0.025, 0.025))]
    out = [dict(at=at, size=sz, hint=(0, 0, 1), mat=1, mirror=False) for at, sz in dots]
    for at, sz, hint in [((0.066, -0.098), (0.05, 0.024), (1, 0, 0)), ((0.135, -0.098), (0.042, 0.022), (1, 0, 0)),
                         ((0.07, -0.228), (0.03, 0.02), (1, 0, -1)), ((0.07, -0.012), (0.03, 0.02), (1, 0, 1))]:
        out.append(dict(at=at, size=sz, hint=hint, mat=1, mirror=True))
    return out


def _crab_spots():
    """Sky-blue speckles and patches over the front and middle of the crab's shell, from its model sheet."""
    pts = [(0.38, 0.30, 0.06), (0.3, 0.22, 0.05), (0.24, 0.31, 0.045), (0.45, 0.18, 0.045), (0.19, 0.38, 0.04),
           (0.31, 0.1, 0.052), (0.43, 0.04, 0.04), (0.14, 0.23, 0.042), (0.2, 0.09, 0.036), (0.11, -0.05, 0.045),
           (0.07, -0.17, 0.04), (0.36, -0.04, 0.034)]
    return [dict(at=(x, z), size=(r * 1.25, r), hint=(1, 0, 0.4), mat=1, mirror=True) for x, z, r in pts]


# the honeybee's abdomen, in two pieces hinged at its second stripe so the back half can curl under to sting
BEE_ABDOMEN = [E((0, 0.385, -0.26), (0.2, 0.2, 0.215), pitch=-9),
               C((0, 0.375, -0.34), (0, 0.322, -0.462), 0.15, 0.035, k=0.09)]
BEE_BANDS = bands((0, 0.43, -0.07), (0, 0.31, -0.5), (0.25, 0.47, 0.68, 0.88), 0.055, 1, 0)
BEE_CUT, BEE_BACK = (0, 0.3736, -0.2721), (0, -0.269, -0.963)

# ---------------------------------------------------------------- species shape presets
# Units of body length (the plan's length_m), x = the animal's left, y up, z forward; the build puts the lowest point
# on the floor afterwards. Leg joints run from the body: base, coxa end (4-bone legs), knee, ankle (the planted
# point, where the tarsus starts), toe tip. Chains and legs list the left side; the right side mirrors it.
# views: the model sheet's figures left to right: (name, "side" | "top" | "wings", turntable degrees), with boxes
# (x0, y0, x1, y1) around them on the sheet. real_side / real_top: outlines of the real animal from its measurements,
# in units of body length (side: (z, y) with z = 0 at mid-body; top: (x, z)).

SHAPES = {
    "honeybee": dict(
        grid=0.0055,
        hub="thorax", facing=("head", "abdomen"), length_bones=("head", "thorax", "abdomen", "abdomen.2"),
        span="wings",
        segments=[
            dict(bone="thorax", head=(0, 0.45, -0.1), tail=(0, 0.47, 0.24), parent="root", mat=2, tris=760,
                 parts=[E((0, 0.46, 0.07), (0.2, 0.21, 0.18))]),
            dict(bone="head", head=(0, 0.47, 0.25), tail=(0, 0.45, 0.5), parent="thorax", mat=1, tris=740,
                 parts=[E((0, 0.455, 0.362), (0.19, 0.2, 0.138)),
                        E((0, 0.35, 0.42), (0.095, 0.08, 0.065), k=0.05)]),
            dict(bone="abdomen", head=(0, 0.35, -0.08), tail=(0, 0.2, -0.224), parent="thorax", mat=0, tris=470,
                 parts=BEE_ABDOMEN + [PL(BEE_CUT, [-v for v in BEE_BACK], k=0.03, op="subtract")], zones=BEE_BANDS),
            dict(bone="abdomen.2", head=(0, 0.2, -0.224), tail=(0, 0.31, -0.5), parent="abdomen", mat=0,
                 tris=430, parts=BEE_ABDOMEN + [PL(BEE_CUT, BEE_BACK, k=0.03, op="subtract")], zones=BEE_BANDS),
        ],
        eyes=[dict(seg="head", at=(0.155, 0.465, 0.41), r=0.1, sink=0.42)],
        chains=[
            dict(name="antenna", parent="head", mat=1, joint=0.74, rings=6, segments=12, roundness=2.0,
                 joint_rings=4, joint_segments=12, joints=[(0.055, 0.61, 0.43), (0.085, 0.72, 0.455), (0.135, 0.76, 0.55),
                                         (0.185, 0.725, 0.625), (0.21, 0.645, 0.665)],
                 radii=[0.04, 0.04, 0.038, 0.038, 0.042]),
            dict(name="mandible", parent="head", mat=1, rings=5, segments=10,
                 joints=[(0.048, 0.31, 0.44), (0.026, 0.265, 0.47)], radii=[0.026, 0.0]),
            dict(name="stinger", parent="abdomen.2", mirror=False, option="stinger", mat=4, rings=5, segments=8,
                 roundness=2.0, joints=[(0, 0.33, -0.47), (0, 0.27, -0.565)], radii=[0.028, 0.0]),
        ],
        # smooth tapered segments that run into each other (no joint balls); the hind tibia flattened and broad
        legs=dict(
            mat=1, joint=0, gap=-0.4, roundness=3.0, rings=6, segments=12,
            pair_squash={3: [(1.0, 1.0), (1.0, 1.0), (1.5, 0.62), (1.2, 0.8)]},
            joints=[[(0.1, 0.33, 0.17), (0.15, 0.3, 0.2), (0.27, 0.33, 0.28), (0.38, 0.046, 0.37),
                     (0.41, 0.04, 0.455)],
                    [(0.12, 0.32, 0.07), (0.17, 0.29, 0.07), (0.3, 0.32, 0.06), (0.45, 0.046, 0.03),
                     (0.525, 0.04, 0.01)],
                    [(0.11, 0.33, 0.0), (0.175, 0.3, -0.03), (0.31, 0.35, -0.12), (0.42, 0.046, -0.29),
                     (0.45, 0.04, -0.375)]],
            radii=[[0.044, 0.052, 0.048, 0.038, 0.032],
                   [0.044, 0.052, 0.048, 0.038, 0.032],
                   [0.046, 0.056, 0.06, 0.04, 0.034]]),
        # folded flat over the abdomen in a narrow V: each wing over its own half, about 16 degrees out from the
        # midline, coming out from under the back of the thorax and ending at about 83% of the abdomen, so the
        # bands show between them and the tip and stinger show behind. Each turns about its hinge on the side of the
        # thorax (the bone's head), out beside the wing's inner root, so spread straight out they still reach the
        # plan's wingspan.
        wings=[
            dict(name="forewing", hinge=(0.12, 0.61, 0.17), root=(0.035, 0.625, 0.15), tip=(0.2, 0.585, -0.42),
                 r=(0.026, 0.14), thick=0.07, mat=3, vein_mat=1, rim=0.86, rings=12, segments=18,
                 veins=[[(0.03, 0.25), (0.35, 0.5), (0.68, 0.6)],
                        [(0.03, -0.05), (0.42, 0.0), (0.62, -0.25), (0.86, -0.42)],
                        [(0.42, 0.0), (0.55, 0.3), (0.68, 0.6)],
                        [(0.55, 0.3), (0.77, 0.18), (0.92, 0.3)],
                        [(0.25, -0.45), (0.42, 0.0)]]),
            dict(name="hindwing", hinge=(0.11, 0.59, 0.1), root=(0.06, 0.605, 0.07), tip=(0.16, 0.57, -0.27),
                 r=(0.02, 0.1), thick=0.07, mat=3, vein_mat=1, rim=0.84, rings=8, segments=14,
                 veins=[[(0.04, 0.2), (0.5, 0.35), (0.85, 0.3)], [(0.3, 0.27), (0.55, -0.2)]]),
        ],
        walk=dict(frames=10, stride=0.2, duty=0.55, lag=0.5, lift=0.075, dir=(0, 0, 1), curl=0.6, bob=0.008,
                  sway=0.05, follow=0.35),
        # in flight each leg swings back at the coxa: (ankle target, knee direction) per pair, left side, in the
        # body's rest frame; the front pair in under the head, the middle pair angled back, the hind pair trailing
        # down under the abdomen, all inside the body's width. spread: radians from the folded V to straight out.
        fly=dict(height=0.42, spread=1.21, flap=0.85, bias=0.32,
                 feet=[((0.1, 0.15, 0.36), (0.5, -0.4, -0.6)), ((0.14, 0.04, -0.1), (0.5, -0.4, -1.0)),
                       ((0.13, -0.02, -0.34), (0.5, 0.0, -1.0))]),
        # Sting: hub rise (body lengths) and pitch (nose down +), waist bend, curl of the abdomen's back half and its
        # jab, stinger angle, how far the hind feet brace out
        sting=dict(rise=0.03, pitch=0.25, waist=0.1, curl=0.85, jab=0.28, stinger=0.2, brace=0.04),
        views=[("front", "side", 0), ("side", "side", -90), ("top", "top", 180), ("three-quarter", "side", -38),
               ("wings spread", "wings", 180)],
        boxes=[(16, 344, 300, 542), (268, 344, 576, 542), (586, 236, 792, 534), (804, 348, 1068, 540),
               (1050, 236, 1360, 530)],
        # a worker: head about 2.5 mm long and 3.5 mm tall, thorax 4 x 3.8 mm, abdomen 6 x 3.5 mm, carried about
        # 2 mm off the ground; forewing 9 mm
        real_side=[ellipse((0.4, 0.3), (0.1, 0.14)), ellipse((0.13, 0.31), (0.17, 0.15)),
                   ellipse((-0.25, 0.27), (0.25, 0.14)),
                   [(0.2, 0.2), (0.27, 0.12), (0.34, 0.0)], [(0.08, 0.17), (0.07, 0.08), (0.04, 0.0)],
                   [(-0.02, 0.19), (-0.16, 0.13), (-0.3, 0.0)], [(0.44, 0.4), (0.47, 0.5), (0.62, 0.46)]],
        real_top=[ellipse((0, 0.4), (0.16, 0.1)), ellipse((0, 0.13), (0.17, 0.17)),
                  ellipse((0, -0.25), (0.19, 0.25))],
    ),
    "garden-spider": dict(
        grid=0.0065,
        hub="cephalothorax", facing=("fang.L", "abdomen"), length_bones=("cephalothorax", "abdomen"), span="legs",
        segments=[
            dict(bone="cephalothorax", head=(0, 0.45, 0.1), tail=(0, 0.46, 0.45), parent="root", mat=0, tris=820,
                 parts=[E((0, 0.45, 0.27), (0.21, 0.165, 0.2)), E((0, 0.5, 0.33), (0.16, 0.12, 0.13), k=0.06)],
                 zones=[(3, below_zone(0.34))]),
            # the leaf sits in the middle of the top, orange all round it, pointing back
            dict(bone="abdomen", head=(0, 0.55, 0.08), tail=(0, 0.62, -0.5), parent="cephalothorax", mat=0,
                 tris=1650, tilt=(22, (0, 0.69, -0.15)),
                 parts=[E((0, 0.69, -0.15), (0.34, 0.33, 0.345)),
                        C((0.03, 0.57, -0.455), (0.034, 0.55, -0.495), 0.028, 0.02, k=0.02),
                        C((-0.03, 0.57, -0.455), (-0.034, 0.55, -0.495), 0.028, 0.02, k=0.02)],
                 zones=[(3, below_zone(0.47, slope_z=0.12)),
                        (2, leaf_zone(-0.36, 0.13, 0.19, 0.6, teeth=3, depth=0.024, tilt=(22, (0, 0.69, -0.15))))],
                 decals=_spider_dots()),
        ],
        eyes=[dict(seg="cephalothorax", at=(0.088, 0.49, 0.47), r=0.074, sink=0.34),
              dict(seg="cephalothorax", at=(0.048, 0.59, 0.425), r=0.02, sink=0.3),
              dict(seg="cephalothorax", at=(0.135, 0.57, 0.4), r=0.02, sink=0.3),
              dict(seg="cephalothorax", at=(0.185, 0.5, 0.395), r=0.018, sink=0.3)],
        chains=[
            dict(name="fang", parent="cephalothorax", mat=2, rings=5, segments=8, roundness=2.2,
                 joints=[(0.042, 0.37, 0.44), (0.036, 0.245, 0.47)], radii=[0.045, 0.0]),
            dict(name="palp", parent="cephalothorax", mat=3, joint_mat=3, joint=0.7, rings=5, segments=10,
                 joint_rings=4, joint_segments=10,
                 joints=[(0.1, 0.38, 0.42), (0.155, 0.37, 0.515), (0.168, 0.27, 0.57), (0.164, 0.17, 0.605)],
                 radii=[0.045, 0.045, 0.042, 0.04]),
        ],
        legs=dict(
            mat=3, bands=((0.52, 2),), joint_mat=3, beads=[1, 1, 2, 1], joint=0.7, rings=6, segments=11,
            joint_rings=4, joint_segments=11,
            joints=[[(0.13, 0.4, 0.42), (0.2, 0.42, 0.5), (0.42, 0.72, 0.78), (0.7, 0.25, 1.06), (0.8, 0.035, 1.17)],
                    [(0.17, 0.4, 0.34), (0.25, 0.42, 0.38), (0.55, 0.74, 0.5), (0.95, 0.25, 0.56),
                     (1.08, 0.035, 0.56)],
                    [(0.17, 0.4, 0.25), (0.25, 0.42, 0.22), (0.55, 0.72, 0.05), (0.93, 0.25, -0.12),
                     (1.05, 0.035, -0.18)],
                    [(0.13, 0.4, 0.16), (0.2, 0.42, 0.1), (0.53, 0.7, -0.32), (0.74, 0.25, -0.79),
                     (0.83, 0.035, -0.92)]],
            radii=[0.06, 0.068, 0.066, 0.056, 0.042]),
        walk=dict(frames=16, stride=0.42, duty=0.6, lag=0.5, lift=0.12, dir=(0, 0, 1), curl=0.5, bob=0.01,
                  sway=0.03, follow=0.6),
        views=[("front", "side", 0), ("side", "side", -90), ("top", "top", 0), ("three-quarter", "side", -38)],
        boxes=[(20, 252, 365, 546), (396, 252, 696, 546), (698, 210, 1014, 536), (1020, 254, 1358, 550)],
        # an adult female: cephalothorax about 5.5 mm long, abdomen 8 x 7 mm and 6.5 mm tall, carried about
        # 2.5 mm off the ground on legs that span 3-4 cm
        real_side=[ellipse((0.29, 0.31), (0.21, 0.11)), ellipse((-0.19, 0.48), (0.31, 0.25)),
                   [(0.4, 0.3), (0.72, 0.62), (1.05, 0.25), (1.2, 0.0)],
                   [(0.14, 0.27), (-0.28, 0.6), (-0.72, 0.25), (-0.88, 0.0)]],
        real_top=[ellipse((0, 0.29), (0.17, 0.21)), ellipse((0, -0.19), (0.27, 0.31))],
    ),
    # crouched low and flat: the shell's underside about a quarter of its length off the floor, each leg rising from
    # the shell to a knee above its top edge, then angling down and out
    "crab": dict(
        grid=0.008,
        hub="carapace", facing=("eyestalk.L", "carapace"), length_bones=("carapace",), span=None,
        segments=[
            dict(bone="carapace", head=(0, 0.57, 0.0), tail=(0, 0.59, 0.4), parent="root", mat=0, tris=1500,
                 parts=[E((0, 0.66, -0.02), (0.58, 0.2, 0.5)), E((0, 0.51, 0.04), (0.5, 0.22, 0.43), k=0.1),
                        E((0, 0.7, 0.33), (0.42, 0.12, 0.14), k=0.08)],
                 zones=[(3, below_zone(0.615, slope_z=0.05, curve_x=-0.06))],
                 decals=_crab_spots()),
        ],
        eyes=[dict(bone="eyestalk", ball=(0.26, 0.92, 0.445), dir=(0.3, 0.45, 0.85), r=0.1)],
        chains=[
            dict(name="eyestalk", parent="carapace", mat=0, rings=6, segments=10,
                 joints=[(0.21, 0.75, 0.4), (0.25, 0.85, 0.43)], radii=[0.088, 0.078]),
            dict(name="antenna", parent="carapace", mat=0, joint_mat=2, joint=0.8, rings=5, segments=8,
                 joints=[(0.07, 0.71, 0.46), (0.09, 0.77, 0.56), (0.105, 0.79, 0.65)], radii=[0.026, 0.023, 0.016]),
            # big claws folded in front of the face: a red hand with blue speckles on top (the moving finger's side)
            # and a pale underside (underside: material, how far below the hand's axis it starts), two pale fingers
            dict(name="arm", bones=["arm.1", "arm.2", "claw"], parent="carapace", option="pincers", mat=0,
                 joint_mat=2, joint=0.6, rings=8, segments=14, joint_rings=4, joint_segments=12, right_scale=1.1,
                 roundness=[beads.ROUND, beads.ROUND, 2.3], underside=(3, -0.02),
                 joints=[(0.31, 0.46, 0.36), (0.5, 0.5, 0.55), (0.44, 0.47, 0.73), (0.22, 0.3, 0.84)],
                 radii=[0.1, 0.12, 0.2, 0.17],
                 # the fixed finger, about as long as the hand (the moving finger opens away from it)
                 extras=[dict(seg=2, a=(0.2, 0.26, 0.86), b=(0.07, 0.08, 1.0), ra=0.08, rb=0.026, mat=3,
                              roundness=2.2)],
                 decals=[dict(seg=2, at=(0.349, 0.553, 0.961), size=(0.06, 0.048), mat=1),
                         dict(seg=2, at=(0.204, 0.574, 0.865), size=(0.055, 0.044), mat=1),
                         dict(seg=2, at=(0.399, 0.441, 1.008), size=(0.052, 0.04), mat=1),
                         dict(seg=2, at=(0.273, 0.486, 1.005), size=(0.046, 0.036), mat=1),
                         dict(seg=2, at=(0.493, 0.41, 0.971), size=(0.046, 0.036), mat=1),
                         dict(seg=2, at=(0.41, 0.321, 1.01), size=(0.04, 0.032), mat=1)]),
            dict(name="finger", parent="claw", option="pincers", mat=3, rings=6, segments=10, right_scale=1.1,
                 roundness=2.2, joints=[(0.26, 0.4, 0.88), (0.11, 0.15, 1.03)], radii=[0.075, 0.024]),
        ],
        # Pinch: the claws reach forward and a little out, low in front of the shell (below the eyes): the wrist's
        # target, the hand's direction and which way its top faces, which way the elbow bends; then the moving
        # fingers open this far (radians) and snap shut, twice
        pinch=dict(wrist=(0.5, 0.45, 0.72), hand=(-0.15, -0.2, 1.0), up=(0.15, 1.0, 0.35), pole=(1.0, -0.3, 0.0),
                   open=0.75),
        # thick flattened segments running into each other, yellow rings at the joints, yellow tips
        legs=dict(
            mat=0, joint_mat=2, joint=0.92, gap=-0.3, roundness=3.0, rings=6, segments=12, joint_rings=4,
            joint_segments=12, squash=(0.6, 1.0), bands=[(), (), (), ((0.4, 2),)],
            joints=[[(0.4, 0.42, 0.2), (0.56, 0.48, 0.27), (0.86, 0.84, 0.45), (1.2, 0.22, 0.62), (1.25, 0.03, 0.66)],
                    [(0.46, 0.42, 0.05), (0.62, 0.48, 0.07), (0.98, 0.86, 0.1), (1.34, 0.22, 0.1), (1.39, 0.03, 0.1)],
                    [(0.45, 0.42, -0.12), (0.6, 0.48, -0.16), (0.94, 0.84, -0.33), (1.27, 0.22, -0.5),
                     (1.32, 0.03, -0.53)],
                    [(0.36, 0.42, -0.28), (0.48, 0.48, -0.36), (0.71, 0.82, -0.66), (0.94, 0.22, -1.0),
                     (0.97, 0.03, -1.06)]],
            radii=[0.1, 0.112, 0.106, 0.086, 0.0]),
        walk=dict(frames=12, stride=0.42, duty=0.6, lag=0.5, lift=0.13, dir=(1, 0, 0), curl=0.3, bob=0.012,
                  sway=0.03, follow=0.4),
        views=[("front", "side", 0), ("side", "side", -90), ("top", "top", 180), ("three-quarter", "side", -38)],
        boxes=[(30, 310, 394, 522), (398, 306, 690, 526), (684, 250, 1020, 520), (1024, 310, 1354, 528)],
        # Grapsus grapsus: carapace about 6 cm long and a little wider, about 2 cm deep, carried about 2 cm off the
        # ground on long flattened legs
        real_side=[ellipse((0.0, 0.48), (0.5, 0.17), power=2.6),
                   [(0.25, 0.36), (0.45, 0.62), (0.58, 0.0)], [(-0.28, 0.36), (-0.62, 0.6), (-0.86, 0.0)],
                   [(0.4, 0.6), (0.45, 0.72)]],
        real_top=[ellipse((0, 0), (0.56, 0.5), power=2.8)],
    ),
}


# ---------------------------------------------------------------- the design: bones and parts

class Design:
    pass


def mirror_x(p):
    return (-p[0], p[1], p[2])


def chain_names(name, k, side, bones=None):
    suf = f".{side}" if side else ""
    if bones:
        return [f"{b}{suf}" for b in bones]
    return [f"{name}{suf}"] if k == 1 else [f"{name}.{i + 1}{suf}" for i in range(k)]


def design(plan):
    S = SHAPES[plan["id"]]
    opts = set(plan.get("options", []))
    d = Design()
    d.S, d.s, d.plan, d.opts = S, plan["size"]["length_m"], plan, opts
    d.hub = S["hub"]
    bones = [dict(name="root", head=(0, 0, 0), tail=(0, 0, 0.1), up=(0, 1, 0))]
    for seg in S["segments"]:
        bones.append(dict(name=seg["bone"], head=seg["head"], tail=seg["tail"], parent=seg["parent"]))
    known = {b["name"] for b in bones}
    d.chains, d.chain_specs = {}, []
    for ch in S.get("chains", []):
        if ch.get("option") and ch["option"] not in opts:
            continue
        d.chain_specs.append(ch)
        K = len(ch["joints"]) - 1
        for side in (("L", "R") if ch.get("mirror", True) else ("",)):
            J = [mirror_x(p) if side == "R" else tuple(p) for p in ch["joints"]]
            nm = chain_names(ch["name"], K, side, ch.get("bones"))
            par = ch["parent"]
            if side and f"{par}.{side}" in known:
                par = f"{par}.{side}"
            for i in range(K):
                bones.append(dict(name=nm[i], head=J[i], tail=J[i + 1], parent=par if i == 0 else nm[i - 1],
                                  connect=i > 0))
                known.add(nm[i])
            d.chains.setdefault(ch["name"], {})[side] = nm
    d.legs = []
    Lg = S["legs"]
    for n, J0 in enumerate(Lg["joints"]):
        lb = LEG_BONES if len(J0) == 5 else LEG_BONES[1:]
        for side in ("L", "R"):
            J = [mirror_x(p) if side == "R" else tuple(p) for p in J0]
            nm = [f"leg.{n + 1}.{b}.{side}" for b in lb]
            for i in range(len(nm)):
                bones.append(dict(name=nm[i], head=J[i], tail=J[i + 1], parent=d.hub if i == 0 else nm[i - 1],
                                  connect=i > 0))
            d.legs.append(dict(key=f"{side}{n + 1}", side=side, pair=n + 1, bones=nm, ankle=J[-2]))
    d.pairs = len(Lg["joints"])
    d.wings = []
    if "winged" in opts:
        for w in S.get("wings", []):
            for side in ("L", "R"):
                m = mirror_x if side == "R" else tuple
                bones.append(dict(name=f"{w['name']}.{side}", head=m(w.get("hinge", w["root"])), tail=m(w["tip"]),
                                  parent=w.get("parent", d.hub)))
                d.wings.append(dict(name=f"{w['name']}.{side}", side=side, kind=w["name"]))
    d.bones = bones
    d.bone_names = [b["name"] for b in bones]
    clips = {"Idle": CLIP_SECONDS["Idle"], "Walk": S["walk"]["frames"] / FPS}
    if d.wings:
        clips["Fly"] = CLIP_SECONDS["Fly"]
    if "stinger" in opts:
        clips["Sting"] = CLIP_SECONDS["Sting"]
    if "pincers" in opts:
        clips["Pinch"] = CLIP_SECONDS["Pinch"]
    if not {"stinger", "pincers"} & opts:
        clips["Bite"] = CLIP_SECONDS["Bite"]
    d.clips = clips
    return d


def make_parts(specs, bone):
    parts = []
    for i, sp in enumerate(specs):
        name = f"{bone}.{i}"
        if sp["kind"] == "ellipsoid":
            a = math.radians(sp["pitch"])
            axes = None if not a else [(1, 0, 0), (0, math.cos(a), math.sin(a)), (0, -math.sin(a), math.cos(a))]
            parts.append(shapes.ellipsoid(name, sp["c"], sp["r"], axes=axes, k=sp["k"], op=sp["op"],
                                          bind={bone: 1.0}))
        elif sp["kind"] == "plane":
            p0, nn = np.asarray(sp["p"], float), np.asarray(sp["n"], float)
            nn = nn / np.linalg.norm(nn)
            parts.append(shapes.Part(name, lambda q, p0=p0, nn=nn: (q - p0) @ nn, (p0 - 1.0, p0 + 1.0), k=sp["k"],
                                     op=sp["op"]))
        else:
            parts.append(shapes.round_cone(name, sp["a"], sp["b"], sp["r1"], sp["r2"], squash=sp["squash"],
                                           k=sp["k"], op=sp["op"], bind={bone: 1.0}))
    return parts


def top_point(parts, x, z, tilt=None):
    """The highest point of the surface above (x, z), in the frame tilted by `tilt` (see tilted())."""
    hi = max(p.bbox[1][1] for p in parts) + 0.3
    lo = min(p.bbox[0][1] for p in parts) - 0.3
    ys = np.linspace(hi, lo, 600)

    def at(y):
        return untilted(np.stack([np.full_like(y, x), y, np.full_like(y, z)], 1), tilt)
    f = shapes.field(parts, at(ys))
    inside = np.nonzero(f < 0)[0]
    if not len(inside):
        return None
    i = inside[0]
    a, b = ys[i - 1], ys[i]
    for _ in range(40):
        m = (a + b) / 2
        if shapes.field(parts, at(np.array([m])))[0] < 0:
            b = m
        else:
            a = m
    return at(np.array([(a + b) / 2]))[0]


def eye_mesh(c, n, r, mat, extent=2.0, rings=9, segments=18, cap=0.22):
    """A glossy dome with a painted highlight (the fox's eyes)."""
    Ve, Fe, Ne = shapes.dome(c, r, n, rings=rings, segments=segments, extent=extent)
    Me = np.full(len(Fe), mat, dtype=np.int64)
    hl = np.asarray(HIGHLIGHT, float)
    hl /= np.linalg.norm(hl)
    Ve, Fe, Me = patterns.paint(Ve, Fe, Me, math.cos(cap) - ((Ve - c) / r) @ hl, mat + 1)
    Ne = np.concatenate([Ne, (Ve[len(Ne):] - c) / r])
    return Ve, Fe, Ne, Me


def chain_options(spec):
    """beads.chain keyword arguments from a preset's chain or legs entry."""
    keys = dict(beads="beads", mat="mats", joint_mat="joint_mat", joint="joint", bands="bands", squash="squash",
                roundness="roundness", rings="rings", segments="segments", gap="gap", inner_gap="inner_gap",
                joint_rings="joint_rings", joint_segments="joint_segments")
    return {arg: spec[key] for key, arg in keys.items() if key in spec}


def make_pieces(d, eye_mat):
    """Every closed piece of the model, in preset units, each with its bone."""
    S = d.S
    P = beads.Pieces()
    d.seg_parts = {}
    for seg in S["segments"]:
        bone = seg["bone"]
        parts = make_parts(seg["parts"], bone)
        d.seg_parts[bone] = parts
        V, F = shapes.body_mesh(parts, S["grid"], seg["tris"])
        M = np.full(len(F), seg["mat"], dtype=np.int64)
        for mat, fn in seg.get("zones", []):
            V, F, M = patterns.paint(V, F, M, fn(V), mat, project=lambda q, pp=parts: shapes.project(pp, q, 3))
        P.add((V, F, shapes.normals(parts, V), M), bone)
        proj = (lambda q, pp=parts: shapes.project(pp, q, 12))
        norm = (lambda q, pp=parts: shapes.normals(pp, q))
        for dc in seg.get("decals", []):
            for sx in ((1, -1) if dc.get("mirror", True) else (1,)):
                at = dc["at"]
                tilt = seg.get("tilt")
                p = top_point(parts, sx * at[0], at[1], tilt) if len(at) == 2 else np.array(at) * (sx, 1, 1)
                if p is None:
                    continue
                hint = np.array(dc.get("hint", (0, 0, 1)), float) * (sx, 1, 1)
                hint = untilted(hint[None], (tilt[0], (0, 0, 0)))[0] if tilt else hint
                P.add(beads.decal(proj, norm, p, dc["size"], hint=hint, lift=0.0025, sink=0.003, mat=dc["mat"],
                                  rings=2, segments=10), bone)
    for e in S.get("eyes", []):
        for side, sx in (("L", 1), ("R", -1)):
            if "seg" in e:
                parts = d.seg_parts[e["seg"]]
                at = np.array(e["at"], float) * (sx, 1, 1)
                surf = shapes.project(parts, at[None, :], 12)[0]
                n = shapes.normals(parts, surf[None, :])[0]
                c = surf - n * e["r"] * e["sink"]
                rings, segs = (9, 20) if e["r"] > 0.04 else (5, 10)
                P.add(eye_mesh(c, n, e["r"], eye_mat, rings=rings, segments=segs), e["seg"])
            else:
                c = np.array(e["ball"], float) * (sx, 1, 1)
                n = np.array(e["dir"], float) * (sx, 1, 1)
                P.add(eye_mesh(c, n / np.linalg.norm(n), e["r"], eye_mat, extent=math.pi - 0.2, rings=9, segments=20),
                      f"{e['bone']}.{side}")
    for ch in d.chain_specs:
        K = len(ch["joints"]) - 1
        for side in (("L", "R") if ch.get("mirror", True) else ("",)):
            sx = -1 if side == "R" else 1
            sc = ch.get("right_scale", 1.0) if side == "R" else 1.0
            J = [np.array(p, float) * (sx, 1, 1) for p in ch["joints"]]
            names = d.chains[ch["name"]][side]
            items = beads.chain(J, [r * sc for r in ch["radii"]], **chain_options(ch))
            seg_bead = {}
            for i, piece in items:
                if isinstance(piece, beads.Bead):
                    seg_bead.setdefault(i, piece)
            if ch.get("underside"):
                mat, below = ch["underside"]
                hand = seg_bead[K - 1]
                top = claw_frame(d, sx)[1]
                hand.paint(lambda q, b=hand, top=top: (q - b.a) @ top - below, mat)
            for i, piece in items:
                P.add(piece, names[i])
            for ex in ch.get("extras", []):
                P.add(beads.Bead(np.array(ex["a"]) * (sx, 1, 1), np.array(ex["b"]) * (sx, 1, 1), ex["ra"] * sc,
                                 ex["rb"] * sc, mat=ex["mat"], rings=ex.get("rings", 6),
                                 segments=ex.get("segments", 9), roundness=ex.get("roundness", beads.ROUND)),
                      names[ex["seg"]])
            for dc in ch.get("decals", []):
                bd = seg_bead[dc["seg"]]
                P.add(beads.decal(bd.project, bd.normal, np.array(dc["at"]) * (sx, 1, 1),
                                  [v * sc for v in dc["size"]], hint=dc.get("hint", (0, 1, 0)), lift=0.003,
                                  sink=0.003, mat=dc["mat"], rings=2, segments=10), names[dc["seg"]])
    Lg = S["legs"]
    for n, J0 in enumerate(Lg["joints"]):
        R0 = Lg["radii"][n] if isinstance(Lg["radii"][0], (list, tuple)) else Lg["radii"]
        for leg in (x for x in d.legs if x["pair"] == n + 1):
            sx = -1 if leg["side"] == "R" else 1
            J = [np.array(p, float) * (sx, 1, 1) for p in J0]
            opts = chain_options(Lg)
            if n + 1 in Lg.get("pair_squash", {}):
                opts["squash"] = list(Lg["pair_squash"][n + 1])
            for i, piece in beads.chain(J, R0, **opts):
                P.add(piece, leg["bones"][i])
    for w in S.get("wings", []) if d.wings else []:
        for side, sx in (("L", 1), ("R", -1)):
            dy = np.array([0.0, w.get("side_dy", 0.0) * sx, 0.0])
            root = np.array(w["root"], float) * (sx, 1, 1) + dy
            tip = np.array(w["tip"], float) * (sx, 1, 1) + dy
            bd = beads.Bead(root, tip, w["r"][0], w["r"][1], squash=(1.0, w["thick"]), roundness=2.2,
                            rings=w.get("rings", 10), segments=w.get("segments", 16), mat=w["mat"])
            if w.get("rim"):
                bd.paint(lambda q, b=bd, rim=w["rim"]: np.minimum(rim - np.abs(np.cos(b.coords(q)[1])),
                                                                 (0.975 - b.coords(q)[0]) * 3.0), w["vein_mat"])
            bone = f"{w['name']}.{side}"
            P.add(bd, bone)
            outer = 1.0 if bd.u @ np.array([sx, 0, 0]) > 0 else -1.0
            for path in w.get("veins", []):
                P.add(bd.strip([(t, c * outer) for t, c in path], width=0.009, lift=0.0015, mat=w["vein_mat"]), bone)
    return P


# ---------------------------------------------------------------- build

class Model:
    pass


def build(plan, with_outline=False):
    t0 = time.time()
    d = design(plan)
    s = d.s
    sid = plan["id"]
    coll = bpy.data.collections.new(sid)
    bpy.context.scene.collection.children.link(coll)
    hexes = [c["hex"] for c in plan["colours"]]
    eye_mat = len(hexes)
    pieces = make_pieces(d, eye_mat)
    V, F, N, M, B = pieces.mesh(d.bone_names)
    # the lowest point on the floor
    lift = -float(V[:, 1].min())
    V[:, 1] += lift
    for b in d.bones:
        if b["name"] != "root":
            b["head"] = (b["head"][0], b["head"][1] + lift, b["head"][2])
            b["tail"] = (b["tail"][0], b["tail"][1] + lift, b["tail"][2])
    d.lift = lift
    log(f"{len(F)} triangles in {len(pieces.items)} pieces; by bone: " +
        ", ".join(f"{k} {v}" for k, v in sorted(pieces.by_bone().items(), key=lambda kv: -kv[1])[:8]))
    mats = [materials.vinyl(f"{sid}.{i}", h) for i, h in enumerate(hexes)]
    for w in (d.S.get("wings", []) if d.wings else []):
        bsdf = next(n for n in mats[w["mat"]].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Alpha"].default_value = WING_ALPHA
        mats[w["mat"]].use_backface_culling = False
    mats += [materials.eye(f"{sid}.eye"), materials.vinyl(f"{sid}.eye.highlight", "#ffffff")]
    body = shapes.mesh_object(f"{sid}.body", V * s, F, M, N, mats, coll)
    scaled = [dict(b, head=tuple(np.array(b["head"]) * s), tail=tuple(np.array(b["tail"]) * s)) for b in d.bones]
    arm = rig.make_armature(sid, scaled, coll)
    rig.bind_rigid(body, arm, B, d.bone_names)
    meshes = [body]
    shell = None
    if with_outline:
        # the Gate 1 test only: every piece's shell, offset along its normals and flipped, on the same bone
        shell = shapes.mesh_object(f"{sid}.outline", (V + N * 0.012) * s, F[:, ::-1].copy(), np.zeros(len(F), int),
                                   -N, [materials.outline(f"{sid}.outline")], coll)
        rig.bind_rigid(shell, arm, B, d.bone_names)
        meshes.append(shell)
    log(f"mesh and rig built in {time.time() - t0:.1f} s")
    m = Model()
    m.design, m.armature, m.body, m.outline, m.meshes = d, arm, body, shell, meshes
    m.rest_V = V * s
    m.rest_B = B
    m.clips = d.clips
    m.speeds = {}
    m.actions = {}
    make_clips(m)
    log(f"{sid} built in {time.time() - t0:.1f} s")
    return m


# ---------------------------------------------------------------- posing

def smooth_pulse(t, a, b, ramp):
    """0 before a, eases to 1 over `ramp`, holds, eases back to 0 ending at b."""
    if t <= a or t >= b:
        return 0.0
    return min(util.ease((t - a) / ramp), util.ease((b - t) / ramp))


class Poser:
    """FK for the body and chains, IK for the legs: each leg's femur and tibia reach the ankle target, the coxa turns
    part of the way toward it, and the tarsus keeps a set direction, so a planted ankle and toe stay put exactly."""

    def __init__(self, m):
        d = m.design
        self.d = d
        sk = self.skel = anim.Skeleton(m.armature)
        self.hub = d.hub
        self.legs = {}
        follow = d.S["walk"].get("follow", 0.5)
        for leg in d.legs:
            names = leg["bones"]
            fem, tib, tar = names[-3:]
            A, K, Cn = sk.rest_head(fem), sk.rest_head(tib), sk.rest_head(tar)
            T = sk.rest_tail(tar)
            ac = (Cn - A).normalized()
            pole = (K - A) - ac * (K - A).dot(ac)
            self.legs[leg["key"]] = dict(coxa=names[0] if len(names) == 4 else None, bones=(fem, tib, tar), C=Cn,
                                         dir=(T - Cn).normalized(), pole=pole.normalized(), parent=sk.parent[names[0]],
                                         follow=follow)
        self.miss = {}
        self.clip = ""
        self.hub_still = False

    def has(self, name):
        return name in self.skel.rest

    def body(self, hub=(0, 0, 0), hub_rot=(0, 0, 0), rot=None, extra=None):
        """Basis for the hub (offset in metres, animal space; pitch, yaw, roll) and any bones by name."""
        sk = self.skel
        b = {}
        rest_rot = sk.rest[self.hub].to_3x3()
        if self.hub_still:
            hub = (0.0, 0.0, 0.0)
        b[self.hub] = Matrix.Translation(rest_rot.inverted() @ Vector(bl(hub))) @ sk.pyr(self.hub, *hub_rot)
        for name, a in (rot or {}).items():
            if name in sk.rest:
                b[name] = sk.pyr(name, *a)
        b.update(extra or {})
        return b

    def solve(self, basis, feet):
        """feet: {leg key: dict(d=offset (m, animal space), body=bool, curl=radians, pole=direction)}. A planted
        foot's ankle is at its rest spot plus d in the world; with body=True it rides with the hub instead (lifted
        legs, flight). pole (animal space, turning with the hub) overrides which way the knee bends."""
        sk = self.skel
        P = sk.fk(basis)
        hubQ = P[self.hub] @ sk.rest[self.hub].inverted()
        up = Vector((0, 0, 1))
        for key, r in self.legs.items():
            f = feet.get(key, {})
            off = Vector(bl(f.get("d", (0, 0, 0))))
            fem, tib, tar = r["bones"]
            if f.get("body"):
                Ct = hubQ @ (r["C"] + off)
                dr = hubQ.to_3x3() @ r["dir"]
            else:
                Ct = r["C"] + off
                dr = r["dir"].copy()
            curl = f.get("curl", 0.0)
            if curl:
                ax = dr.cross(up)
                if ax.length > 1e-6:
                    dr = Matrix.Rotation(curl, 3, ax.normalized()) @ dr
            par = r["parent"]
            if r["coxa"]:
                cx = r["coxa"]
                Fp = P[par] @ sk.rest[par].inverted()
                q = Fp.inverted() @ Ct
                base = sk.rest_head(cx)
                v0, v1 = r["C"] - base, q - base
                ang = math.atan2(v0.x * v1.y - v0.y * v1.x, v0.x * v1.x + v0.y * v1.y)
                basis[cx] = sk.rot(cx, (0, 1, 0), r["follow"] * ang)
                P[cx] = sk.frame(P, cx) @ basis[cx]
                Q = P[cx].to_3x3() @ sk.rest[cx].to_3x3().inverted()
            else:
                Q = P[par].to_3x3() @ sk.rest[par].to_3x3().inverted()
            A = sk.frame(P, fem).translation
            pole = Q @ r["pole"] if "pole" not in f else hubQ.to_3x3() @ Vector(bl(f["pole"]))
            Bk, Cr, err = anim.two_bone(A, Ct, sk.length[fem], sk.length[tib], pole)
            basis[fem] = sk.aim(P, fem, Bk - A)
            basis[tib] = sk.aim(P, tib, Cr - sk.frame(P, tib).translation)
            basis[tar] = sk.aim(P, tar, dr)
            k = f"{self.clip} {key}"
            self.miss[k] = max(self.miss.get(k, 0.0), err)
        return basis, P

    def wing(self, name, spread, flap, pitch=0.0):
        """A wing swung out by `spread` (radians from folded back toward straight out), then beaten up by `flap`."""
        sk = self.skel
        sx = 1 if name.endswith(".L") else -1
        return sk.rot(name, (0, 0, 1), sx * flap) @ sk.rot(name, (1, 0, 0), pitch) @ sk.rot(name, (0, 1, 0),
                                                                                             -sx * spread)


def sides(po, chain):
    """[(side, sign, bone names)] for a mirrored chain that exists on this animal."""
    out = []
    for side, names in po.d.chains.get(chain, {}).items():
        out.append((side, -1.0 if side == "R" else 1.0, names))
    return out


def make_clips(m):
    d = m.design
    po = Poser(m)
    frames = {}
    for name in d.clips:
        po.clip = name
        frames[name] = CLIP_FUNCS[name](po, m)
        moves = np.array([list(fr[d.hub].translation) for fr in frames[name]])
        if 0 < np.ptp(moves, axis=0).max() < MIN_HUB_MOVE:
            po.hub_still = True
            frames[name] = CLIP_FUNCS[name](po, m)
            po.hub_still = False
            log(f"{name}: the {d.hub} moves less than {MIN_HUB_MOVE * 1000:.2f} mm, so it stays still")
    miss = {k: v for k, v in po.miss.items() if v > 1e-4 * d.s}
    log("leg reach misses over 0.01% of body length: " +
        (", ".join(f"{k} {v / d.s:.4f}" for k, v in miss.items()) or "none"))
    m.reach_error = max(po.miss.values()) if po.miss else 0.0
    m.clashes = {name: clashes(m, po.skel, fr) for name, fr in frames.items()}
    for name, (depth, seg, bone, f) in m.clashes.items():
        log(f"{name}: deepest a piece goes into a body segment it clears at rest: {depth:.3f} body lengths"
            + (f" ({bone} into {seg}, frame {f})" if depth > 0 else ""))
    for name, fr in frames.items():
        m.actions[name] = anim.write_clip(m.armature, name, fr, loop=name in LOOPS)


def clashes(m, sk, frames):
    """How deep any piece sinks into a body segment (head, thorax, abdomen, carapace...) that it clears in the rest
    pose, over every frame of a clip: (depth in body lengths, segment, bone, frame). Pieces are rigid, so each vertex
    simply follows its bone; the segments' own shape fields measure the depth."""
    d = m.design
    s = d.s
    Vb = util.bl_np(m.rest_V)
    Vh = np.c_[Vb, np.ones(len(Vb))]
    names = d.bone_names
    rest_inv = {n: np.array(sk.rest[n].inverted()) for n in names}

    def to_preset(bl_pts):
        a = util.from_bl_np(bl_pts) / s
        a[:, 1] -= d.lift
        return a
    ok = {}
    for seg, parts in d.seg_parts.items():
        ok[seg] = (shapes.field(parts, to_preset(Vb)) > 0) & (m.rest_B != names.index(seg))
    worst = (0.0, "", "", 0)
    for f, basis in enumerate(frames):
        P = sk.fk(basis)
        T = np.stack([np.array(P[n]) @ rest_inv[n] for n in names])
        posed = np.einsum("nij,nj->ni", T[m.rest_B], Vh)
        for seg, parts in d.seg_parts.items():
            sel = ok[seg]
            Tg = np.linalg.inv(T[names.index(seg)])
            q = (posed[sel] @ Tg.T)[:, :3]
            depth = -shapes.field(parts, to_preset(q))
            i = int(np.argmax(depth))
            if depth[i] > worst[0]:
                worst = (float(depth[i]), seg, names[m.rest_B[np.nonzero(sel)[0][i]]], f)
    return worst


def idle_frames(po, m):
    d = m.design
    s = d.s
    T = d.clips["Idle"]
    n = int(round(T * FPS))
    out = []
    for f in range(n + 1):
        t = f / FPS
        env = smooth_pulse(t, 0.0, T, 0.6)
        br = math.sin(2 * math.pi * t / 2.0)
        rot = {"abdomen": (0.04 * br, 0.04 * env * math.sin(2 * math.pi * t / 4.0), 0.0),
               "abdomen.2": (-0.05 * (0.5 - 0.5 * math.cos(2 * math.pi * t / 2.0)), 0.0, 0.0),
               "head": (0.05 * env * math.sin(2 * math.pi * t / 4.0 + 1.0),
                        0.09 * env * math.sin(2 * math.pi * t / 4.0), 0.0)}
        for side, sg, names in sides(po, "antenna"):
            flick = smooth_pulse(t, 1.1 if side == "L" else 2.5, 1.5 if side == "L" else 2.9, 0.12)
            for i, b in enumerate(names):
                k = (i + 1) / len(names)
                rot[b] = (env * 0.1 * k * math.sin(2 * math.pi * (t / 2.0 - 0.12 * i) + (0 if sg > 0 else 1.7))
                          - 0.35 * flick * (1 if i == 0 else 0.4),
                          sg * env * 0.12 * math.sin(2 * math.pi * t / 4.0 + 0.4 * i), 0.0)
        for side, sg, names in sides(po, "palp"):
            tap = smooth_pulse(t, 0.8 if side == "L" else 1.6, 1.3 if side == "L" else 2.1, 0.2) + \
                smooth_pulse(t, 2.6 if side == "L" else 3.0, 3.1 if side == "L" else 3.5, 0.2)
            rot[names[0]] = (-0.3 * tap, 0.0, 0.0)
            rot[names[-1]] = (0.25 * tap, 0.0, 0.0)
        for side, sg, names in sides(po, "eyestalk"):
            look = smooth_pulse(t, 0.6, 2.0, 0.3) - smooth_pulse(t, 2.2, 3.6, 0.3)
            rot[names[0]] = (-0.12 * smooth_pulse(t, 0.6, 3.6, 0.4), 0.3 * look, 0.0)
        for side, sg, names in sides(po, "arm"):
            rot[names[0]] = (-0.07 * env * (0.5 - 0.5 * math.cos(2 * math.pi * t / 2.0 + (0 if sg > 0 else 1.5))),
                             0.0, 0.0)
        extra = {}
        for side, sg, names in sides(po, "finger"):
            extra[names[0]] = po.skel.rot(names[0], finger_axis(d, sg),
                                          0.35 * smooth_pulse(t, 1.5 if sg > 0 else 2.4, 2.1 if sg > 0 else 3.0, 0.15))
        for chain in ("fang", "mandible"):
            for side, sg, names in sides(po, chain):
                rot[names[0]] = (0.0, 0.0, sg * 0.3 * (smooth_pulse(t, 0.9, 1.25, 0.12) +
                                                      smooth_pulse(t, 2.3, 2.65, 0.12)))
        for w in d.wings:
            flick = smooth_pulse(t, 3.0, 3.4, 0.12)
            extra[w["name"]] = po.wing(w["name"], 0.25 * flick, 0.15 * flick)
        feet = {}
        step = smooth_pulse(t, 1.7, 2.3, 0.25)
        for key in ("L1",):
            feet[key] = dict(d=(0.0, 0.07 * s * step, 0.03 * s * step), curl=0.5 * step)
        basis = po.body(hub=(0, 0.004 * s * br, 0), rot=rot, extra=extra)
        out.append(po.solve(basis, feet)[0])
    return out


def walk_frames(po, m):
    d = m.design
    s = d.s
    W = d.S["walk"]
    n = W["frames"]
    T = n / FPS
    phases = {}
    for leg in d.legs:
        phases[leg["key"]] = ((leg["pair"] - 1) * W["lag"] + (0.5 if leg["side"] == "R" else 0.0)) % 1.0
    gait = anim.Gait(T, W["stride"] * s / T, W["duty"], phases, W["lift"] * s)
    m.speeds["Walk"] = gait.speed
    m.walk_dir = tuple(W["dir"])
    dvec = np.array(W["dir"], float)
    sideways = abs(dvec[0]) > 0.5
    out = []
    for f in range(n + 1):
        t = f / FPS
        w = 2 * math.pi * t / T
        feet = {}
        for leg in d.legs:
            dz, dy, contact, sw = gait.foot(leg["key"], t)
            off = dvec * dz + np.array([0.0, dy, 0.0])
            feet[leg["key"]] = dict(d=tuple(off), curl=0.0 if contact else W["curl"] * math.sin(math.pi * sw))
        bob = -W["bob"] * s * (1 + math.cos(2 * w)) / 2
        if sideways:
            hub_rot = (0.0, 0.0, W["sway"] * math.sin(w))
        else:
            hub_rot = (0.0, W["sway"] * math.sin(w), 0.0)
        rot = {"abdomen": (0.03 * math.cos(2 * w), -1.2 * W["sway"] * math.sin(w), 0.0),
               "head": (0.03 * math.sin(2 * w), -0.8 * W["sway"] * math.sin(w), 0.0)}
        for side, sg, names in sides(po, "antenna"):
            for i, b in enumerate(names):
                rot[b] = (0.08 * math.sin(2 * w - 0.5 * i + (0 if sg > 0 else 1.0)), 0.0, 0.0)
        for side, sg, names in sides(po, "palp"):
            rot[names[0]] = (0.15 * math.sin(w + (0 if sg > 0 else math.pi)), 0.0, 0.0)
        for side, sg, names in sides(po, "arm"):
            rot[names[0]] = (-0.05 * (0.5 - 0.5 * math.cos(2 * w)), 0.0, 0.0)
        for side, sg, names in sides(po, "eyestalk"):
            rot[names[0]] = (0.04 * math.sin(2 * w + 0.6), 0.0, 0.0)
        basis = po.body(hub=(0, bob, 0), hub_rot=hub_rot, rot=rot)
        out.append(po.solve(basis, feet)[0])
    return out


def fly_frames(po, m):
    d = m.design
    s = d.s
    Fp = d.S["fly"]
    T = d.clips["Fly"]
    n = int(round(T * FPS))
    out = []
    for f in range(n + 1):
        t = f / FPS
        w = 2 * math.pi * t / T
        beat = 2 * math.pi * f / FLAP_FRAMES
        rot = {"abdomen": (0.12 + 0.05 * math.sin(w + 1.0), 0.0, 0.0), "abdomen.2": (-0.08, 0.0, 0.0),
               "head": (-0.06, 0.0, 0.0)}
        for side, sg, names in sides(po, "antenna"):
            for i, b in enumerate(names):
                rot[b] = (-0.25 + 0.05 * math.sin(w + 0.3 * i), 0.0, 0.0)
        for side, sg, names in sides(po, "stinger"):
            rot[names[0]] = (0.0, 0.0, 0.0)
        extra = {}
        for wg in d.wings:
            extra[wg["name"]] = po.wing(wg["name"], Fp["spread"], Fp["bias"] + Fp["flap"] * math.cos(beat))
        feet = {}
        for leg in d.legs:
            sx = 1.0 if leg["side"] == "L" else -1.0
            (tx, ty, tz), pole = Fp["feet"][leg["pair"] - 1]
            ax, ay, az = leg["ankle"]
            sway = 0.012 * math.sin(w + leg["pair"])
            feet[leg["key"]] = dict(d=((sx * tx - ax) * s, (ty - ay) * s, (tz - az + sway) * s), body=True,
                                    curl=0.8 + 0.1 * math.sin(w + leg["pair"]), pole=(pole[0] * sx, pole[1], pole[2]))
        hub = (0.0, (Fp["height"] + 0.025 * math.sin(w)) * s, 0.0)
        basis = po.body(hub=hub, hub_rot=(-0.12 + 0.03 * math.sin(w + 0.5), 0.0, 0.03 * math.sin(w)), rot=rot,
                        extra=extra)
        out.append(po.solve(basis, feet)[0])
    return out


def sting_frames(po, m):
    d = m.design
    s = d.s
    T = d.clips["Sting"]
    n = int(round(T * FPS))
    St = d.S["sting"]
    out = []
    for f in range(n + 1):
        t = f / FPS
        k = smooth_pulse(t, 0.0, T, 0.5)
        jab = smooth_pulse(t, 0.75, 0.95, 0.08) + smooth_pulse(t, 1.1, 1.3, 0.08)
        brace = util.ease(min(1.0, max(0.0, (t - 0.05) / 0.35))) if t < 1.0 else \
            util.ease(min(1.0, max(0.0, (1.95 - t) / 0.35)))
        rot = {"abdomen": (-St["waist"] * k - 0.04 * jab, 0.0, 0.0),
               "abdomen.2": (-St["curl"] * k - St["jab"] * jab, 0.0, 0.0), "head": (0.14 * k, 0.0, 0.0)}
        for side, sg, names in sides(po, "stinger"):
            rot[names[0]] = (-St["stinger"] * k - 0.4 * jab, 0.0, 0.0)
        for side, sg, names in sides(po, "antenna"):
            for i, b in enumerate(names):
                rot[b] = (-0.3 * k if i == 0 else 0.1 * k, sg * 0.15 * k, 0.0)
        extra = {}
        for wg in d.wings:
            buzz = 0.18 * k * math.sin(2 * math.pi * f / FLAP_FRAMES) * smooth_pulse(t, 0.5, 1.5, 0.15)
            extra[wg["name"]] = po.wing(wg["name"], 0.0, 0.25 * k + buzz)
        feet = {}
        for leg in d.legs:
            if leg["pair"] == d.pairs:
                sx = 1.0 if leg["side"] == "L" else -1.0
                feet[leg["key"]] = dict(d=(sx * St["brace"] * s * brace, 0.05 * s * math.sin(math.pi * brace),
                                           -0.01 * s * brace))
        basis = po.body(hub=(0.0, St["rise"] * s * k, 0.0), hub_rot=(St["pitch"] * k, 0.0, 0.0), rot=rot,
                        extra=extra)
        out.append(po.solve(basis, feet)[0])
    return out


def _claw_parts(d, sg):
    """The claw's hand axis (from the arm chain's last segment), the moving finger (a, b) and the fixed finger (the
    arm's first extra piece) (a, b), at rest, the left side's numbers mirrored for the right."""
    arm = next(c for c in d.chain_specs if c["name"] == "arm")
    mv = next(c for c in d.chain_specs if c["name"] == "finger")
    sx = np.array([sg, 1.0, 1.0])
    h = (np.array(arm["joints"][-1]) - np.array(arm["joints"][-2])) * sx
    fx = arm["extras"][0]
    return (h / np.linalg.norm(h), (np.array(mv["joints"][0]) * sx, np.array(mv["joints"][-1]) * sx),
            (np.array(fx["a"]) * sx, np.array(fx["b"]) * sx))


def claw_frame(d, sg):
    """(hand axis, top) in animal space at rest: the top is the side the moving finger sits on, square to the axis."""
    h, (ma, mb), (fa, fb) = _claw_parts(d, sg)
    off = (ma + mb - fa - fb) / 2
    top = off - h * (off @ h)
    return h, top / np.linalg.norm(top)


def finger_axis(d, sg):
    """The moving finger's hinge (animal space, as seen at rest): turning about it by a positive angle opens the
    finger straight toward the hand's top, away from the fixed finger."""
    h, (a, b), fixed = _claw_parts(d, sg)
    n = np.cross(b - a, claw_frame(d, sg)[1])
    return tuple(n / np.linalg.norm(n))


def claw_reach(po, side, sg):
    """Bases (as quaternions) for arm.1, arm.2 and claw that hold the claw in the preset's Pinch pose: the arm reaches
    the wrist target (two-bone IK, the elbow bending toward the pole), then the hand turns so its axis runs along
    `hand` and its top (claw_frame) faces `up`, so the moving finger opens upward. Animal space, the left side's
    numbers mirrored for the right."""
    d = po.d
    sk = po.skel
    s = d.s
    Pz = d.S["pinch"]
    n1, n2, n3 = d.chains["arm"][side]

    def W(p):
        return Vector(bl((p[0] * sg * s, (p[1] + d.lift) * s, p[2] * s)))

    def D(v):
        return Vector(bl((v[0] * sg, v[1], v[2]))).normalized()
    P = sk.fk({})
    A = sk.rest_head(n1)
    Bk, Cr, err = anim.two_bone(A, W(Pz["wrist"]), sk.length[n1], sk.length[n2], D(Pz["pole"]))
    q1 = sk.aim(P, n1, Bk - A)
    q2 = sk.aim(P, n2, Cr - sk.frame(P, n2).translation)

    def frame(h, u):
        u = (u - h * h.dot(u)).normalized()
        return Matrix((h, u, h.cross(u))).transposed()
    h0, top = (Vector(bl(v)) for v in claw_frame(d, sg))
    turn = frame(D(Pz["hand"]), D(Pz["up"])) @ frame(h0, top).transposed()
    R = sk.frame(P, n3).to_3x3()
    q3 = (R.inverted() @ turn @ sk.rest[n3].to_3x3()).to_4x4()
    out = []
    for q in (q1, q2, q3):
        q = q.to_3x3().to_quaternion()
        out.append(-q if q.w < 0 else q)
    return out


def pinch_frames(po, m):
    d = m.design
    s = d.s
    T = d.clips["Pinch"]
    n = int(round(T * FPS))
    reach = {side: claw_reach(po, side, sg) for side, sg, names in sides(po, "arm")}
    out = []
    for f in range(n + 1):
        t = f / FPS
        k = smooth_pulse(t, 0.0, T, 0.45)
        rot = {}
        extra = {}
        for side, sg, names in sides(po, "arm"):
            for name, q in zip(names, reach[side]):
                extra[name] = Quaternion().slerp(q, k).to_matrix().to_4x4()
            lag = 0.0 if sg > 0 else 0.12
            opn = smooth_pulse(t, 0.45 + lag, 0.8 + lag, 0.12) + smooth_pulse(t, 1.0 + lag, 1.32 + lag, 0.1)
            fingers = d.chains.get("finger", {}).get(side)
            if fingers:
                extra[fingers[0]] = po.skel.rot(fingers[0], finger_axis(d, sg), d.S["pinch"]["open"] * opn)
        for side, sg, names in sides(po, "eyestalk"):
            rot[names[0]] = (-0.25 * k, sg * 0.1 * k, 0.0)
        for side, sg, names in sides(po, "antenna"):
            rot[names[0]] = (-0.2 * k, 0.0, 0.0)
        basis = po.body(hub=(0.0, 0.06 * s * k, -0.02 * s * k), hub_rot=(-0.1 * k, 0.0, 0.0), rot=rot, extra=extra)
        out.append(po.solve(basis, {})[0])
    return out


def bite_frames(po, m):
    d = m.design
    s = d.s
    T = d.clips["Bite"]
    n = int(round(T * FPS))
    out = []
    for f in range(n + 1):
        t = f / FPS
        k = smooth_pulse(t, 0.0, T, 0.5)
        opn = smooth_pulse(t, 0.55, 0.95, 0.2)
        snap = smooth_pulse(t, 0.95, 1.4, 0.1)
        rot = {"abdomen": (0.2 * k, 0.0, 0.0)}
        for chain in ("fang", "mandible"):
            for side, sg, names in sides(po, chain):
                rot[names[0]] = (-0.6 * opn + 0.15 * snap, 0.0, sg * 0.25 * opn)
        for side, sg, names in sides(po, "palp"):
            rot[names[0]] = (-0.5 * k, sg * 0.2 * k, 0.0)
            rot[names[-1]] = (0.3 * k, 0.0, 0.0)
        feet = {}
        for leg in d.legs:
            if leg["pair"] == 1:
                feet[leg["key"]] = dict(d=(0.0, 0.42 * s * k, 0.12 * s * k), body=True, curl=0.6 * k)
            elif leg["pair"] == 2:
                feet[leg["key"]] = dict(d=(0.0, 0.12 * s * k, 0.06 * s * k), body=True, curl=0.3 * k)
        basis = po.body(hub=(0.0, 0.08 * s * k, -0.04 * s * k), hub_rot=(-0.2 * k, 0.0, 0.0), rot=rot)
        out.append(po.solve(basis, feet)[0])
    return out


CLIP_FUNCS = {"Idle": idle_frames, "Walk": walk_frames, "Fly": fly_frames, "Sting": sting_frames,
              "Pinch": pinch_frames, "Bite": bite_frames}


# ---------------------------------------------------------------- checks

def _bone_points(g):
    """Rest-pose world positions of the body's vertices and the bone each one rides on."""
    body = next(x for x in g.skinned_meshes() if x[1].endswith(".body"))
    world = g.world()
    Mw = world[body[0]]
    Pw = body[2] @ Mw[:3, :3].T + Mw[:3, 3]
    names = [g.nodes[k]["name"] for k in g.json["skins"][0]["joints"]]
    dom = np.array(names)[body[3][np.arange(len(body[3])), body[4].argmax(1)]]
    pos = {g.nodes[i]["name"]: world[i][:3, 3] for i in range(len(g.nodes)) if "name" in g.nodes[i]}
    return Pw, dom, pos


def measure_body(g, d):
    """{plan size key: measured metres}: body length along z (without legs, antennae, mandibles or stinger), and the
    span: wingspan with the forewings held straight out, or the widest leg span seen from above."""
    Pw, dom, pos = _bone_points(g)
    out = {}
    sel = np.isin(dom, list(d.S["length_bones"]))
    out["length_m"] = float(Pw[sel, 2].max() - Pw[sel, 2].min())
    if d.S.get("span") == "wings" and "forewing.L" in pos:
        reach = max(float(np.linalg.norm(Pw[dom == f"forewing.{sd}"] - pos[f"forewing.{sd}"], axis=1).max())
                    for sd in "LR")
        out["span_m"] = abs(pos["forewing.L"][0] - pos["forewing.R"][0]) + 2 * reach
    elif d.S.get("span") == "legs":
        legs = Pw[np.char.startswith(dom.astype(str), "leg.")][:, [0, 2]]
        # widest pair of points: check against the extreme points along many directions
        best = 0.0
        for a in np.linspace(0, math.pi, 90, endpoint=False):
            u = np.array([math.cos(a), math.sin(a)])
            pr = legs @ u
            best = max(best, float(pr.max() - pr.min()))
        out["span_m"] = best
    out["mid_z"] = float((Pw[sel, 2].max() + Pw[sel, 2].min()) / 2)
    return out


def check_spec(plan, m):
    d = m.design
    sz = plan["size"]

    def measure(g, world, allp):
        got = measure_body(g, d)
        return {k: (got[k], sz.get(k)) for k in ("length_m", "span_m") if k in got}

    feet = []
    if abs(m.walk_dir[0]) < 0.5:
        for leg in d.legs:
            feet.append((leg["bones"][-1], "Walk", m.speeds["Walk"]))
    return dict(clips=d.clips, gaits=GAITS & set(d.clips), measure=measure, feet=feet, facing=d.S["facing"])


def extra_checks(path, plan, m, report):
    """Checks on the skinned mesh in every frame (common.posecheck): nothing below the floor, and every planted foot
    on it during Walk. Then, for animals that walk sideways (glbcheck's own check assumes walking along +Z): while a
    foot is planted it moves opposite the walking direction at exactly the ground speed."""
    g = glbcheck.GLB(path)
    mn, mx = (np.array(v) for v in report.facts["bounds"])
    limit = min(FLOOR_LIMIT, 0.01 * float((mx - mn).max()))
    posecheck.floor(report, g, list(m.design.clips), limit, feet=[(leg["bones"][-1], "Walk") for leg in m.design.legs])
    for name, (depth, seg, bone, f) in m.clashes.items():
        report.check(f"{name}: nothing passes through the body", depth <= CLASH_DEPTH,
                     f"deepest {depth:.3f} body lengths into a segment it clears at rest"
                     + (f" ({bone} into {seg}, frame {f})" if depth > 0 else "") + f"; limit {CLASH_DEPTH}")
    print("\n".join(f"  {'PASS' if ok else 'FAIL'}  {name}: {detail}" for name, ok, detail in report.rows
                    if "floor" in name or "through the body" in name), flush=True)
    if abs(m.walk_dir[0]) < 0.5:
        return
    clips = g.clips()
    c = clips.get("Walk")
    mn, mx = (np.array(v) for v in report.facts["bounds"])
    size = mx - mn
    speed = m.speeds["Walk"]
    u = np.array(m.walk_dir, float)
    u /= np.linalg.norm(u)
    word = "to its left" if u[0] > 0 else "to its right"
    n = int(round(c["duration"] * FPS))
    poses = [g.world(g.pose_at(c, f / FPS)) for f in range(n + 1)]
    for leg in m.design.legs:
        bone = leg["bones"][-1]
        k = g.node_index(bone)
        pos = np.array([P[k][:3, 3] for P in poses])
        ground = pos[:, 1].min()
        planted = pos[:, 1] < ground + 0.002 * size.max()
        v = np.array([(pos[f + 1] - pos[f]) * FPS for f in range(n) if planted[f] and planted[f + 1]])
        if not len(v):
            report.check(f"Walk {bone} planted (sideways)", False, "never on the ground")
            continue
        along = v @ u
        err = float(np.abs(along + speed).max())
        drift = float(np.linalg.norm(v - along[:, None] * u, axis=1).max())
        report.check(f"Walk {bone} planted at {speed:.3f} m/s, walking {word}",
                     err <= 0.05 * speed and drift <= 0.05 * speed,
                     f"stance frames {planted.sum()}/{n + 1}, speed error {err:.4f} m/s, drift {drift:.4f} m/s")
    print("\n".join(f"  {'PASS' if ok else 'FAIL'}  {name}: {detail}" for name, ok, detail in report.rows
                    if "sideways" in name or "walking to" in name), flush=True)


# ---------------------------------------------------------------- pictures

def posed_vertices(obj):
    """World-space (Blender) vertex positions of a mesh as currently posed."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    ev.to_mesh_clear()
    co = co.reshape(-1, 3)
    Mw = np.array(obj.matrix_world)
    return co @ Mw[:3, :3].T + Mw[:3, 3]


def view_axes(Vb, degrees, elevation):
    """Screen-right and screen-up coordinates (m) of Blender points once the turntable turns them by `degrees`, for an
    orthographic camera looking along +Y tilted down by `elevation` degrees."""
    a, e = math.radians(degrees), math.radians(elevation)
    x = Vb[:, 0] * math.cos(a) - Vb[:, 1] * math.sin(a)
    y = Vb[:, 0] * math.sin(a) + Vb[:, 1] * math.cos(a)
    return x, y * math.sin(e) + Vb[:, 2] * math.cos(e)


def wings_pose(m):
    """The rest pose with the wings swung straight out and level (the model sheet's wings-spread view)."""
    render.set_clip(m.armature, None, 0)
    po = Poser(m)
    for wg in m.design.wings:
        pb = m.armature.pose.bones[wg["name"]]
        pb.rotation_quaternion = po.wing(wg["name"], m.design.S["fly"]["spread"], 0.0).to_quaternion()
    bpy.context.view_layer.update()


def turned_centre(Vb, degrees):
    a = math.radians(degrees)
    x = Vb[:, 0] * math.cos(a) - Vb[:, 1] * math.sin(a)
    y = Vb[:, 0] * math.sin(a) + Vb[:, 1] * math.cos(a)
    return (x.min() + x.max()) / 2, (y.min() + y.max()) / 2


def render_all(plan, m, report, args):
    t0 = time.time()
    d = m.design
    S = d.S
    s = d.s
    sid = plan["id"]
    out = util.ensure_dir(os.path.join(util.RENDERS, sid))
    only = set(args.only.split(",")) if args.only else {"review", "gallery"}
    V = m.rest_V
    Vb = util.bl_np(V)
    H = float(V[:, 1].max())
    R = float(np.linalg.norm(V - V.mean(0), axis=1).max())
    q = 0.4 if args.quick else 1.0
    studio = render.Studio(m.armature, m.meshes, R, H, samples=int(48 * q))
    if m.outline is not None:
        m.outline.hide_render = True
    clips = d.clips

    if "review" in only:
        sheet = render.load(os.path.join(util.REFERENCE, sid, "model-sheet.jpg"))
        sh, sw = sheet.shape[:2]
        views = S["views"]
        boxes = S["boxes"]
        # poses and projections for each view
        projs = []
        for (name, kind, ang), b in zip(views, boxes):
            if kind == "wings":
                wings_pose(m)
                Vv = posed_vertices(m.body)
                render.set_clip(m.armature, None, 0)
            else:
                Vv = Vb
            elev = 89.9 if kind in ("top", "wings") else 5.0
            pr, pu = view_axes(Vv, ang, elev)
            projs.append((pr, pu, elev))
        # one scale for every view, from the heights of the side-on figures; then each view is centred on its
        # figure and pushed sideways only as far as it takes not to overlap its neighbours (real legs and wings
        # can be longer than the sheet's), shrinking everything only if the row would not fit at all
        ratios = [(b[3] - b[1]) / (pu.max() - pu.min()) for (n_, kind, a_), b, (pr, pu, e) in
                  zip(views, boxes, projs) if kind == "side"]
        ppm = float(np.median(ratios))
        gap = 16
        ext = [pr.max() - pr.min() for pr, pu, e in projs]
        ppm = min(ppm, (sw - gap * (len(views) + 1)) / sum(ext),
                  min((sh - 60) / (pu.max() - pu.min()) for pr, pu, e in projs))
        widths = [x * ppm for x in ext]
        left = [(b[0] + b[2]) / 2 - w / 2 for b, w in zip(boxes, widths)]
        for i in range(1, len(left)):
            left[i] = max(left[i], left[i - 1] + widths[i - 1] + gap)
        left[-1] = min(left[-1], sw - gap - widths[-1])
        for i in range(len(left) - 2, -1, -1):
            left[i] = min(left[i], left[i + 1] - gap - widths[i])
        left[0] = max(left[0], gap)
        canvas = render.blank(sw, sh, (1, 1, 1))
        for ((name, kind, ang), b, (pr, pu, elev), x_left) in zip(views, boxes, projs, left):
            ox = x_left - pr.min() * ppm
            if kind == "side":
                oy = min(b[3], sh - 12) + pu.min() * ppm
            else:
                oy = min(max((b[1] + b[3]) / 2, 30 + (pu.max() - pu.min()) / 2 * ppm),
                         sh - 30 - (pu.max() - pu.min()) / 2 * ppm) + (pu.min() + pu.max()) / 2 * ppm
            if kind == "wings":
                wings_pose(m)
            studio.floor.hide_render = kind != "side"
            studio.turn(ang)
            studio.ortho((sw, sh), ppm, elev, (ox, oy))
            x0, x1 = int(ox + pr.min() * ppm) - 40, int(ox + pr.max() * ppm) + 40
            y0, y1 = int(oy - pu.max() * ppm) - 40, int(oy - pu.min() * ppm) + 40
            x0, y0, x1, y1 = max(0, x0), max(0, y0), min(sw, x1), min(sh, y1)
            img = studio.shoot((x0, y0, x1, y1))
            render.over(canvas, img, x0, y0)
            if kind == "wings":
                render.set_clip(m.armature, None, 0)
        studio.floor.hide_render = False
        studio.turn(0)
        rows = [("MODEL SHEET (REFERENCE)", sheet), ("BUILD, SAME VIEWS, ONE SCALE", canvas)]
        # clip frames
        picks = {"Idle": 1.3, "Walk": 0.1, "Fly": 2 / FPS, "Sting": 1.0, "Pinch": 0.6, "Bite": 0.9}
        tw = sw // len(clips)
        tiles = []
        for name in clips:
            render.set_clip(m.armature, m.actions[name], int(round(picks[name] * FPS)))
            ang = -90 if name == "Walk" and abs(m.walk_dir[0]) < 0.5 else (0 if name == "Walk" else -38)
            studio.turn(ang)
            cx, cy = turned_centre(Vb, ang)
            hz = H * (0.42 if name != "Fly" else 0.75)
            studio.persp((tw, tw), 0, 14 if name == "Fly" else 8, lens=60, fill=0.9 if name != "Fly" else 0.8,
                         target=Vector((cx, cy, hz)))
            tiles.append((name, render.flatten(studio.shoot())))
        render.set_clip(m.armature, None, 0)
        studio.turn(0)
        clip_row = render.blank(sw, tw + 34)
        for i, (name, img) in enumerate(tiles):
            render.over(clip_row, img, i * tw, 34)
            render.text(clip_row, f"{name} {clips[name]:.2f} S", i * tw + 10, 4, 2)
            if name in m.speeds:
                render.text(clip_row, f"{m.speeds[name] * 100:.2f} CM/S", i * tw + 10, 20, 2)
        sil = silhouettes(plan, m, report, studio, sw)
        title_h = 56
        heights = [title_h] + [r[1].shape[0] + 30 for r in rows] + [clip_row.shape[0] + 30, sil.shape[0] + 10]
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
        render.text(sheet_img, "ONE FRAME FROM EACH CLIP", 16, y + 8, 2)
        render.over(sheet_img, clip_row, 0, y + 30)
        y += clip_row.shape[0] + 30
        render.over(sheet_img, sil, 0, y)
        render.save(sheet_img, os.path.join(out, "review.jpg"), 88)
        render.save(canvas, os.path.join(out, "plain.jpg"), 90)
        log(f"review sheet {os.path.join(out, 'review.jpg')}")

    if "frames" in only:
        # contact strips for checking the motion: 8 frames of every clip, from the side and three-quarter
        studio.scene.cycles.samples = 8
        tw = 240
        strip = render.blank(tw * 8, (tw + 20) * len(clips) * 2)
        y = 0
        for name in clips:
            n = int(round(clips[name] * FPS))
            for ang in (-90, -38):
                studio.turn(ang)
                studio.persp((tw, tw), 0, 10, lens=60, fill=0.72, target_z=H * (0.5 if name != "Fly" else 0.8))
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
        cx, cy = turned_centre(Vb, -38)
        studio.persp((1200, 1500), 0, 16, lens=80, fill=0.95, target=Vector((cx, cy, H * 0.4)))
        img = render.flatten(studio.shoot())
        studio.turn(0)
        path = os.path.join(util.ROOT, plan["folder"], "screenshots", sid + ".jpg")
        render.save(img, path, 92)
        log(f"gallery picture {path}")
    log(f"pictures in {time.time() - t0:.1f} s")


def silhouettes(plan, m, report, studio, sw):
    """Side and top silhouettes (filled) over outlines of the real animal from its measurements (blue)."""
    d = m.design
    S = d.S
    sz = plan["size"]
    L = sz["length_m"]
    V = m.rest_V
    Vb = util.bl_np(V)
    got = measure_body(glbcheck.GLB(util.out_path(plan)), d)
    mid = got["mid_z"]
    span = sz.get("span_m") or 0.0
    panel_h = 440
    pw = sw // 2
    row = render.blank(sw, panel_h + 60)
    fill = np.array([0.93, 0.62, 0.48])
    ink = (0.1, 0.25, 0.6)
    for i, kind in enumerate(("side", "top")):
        if kind == "side":
            ang, elev = -90, 0.0
            Vv = Vb
        else:
            ang, elev = 180, 89.9
            if d.wings:
                wings_pose(m)
                Vv = posed_vertices(m.body)
            else:
                Vv = Vb
        pr, pu = view_axes(Vv, ang, elev)
        ext_r = max(pr.max() - pr.min(), (span if kind == "top" else 0) * 1.05, 1e-9)
        ext_u = max(pu.max() - pu.min(), (span if kind == "top" and S.get("span") == "legs" else 0) * 1.05, 1e-9)
        ppm = min((pw - 60) / ext_r, (panel_h - 70) / ext_u)
        ox = pw / 2 - (pr.min() + pr.max()) / 2 * ppm
        oy = (panel_h - 20) + pu.min() * ppm if kind == "side" else 40 + (panel_h - 40) / 2 + \
            (pu.min() + pu.max()) / 2 * ppm
        studio.turn(ang)
        studio.ortho((pw, panel_h), ppm, elev, (ox, oy))
        studio.floor.hide_render = True
        img = studio.shoot()
        studio.floor.hide_render = False
        studio.turn(0)
        if kind == "top" and d.wings:
            render.set_clip(m.armature, None, 0)
        pane = render.blank(pw, panel_h)
        a = img[..., 3:4]
        pane[..., :3] = pane[..., :3] * (1 - a) + (fill * 0.55 + img[..., :3] * 0.45) * a
        if kind == "side":
            # facing left: animal +z is screen-left
            for line in S.get("real_side", []):
                render.line(pane, [(ox - (mid + z * L) * ppm, oy - y * L * ppm) for z, y in line], ink, 3)
            render.line(pane, [(10, oy), (pw - 10, oy)], (0.6, 0.6, 0.6), 1)
        else:
            # from above with the head up: animal +x is screen-left, +z is screen-up
            for line in S.get("real_top", []):
                render.line(pane, [(ox - x * L * ppm, oy - (mid + z * L) * ppm) for x, z in line], ink, 3)
            if span and S.get("span") == "legs":
                cz = mid
                ring = [(ox - span / 2 * math.cos(a_) * ppm, oy - (cz + span / 2 * math.sin(a_)) * ppm)
                        for a_ in np.linspace(0, 2 * math.pi, 120)]
                render.line(pane, ring, ink, 2)
            elif span and S.get("span") == "wings":
                zr = float(np.mean([b["head"][2] for b in d.bones if b["name"].startswith("forewing")])) * d.s
                yy = oy - zr * ppm
                render.line(pane, [(ox - span / 2 * ppm, yy), (ox + span / 2 * ppm, yy)], ink, 2)
                for xe in (-1, 1):
                    render.line(pane, [(ox + xe * span / 2 * ppm, yy - 12), (ox + xe * span / 2 * ppm, yy + 12)], ink,
                                2)
        render.over(row, pane, i * pw, 60)
    render.text(row, "SIDE AND TOP SILHOUETTES (FILLED) OVER A REAL " + plan["name"].upper() +
                " OUTLINE FROM ITS MEASUREMENTS (BLUE)", 16, 8, 2)
    facts = [f"LENGTH {sz['length_m'] * 1000:.1f} MM"] + ([f"SPAN {span * 1000:.1f} MM"] if span else [])
    built = [f"LENGTH {got['length_m'] * 1000:.1f} MM"] + ([f"SPAN {got['span_m'] * 1000:.1f} MM"]
                                                         if "span_m" in got else [])
    render.text(row, "PLAN: " + ", ".join(facts) + ".  BUILD: " + ", ".join(built) +
                ("   (TOP: WINGSPAN WITH THE WINGS HELD STRAIGHT OUT)" if S.get("span") == "wings" else
                 "   (TOP: LEG SPAN CIRCLE)" if S.get("span") == "legs" else ""), 16, 30, 2)
    return row

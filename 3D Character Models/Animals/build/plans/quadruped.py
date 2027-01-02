"""Quadruped: dogs, cats, bears, hoofed animals, elephants, rodents, rabbits. Pilot: the red fox.

The body is one moulded surface: smooth unions of a torso, chest, haunches, neck, a big chibi head with cheeks, muzzle,
nose and ears, four legs with paws and a tail. A species preset (SHAPES) holds the shape numbers read off its model
sheet, in metres for the preset's own head-body length; the plan's real sizes then scale it, so the sizes in the plan
always win.

Bones: root, hips, spine.1, spine.2, chest, neck.1, neck.2, head, jaw, ear.L/R, tail.1-6, and per leg
upperarm, forearm, frontfoot, fronttoe (front) and thigh, shin, hindfoot, hindtoe (hind), .L and .R.
Clips: Idle, Walk, Run, Eat, Look, Sit (Hop for rabbits, later).
"""
import functools
import math
import os
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

from common import anim, materials, patterns, render, rig, shapes, util
from common import outline as outline_kit
from common.patterns import zigzag
from common.refine import refine as refine_edge
from common.rig import Chain
from common.shapes import ellipsoid, round_cone, tube
from common.util import FPS, bl, log

OUTLINE_DEFAULT = False          # decided at Gate 1 (2026-12-31): no toon outline on any model
CLIPS = {"Idle": 4.0, "Walk": 0.8, "Run": 0.4, "Eat": 3.2, "Look": 3.0, "Sit": 4.0}
GAITS = {"Walk", "Run"}
LOOPS = {"Idle", "Walk", "Run"}
# the model sheet's views, left to right: name, turntable angle (degrees; the animal faces the camera at 0)
VIEWS = [("front", 0.0), ("side", -90.0), ("back", 180.0), ("three-quarter", -38.0)]
TAIL_BONES = 6
LEGS = {
    "LF": (("upperarm.L", "forearm.L", "frontfoot.L", "fronttoe.L"), "chest"),
    "RF": (("upperarm.R", "forearm.R", "frontfoot.R", "fronttoe.R"), "chest"),
    "LH": (("thigh.L", "shin.L", "hindfoot.L", "hindtoe.L"), "hips"),
    "RH": (("thigh.R", "shin.R", "hindfoot.R", "hindtoe.R"), "hips"),
}

# ---------------------------------------------------------------- species shape presets
# Metres, read off the model sheet for an animal of head-body length `length`; x is the animal's left side.

SHAPES = {
    "red-fox": dict(
        length=0.68,
        grid=0.004, body_tris=8000, outline_tris=3000, outline_t=0.005, sigma=0.012,
        spine=[(0, 0.32, -0.17), (0, 0.33, -0.07), (0, 0.335, 0.03), (0, 0.34, 0.11), (0, 0.36, 0.20)],
        neck=[(0, 0.37, 0.155), (0, 0.43, 0.165), (0, 0.49, 0.17)],
        head=((0, 0.49, 0.17), (0, 0.50, 0.35)),
        jaw=((0, 0.47, 0.28), (0, 0.465, 0.42)),
        ear=((0.14, 0.69, 0.18), (0.212, 0.852, 0.18)),
        front=[(0.075, 0.33, 0.17), (0.082, 0.20, 0.125), (0.086, 0.065, 0.175), (0.086, 0.028, 0.19),
               (0.086, 0.02, 0.235)],
        hind=[(0.08, 0.315, -0.15), (0.088, 0.19, -0.095), (0.09, 0.10, -0.205), (0.09, 0.028, -0.172),
              (0.09, 0.02, -0.122)],
        tail=[(0, 0.3435, -0.2127), (0, 0.2934, -0.2668), (0, 0.2433, -0.3270), (0, 0.1971, -0.3972),
              (0, 0.1733, -0.4674), (0, 0.1892, -0.5176), (0, 0.2433, -0.5479)],
        tail_r=[0.044, 0.07, 0.084, 0.084, 0.068, 0.044, 0.008],
        eye=dict(at=(0.105, 0.565, 0.40), r=0.039, sink=0.3, highlight=(-0.35, 0.5, 0.8), cap=0.22),
        socks=(0.115, 0.105),          # top of the black socks, front and hind (m)
        ear_tip=(0.68, 0.62),          # fraction up the ear where the dark tip starts, front and back face
        tail_tip=0.72,                 # fraction along the tail where the white tip starts
        ground=True,
    ),
}


# Shape numbers a preset may leave out: the red fox's. Centres (c) and radii (r) in the preset's metres.
DEFAULTS = dict(
    leg_stretch=1.0,                                   # stretch of the legs between LEG_BAND heights (body rides up)
    torso=((0, 0.30, 0.02), (0.105, 0.12, 0.235)),     # (c, r)
    chest=((0, 0.315, 0.15), (0.115, 0.13, 0.115)),
    haunch=((0.07, 0.30, -0.135), (0.085, 0.115, 0.10)),
    neck_r=(0.09, 0.10, 0.09),
    skull=((0, 0.595, 0.19), (0.205, 0.172, 0.16)),
    cheek=((0.10, 0.50, 0.255), (0.115, 0.085, 0.10)),
    ruff=1.0,                                          # size of the cheek tufts (0: none)
    muzzle=(1.0, 1.0),                                 # muzzle length (from z = 0.30) and thickness factors
    muzzle_tip=1.0, muzzle_k=0.04,                     # muzzle tip thickness factor; how softly it joins the head
    nose_r=1.0,
    ear_r=(0.088, 0.012), ear_squash=0.52,             # ear radius at the base and tip, flatness
    ear_turn=0.0,                                      # ear openings turned outward (rad)
    leg_r=1.0, paw=1.0,                                # leg thickness, paw width and length factors
    toes=0,                                            # grooves across the front of each paw (3: four toes)
    sit_tilt=-0.62,                                    # body tilt when sitting (rad); None: fitted to the build
    sit_flex=-1.0,                                     # how far the hind feet fold down flat when sitting
    sit_step=0.11,                                     # how far forward the hind paws step to sit (None: auto)
    sit_tail=1.15,                                     # how far the tail root swings down when sitting (rad)
    zones=None,                                        # colour zones (make_zones); None: the red fox's own
    fine_zones=(),                                     # zones thin enough to need finer triangles along them
    untangle=False,                                    # relax triangles the decimation left folded over in creases
    ground=False,                                      # lift the rest stance onto the floor; sitting hocks lie on it
    body_stretch=1.0,                                  # trunk length between the legs (Z_BAND) factor
    ear_drop=False,                                    # ears hang down beside the cheeks, flat against them, no hollow
    sit_ease_hock=True,                                # the fitted sit tilt also eases to keep the hocks up
    eat_mesh=False,                                    # the Eat bow stops before the body or head nears the floor
    eat_bow=1.0,                                       # how far the body tips forward in Eat (the neck bends the rest)
    run_stride=1.0,                                    # Run speed (and stride) factor
    ear_tuft=None,                                     # (length, radius): a tuft of fur standing up from each ear tip
    muzzle_pads=0.0,                                   # size of the whisker pads either side of the muzzle (0: none)
    sharp_zones={},                                    # zone: shortest edge (m), or (that, tol), to split along its
                                                       # edge so spots, rings and stripes come out clean
    nose_pad=None,      # {r: (half-width, half-height, depth), zone or hex, y, taper}: a rounded nose pad laid on the
                        # front of the muzzle at the height y, in a zone's colour or its own
    iris=None,          # (hex, iris, pupil): a coloured iris round a black pupil, their radii in radians of the eye
    jaw_ruff=0.0,       # size of a cat's ruff: a soft roll down each side of the jaw to the throat (0: none)
    mane=None,          # (centre, radii): a lion's mane, one full rounded shape round the head, neck and chest
    mane_ring=None,     # (centre, (rx, ry), radius): a thick ring of mane round the face, melted into it
    mane_bib=None,      # (top, bottom, r0, r1): the mane tapering into a bib down the chest
    ear_round=False,    # short round-topped ears (the big cats') instead of pointed ones
    tail_tuft=None,     # (radius, length): a tuft of fur at the end of the tail
    inlay_faces=False,  # stricter inlays: a sample counts as under the body only if the mesh face above it faces out
                        # too (else the shape's normal alone decides, which creases fool), and a point cast past an
                        # outline onto the body behind is put on the nearest surface instead
)
LEG_BAND = (0.07, 0.24)
Z_BAND = (-0.08, 0.11)         # the trunk between the hind and fore legs, which body_stretch lengthens
# the legs' centre lines in the preset (height, z) for the colour zones: front, hind
LEG_AXES = ((np.array([0.0, 0.03, 0.06, 0.16, 0.28]), np.array([0.19, 0.19, 0.175, 0.17, 0.165])),
            (np.array([0.0, 0.03, 0.05, 0.10, 0.13, 0.22]), np.array([-0.163, -0.163, -0.178, -0.2, -0.18, -0.12])))


def preset(plan):
    S = dict(DEFAULTS, **SHAPES[plan["id"]])
    return S, plan["size"]["length_m"] / S["length"]


def warp(p, k, kz=1.0):
    """Stretch preset heights between LEG_BAND by k (longer or shorter legs); everything above moves with it. kz
    stretches the trunk between Z_BAND (between the fore and hind legs) about its middle: the legs, the head and the
    tail move out with it."""
    if k == 1.0 and kz == 1.0:
        return p
    q = np.array(p, float)
    if k != 1.0:
        y0, y1 = LEG_BAND
        y = q[..., 1]
        q[..., 1] = np.where(y < y0, y, np.where(y < y1, y0 + (y - y0) * k, y + (y1 - y0) * (k - 1)))
    if kz != 1.0:
        z0, z1 = Z_BAND
        zc, h = (z0 + z1) / 2, (z1 - z0) / 2
        z = q[..., 2] - zc
        q[..., 2] = zc + np.where(np.abs(z) < h, z * kz, z + np.sign(z) * h * (kz - 1))
    return q


def unwarp_y(y, k):
    if k == 1.0:
        return y
    y0, y1 = LEG_BAND
    return np.where(y < y0, y, np.where(y < y0 + (y1 - y0) * k, y0 + (y - y0) / k, y - (y1 - y0) * (k - 1)))


def unwarp_z(z, kz):
    if kz == 1.0:
        return z
    z0, z1 = Z_BAND
    zc, h = (z0 + z1) / 2, (z1 - z0) / 2
    z = z - zc
    return zc + np.where(np.abs(z) < h * kz, z / kz, z - np.sign(z) * h * (kz - 1))


def bent_tail(scale, droop, length=1.0):
    """The red fox's tail curve scaled about its base and turned down by `droop` radians; `length` stretches it
    further along its own length. Returns the tail points."""
    pts = np.array(SHAPES["red-fox"]["tail"], float)
    r = (pts - pts[0]) * scale
    r[:, 2] *= length
    c, sn = math.cos(droop), math.sin(droop)
    out = pts[0] + np.stack([r[:, 0], r[:, 1] * c + r[:, 2] * sn, -r[:, 1] * sn + r[:, 2] * c], axis=1)
    return [tuple(round(float(v), 4) for v in p) for p in out]


FOX = SHAPES["red-fox"]
# close relatives start from the red fox and change only what differs
SHAPES["arctic-fox"] = dict(
    FOX, length=0.645, leg_stretch=0.47,
    torso=((0, 0.295, 0.02), (0.115, 0.108, 0.225)), chest=((0, 0.30, 0.15), (0.12, 0.125, 0.11)),
    haunch=((0.072, 0.30, -0.13), (0.09, 0.11, 0.10)), neck_r=(0.10, 0.105, 0.095), ruff=0.9,
    muzzle=(0.7, 1.0), nose_r=0.85, ear=((0.13, 0.69, 0.17), (0.16, 0.775, 0.17)), ear_r=(0.075, 0.045),
    eye=dict(FOX["eye"], r=0.034, sink=0.5), untangle=True,
    ear_squash=0.6, leg_r=1.1, paw=1.15, toes=3, sit_tilt=None, sit_flex=-0.8, ground=True,
    tail=bent_tail(0.77, -0.12), tail_r=[0.05, 0.08, 0.097, 0.097, 0.08, 0.052, 0.01],
    zones=[("black", ("nose",))],
)
SHAPES["fennec-fox"] = dict(
    FOX, length=0.674, leg_stretch=0.67, body_tris=6900, untangle=True, fine_zones=("rust",),
    torso=((0, 0.30, 0.02), (0.095, 0.10, 0.225)), chest=((0, 0.31, 0.15), (0.10, 0.115, 0.11)),
    haunch=((0.068, 0.30, -0.135), (0.078, 0.105, 0.095)), neck_r=(0.08, 0.095, 0.085), ruff=0.8,
    muzzle=(0.9, 0.9), nose_r=0.8, ear=((0.11, 0.66, 0.17), (0.29, 0.99, 0.15)), ear_r=(0.13, 0.05),
    ear_turn=0.5,
    leg_r=0.8, toes=3, sit_tilt=None, sit_flex=-0.9, ground=True,
    eye=dict(FOX["eye"], r=0.041, sink=0.5),
    tail=bent_tail(1.08, 0.04), tail_r=[0.04, 0.062, 0.075, 0.075, 0.062, 0.04, 0.008],
    zones=[("cream", ("or", ("bib", dict(top=0.53, curve=2.0)), ("ear_front", 0.06, 0.35), ("ear_inside", 0.003),
                      ("y<", 0.2))),
           ("rust", ("streak", [(0.093, 0.548, 0.40), (0.08, 0.52, 0.425), (0.068, 0.494, 0.44)], 0.0095, 0.002)),
           ("black", ("or", ("nose",), ("tail_tip", 0.8, 3, 0.04)))],
)
SHAPES["coyote"] = dict(
    FOX, length=0.746, leg_stretch=1.42, body_tris=7400, untangle=True,
    torso=((0, 0.30, 0.02), (0.098, 0.11, 0.235)), chest=((0, 0.315, 0.15), (0.108, 0.125, 0.115)),
    haunch=((0.07, 0.30, -0.135), (0.08, 0.11, 0.10)), neck_r=(0.085, 0.10, 0.09),
    muzzle=(1.35, 1.0), muzzle_tip=1.1, muzzle_k=0.07, ruff=0.6,
    skull=((0, 0.595, 0.19), (0.20, 0.178, 0.172)), cheek=((0.10, 0.50, 0.255), (0.105, 0.08, 0.095)),
    ear=((0.14, 0.69, 0.18), (0.215, 0.87, 0.18)), ear_r=(0.09, 0.012),
    leg_r=0.9, toes=3, sit_tilt=None, sit_step=None, sit_tail=1.75, ground=True,
    eye=dict(FOX["eye"], r=0.037, sink=0.5),
    tail=bent_tail(0.61, 0.45), tail_r=[0.04, 0.06, 0.07, 0.07, 0.058, 0.038, 0.008],
    zones=[("cinnamon", ("or", ("and", ("or", ("part", "muzzle", 0.02),
                                       ("blob", (0.095, 0.56, 0.41), (0.05, 0.045, 0.065))), ("y<", 0.6)),
                        ("and", ("ear", 0.1), ("not", ("or", ("ear_front", 0.1, 0.45), ("ear_inside", 0.004)))),
                        ("and", ("y<", 0.2), ("z>", -0.26)))),
           ("cream", ("or", ("bib",), ("and", ("y<", 0.205), ("|x|<", 0.075), ("z<", 0.14), ("z>", -0.12)))),
           ("black", ("or", ("nose",), ("tail_tip", 0.78, 3, 0.04), ("tail_top", -0.88),
                     ("and", ("|x|<", 0.02), ("y>", 0.37), ("z<", 0.16), ("z>", -0.22))))],
)
SHAPES["grey-wolf"] = dict(
    FOX, length=0.736, leg_stretch=0.9, body_tris=7400, untangle=True,
    torso=((0, 0.30, 0.02), (0.12, 0.12, 0.24)), chest=((0, 0.31, 0.15), (0.13, 0.14, 0.12)),
    haunch=((0.075, 0.30, -0.14), (0.095, 0.12, 0.11)), neck_r=(0.11, 0.115, 0.10), ruff=1.4,
    skull=((0, 0.595, 0.19), (0.215, 0.168, 0.16)), cheek=((0.11, 0.50, 0.25), (0.125, 0.09, 0.10)),
    muzzle=(1.15, 1.25), muzzle_tip=1.6, muzzle_k=0.06, nose_r=0.9,
    ear=((0.14, 0.69, 0.17), (0.19, 0.82, 0.17)), ear_r=(0.085, 0.022),
    leg_r=1.15, paw=1.1, toes=3, sit_tilt=None, sit_step=None, sit_tail=1.75, sit_flex=-0.85, ground=True,
    eye=dict(FOX["eye"], r=0.036, sink=0.5),
    tail=bent_tail(0.485, 0.75), tail_r=[0.036, 0.05, 0.058, 0.058, 0.05, 0.034, 0.008],
    zones=[("charcoal", ("or", ("blob", (0, 0.44, -0.01), (0.2, 0.1, 0.15)), ("tail_top", 0.3),
                        ("tail_tip", 0.75, 3, 0.03))),
           ("buff", ("or", ("and", ("y<", 0.16), ("z>", -0.26)), ("ear_back", 0.25), ("ear_front", 0.05, 0.0))),
           ("cream", ("or", ("and", ("bib", dict(top=0.61, curve=0.3, wchest=0.09)),
                                ("not", ("and", ("plane", (1, -0.5, 0), (0.02, 0.52, 0)), ("y>", 0.51), ("z>", 0.2)))),
                     ("and", ("y<", 0.19), ("|x|<", 0.08), ("z<", 0.14), ("z>", -0.13)))),
           ("black", ("nose",))],
)
WOLF = SHAPES["grey-wolf"]
DOG = dict(sit_ease_hock=False, eat_mesh=True)     # ground lays the sitting hocks on the floor instead
TAIL_UNDER = ("and", ("part", "tail", 0.004), ("not", ("tail_top", 0.15)), ("z<", -0.23))   # the tail's underside
# dogs: the shepherd and the husky start from the wolf; the retriever and the dachshund have drop ears
GSD_MUZZLE = ("and", ("or", ("part", "muzzle", 0.008), ("part", "chin", 0.01)),      # the black muzzle, not the eyes
              ("not", ("blob", (0.105, 0.565, 0.40), (0.07, 0.06, 0.07))))
SHAPES["german-shepherd"] = dict(
    WOLF, **DOG, length=0.753, leg_stretch=1.05, ruff=0.9,
    skull=((0, 0.595, 0.19), (0.205, 0.17, 0.165)), cheek=((0.105, 0.50, 0.255), (0.11, 0.085, 0.10)),
    muzzle=(1.35, 1.1), muzzle_tip=1.3, muzzle_k=0.07,
    ear=((0.14, 0.69, 0.17), (0.225, 0.905, 0.17)), ear_r=(0.10, 0.014),
    tail=bent_tail(0.655, 0.75), tail_r=[0.04, 0.055, 0.066, 0.066, 0.056, 0.036, 0.008],
    zones=[("saddle", ("or", ("blob", (0, 0.52, -0.04), (0.22, 0.27, 0.22)), ("tail_top", 0.2))),
           ("mask", ("or", ("nose",), ("ear", 0.22), GSD_MUZZLE)),
           ("pale", ("or", ("and", ("bib", dict(top=0.50, curve=0.5, wchest=0.07)), ("not", GSD_MUZZLE)), TAIL_UNDER,
                     ("y<", 0.1), ("and", ("ear_inside", 0.004), ("not", ("ear", 0.78)))))],
)
SHAPES["siberian-husky"] = dict(
    WOLF, **DOG, length=0.70, leg_stretch=1.15, ruff=1.2, iris=("#a9d3ea", 0.85, 0.5),
    muzzle=(1.0, 1.1), muzzle_tip=1.3,
    ear=((0.12, 0.70, 0.17), (0.165, 0.86, 0.17)), ear_r=(0.085, 0.016),
    tail=bent_tail(0.53, 0.6), tail_r=[0.045, 0.065, 0.078, 0.078, 0.065, 0.042, 0.01],
    zones=[("white", ("or", ("bib", dict(top=0.61, curve=0.6, wchest=0.10)), ("y<", 0.2), ("ear_front", 0.08, 0.35),
                      TAIL_UNDER)),
           ("charcoal", ("or", ("and", ("|x|<", 0.016), ("y>", 0.55), ("z>", 0.22), ("z<", 0.40)),
                         ("and", ("|x|<", 0.02), ("y>", 0.37), ("z<", 0.12), ("z>", -0.2)))),
           ("black", ("nose",))],
)
SHAPES["golden-retriever"] = dict(
    WOLF, **DOG, length=0.74, leg_stretch=0.9, ruff=0,
    torso=((0, 0.30, 0.02), (0.12, 0.125, 0.24)),
    skull=((0, 0.595, 0.19), (0.225, 0.175, 0.165)), muzzle=(1.05, 1.3), muzzle_tip=1.7, muzzle_k=0.07, nose_r=1.0,
    ear_drop=True, ear=((0.20, 0.67, 0.17), (0.245, 0.47, 0.19)), ear_r=(0.042, 0.066), ear_squash=0.35,
    tail=bent_tail(0.6, -0.55), tail_r=[0.04, 0.06, 0.075, 0.08, 0.07, 0.045, 0.01],
    zones=[("cream", ("or", ("bib", dict(top=0.46, curve=0.0, wchest=0.08)), TAIL_UNDER,
                      ("and", ("y<", 0.2), ("|x|<", 0.075), ("z<", 0.14), ("z>", -0.12)))),
           ("black", ("nose",))],
)
SHAPES["dachshund"] = dict(
    WOLF, **DOG, length=0.753, leg_stretch=0.3, body_stretch=1.15, eat_bow=0.25, sit_tail=0.7,
    ruff=0, paw=1.0, leg_r=1.0, sit_flex=-1.0,
    torso=((0, 0.29, 0.02), (0.10, 0.105, 0.26)), chest=((0, 0.28, 0.17), (0.11, 0.13, 0.12)),
    haunch=((0.065, 0.29, -0.135), (0.075, 0.10, 0.09)), neck_r=(0.085, 0.10, 0.09),
    skull=((0, 0.595, 0.19), (0.19, 0.165, 0.17)), cheek=((0.095, 0.50, 0.255), (0.10, 0.08, 0.10)),
    muzzle=(1.25, 0.9), muzzle_tip=1.2, muzzle_k=0.07, nose_r=1.0,
    ear_drop=True, ear=((0.17, 0.66, 0.16), (0.215, 0.43, 0.19)), ear_r=(0.048, 0.08), ear_squash=0.32,
    tail=bent_tail(0.6, -0.7), tail_r=[0.03, 0.035, 0.033, 0.028, 0.022, 0.015, 0.006],
    zones=[("ears", ("part", "ear", 0.002)), ("black", ("nose",))],
)


# cats: a round head, a short muzzle with whisker pads, a thin tail; markings are streaks, rings and spread spots
def flank_stripes(zs, top=0.40, bottom=0.22, lean=0.02, w=0.015):
    """Tabby stripes down each flank, one per z, from the spine (width 2w) tapering to a point at `bottom`."""
    return [("stripe", [(0.0, top, z), (0.085, (top + bottom) / 2 + 0.03, z + lean / 2), (0.115, bottom, z + lean)],
             w, 0.006) for z in zs]


def inlaid(stripes):
    """Stripe pieces as one inlay piece: ribbons laid on, not painted."""
    return ("inlay", *[dict(line=st[1], w=(st[2], st[3])) for st in stripes])


def leg_bars(heights, w=0.009, legs=(0, 1)):
    """Bars round the outer half of the legs at these preset heights (front legs 0, hind legs 1)."""
    out = []
    for leg in legs:
        hs, zs = LEG_AXES[leg]
        x = (0.08, 0.09)[leg]
        for y in heights:
            zc = float(np.interp(y, hs, zs))
            out.append(("stripe", [(x + 0.005, y, zc + 0.04), (x + 0.05, y, zc), (x + 0.005, y, zc - 0.04)], w, w))
    return out


CAT = dict(
    FOX, untangle=True, toes=3, sit_tilt=None, sit_step=None, sit_flex=-0.9, ground=True, ruff=0,
    sit_ease_hock=False, eat_mesh=True, eat_bow=2.2, muzzle_pads=1.0,
    skull=((0, 0.60, 0.19), (0.205, 0.19, 0.18)), cheek=((0.095, 0.51, 0.25), (0.105, 0.085, 0.09)),
    muzzle=(0.45, 0.9), muzzle_tip=1.4, muzzle_k=0.06, nose_r=0.6,
    ear=((0.12, 0.72, 0.17), (0.16, 0.86, 0.17)), ear_r=(0.08, 0.016), ear_squash=0.5,
    eye=dict(FOX["eye"], at=(0.09, 0.585, 0.37), r=0.045, sink=0.5),
)
SHAPES["house-cat"] = dict(
    CAT, length=0.63, leg_stretch=0.6, body_stretch=1.1, leg_r=0.85, body_tris=7000,
    nose_pad=dict(r=(0.02, 0.014, 0.009), zone="pink"),
    torso=((0, 0.29, 0.02), (0.095, 0.10, 0.245)), chest=((0, 0.30, 0.15), (0.10, 0.115, 0.11)),
    haunch=((0.065, 0.29, -0.135), (0.075, 0.105, 0.095)), neck_r=(0.08, 0.095, 0.085),
    tail=[(0, 0.3435, -0.2127), (0, 0.372, -0.273), (0, 0.42, -0.32), (0, 0.484, -0.352), (0, 0.553, -0.368),
          (0, 0.617, -0.363), (0, 0.664, -0.342)],
    tail_r=[0.03, 0.03, 0.029, 0.028, 0.027, 0.025, 0.02],
    sharp_zones={"charcoal": (0.006, 0.003), "pale": (0.005, 0.002)},
    zones=[("charcoal", ("or", ("tail_tip", 0.82, 0, 0),
                         ("inlay", *[dict(band=(u, u + 0.07)) for u in (0.12, 0.29, 0.46, 0.63)]),
                         inlaid([*flank_stripes((-0.16, -0.09, -0.02, 0.05, 0.12)), *leg_bars((0.11, 0.17), w=0.01),
                         ("stripe", [(0.0, 0.66, 0.35), (0.0, 0.75, 0.28), (0.0, 0.79, 0.19)], 0.011, 0.006),
                         ("stripe", [(0.045, 0.645, 0.35), (0.055, 0.73, 0.29), (0.06, 0.775, 0.21)], 0.01, 0.006),
                         ("stripe", [(0.135, 0.57, 0.33), (0.17, 0.555, 0.28), (0.195, 0.535, 0.23)], 0.011, 0.007)]))),
           ("pale", ("or", ("bib", dict(top=0.49, curve=0.3, wchest=0.07)),
                     ("and", ("y<", 0.2), ("|x|<", 0.07), ("z<", 0.14), ("z>", -0.12)))),
           ("pink", ("ear_inside", 0.003))],
)
BELLY = ("and", ("y<", 0.21), ("|x|<", 0.075), ("z<", 0.14), ("z>", -0.12))
CAT_MUZZLE = ("blob", (0, 0.475, 0.41), (0.09, 0.05, 0.08))        # the whole lower muzzle, one smooth patch
LYNX_CREAM = ("or", ("bib", dict(top=0.46, curve=0.3, wchest=0.08)), CAT_MUZZLE,
              ("blob", (0, 0.44, 0.27), (0.25, 0.09, 0.16)), BELLY)
SHAPES["lynx"] = dict(
    CAT, length=0.62, leg_stretch=1.05, leg_r=1.12, paw=1.2, body_tris=7000, jaw_ruff=1.0, ear_tuft=(0.05, 0.0065),
    nose_pad=dict(r=(0.02, 0.014, 0.009), hex="#b3796b"),
    torso=((0, 0.30, 0.02), (0.105, 0.115, 0.235)), chest=((0, 0.31, 0.15), (0.11, 0.125, 0.115)),
    haunch=((0.07, 0.30, -0.135), (0.08, 0.115, 0.10)), neck_r=(0.09, 0.10, 0.09),
    ear=((0.125, 0.71, 0.16), (0.17, 0.875, 0.16)), ear_r=(0.078, 0.012),
    tail=bent_tail(0.18, 0.85), tail_r=[0.035, 0.045, 0.048, 0.046, 0.042, 0.034, 0.016],
    sharp_zones={"cream": (0.004, 0.0015), "black": 0.005},
    zones=[("cream", LYNX_CREAM),
           ("spots", ("inlay", dict(seed=3, gap=0.05, r=(0.008, 0.011),
                                    region=("and", ("y<", 0.46), ("y>", 0.05), ("not", ("grow", LYNX_CREAM, 0.016)),
                                            ("not", ("part", "tail", 0.02)))))),
           ("black", ("or", ("part", "tuft", 0.003), ("ear", 0.7), ("tail_tip", 0.6, 0, 0)))],
)
CHEETAH_WHITE = ("or", ("bib", dict(top=0.47, curve=0.3, wchest=0.075)), CAT_MUZZLE,
                 BELLY, ("and", ("y<", 0.22), ("y>", 0.04), ("|x|<", 0.08), ("z>", -0.24), ("z<", -0.05)),
                 ("tail_tip", 0.91, 0, 0))
SHAPES["cheetah"] = dict(
    CAT, length=0.645, leg_stretch=1.1, body_stretch=1.15, leg_r=0.85, paw=0.95, body_tris=5800, run_stride=0.85,
    nose_pad=dict(r=(0.02, 0.014, 0.009), zone="marks"),
    torso=((0, 0.30, 0.02), (0.085, 0.09, 0.25)), chest=((0, 0.30, 0.15), (0.095, 0.13, 0.11)),
    haunch=((0.06, 0.30, -0.135), (0.07, 0.10, 0.09)), neck_r=(0.075, 0.09, 0.085),
    skull=((0, 0.60, 0.19), (0.19, 0.17, 0.165)), cheek=((0.09, 0.51, 0.25), (0.095, 0.08, 0.085)),
    ear=((0.12, 0.70, 0.15), (0.14, 0.77, 0.15)), ear_r=(0.06, 0.035), ear_squash=0.55,
    eye=dict(CAT["eye"], r=0.042),
    tail=bent_tail(0.71, 0.12, 1.15), tail_r=[0.028, 0.03, 0.028, 0.026, 0.024, 0.022, 0.018],
    sharp_zones={"white": (0.004, 0.0015), "marks": (0.005, 0.003)},
    zones=[("white", CHEETAH_WHITE),
           ("spots", ("inlay",
                      dict(seed=5, gap=0.046, r=(0.0075, 0.0095),
                           region=("and", ("y<", 0.5), ("y>", 0.045), ("not", ("grow", CHEETAH_WHITE, 0.013)),
                                   ("not", ("tail_band", 0.6, 1.0)))),
                      dict(seed=6, gap=0.036, r=(0.005, 0.006),
                           region=("and", ("part", "skull", 0.01), ("y>", 0.655),
                                   ("not", ("grow", ("ear", 0.0), 0.012)))))),
           ("marks", ("or", ("ear_back", 0.0),
                      inlaid([("stripe", [(0.06, 0.575, 0.39), (0.052, 0.535, 0.40), (0.045, 0.495, 0.395)],
                               0.006, 0.005)]),
                      ("inlay", *[dict(band=(u, u + 0.045)) for u in (0.64, 0.71, 0.78, 0.85)])))],
)
LEOPARD_CREAM = ("or", ("bib", dict(top=0.46, curve=0.3, wchest=0.075)), CAT_MUZZLE,
                 BELLY, ("and", ("y<", 0.2), ("y>", 0.04), ("|x|<", 0.08), ("z>", -0.24), ("z<", -0.05)))
SHAPES["leopard"] = dict(
    CAT, length=0.67, leg_stretch=0.6, body_stretch=1.25, leg_r=1.15, paw=1.1, body_tris=4800, run_stride=0.85,
    nose_pad=dict(r=(0.02, 0.014, 0.009), zone="pink"),
    torso=((0, 0.29, 0.02), (0.10, 0.09, 0.26)), chest=((0, 0.30, 0.15), (0.105, 0.11, 0.115)),
    haunch=((0.07, 0.29, -0.135), (0.075, 0.10, 0.095)), neck_r=(0.09, 0.10, 0.09),
    skull=((0, 0.60, 0.19), (0.225, 0.19, 0.18)), cheek=((0.10, 0.51, 0.25), (0.11, 0.09, 0.095)),
    muzzle=(0.5, 1.0), muzzle_tip=1.5,
    ear=((0.135, 0.71, 0.15), (0.155, 0.78, 0.15)), ear_r=(0.065, 0.04), ear_squash=0.55,
    tail=bent_tail(0.85, 0.15, 1.2), tail_r=[0.032, 0.034, 0.032, 0.03, 0.028, 0.026, 0.022],
    sharp_zones={"cream": (0.004, 0.0015)},
    zones=[("cream", LEOPARD_CREAM),
           ("black", ("inlay",
                      dict(seed=7, gap=0.068, r=(0.016, 0.021), ring=dict(w=0.0045, gaps=(1, 2), gap=0.55),
                           region=("and", ("y>", 0.16), ("y<", 0.5), ("z>", -0.21), ("z<", 0.23),
                                   ("not", ("grow", LEOPARD_CREAM, 0.03)))),
                      dict(seed=8, gap=0.06, r=(0.005, 0.0065),
                           region=("or", ("and", ("part", "skull", 0.01), ("y>", 0.65),
                                          ("not", ("grow", ("ear", 0.0), 0.012))),
                                   ("and", ("y<", 0.13), ("y>", 0.045)),
                                   ("and", BELLY, ("y<", 0.19)))),
                      dict(seed=9, gap=0.04, r=(0.006, 0.0075),
                           region=("and", ("part", "tail", 0.004), ("z<", -0.26))))),
           ("pink", ("inlay",))],
)


# the big cats: broad heads, small round ears, heavy legs, and a shorter Run stride so their feet keep to the floor
BIG_CAT = dict(
    CAT, run_stride=0.85, nose_pad=dict(r=(0.022, 0.015, 0.009), zone="nose"), inlay_faces=True,
    skull=((0, 0.60, 0.19), (0.22, 0.19, 0.18)), cheek=((0.10, 0.51, 0.25), (0.115, 0.09, 0.095)),
    muzzle=(0.55, 1.05), muzzle_tip=1.5,
    ear=((0.13, 0.715, 0.15), (0.145, 0.77, 0.15)), ear_r=(0.055, 0.0), ear_round=True, ear_squash=0.55,
    torso=((0, 0.31, 0.02), (0.11, 0.11, 0.26)), chest=((0, 0.32, 0.15), (0.115, 0.13, 0.115)),
    haunch=((0.07, 0.30, -0.135), (0.08, 0.11, 0.10)), neck_r=(0.10, 0.11, 0.10),
    tail_r=[0.03, 0.028, 0.026, 0.024, 0.022, 0.02, 0.018],
)
INNER_HIND = ("and", ("y<", 0.2), ("y>", 0.04), ("|x|<", 0.08), ("z>", -0.24), ("z<", -0.05))
BIG_CREAM = ("or", CAT_MUZZLE, BELLY, INNER_HIND)
SHAPES["lion"] = dict(
    BIG_CAT, length=0.68, leg_stretch=0.85, body_stretch=1.1, leg_r=1.25, paw=1.1, body_tris=8200, run_stride=0.8,
    eat_bow=4.5,        # a deeper bow, so the head tips less and the face stays in front of the mane
    # the mane: behind the cheeks, over the neck to the shoulders, and a bib down the chest
    # a face a little smaller than the other cats', so the mane can frame it
    skull=((0, 0.60, 0.21), (0.175, 0.16, 0.16)), cheek=((0.085, 0.51, 0.27), (0.095, 0.08, 0.085)),
    mane=((0, 0.56, 0.11), (0.21, 0.23, 0.15)), mane_ring=((0, 0.585, 0.19), (0.18, 0.18), 0.065),
    mane_bib=((0, 0.40, 0.23), (0, 0.24, 0.27), 0.085, 0.04),
    ear=((0.125, 0.74, 0.20), (0.135, 0.785, 0.20)), ear_r=(0.05, 0.0),
    tail=bent_tail(0.49, 0.35, 1.2), tail_tuft=(0.034, 0.08),
    sharp_zones={"cream": (0.004, 0.0015), "dark": (0.004, 0.0015)},
    # the mane; round each ear (off the face) all of it but the ear itself, cut cleanly across where it comes out
    zones=[("mane", ("and", ("or", ("part", "mane", 0.004), ("and", ("grow", ("ear", -0.3), 0.025),
                                                                    ("not", ("part", "skull", 0.012)))),
                     ("not", ("ear", 0.75)))),
           ("cream", BIG_CREAM),
           ("dark", ("or", ("part", "tail_tuft", 0.003), ("ear_back", 0.0))), ("nose", ("inlay",))],
)
SHAPES["lioness"] = dict(
    BIG_CAT, length=0.67, leg_stretch=1.05, body_stretch=1.1, leg_r=1.15, paw=1.1, body_tris=7400,
    torso=((0, 0.30, 0.02), (0.10, 0.10, 0.25)), chest=((0, 0.31, 0.15), (0.105, 0.12, 0.11)),
    haunch=((0.07, 0.30, -0.135), (0.075, 0.105, 0.095)), neck_r=(0.09, 0.10, 0.09),
    tail=bent_tail(0.51, 0.35, 1.2), tail_tuft=(0.03, 0.07),
    sharp_zones={"cream": (0.004, 0.0015), "dark": (0.004, 0.0015)},
    zones=[("cream", ("or", ("bib", dict(top=0.46, curve=0.3, wchest=0.075)), BIG_CREAM)),
           ("dark", ("or", ("part", "tail_tuft", 0.003), ("ear_back", 0.0),
                     inlaid([("stripe", [(0.06, 0.464, 0.40), (0.066, 0.462, 0.392)], 0.003, 0.003)]))),
           ("nose", ("inlay",))],
)


def tapered(bands):
    """Bands [(line, w), ...] as one inlay piece: ribbons swelling to half-width w, pointed at both ends."""
    return ("inlay", *[dict(line=ln, w=(w, w), taper=True) for ln, w in bands])


def tiger_band(z, bottom, w, lean=0.03):
    """A band down the flank from beside the spine at z, to `bottom`, leaning back by `lean`."""
    return [(0.02, 0.405, z), (0.065, 0.375, z + lean * 0.3), (0.095, 0.325, z + lean * 0.65),
            (0.108, bottom, z + lean)], w


TIGER_WHITE = ("or", ("bib", dict(top=0.47, curve=0.3, wchest=0.075)), ("blob", (0, 0.46, 0.27), (0.27, 0.10, 0.17)),
               BIG_CREAM)
TIGER_BANDS = [
    tiger_band(-0.215, 0.22, 0.018), tiger_band(-0.17, 0.27, 0.013),             # a pair over the haunch
    tiger_band(-0.11, 0.22, 0.02), ([(0.065, 0.375, -0.101), (0.095, 0.30, -0.14), (0.105, 0.25, -0.155)], 0.012),
    tiger_band(-0.05, 0.23, 0.018),                                               # (that one forked)
    tiger_band(0.005, 0.25, 0.016), tiger_band(0.045, 0.28, 0.012),               # a pair
    tiger_band(0.10, 0.24, 0.016),
    ([(0.13, 0.33, -0.10), (0.15, 0.27, -0.13), (0.14, 0.21, -0.16)], 0.014),    # on the thigh
    *[(st[1], 0.013) for st in leg_bars((0.10, 0.16, 0.22))],
    ([(0.0, 0.70, 0.345), (0.0, 0.755, 0.30), (0.0, 0.785, 0.23)], 0.014),       # the forehead
    ([(0.055, 0.69, 0.345), (0.065, 0.745, 0.30), (0.07, 0.775, 0.23)], 0.012),
    ([(0.10, 0.675, 0.335), (0.115, 0.72, 0.30), (0.12, 0.75, 0.25)], 0.01),
    ([(0.15, 0.53, 0.31), (0.19, 0.515, 0.27), (0.225, 0.50, 0.22)], 0.013),     # the cheeks, one forked
    ([(0.19, 0.515, 0.27), (0.215, 0.47, 0.24)], 0.009),
    ([(0.14, 0.495, 0.31), (0.18, 0.475, 0.275), (0.21, 0.455, 0.23)], 0.011),
    ([(0.175, 0.625, 0.30), (0.205, 0.605, 0.245), (0.22, 0.585, 0.19)], 0.013),  # behind the eye
]
SHAPES["tiger"] = dict(
    BIG_CAT, length=0.69, leg_stretch=0.8, body_stretch=1.2, leg_r=1.2, paw=1.05, body_tris=4700,
    torso=((0, 0.30, 0.02), (0.105, 0.10, 0.26)), chest=((0, 0.31, 0.15), (0.11, 0.12, 0.115)),
    haunch=((0.07, 0.30, -0.135), (0.08, 0.105, 0.10)), neck_r=(0.095, 0.105, 0.095),
    skull=((0, 0.60, 0.19), (0.23, 0.19, 0.18)), cheek=((0.11, 0.51, 0.25), (0.12, 0.09, 0.10)),
    tail=bent_tail(0.72, 0.3, 1.2), tail_r=[0.032, 0.032, 0.03, 0.028, 0.026, 0.024, 0.02],
    sharp_zones={"white": (0.004, 0.0015), "black": (0.005, 0.003)},
    zones=[("white", ("or", TIGER_WHITE,         # and a white spot on the back of each ear
                      ("inlay", dict(line=[(0.137, 0.745, 0.10), (0.138, 0.75, 0.10)], w=(0.016, 0.016), mid=True)))),
           ("black", ("or", ("ear_back", 0.0), ("tail_tip", 0.88, 0, 0),
                      ("inlay", *[dict(band=(u, u + 0.05)) for u in (0.2, 0.32, 0.44, 0.56, 0.68, 0.79)]),
                      tapered(TIGER_BANDS))),
           ("nose", ("inlay",))],
)
JAGUAR_CREAM = ("or", ("bib", dict(top=0.46, curve=0.3, wchest=0.075)), BIG_CREAM)
JAGUAR_ROSETTES = dict(seed=11, gap=0.08, r=(0.019, 0.025), lift=2.0,      # on the flanks and back only
                       ring=dict(w=0.006, gaps=(0, 0), gap=0.0, blotches=(3, 5), dots=(1, 3)),
                       region=("and", ("y>", 0.21), ("y<", 0.5), ("z>", -0.15), ("z<", 0.12),
                               ("not", ("grow", JAGUAR_CREAM, 0.03))))
SHAPES["jaguar"] = dict(
    BIG_CAT, length=0.69, leg_stretch=0.55, body_stretch=1.2, leg_r=1.25, paw=1.15, body_tris=4300,
    torso=((0, 0.29, 0.02), (0.105, 0.095, 0.25)), chest=((0, 0.30, 0.15), (0.11, 0.115, 0.115)),
    haunch=((0.07, 0.29, -0.135), (0.08, 0.105, 0.10)), neck_r=(0.095, 0.105, 0.095),
    skull=((0, 0.60, 0.19), (0.235, 0.185, 0.18)), cheek=((0.11, 0.51, 0.25), (0.125, 0.095, 0.10)),
    muzzle=(0.6, 1.1), muzzle_tip=1.6,
    tail=bent_tail(0.55, 0.15, 1.2), tail_r=[0.034, 0.036, 0.034, 0.032, 0.03, 0.028, 0.024],
    sharp_zones={"cream": (0.004, 0.0015)},
    zones=[("inside", ("inlay", dict(fill_of=JAGUAR_ROSETTES))),
           ("cream", JAGUAR_CREAM),
           ("black", ("or", ("tail_tip", 0.9, 0, 0),
                      ("inlay", JAGUAR_ROSETTES,
                       dict(seed=12, gap=0.05, r=(0.005, 0.011),             # solid spots, densest on the head
                            region=("or", ("and", ("part", "skull", 0.01), ("y>", 0.64),
                                           ("not", ("grow", ("ear", 0.0), 0.012))),
                                    ("and", ("part", "cheek", 0.01), ("not", ("grow", JAGUAR_CREAM, 0.02))))),
                       dict(seed=14, gap=0.046, r=(0.0055, 0.008),           # solid spots down the legs to the paws
                            region=("or", ("and", ("y<", 0.21), ("y>", 0.04)), ("and", BELLY, ("y<", 0.19)))),
                       dict(seed=15, gap=0.052, r=(0.007, 0.011),            # and on the shoulders and haunches
                            region=("and", ("y>", 0.21), ("y<", 0.45), ("or", ("z>", 0.12), ("z<", -0.15)),
                                    ("not", ("part", "tail", 0.004)), ("not", ("grow", JAGUAR_CREAM, 0.02)))),
                       dict(seed=13, gap=0.045, r=(0.0065, 0.008),
                            region=("and", ("part", "tail", 0.004), ("z<", -0.26), ("not", ("tail_band", 0.66, 1.0)))),
                       *[dict(band=(u, u + 0.05)) for u in (0.7, 0.8)]))),
           ("nose", ("inlay",))],
)


# ---------------------------------------------------------------- the design: parts, bones, zones

class Design:
    pass


def design(plan, lift=0.0):
    """lift: metres the whole animal is raised (ground: as far as puts the lowest paw on the floor)."""
    S, s = preset(plan)
    k_leg, kz = S["leg_stretch"], S["body_stretch"]
    Lm, Tm = S["muzzle"]
    up = np.array([0.0, lift, 0.0])
    P = (lambda p: warp(np.asarray(p, float), k_leg, kz) * s + up) if lift else \
        (lambda p: warp(np.asarray(p, float), k_leg, kz) * s)       # noqa: E731  scale a preset point
    M = lambda p: P(np.asarray(p, float) * np.array([-1, 1, 1]))   # noqa: E731  mirrored to the right side
    R = lambda r: np.asarray(r, float) * s                  # noqa: E731  scale preset radii (never warped)

    def mz(p):
        """Muzzle points: their distance ahead of z = 0.30 scaled by the muzzle length."""
        return p if Lm == 1.0 or p[2] <= 0.30 else (p[0], p[1], 0.30 + (p[2] - 0.30) * Lm)
    d = Design()
    d.S, d.s, d.P, d.mz, d.lift = S, s, P, mz, lift
    sp = [P(p) for p in S["spine"]]
    nk = [P(p) for p in S["neck"]]
    hd = [P(p) for p in S["head"]]
    jw = [P(mz(p)) for p in S["jaw"]]
    tail = [P(p) for p in S["tail"]]
    tr = [r * s for r in S["tail_r"]]

    # bones -----------------------------------------------------------------
    F = (0, 0, 1)
    bones = [dict(name="root", head=(0, 0, 0), tail=(0, 0, 0.1 * s), up=(0, 1, 0)),
             dict(name="hips", head=sp[0], tail=sp[1], parent="root")]
    for i, name in enumerate(["spine.1", "spine.2", "chest"]):
        bones.append(dict(name=name, head=sp[i + 1], tail=sp[i + 2], parent=bones[-1]["name"], connect=True))
    bones += [dict(name="neck.1", head=nk[0], tail=nk[1], parent="chest", up=F),
              dict(name="neck.2", head=nk[1], tail=nk[2], parent="neck.1", connect=True, up=F),
              dict(name="head", head=hd[0], tail=hd[1], parent="neck.2", connect=True),
              dict(name="jaw", head=jw[0], tail=jw[1], parent="head")]
    for side, m in (("L", P), ("R", M)):
        bones.append(dict(name=f"ear.{side}", head=m(S["ear"][0]), tail=m(S["ear"][1]), parent="head", up=F))
    # tail bones evenly along the tail curve
    tj = resample(tail, TAIL_BONES + 1)
    d.tail_joints = tj
    for i in range(TAIL_BONES):
        bones.append(dict(name=f"tail.{i + 1}", head=tj[i], tail=tj[i + 1],
                          parent="hips" if i == 0 else f"tail.{i}", connect=i > 0))
    legs = {}
    for side, m in (("L", P), ("R", M)):
        for key, pts, names, parent in (("F", S["front"], ["upperarm", "forearm", "frontfoot", "fronttoe"], "chest"),
                                        ("H", S["hind"], ["thigh", "shin", "hindfoot", "hindtoe"], "hips")):
            J = [m(p) for p in pts]
            nm = [f"{n}.{side}" for n in names]
            legs[side + key] = (J, nm)
            for i in range(4):
                bones.append(dict(name=nm[i], head=J[i], tail=J[i + 1], parent=parent if i == 0 else nm[i - 1],
                                  connect=i > 0, up=F if i < 3 else None))
    d.bones = bones
    d.bone_names = [b["name"] for b in bones]
    d.legs = legs

    # shape parts -----------------------------------------------------------
    spine_chain = Chain(sp, ["hips", "spine.1", "spine.2", "chest"], 0.06 * s)
    neck_chain = Chain([sp[3]] + nk, ["chest", "neck.1", "neck.2"], 0.04 * s)
    tail_chain = Chain([P((0, 0.36, -0.17))] + tj, ["hips"] + [f"tail.{i + 1}" for i in range(TAIL_BONES)],
                       0.035 * s)
    parts = [
        ellipsoid("torso", P(S["torso"][0]), R(S["torso"][1]), bind=spine_chain),
        ellipsoid("chest", P(S["chest"][0]), R(S["chest"][1]), k=0.06 * s, bind=spine_chain),
    ]
    for side, m in (("L", P), ("R", M)):
        parts.append(ellipsoid(f"haunch.{side}", m(S["haunch"][0]), R(S["haunch"][1]), k=0.05 * s,
                               bind={f"thigh.{side}": 0.55, "hips": 0.45}))
    parts += [
        ellipsoid("neck", P((0, 0.43, 0.16)), R(S["neck_r"]), k=0.06 * s, bind=neck_chain),
        ellipsoid("skull", P(S["skull"][0]), R(S["skull"][1]), k=0.05 * s, bind={"head": 1}),
    ]
    rf = S["ruff"]
    for side, m in (("L", P), ("R", M)):
        parts.append(ellipsoid(f"cheek.{side}", m(S["cheek"][0]), R(S["cheek"][1]), k=0.05 * s,
                               bind={"head": 1}))
        if rf:
            a = m((0.15, 0.48, 0.225))
            parts.append(round_cone(f"ruff.{side}", a, a + (m((0.2, 0.45, 0.21)) - a) * rf, 0.04 * s * rf,
                                    0.018 * s * rf, k=0.04 * s, bind={"head": 1}))
        if S["jaw_ruff"]:
            jr = S["jaw_ruff"]
            parts.append(round_cone(f"ruff.{side}", m((0.165, 0.48, 0.23)), m((0.07, 0.40, 0.21)), 0.045 * s * jr,
                                    0.028 * s * jr, k=0.05 * s, bind={"head": 1}))
    if S["mane"]:       # over the head, neck and chest, moving with each of them
        mane_chain = Chain([sp[3]] + nk + [hd[1]], ["chest", "neck.1", "neck.2", "head"], 0.05 * s)
        mane = [ellipsoid("mane", P(S["mane"][0]), R(S["mane"][1]))]
        if S["mane_ring"]:      # a thick ring round the face: the face looks out through it
            (cx, cy, cz), (rx, ry), rt = S["mane_ring"]
            mane.append(tube("mane", [P((cx + rx * math.cos(a), cy + ry * math.sin(a), cz))
                                      for a in np.linspace(0, 2 * np.pi, 25)], [rt * s] * 25))
        if S["mane_bib"]:       # a bib tapering down the chest between the front legs
            a, b, r0, r1 = S["mane_bib"]
            mane.append(round_cone("mane", P(a), P(b), r0 * s, r1 * s))
        fns = [q.fn for q in mane]      # all melted into one smooth shape
        mane = shapes.Part("mane", lambda p: functools.reduce(lambda x, f: shapes.smin(x, f(p), 0.05 * s), fns[1:],
                                                              fns[0](p)),
                           (np.min([q.bbox[0] for q in mane], axis=0), np.max([q.bbox[1] for q in mane], axis=0)),
                           k=0.012 * s, bind=mane_chain)
        parts.append(mane)
    mt = S["muzzle_tip"]
    parts += [
        round_cone("muzzle", P((0, 0.535, 0.30)), P(mz((0, 0.505, 0.445))), 0.075 * s * Tm, 0.028 * s * Tm * mt,
                   k=S["muzzle_k"] * s, bind={"head": 1}),
        ellipsoid("chin", P(mz((0, 0.475, 0.36))), R((0.055 * Tm, 0.035 * Tm, 0.07 * Lm)), k=0.03 * s,
                  bind={"jaw": 1}),
    ]
    # the nose keeps the fox's step ahead of the muzzle tip whatever the muzzle's length and tip
    nose_c = P((0, 0.506, 0.458)) if Lm == Tm * mt == 1.0 else \
        P(mz((0, 0.506, 0.445))) + R((0, 0, 0.028 * Tm * mt - 0.015))
    nose = ellipsoid("nose", nose_c, R((0.032, 0.024, 0.022)) * S["nose_r"], k=0.006 * s,
                     bind={"head": 1})
    parts.append(nose)
    if S["muzzle_pads"]:        # a cat's whisker pads: two rounded cushions under the nose
        for side, m in (("L", P), ("R", M)):
            parts.append(ellipsoid(f"pad.{side}", m(mz((0.03, 0.492, 0.43))), R((0.034, 0.03, 0.03)) * S["muzzle_pads"],
                                   k=0.02 * s, bind={"head": 1}))
    d.ears, d.hollows, d.ear_refs = [], [], []
    er0, er1 = S["ear_r"]
    f = er0 / 0.088
    et = S["ear_turn"]
    for side, m in (("L", P), ("R", M)):
        base, tip = m(S["ear"][0]), m(S["ear"][1])
        if et:          # the ear's opening turned outward by et radians
            ref = ((1 if side == "L" else -1) * math.sin(et), 0.0, math.cos(et))
            off1 = np.array(ref) * 0.03 * s * f
            off2 = (np.array(ref) * 0.014 + np.array([0, -0.014, 0])) * s * f
        else:
            ref, off1, off2 = (0, 0, 1), R((0, 0.0, 0.03)) * f, R((0, -0.014, 0.014)) * f
        if S["ear_drop"]:       # a flap hanging from the skull, flat against the cheek: its facing points outward
            ref = (1.0 if side == "L" else -1.0, 0.0, 0.0)
            parts.append(round_cone(f"ear.{side}", base, tip, er0 * s, er1 * s, squash=(1.0, S["ear_squash"]),
                                    ref=ref, k=0.008 * s, bind={f"ear.{side}": 1}))
            d.ears.append((base, tip))
            d.ear_refs.append(np.array(ref, float))
            continue
        # a rounded ear keeps nearly its base width to a round top, its hollow too
        e1, h0, h1 = (er0 * 0.85, er0 * 0.55, er0 * 0.48) if S["ear_round"] else \
            (er1, er0 * 0.625, max(0.004, er1 / 3))
        parts.append(round_cone(f"ear.{side}", base, tip, er0 * s, e1 * s, squash=(1.0, S["ear_squash"]),
                                ref=ref, k=0.03 * s, bind={f"ear.{side}": 1}))
        hb = base + off1 + (tip - base) * 0.32
        hollow = round_cone(f"ear.{side}.hollow", hb, tip + off2, h0 * s,
                            h1 * s, squash=(0.85, 0.4), ref=ref, k=0.012 * s, op="subtract")
        parts.append(hollow)
        if S["ear_tuft"]:       # a thin cone carrying on from the ear tip
            tl, tw = S["ear_tuft"]
            ax = (tip - base) / np.linalg.norm(tip - base)
            parts.append(round_cone(f"tuft.{side}", tip - ax * er1 * s, tip + ax * tl * s, tw * s, 0.0025 * s,
                                    k=0.004 * s, bind={f"ear.{side}": 1}))
        d.ears.append((base, tip))
        d.hollows.append(hollow)
        d.ear_refs.append(np.array(ref, float))
    lr, pw = S["leg_r"], np.array([S["paw"], 1.0, S["paw"]])
    paws = []

    def toe_grooves(name, c, r):
        n = S["toes"]
        for i in range(n):
            g = c + np.array([(i - (n - 1) / 2) * 2 * r[0] / (n + 1), 0.45 * r[1], 0.78 * r[2]])
            parts.append(ellipsoid(f"{name}.toe{i}", g, r * np.array([0.13, 0.7, 0.42]), k=0.004 * s,
                                   op="subtract"))
    for side, m in (("L", P), ("R", M)):
        J, nm = legs[side + "F"]
        ch = Chain(J, nm, 0.022 * s)
        parts.append(tube(f"foreleg.{side}", [m((0.075, 0.28, 0.165)), m((0.08, 0.16, 0.17)), m((0.085, 0.06, 0.175))],
                          [0.05 * s * lr, 0.045 * s * lr, 0.043 * s * lr], k=0.035 * s, bind=ch))
        c, r = m((0.086, 0.03, 0.19)), R((0.046, 0.03, 0.056)) * pw
        parts.append(ellipsoid(f"forepaw.{side}", c, r, k=0.02 * s, bind=ch))
        toe_grooves(f"forepaw.{side}", c, r)
        paws.append((c, r))
        J, nm = legs[side + "H"]
        ch = Chain(J, nm, 0.022 * s)
        parts.append(tube(f"hindleg.{side}", [m((0.085, 0.22, -0.12)), m((0.088, 0.13, -0.18)), m((0.09, 0.10, -0.2)),
                                              m((0.09, 0.05, -0.178))],
                          [0.055 * s * lr, 0.047 * s * lr, 0.044 * s * lr, 0.042 * s * lr], k=0.04 * s, bind=ch))
        c, r = m((0.09, 0.03, -0.163)), R((0.046, 0.03, 0.056)) * pw
        parts.append(ellipsoid(f"hindpaw.{side}", c, r, k=0.02 * s, bind=ch))
        toe_grooves(f"hindpaw.{side}", c, r)
        paws.append((c, r))
    parts.append(tube("tail", [P((0, 0.36, -0.17))] + tail, [0.035 * s] + tr, squash=(1.12, 1.0), k=0.04 * s,
                      bind=tail_chain))
    if S["tail_tuft"]:          # a teardrop carrying on from the tail's tip, fattest at the end
        tr_, tl_ = S["tail_tuft"]
        ax = (tail[-1] - tail[-2]) / np.linalg.norm(tail[-1] - tail[-2])
        parts.append(round_cone("tail_tuft", tail[-1] - ax * tl_ * 0.4 * s, tail[-1] + ax * tl_ * 0.6 * s,
                                tr_ * 0.45 * s, tr_ * s, k=0.01 * s, bind={f"tail.{TAIL_BONES}": 1}))
    d.parts = parts
    d.nose = nose

    # colour zones (negative inside) ------------------------------------------
    tail_len = float(np.sum(np.linalg.norm(np.diff(np.array(tail), axis=0), axis=1)))
    tip_axis_a, tip_axis_b = np.array(tail[-3]), np.array(tail[-1])
    tchain = Chain(tail, ["t"] * (len(tail) - 1), 0.01)

    def white(p):
        x, y, z = p[:, 0] / s, p[:, 1] / s, p[:, 2] / s
        ax = np.abs(x)
        face = y > 0.44
        top = y - (0.515 + 0.25 * x * x - 1.0 * np.maximum(0.0, 0.29 - z))
        zb = np.where(face, 0.165, 0.215 + 0.06 * util.smoothstep(0.42, 0.25, y))
        back = zb - z
        w = np.where(face, 0.4, 0.06 + 0.05 * util.smoothstep(0.2, 0.44, y)) + zigzag(y * 4, 2.5, 0.012)
        side = ax - w
        bottom = (0.185 + zigzag(x * 5, 2.0, 0.018)) - y
        front = patterns.intersect(top, back, side, bottom)
        belly = patterns.intersect(y - 0.198, np.abs(z - 0.02) - 0.12, ax - 0.075)
        # tail tip: arc position along the tail with a torn edge around it
        u = tchain.arc(p * 1.0) / tail_len
        r = p - tip_axis_a
        axis = (tip_axis_b - tip_axis_a) / np.linalg.norm(tip_axis_b - tip_axis_a)
        side_v = np.cross(axis, [1.0, 0, 0])
        ang = np.arctan2(r @ side_v, r[:, 0]) / (2 * np.pi)
        tip = (S["tail_tip"] + zigzag(ang + 0.1, 3, 0.07)) - u
        tip = np.where(z < -0.2, tip, 1.0)
        return patterns.union(front, belly, tip) * s

    def black(p):
        x, y, z = p[:, 0] / s, p[:, 1] / s, p[:, 2] / s
        socks = np.where(z > 0, y - S["socks"][0], y - S["socks"][1])
        socks = np.maximum(socks, np.minimum(np.abs(z - 0.18), np.abs(z + 0.175)) - 0.1)
        return np.minimum(socks * s, nose.fn(p) - 0.0015 * s)

    def brown(p):
        out = np.full(len(p), 1.0)
        for base, tip in d.ears:
            ax = tip - base
            L2 = ax @ ax
            t = ((p - base) @ ax) / L2
            fwd = (p - base) @ np.array([0, 0, 1.0])
            backness = np.clip(-(fwd - 0.0 * s) / (0.025 * s), 0, 1)
            thr = S["ear_tip"][0] + (S["ear_tip"][1] - S["ear_tip"][0]) * backness
            near = np.linalg.norm(np.cross(p - base, ax), axis=1) / math.sqrt(L2) - 0.12 * s
            out = np.minimum(out, np.maximum(thr - t, near))
        return out
    d.tail = tail
    d.zones = make_zones(d) if S["zones"] else [("white", white), ("black", black), ("brown", brown)]
    if S["ground"] and not lift:
        low = lowest_under(parts, paws, s)
        if low < 0:
            log(f"rest stance lifted {-low * 1000:.1f} mm onto the floor")
            return design(plan, lift=-low)
    return d


def lowest_under(parts, paws, s):
    """The lowest height of the body surface under the paws (m): bisection down columns across each paw's footprint,
    which takes in the leg tubes' blend into the paws."""
    g = np.linspace(-1.3, 1.3, 9)
    X = np.array([(c[0] + a * r[0], c[1], c[2] + b * r[2]) for c, r in paws for a in g for b in g])
    X = X[shapes.field(parts, X) < 0]
    hi, lo = X[:, 1].copy(), X[:, 1] - 0.2 * s
    for _ in range(30):
        mid = (hi + lo) / 2
        inside = shapes.field(parts, np.column_stack([X[:, 0], mid, X[:, 2]])) < 0
        hi, lo = np.where(inside, mid, hi), np.where(inside, lo, mid)
    return float(hi.min())


def make_zones(d):
    """Colour zones from the preset's `zones`: [(name, piece), ...]; zone i is painted colours[i + 1], later zones
    over earlier ones. A piece is (kind, args...): ("or", p, q...) unions, ("and", p, q...) intersects, ("not", p).
    Kinds, in preset metres with the legs un-stretched, x mirrored (|x|) unless noted, negative inside:
      ("y<", v), ("y>", v), ("z<", v), ("z>", v), ("|x|<", v), ("|x|>", v)   half-spaces
      ("plane", n, at)             the side of a plane opposite its normal n (in y, z: n = (0, ny, nz))
      ("blob", c, r)               an ellipsoid region, one each side
      ("streak", [a, b, ...], w0, w1)   a band along the points (left side) put onto the surface, half-width w0
                                   tapering to w1
      ("stripe", [a, b, ...], w0, w1)   the same, with the line laid onto the surface every 4 mm: a narrow band
                                   over a curve stays whole
      ("part", name, margin)       the surface of one shape part (and `margin` around it)
      ("bib", {overrides})         the red fox's white face, throat and chest: top, curve, zface, wface, zchest,
                                   wchest, bottom (see the code for what each moves)
      ("nose",)                    the nose
      ("tail_tip", u, teeth, depth)   the tail beyond the fraction u of its length, with a torn edge
      ("tail_top", w)              the upper side of the tail (w: how far down the sides)
      ("ear", t0), ("ear_back", t0), ("ear_front", t0, rim)   the ears above the fraction t0 of their length, their
                                   backs, their fronts (rim 0..1 leaves that much of the edge out)
      ("ear_inside", margin)       the ear hollows
      ("leg_front", off)           the fronts of the legs and paws (ahead of the leg centre line + off)
      ("grow", piece, m)           a piece grown by m (shrunk if m < 0)
      ("tail_band", u0, u1)        a ring round the tail from the fraction u0 of its length to u1
      ("spots", {seed, gap, r, region, ring})   round spots spread evenly over `region` (a piece), `gap` apart
                                   centre to centre, radii drawn from r = (r0, r1); ring = {w, gaps, gap}: open rings
                                   (rosettes) of half-width w instead, broken by gaps = (g0, g1) gaps of half-angle gap
    ("inlay", {spots} or {line, w}, ...) is not painted: its spots, or stripes along `line` of half-width w = (w0, w1),
    are laid on as thin pieces (inlay_meshes). There a ring may be broken blotches round dots instead (ring = {...,
    blotches: (n0, n1), dots: (n0, n1)}: a jaguar's rosette), {fill_of: {spots}} fills another set's rings, a stripe
    with taper=True swells to w0 and is pointed at both ends, {band: (u0, u1)} rings the tail, and `lift` raises a
    set further off the body."""
    S, s, kl = d.S, d.s, d.S["leg_stretch"]
    tail = np.array(d.tail)
    tail_len = float(np.sum(np.linalg.norm(np.diff(tail, axis=0), axis=1)))
    tchain = Chain(tail, ["t"] * (len(tail) - 1), 0.01)

    def seg_dist(p, a, b):
        ab = b - a
        t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1)
        return np.linalg.norm(p - (a + t[:, None] * ab), axis=1), t

    def ev(pc, p, q, qm):
        kind, a = pc[0], pc[1:]
        if kind in ("or", "and"):
            return (np.minimum if kind == "or" else np.maximum).reduce([ev(x, p, q, qm) for x in a])
        if kind == "not":
            return -ev(a[0], p, q, qm)
        if kind in ("y<", "y>", "z<", "z>"):
            v = q[:, 1 if kind[0] == "y" else 2]
            return v - a[0] if kind[1] == "<" else a[0] - v
        if kind == "|x|<":
            return qm[:, 0] - a[0]
        if kind == "|x|>":
            return a[0] - qm[:, 0]
        if kind == "plane":
            n = np.asarray(a[0], float)
            return (qm - np.asarray(a[1], float)) @ (n / np.linalg.norm(n))
        if kind == "blob":
            c, r = np.asarray(a[0], float), np.asarray(a[1], float)
            return (np.linalg.norm((qm - c) / r, axis=1) - 1) * r.min()
        if kind in ("streak", "stripe"):
            if kind == "stripe":        # a point every 4 mm (preset) along the line, so the band hugs the surface
                line = np.array(a[0], float)
                line = resample(line, max(4, int(np.sum(np.linalg.norm(np.diff(line, axis=0), axis=1)) / 0.004)))
                pts = shapes.project(d.parts, np.array([d.P(x) for x in line]), 8)
            else:
                pts = shapes.project(d.parts, np.array([d.P(np.array(x, float)) for x in a[0]]), 8)
            pm = p * np.array([-1.0, 1, 1])
            pm = np.where(p[:, :1] < 0, pm, p)
            w0, w1 = a[1], a[2] if len(a) > 2 else a[1]
            seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
            cum = np.concatenate([[0.0], np.cumsum(seg)])
            best, u = np.full(len(p), np.inf), np.zeros(len(p))
            for i in range(len(pts) - 1):
                dist, t = seg_dist(pm, pts[i], pts[i + 1])
                better = dist < best
                best[better], u[better] = dist[better], (cum[i] + t[better] * seg[i]) / cum[-1]
            return best / s - (w0 + (w1 - w0) * u)
        if kind == "bib":
            b = dict(top=0.515, curve=0.25, zface=0.165, wface=0.4, zchest=0.215, wchest=0.06, bottom=0.185)
            b.update(a[0] if a else {})
            x, y, z = qm[:, 0], q[:, 1], q[:, 2]
            face = util.smoothstep(0.40, 0.48, y)          # face above, throat and chest below, blended
            top = y - (b["top"] + b["curve"] * x * x - 1.0 * np.maximum(0.0, 0.29 - z))
            back = face * b["zface"] + (1 - face) * (b["zchest"] + 0.06 * util.smoothstep(0.42, 0.25, y)) - z
            side = x - (face * b["wface"] + (1 - face) * (b["wchest"] + 0.05 * util.smoothstep(0.2, 0.44, y)))
            return np.maximum.reduce([top, back, side, b["bottom"] - y])
        if kind == "nose":
            return d.nose.fn(p) / s - 0.0015
        if kind == "tail_tip":
            u, teeth, depth = a
            ta, tb = tail[-3], tail[-1]
            axis = (tb - ta) / np.linalg.norm(tb - ta)
            r = p - ta
            ang = np.arctan2(r @ np.cross(axis, [1.0, 0, 0]), r[:, 0]) / (2 * np.pi)
            tip = (u + zigzag(ang + 0.1, teeth, depth)) - tchain.arc(p) / tail_len
            return np.where(p[:, 2] < tail[0][2], tip, 1.0)
        if kind == "tail_top":
            best, up = np.full(len(p), np.inf), np.zeros(len(p))
            for i in range(len(tail) - 1):
                dist, t = seg_dist(p, tail[i], tail[i + 1])
                c = tail[i] + t[:, None] * (tail[i + 1] - tail[i])
                better = dist < best
                best[better], up[better] = dist[better], (p[better, 1] - c[better, 1]) / dist[better].clip(1e-9)
            along = tchain.arc(p) / tail_len
            return np.maximum(-a[0] - up, np.where((p[:, 2] < tail[0][2]) & (along > 0.02), -1.0, 1.0))
        if kind in ("ear", "ear_back", "ear_front"):
            er0, er1 = S["ear_r"]
            if S["ear_round"]:          # as wide at the round top as the ear itself
                er1 = er0 * 0.85
            out = np.full(len(p), 1.0)
            for (base, tip), ref in zip(d.ears, d.ear_refs):
                ax = tip - base
                t = ((p - base) @ ax) / (ax @ ax)
                foot = base + np.clip(t, 0, 1)[:, None] * ax
                rt = er0 + (er1 - er0) * np.clip(t, 0, 1)
                f = np.maximum(np.linalg.norm(p - foot, axis=1) / s - rt - 0.01, a[0] - t)
                n = ref - ax * (ref @ ax) / (ax @ ax)          # the ear's facing, square to its length
                fwd = ((p - foot) @ (n / np.linalg.norm(n))) / s
                if kind == "ear_back":
                    f = np.maximum(f, fwd)
                elif kind == "ear_front":                      # a[1]: how much of a rim to leave, 0..1
                    f = np.maximum(f, a[1] * rt * S["ear_squash"] - fwd)
                out = np.minimum(out, f)
            return out
        if kind == "part":
            # a part, or both sides' ("ear": ear.L and ear.R)
            return np.minimum.reduce([x.fn(p) for x in d.parts if x.name in (a[0], a[0] + ".L", a[0] + ".R")]) \
                / s - a[1]
        if kind == "ear_inside":
            return np.minimum.reduce([h.fn(p) for h in d.hollows]) / s - a[0]
        if kind == "leg_front":
            (hf, zf), (hh, zh) = LEG_AXES
            return np.where(q[:, 2] > 0, np.interp(q[:, 1], hf, zf), np.interp(q[:, 1], hh, zh)) + a[0] - q[:, 2]
        if kind == "grow":
            return ev(a[0], p, q, qm) - a[1]
        if kind == "inlay":             # laid on as separate pieces (inlay_meshes), not painted
            return np.ones(len(p))
        if kind == "tail_band":
            u = tchain.arc(p) / tail_len
            return np.where(p[:, 2] < tail[0][2], np.maximum(a[0] - u, u - a[1]) * tail_len / s, 1.0)
        if kind == "spots":
            C, U, W, rad, w, gaps = spot_set(a[0])
            out = np.full(len(p), np.inf)
            for i in range(len(C)):
                r = p - C[i]
                dist = np.linalg.norm(r, axis=1)
                if w is None:
                    out = np.minimum(out, dist - rad[i])
                    continue
                f = np.abs(dist - rad[i]) - w
                th = np.arctan2(r @ W[i], r @ U[i])
                for g, h in gaps[i]:          # a gap: the ring ends there in round caps
                    gap = np.abs((th - g + np.pi) % (2 * np.pi) - np.pi) < h
                    ends = [np.linalg.norm(p - (C[i] + rad[i] * (np.cos(g + e) * U[i] + np.sin(g + e) * W[i])),
                                           axis=1) for e in (-h, h)]
                    f = np.where(gap, np.minimum(*ends) - w, f)
                out = np.minimum(out, f)
            return out / s
        raise ValueError(f"unknown zone piece {kind}")

    def frames(p):
        q = (p - np.array([0.0, d.lift, 0.0])) / s if d.lift else p / s
        q[:, 1] = unwarp_y(q[:, 1], kl)
        q[:, 2] = unwarp_z(q[:, 2], S["body_stretch"])
        qm = q * np.array([-1.0, 1, 1])
        qm = np.where(q[:, :1] < 0, qm, q)
        return q, qm

    cache = {}

    def spot_set(o):
        """Centres spread evenly over the region (a Poisson-disc draw on the body mesh, d.surface, which build() sets
        before painting), each with its radius, surface frame and, for rings, its gaps. Drawn once per piece."""
        key = id(o)
        if key in cache:
            return cache[key]
        o = dict(dict(seed=1, gap=0.05, r=(0.01, 0.01), region=None, ring=None), **o)
        rng = np.random.default_rng(o["seed"])
        V, F = d.surface
        e1, e2 = V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]
        A = np.linalg.norm(np.cross(e1, e2), axis=1)
        D = o["gap"] * s
        n = int(10 * A.sum() / 2 / (D * D))
        t = rng.choice(len(F), n, p=A / A.sum())
        u, v = rng.random(n), rng.random(n)
        flip = u + v > 1
        u[flip], v[flip] = 1 - u[flip], 1 - v[flip]
        X = V[F[t, 0]] + u[:, None] * e1[t] + v[:, None] * e2[t]
        if o["region"] is not None:
            X = X[ev(o["region"], X, *frames(X)) < 0]
        keep = np.empty((0, 3))
        for x in X:
            if not len(keep) or np.min(np.sum((keep - x) ** 2, axis=1)) > D * D:
                keep = np.vstack([keep, x])
        C = shapes.project(d.parts, keep, 8)
        N = shapes.normals(d.parts, C)
        U = np.cross(N, np.where(np.abs(N[:, :1]) < 0.9, [[1.0, 0, 0]], [[0, 1.0, 0]]))
        U /= np.linalg.norm(U, axis=1, keepdims=True)
        rad = rng.uniform(*o["r"], len(C)) * s
        gaps = []
        if o["ring"]:
            w, (g0, g1), half = o["ring"]["w"] * s, o["ring"]["gaps"], o["ring"]["gap"]
            for _ in range(len(C)):
                k = int(rng.integers(g0, g1 + 1))
                g = rng.uniform(0, 2 * np.pi) + np.arange(k) * 2 * np.pi / max(k, 1) + rng.uniform(-0.4, 0.4, k)
                gaps.append([(a, half * rng.uniform(0.7, 1.3)) for a in g])
        log(f"spots: {len(C)} (seed {o['seed']})")
        cache[key] = (C, U, np.cross(N, U), rad, o["ring"]["w"] * s if o["ring"] else None, gaps)
        return cache[key]

    def field(piece):
        def fn(p):
            return ev(piece, p, *frames(p)) * s
        return fn
    d.spot_set = spot_set

    def inlays_of(pc):
        return list(pc[1:]) if pc[0] == "inlay" else \
            [o for x in pc[1:] for o in inlays_of(x)] if pc[0] == "or" else []
    d.inlays = [(i + 1, o) for i, (name, piece) in enumerate(S["zones"]) for o in inlays_of(piece)]
    return [(name, field(piece)) for name, piece in S["zones"]]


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


def untangle(V, F, parts, rounds=8):
    """Decimation can leave triangles folded over in tight creases (a notch or crease in the shading): move the corners
    of every triangle facing against the surface, and their neighbours, to the middle of their ring and back onto the
    surface, until none is left."""
    V = V.copy()
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    E = np.concatenate([E, E[:, ::-1]])
    cnt = np.bincount(E[:, 0], minlength=len(V)).astype(float).clip(1)
    first = None
    for r in range(rounds):
        a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
        fn = np.cross(b - a, c - a)
        fn /= np.linalg.norm(fn, axis=1, keepdims=True).clip(1e-12)
        bad = np.einsum("ij,ij->i", fn, shapes.normals(parts, (a + b + c) / 3)) < -0.3
        first = int(bad.sum()) if first is None else first
        if not bad.any():
            break
        sel = np.zeros(len(V), bool)
        sel[F[bad].ravel()] = True
        late = r >= rounds // 2
        if not late:
            sel[E[sel[E[:, 0]], 1]] = True
        acc = np.zeros_like(V)
        np.add.at(acc, E[:, 0], V[E[:, 1]])
        # back onto the surface at first; a fold that keeps coming back sits in a crease too tight to mesh: round it
        V[sel] = acc[sel] / cnt[sel, None] if late else shapes.project(parts, acc[sel] / cnt[sel, None], 4)
    log(f"untangled {first} folded triangles, {int(bad.sum())} left")
    return V


def refine(V, F, M, near, project):
    """Split every edge with an end in `near` (bool per vertex) at its midpoint, moved onto the surface by `project`,
    and each triangle into 2, 3 or 4 to match (an edge is split once for both its triangles: no cracks)."""
    nF = len(F)
    E = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
    key, inv = np.unique(E[:, 0] * len(V) + E[:, 1], return_inverse=True)
    split = np.zeros(len(key), bool)
    split[inv] = near[E[:, 0]] | near[E[:, 1]]
    mid = np.full(len(key), -1)
    mid[split] = len(V) + np.arange(split.sum())
    a, b = key[split] // len(V), key[split] % len(V)
    V = np.concatenate([V, project((V[a] + V[b]) / 2)])
    m = mid[inv].reshape(3, nF).T
    F2, M2 = [], []
    for f, ms, mat in zip(F, m, M):
        k = int((ms >= 0).sum())
        if k == 0:
            F2.append(f)
            M2.append(mat)
            continue
        # turn the triangle so the split edges come first: (v0 v1) split, then (v1 v2)
        r = next(r for r in range(3) if ms[r] >= 0 and (k == 1 or ms[(r + 1) % 3] >= 0 or k == 3))
        v0, v1, v2 = f[r], f[(r + 1) % 3], f[(r + 2) % 3]
        m0, m1, m2 = ms[r], ms[(r + 1) % 3], ms[(r + 2) % 3]
        tris = {1: [(v0, m0, v2), (m0, v1, v2)],
                2: [(m0, v1, m1), (v0, m0, m1), (v0, m1, v2)],
                3: [(v0, m0, m2), (m0, v1, m1), (m2, m1, v2), (m0, m1, m2)]}[k]
        F2 += tris
        M2 += [mat] * len(tris)
    return V, np.array(F2, dtype=F.dtype), np.array(M2, dtype=M.dtype)


INLAY_LIFT = 0.0004     # how far inlaid spots stand off the body mesh (preset m)


def inlay_meshes(d, V, F, W, sets):
    """The inlay zones' spots, rings and stripes as thin pieces laid just off the painted body (V, F), so their edges
    stay round and clean whatever triangles lie under them. Spots and rings are drawn in their spot's tangent plane,
    stripes as ribbons along their line; every vertex is cast onto the body mesh along the surface normal and lifted
    INLAY_LIFT, and takes the skin weights of the body triangle under it, so it moves with the surface.
    Each piece is raised further where the body's triangles would poke through its own. A set {pad: {...}} is the
    nose pad (see nose_pad), raised into a cushion whose rim lies on the surface.
    sets: [(material, set)]. Returns [(V, F, N, M, W)], one per set."""
    from mathutils.bvhtree import BVHTree
    s = d.s
    tree = BVHTree.FromPolygons([tuple(v) for v in V.tolist()], F.tolist())
    step = 0.006 * s
    d.fill_tops = {}
    bary = np.array([[1, 1, 1], [3, 3, 0], [0, 3, 3], [3, 0, 3], [4, 1, 1], [1, 4, 1], [1, 1, 4]]) / 6.0

    def clearance(Vs, Fi, Ns):
        """How far each vertex must rise for no body triangle to poke through the pieces' triangles."""
        P = np.einsum("kj,fjd->fkd", bary, Vs[Fi]).reshape(-1, 3)
        Nn = np.einsum("kj,fjd->fkd", bary, Ns[Fi]).reshape(-1, 3)
        Nn /= np.linalg.norm(Nn, axis=1, keepdims=True)
        up, hits = np.zeros(len(P)), []
        for i, (p, n) in enumerate(zip(P, Nn)):         # a sample under the body leaves it going out
            hit, fno, _, dist = tree.ray_cast(Vector(p), Vector(n), 0.004 * s)
            if hit is not None and (not d.S["inlay_faces"] or fno.dot(Vector(n)) > 0):
                hits.append((i, hit, dist))
        if hits:
            idx = np.array([h[0] for h in hits])
            out_ = np.einsum("ij,ij->i", shapes.normals(d.parts, np.array([h[1] for h in hits])), Nn[idx]) > 0
            up[idx[out_]] = np.array([h[2] for h in hits])[out_]
        need = np.zeros(len(Vs))
        np.maximum.at(need, Fi.ravel(), np.repeat(up.reshape(len(Fi), -1).max(1), 3))
        return need

    def cast(P, Nc):
        """Points onto the body mesh along -Nc; their skin weights from the triangle hit."""
        Q, Wq = [], []
        for p, n_c in zip(P, Nc):
            hit, _, f, dist = tree.ray_cast(Vector(p + n_c * 0.02 * s), Vector(-n_c), 0.06 * s)
            if hit is None or (d.S["inlay_faces"] and dist > 0.035 * s):      # (a far hit: past an outline)
                # the nearest point of the body mesh to the shape's surface
                hit, _, f, _ = tree.find_nearest(Vector(shapes.project(d.parts, p[None, :], 8)[0]))
                q = np.array(hit)
            else:
                q = np.array(hit)
            a, b, c = V[F[f]]
            uv = np.linalg.lstsq(np.stack([b - a, c - a], 1), q - a, rcond=None)[0]
            bw = np.array([1 - uv.sum(), uv[0], uv[1]]).clip(0, 1)
            Q.append(q)
            Wq.append(bw / bw.sum() @ W[F[f]])
        return np.array(Q), np.array(Wq)

    def disc(c, u, v, r):
        """A round spot: a fan from its centre c in the plane of u, v."""
        m = max(12, int(2 * np.pi * r / step))
        th = np.linspace(0, 2 * np.pi, m, endpoint=False)
        pts = [c]
        for a in th:
            q = r * np.array([np.cos(a), np.sin(a)])
            pts.append(c + q[0] * u + q[1] * v)
        return np.array(pts), np.tile(np.cross(u, v), (len(pts), 1)), [(0, 1 + j, 1 + (j + 1) % m) for j in range(m)]

    def half_disc(c, r, e_out, e_back, i_out, i_in, pts, tris):
        """A round cap: a fan from c over the half disc of radius r between the points i_out (c + r e_out) and i_in
        (c - r e_out), bulging toward e_back."""
        c0 = len(pts)
        pts.append(c)
        fan = [i_out]
        for ph in np.linspace(0, np.pi, 6)[1:-1]:
            pts.append(c + r * (np.cos(ph) * e_out + np.sin(ph) * e_back))
            fan.append(len(pts) - 1)
        fan.append(i_in)
        tris += [(c0, fan[q], fan[q + 1]) for q in range(len(fan) - 1)]

    out = []
    for mat, o in sets:
        pieces = []             # (3D points in the plane or along the line, their cast normals, triangles)
        if "pad" in o:          # the nose: a rounded-triangle pad, drawn in the tangent plane at the muzzle tip
            pd = o["pad"]
            hit = tree.ray_cast(Vector(d.P(np.array([0, pd.get("y", 0.515), 1.0]))), Vector((0, 0, -1)))[0]
            c = np.array(hit)
            n_c = shapes.normals(d.parts, c[None, :])[0]
            uy = np.array([0, 1.0, 0]) - n_c * n_c[1]
            uy /= np.linalg.norm(uy)
            ux = np.cross(uy, n_c)
            w, h, dp = np.array(pd["r"], float) * s
            rho, m = np.array([0, 0.25, 0.45, 0.62, 0.76, 0.87, 0.95, 1.0]), 20
            pts, H = [c], [dp]
            for r_ in rho[1:]:
                for j in range(m):
                    x, y = r_ * np.cos(2 * np.pi * j / m), r_ * np.sin(2 * np.pi * j / m)
                    pts.append(c + w * x * (1 + pd.get("taper", 0.25) * y) * ux + h * y * uy)
                    H.append(dp * np.sqrt(max(0.0, 1 - r_ * r_)))
            tris = [(0, 1 + j, 1 + (j + 1) % m) for j in range(m)]
            for k in range(len(rho) - 2):
                for j in range(m):
                    a, b = 1 + k * m + j, 1 + k * m + (j + 1) % m
                    tris += [(a, a + m, b + m), (a, b + m, b)]
            pieces.append((np.array(pts), np.tile(n_c, (len(pts), 1)), tris, np.array(H)))
        elif "band" in o:       # a ring round the tail between the fractions band = (u0, u1) of its length
            tl = np.array(d.tail)
            seg = np.linalg.norm(np.diff(tl, axis=0), axis=1)
            cum = np.concatenate([[0.0], np.cumsum(seg)])
            n, rows = 24, max(3, int((o["band"][1] - o["band"][0]) * cum[-1] / (0.006 * s)) + 1)
            pts, nrm = [], []
            def at(u):
                return np.array([np.interp(np.clip(u, 0, 1) * cum[-1], cum, tl[:, k]) for k in range(3)])

            for u in np.linspace(*o["band"], rows):     # rows square to the tail's smoothed line, so none splay
                c = at(u)
                t = at(u + 0.04) - at(u - 0.04)
                t /= np.linalg.norm(t)
                e1 = np.cross(t, [1.0, 0, 0])
                e1 /= np.linalg.norm(e1)
                for th in np.linspace(0, 2 * np.pi, n, endpoint=False):
                    dd = np.cos(th) * e1 + np.sin(th) * np.cross(t, e1)
                    pts.append(c + dd * 0.045 * s)
                    nrm.append(dd)
            tris = []
            for r in range(rows - 1):
                for j in range(n):
                    a, b = r * n + j, r * n + (j + 1) % n
                    tris += [(a, b, b + n), (a, b + n, a + n)]
            pieces.append((np.array(pts), np.array(nrm), tris))
        elif "line" in o:         # a stripe: a ribbon, mirrored to the right side (joined across the middle)
            w0, w1 = o["w"]
            line = np.array(o["line"], float)
            sides = [line]
            if abs(line[0][0]) < 1e-9 and np.abs(line[:, 0]).max() > 1e-9:
                sides = [np.concatenate([line[::-1] * [-1, 1, 1], line[1:]])]
            elif np.abs(line[:, 0]).max() > 1e-9:
                sides = [line, line * [-1, 1, 1]]
            for L in sides:
                seg = np.linalg.norm(np.diff(L, axis=0), axis=1)
                every = 0.008 if o.get("taper") else 0.005      # preset metres between points along the line
                C = shapes.project(d.parts, np.array([d.P(x) for x in resample(L, max(4, int(seg.sum() / every)))]), 8)
                arc = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
                u = ua = arc / arc[-1]
                if len(sides) == 1 and L is not line:       # joined: widest in the middle
                    u = np.abs(2 * u - 1)
                wd = (w0 + (w1 - w0) * u) * s
                if o.get("taper"):      # a band swelling to w0 and pointed at both ends
                    wd = w0 * s * np.maximum(np.sin(np.pi * ua), 0.12) ** 0.7
                N = shapes.normals(d.parts, C)
                t = np.gradient(C, axis=0)
                b = np.cross(N, t)
                b /= np.linalg.norm(b, axis=1, keepdims=True)
                k = len(C)
                pts = list(C + b * wd[:, None]) + list(C - b * wd[:, None])
                nrm = list(N) + list(N)
                tris = []
                if o.get("taper") or o.get("mid"):      # a wide band: a middle row too, to follow the surface across
                    pts += list(C)
                    nrm += list(N)
                    for j in range(k - 1):
                        a_, m_ = j, 2 * k + j
                        tris += [(a_, a_ + 1, m_ + 1), (a_, m_ + 1, m_), (m_, m_ + 1, k + j + 1), (m_, k + j + 1, k + j)]
                for j in range(k - 1 if not (o.get("taper") or o.get("mid")) else 0):
                    tris += [(j, j + 1, k + j + 1), (j, k + j + 1, k + j)]
                for j, sign in ((0, -1.0), (k - 1, 1.0)):
                    n0 = len(pts)
                    tn = t[j] / np.linalg.norm(t[j])
                    half_disc(C[j], wd[j], b[j], sign * tn, j, k + j, pts, tris)
                    nrm += [N[j]] * (len(pts) - n0)
                pieces.append((np.array(pts), np.array(nrm), tris))
        elif "fill_of" in o:    # the insides of another set's rings, reaching just under them
            C, U, Wt, rad, w, gaps = d.spot_set(o["fill_of"])
            pieces = [disc(C[i], U[i], Wt[i], rad[i] - 0.8 * w) for i in range(len(C))]
        else:
            C, U, Wt, rad, w, gaps = d.spot_set(o)
            brng = np.random.default_rng(o.get("seed", 1) + 7919)
            for i in range(len(C)):
                r, n_c = rad[i], np.cross(U[i], Wt[i])
                to3 = lambda q: C[i] + q[0] * U[i] + q[1] * Wt[i]       # noqa: E731
                if w is None:       # a disc: a fan from its centre
                    pieces.append(disc(C[i], U[i], Wt[i], r))
                    continue
                if "blotches" in o["ring"]:     # a jaguar's rosette: a broken ring of blotches round 1 to 3 dots,
                    tops = d.fill_tops.get(id(o))   # laid over its fill
                    top = tops[i] if tops else 0.0
                    b0, b1 = o["ring"]["blotches"]
                    k = int(brng.integers(b0, b1 + 1))
                    rot = brng.uniform(0, 2 * np.pi)
                    for j in range(k):          # each an arc along the ring 2 to 3 times as long as wide, small
                        a0 = rot + (j + brng.uniform(-0.12, 0.12)) * 2 * np.pi / k      # uneven gaps between
                        hl = np.pi * r / k * brng.uniform(0.74, 0.9)
                        rc, hb = r * brng.uniform(0.97, 1.03), np.clip(hl / brng.uniform(2.2, 2.9), 0.8 * w, 1.4 * w)
                        m = max(12, int(2 * np.pi * math.sqrt((hl * hl + hb * hb) / 2) / (1.1 * step)))
                        pts = [to3(rc * np.array([np.cos(a0), np.sin(a0)]))]
                        for ph in np.linspace(0, 2 * np.pi, m, endpoint=False):
                            rr, aa = rc + hb * np.sin(ph), a0 + hl * np.cos(ph) / rc
                            pts.append(to3(rr * np.array([np.cos(aa), np.sin(aa)])))
                        pieces.append((np.array(pts), np.tile(n_c, (m + 1, 1)),
                                       [(0, 1 + q, 1 + (q + 1) % m) for q in range(m)], np.full(m + 1, top)))
                    d0, d1 = o["ring"]["dots"]
                    for _ in range(int(brng.integers(d0, d1 + 1))):
                        rho, ang = brng.uniform(0.0, 0.45) * (r - w), brng.uniform(0, 2 * np.pi)
                        pc = disc(to3(rho * np.array([np.cos(ang), np.sin(ang)])), U[i], Wt[i],
                                  brng.uniform(0.13, 0.2) * r)
                        pieces.append(pc + (np.full(len(pc[0]), top),))
                    continue
                # a ring: arcs between its gaps, each a strip R - w .. R + w with round caps
                g = sorted(gaps[i])
                arcs = [(0.0, 2 * np.pi, False)] if not g else \
                    [(g[k][0] + g[k][1], g[(k + 1) % len(g)][0] - g[(k + 1) % len(g)][1]
                      + (2 * np.pi if k + 1 == len(g) else 0.0), True) for k in range(len(g))]
                for a0, a1, capped in arcs:
                    if a1 - a0 < 0.2:
                        continue
                    n = max(4, int((a1 - a0) * r / step))
                    th = np.linspace(a0, a1, n + 1) if capped else np.linspace(a0, a1, n, endpoint=False)
                    er = [np.array([np.cos(a), np.sin(a)]) for a in th]
                    k = len(th)
                    # three rows (inner edge, middle, outer edge), every one cast: the stroke never sinks
                    pts = [to3(e * (r - w)) for e in er] + [to3(e * r) for e in er] + [to3(e * (r + w)) for e in er]
                    tris = []
                    for row in (0, k):
                        for j in range(k if not capped else k - 1):
                            a, b = row + j, row + (j + 1) % k
                            tris += [(a, k + a, k + b), (a, k + b, b)]
                    if capped:
                        for j, sign in ((0, -1.0), (k - 1, 1.0)):
                            tdir = sign * np.array([-np.sin(th[j]), np.cos(th[j])])
                            half_disc(to3(er[j] * r), w, to3(er[j]) - C[i], to3(tdir) - C[i], 2 * k + j, j, pts,
                                      tris)
                    pieces.append((np.array(pts), np.tile(n_c, (len(pts), 1)), tris))
        Vs, Ws, Ns, T, top, dropped = [], [], [], [], 0.0, 0
        for P, Nc, tris, *H in pieces:
            q, wq = cast(P, Nc)
            nq = shapes.normals(d.parts, q)
            f = np.array(tris, dtype=np.int64)
            fn = np.cross(q[f[:, 1]] - q[f[:, 0]], q[f[:, 2]] - q[f[:, 0]])     # every triangle facing out
            flip = np.einsum("ij,ij->i", fn, nq[f].mean(1)) < 0
            f[flip] = f[flip][:, ::-1]
            if H:
                q = q + nq * H[0][:, None]
            up = clearance(q, f, nq)
            if "fill_of" in o:          # how high each fill lies, for its rosette to lie over it
                d.fill_tops.setdefault(id(o["fill_of"]), []).append(INLAY_LIFT * s + 1.25 * up.max())
            if not ({"line", "band", "pad"} & set(o)) and up.max() > 0.0015 * s:
                dropped += 1            # a spot across a crease: left out rather than raised off the body
                continue
            top = max(top, up.max())
            T.append(f + sum(len(x) for x in Vs))
            Vs.append(q + nq * (INLAY_LIFT * s * o.get("lift", 1.0) + 1.25 * up)[:, None])
            Ws.append(wq)
            Ns.append(nq)
        Vs, Ws, Ns, Fi = np.concatenate(Vs), np.concatenate(Ws), np.concatenate(Ns), np.concatenate(T)
        if "pad" in o:          # shaded as a cushion, not as the body under it
            fn = np.cross(Vs[Fi[:, 1]] - Vs[Fi[:, 0]], Vs[Fi[:, 2]] - Vs[Fi[:, 0]])
            Ns = np.zeros_like(Vs)
            for k in range(3):
                np.add.at(Ns, Fi[:, k], fn)
            Ns /= np.linalg.norm(Ns, axis=1, keepdims=True)
        log(f"inlay: {len(pieces) - dropped} pieces ({dropped} left out), {len(Fi)} triangles, raised up to "
            f"{top * 1000:.1f} mm")
        out.append((Vs, Fi, Ns, np.full(len(Fi), mat), Ws))
    return out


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
    if S["untangle"]:
        V = untangle(V, F, d.parts)
    Vsurf, Fsurf = V.copy(), F.copy()
    d.surface = (Vsurf, Fsurf)          # spots are spread over this
    Mi = np.zeros(len(F), dtype=np.int64)
    zone_mats = [z[0] for z in d.zones]
    for i, (name, fn) in enumerate(d.zones):
        if name in S["fine_zones"]:     # a thin marking: split the triangles along it first so its edge runs clean
            for near in (0.01, 0.005):
                V, F, Mi = refine(V, F, Mi, fn(V) < near * s, lambda q: shapes.project(d.parts, q, 2))
        if name in S["sharp_zones"]:    # split only the edges the zone's edge crosses, down to that length
            ml, tol = (S["sharp_zones"][name], None) if np.isscalar(S["sharp_zones"][name]) else S["sharp_zones"][name]
            V, F, Mi = refine_edge(V, F, Mi, fn, lambda q: shapes.project(d.parts, q, 2), min_len=ml * s,
                                   tol=tol and tol * s)
        V, F, Mi = patterns.paint(V, F, Mi, fn(V), i + 1, project=lambda q: shapes.project(d.parts, q, 2))
    N = shapes.normals(d.parts, V)
    log(f"zones painted: {len(F)} triangles")

    # eyes: inserted glossy domes with a painted highlight
    e = S["eye"]
    eyes_V, eyes_F, eyes_N, eyes_M = [], [], [], []
    base = len(zone_mats) + 1
    for side in (1, -1):
        at = d.P(np.array(e["at"], float) * np.array([side, 1, 1]))
        surf = shapes.project(d.parts, at[None, :], 8)[0]
        n = shapes.normals(d.parts, surf[None, :])[0]
        c = surf - n * e["r"] * s * e["sink"]
        hl = np.array(e["highlight"], float)
        hl /= np.linalg.norm(hl)
        # a dome facing out of the head (its back half would be buried), the highlight painted on as a zone
        Ve, Fe, Ne = shapes.dome(c, e["r"] * s, n, rings=11, segments=24, extent=2.0)
        Me = np.full(len(Fe), base)
        if S["iris"]:           # an iris round a pupil, both centred on the eye's axis
            for a, mat in ((S["iris"][1], base + 2), (S["iris"][2], base)):
                Ve, Fe, Me = patterns.paint(Ve, Fe, Me, math.cos(a) - ((Ve - c) / (e["r"] * s)) @ n, mat)
        Ve, Fe, Me = patterns.paint(Ve, Fe, Me, math.cos(e["cap"]) - ((Ve - c) / (e["r"] * s)) @ hl, base + 1)
        Ne = np.concatenate([Ne, (Ve[len(Ne):] - c) / (e["r"] * s)])
        eyes_F.append(Fe + len(V) + sum(len(v) for v in eyes_V))
        eyes_V.append(Ve)
        eyes_N.append(Ne / np.linalg.norm(Ne, axis=1, keepdims=True))
        eyes_M.append(Me)
    W = rig.skin(d.parts, V, d.bone_names, S["sigma"] * s)
    n_eyes = sum(len(v) for v in eyes_V)
    extra = [("iris", S["iris"][0])] if S["iris"] else []      # materials after the eye's: (name, hex)
    sets = list(getattr(d, "inlays", []))
    if S["nose_pad"]:
        pd = S["nose_pad"]
        sets.append((zone_mats.index(pd["zone"]) + 1 if "zone" in pd else base + 2 + len(extra), {"pad": pd}))
        if "zone" not in pd:
            extra.append(("nose", pd["hex"]))
    inl = inlay_meshes(d, V, F, W, sets) if sets else []
    for k, (Vi, Fi, Ni, Mk, Wi) in enumerate(inl):
        eyes_F.append(Fi + len(V) + n_eyes + sum(len(x[0]) for x in inl[:k]))
    V_all = np.concatenate([V] + eyes_V + [x[0] for x in inl])
    F_all = np.concatenate([F] + eyes_F)
    M_all = np.concatenate([Mi] + eyes_M + [x[3] for x in inl])
    N_all = np.concatenate([N] + eyes_N + [x[2] for x in inl])
    hexes = [c["hex"] for c in plan["colours"]]
    mats = [materials.vinyl(f"{sid}.{name}", h) for name, h in zip(["body"] + zone_mats, hexes)]
    mats += [materials.eye(f"{sid}.eye"), materials.vinyl(f"{sid}.eye.highlight", "#ffffff")]
    mats += [materials.vinyl(f"{sid}.{name}", h) for name, h in extra]
    body = shapes.mesh_object(f"{sid}.body", V_all, F_all, M_all, N_all, mats, coll)

    # rig and skin
    arm = rig.make_armature(sid, d.bones, coll)
    We = np.zeros((n_eyes, len(d.bone_names)))
    We[:, d.bone_names.index("head")] = 1
    Wb = rig.bind(body, arm, np.concatenate([W, We] + [x[4] for x in inl]), d.bone_names)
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

    m = Model()
    m.design, m.armature, m.body, m.outline, m.meshes = d, arm, body, shell_obj, meshes
    m.rest_V = V_all
    m.skin = (V, Wb[:len(V)])      # the body's rest vertices and bound weights, to measure posed points
    m.speeds = {}
    m.actions = {}
    make_clips(m)
    log(f"{sid} built in {time.time() - t0:.1f} s")
    return m


# ---------------------------------------------------------------- posing

class Poser:
    def __init__(self, arm):
        sk = self.skel = anim.Skeleton(arm)
        self.rest = {}
        for leg, (bones, parent) in LEGS.items():
            up, lo, ft, toe = bones
            A, B, C = sk.rest_head(up), sk.rest_head(lo), sk.rest_head(ft)
            D, E = sk.rest_head(toe), sk.rest_tail(toe)
            ac = (C - A).normalized()
            pole = (B - A) - ac * (B - A).dot(ac)
            self.rest[leg] = dict(D=D, foot=(C - D).normalized(), toe=(E - D).normalized(), pole=pole.normalized(),
                                  parent=parent)
        self.miss = {}
        self.clip = ""

    def solve(self, body, feet):
        sk = self.skel
        basis = dict(body)
        P = sk.fk(basis)
        targets = {}
        drop = 0.0
        for leg, (bones, parent) in LEGS.items():
            r = self.rest[leg]
            f = feet.get(leg, {})
            D = Vector(bl(f["at"])) if "at" in f else r["D"] + Vector(bl(f.get("d", (0, 0, 0))))
            targets[leg] = D
            # a paw farther from its hip or shoulder than the straight leg plus foot can reach: dip the body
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
        for leg, (bones, parent) in LEGS.items():
            r = self.rest[leg]
            f = feet.get(leg, {})
            D = targets[leg]
            flex = f.get("flex", 0.0)
            foot = Matrix.Rotation(flex, 3, Vector((1, 0, 0))) @ r["foot"]
            toe = Matrix.Rotation(flex + f.get("curl", 0.0), 3, Vector((1, 0, 0))) @ r["toe"]
            Q = P[parent].to_3x3() @ sk.rest[parent].to_3x3().inverted()
            err = anim.solve_leg(sk, P, basis, bones, D, foot, toe, Q @ r["pole"])
            key = f"{self.clip} {leg}"
            self.miss[key] = max(self.miss.get(key, 0.0), err)
        return basis, P

    # body helpers
    def body(self, hips=(0, 0, 0), hips_rot=(0, 0, 0), spine=((0, 0, 0),) * 3, neck=((0, 0, 0),) * 2,
             head=(0, 0, 0), jaw=0.0, ears=((0, 0, 0), (0, 0, 0)), tail=((0, 0, 0),) * TAIL_BONES):
        sk = self.skel
        b = {}
        rest_rot = sk.rest["hips"].to_3x3()
        b["hips"] = Matrix.Translation(rest_rot.inverted() @ Vector(bl(hips))) @ sk.pyr("hips", *hips_rot)
        for name, a in zip(["spine.1", "spine.2", "chest"], spine):
            b[name] = sk.pyr(name, *a)
        for name, a in zip(["neck.1", "neck.2"], neck):
            b[name] = sk.pyr(name, *a)
        b["head"] = sk.pyr("head", *head)
        b["jaw"] = sk.pyr("jaw", jaw)
        for name, a in zip(["ear.L", "ear.R"], ears):
            b[name] = sk.pyr(name, *a)
        for i, a in enumerate(tail):
            b[f"tail.{i + 1}"] = sk.pyr(f"tail.{i + 1}", *a)
        return b

    def point(self, P, bone, rest_point):
        """Where a rest-pose point carried by `bone` is in pose P (Blender vector)."""
        sk = self.skel
        return P[bone] @ (sk.rest[bone].inverted() @ Vector(bl(rest_point)))


def tail_wave(t, period, amp_yaw, amp_pitch=0.0, lag=0.12, bias=(0.0, 0.0)):
    out = []
    for i in range(TAIL_BONES):
        k = (i + 1) / TAIL_BONES
        out.append((bias[0] + amp_pitch * k * math.sin(2 * math.pi * (t / period - i * lag)),
                    bias[1] + amp_yaw * (0.4 + k) * math.sin(2 * math.pi * (t / period - i * lag)), 0.0))
    return out


def smooth_pulse(t, a, b, ramp):
    """0 before a, eases to 1 over `ramp`, holds, eases back to 0 ending at b."""
    if t <= a or t >= b:
        return 0.0
    return min(util.ease((t - a) / ramp), util.ease((b - t) / ramp))


def make_clips(m):
    d = m.design
    s = d.s
    po = Poser(m.armature)
    S = d.S
    arm = m.armature
    clips = {}

    po.clip = "Idle"
    # Idle: breathing, a slow tail sway, an ear flick each side, small head moves
    n = int(CLIPS["Idle"] * FPS)
    fr = []
    for f in range(n + 1):
        t = f / FPS
        br = math.sin(2 * math.pi * t / 2.0)
        env = smooth_pulse(t, 0.0, CLIPS["Idle"], 0.6)
        ears = ((-0.35 * smooth_pulse(t, 1.1, 1.5, 0.12), 0, -0.15 * smooth_pulse(t, 1.1, 1.5, 0.12)),
                (-0.35 * smooth_pulse(t, 2.9, 3.3, 0.12), 0, 0.15 * smooth_pulse(t, 2.9, 3.3, 0.12)))
        body = po.body(hips=(0, 0.002 * s * br, 0), spine=((0.0, 0, 0), (-0.012 * br, 0, 0), (-0.012 * br, 0, 0)),
                       neck=((0.01 * br, 0, 0), (0, 0.05 * math.sin(2 * math.pi * t / 4.0), 0)),
                       head=(0.03 * env * math.sin(2 * math.pi * t / 4.0 + 1), 0.06 * math.sin(2 * math.pi * t / 4.0),
                             0.05 * env * math.sin(2 * math.pi * t / 4.0 + 0.5)),
                       ears=ears, tail=[tuple(env * v for v in a) for a in tail_wave(t, 4.0, 0.07, 0.03)])
        fr.append(po.solve(body, {})[0])
    clips["Idle"] = fr

    # Walk: lateral-sequence walk, left hind, left fore, right hind, right fore
    T = CLIPS["Walk"]
    gait = anim.Gait(T, 0.38 * s, 0.55, {"LH": 0.0, "LF": 0.75, "RH": 0.5, "RF": 0.25}, 0.035 * s)
    m.speeds["Walk"] = gait.speed
    po.clip = "Walk"
    clips["Walk"] = gait_frames(po, gait, lambda t: walk_body(po, t, T, s), flex=(0.9, 0.7), curl=0.5)

    # Run: transverse gallop with spine flex and a flight phase
    T = CLIPS["Run"]
    gait = anim.Gait(T, 1.50 * s * m.design.S["run_stride"], 0.28, {"LH": 0.0, "RH": 0.92, "LF": 0.6, "RF": 0.52},
                     0.07 * s)
    m.speeds["Run"] = gait.speed
    po.clip = "Run"
    clips["Run"] = gait_frames(po, gait, lambda t: run_body(po, t, T, s), flex=(1.3, 1.0), curl=0.6)

    for name, fn in (("Eat", lambda: eat_frames(po, m)), ("Look", lambda: look_frames(po)),
                     ("Sit", lambda: sit_frames(po, m))):
        po.clip = name
        clips[name] = fn()
    log("leg reach misses over 0.5 mm: " + (", ".join(f"{k} {v * 1000:.1f}" for k, v in po.miss.items() if v > 5e-4)
                                             or "none"))
    m.reach_error = max(po.miss.values())
    for name, frames in clips.items():
        m.actions[name] = anim.write_clip(arm, name, frames, loop=name in LOOPS)


def gait_frames(po, gait, body_fn, flex, curl):
    n = gait.frames()
    out = []
    for f in range(n + 1):
        t = f / FPS
        feet = {}
        for leg in LEGS:
            dz, dy, contact, sw = gait.foot(leg, t)
            amp = flex[0] if leg[1] == "F" else flex[1]
            bump = 0.0 if contact else math.sin(math.pi * sw)
            feet[leg] = dict(d=(0, dy, dz), flex=amp * bump * (1 if leg[1] == "F" else 0.6), curl=curl * bump)
        out.append(po.solve(body_fn(t), feet)[0])
    return out


def walk_body(po, t, T, s):
    w = 2 * math.pi * t / T
    return po.body(hips=(0, -0.004 * s * (1 + math.cos(2 * w)) / 2, 0.004 * s * math.cos(2 * w)),
                   hips_rot=(0.0, 0.035 * math.sin(w), 0.03 * math.sin(w + 0.6)),
                   spine=((0, -0.02 * math.sin(w), 0), (0, -0.02 * math.sin(w), 0), (0, 0.03 * math.sin(w), 0)),
                   neck=((0.02 * math.sin(2 * w), 0, 0), (0, -0.03 * math.sin(w), 0)),
                   head=(-0.02 * math.sin(2 * w + 0.5), -0.03 * math.sin(w), -0.03 * math.sin(w + 0.6)),
                   ears=((0.05 * math.sin(2 * w), 0, 0), (0.05 * math.sin(2 * w), 0, 0)),
                   tail=tail_wave(t, T, 0.09, 0.03, lag=0.1, bias=(0.0, 0.0)))


def run_body(po, t, T, s):
    w = 2 * math.pi * t / T
    flexion = math.sin(w - 0.6)          # + : back rounded (hind legs reaching under), - : stretched out
    return po.body(hips=(0, 0.012 * s * math.sin(2 * w - 1.2) - 0.006 * s, 0),
                   hips_rot=(0.10 * flexion, 0, 0),
                   spine=((-0.07 * flexion, 0, 0), (-0.07 * flexion, 0, 0), (-0.06 * flexion, 0, 0)),
                   neck=((0.06 * flexion, 0, 0), (0.04 * flexion, 0, 0)),
                   head=(0.06 * flexion, 0, 0),
                   ears=((-0.25 * (1 - math.cos(w)) / 2, 0, 0), (-0.25 * (1 - math.cos(w)) / 2, 0, 0)),
                   tail=tail_wave(t, T, 0.0, 0.12, lag=0.1))


def eat_frames(po, m):
    """Lower the head to the ground, nibble, look up. The neck bend is scaled until the nose reaches the ground."""
    s = m.design.s
    T = CLIPS["Eat"]
    nose = m.design.P(m.design.mz((0, 0.505, 0.472)))
    eb = m.design.S["eat_bow"]

    # a bow: the body tips forward over planted front paws (the elbows bend), then the short neck and the big head
    # tip down the rest of the way
    def down_body(k, t_nib=0.0, jaw=0.0):
        b = k * eb
        if m.design.S["ear_drop"]:      # hanging ears turn back against the bow and keep hanging
            e = -0.85 * (0.34 * b + 0.95 * k)
            return po.body(hips_rot=(0.22 * b, 0, 0),
                           spine=((0.03 * b, 0, 0), (0.04 * b, 0, 0), (0.05 * b, 0, 0)),
                           neck=((0.35 * k, 0, 0), (0.3 * k + t_nib, 0, 0)), head=(0.3 * k, 0, 0), jaw=jaw,
                           ears=((e, 0, 0), (e, 0, 0)), tail=tail_wave(0, 1, 0, 0, bias=(-0.05 * k, 0)))
        return po.body(hips_rot=(0.22 * b, 0, 0),
                       spine=((0.03 * b, 0, 0), (0.04 * b, 0, 0), (0.05 * b, 0, 0)),
                       neck=((0.35 * k, 0, 0), (0.3 * k + t_nib, 0, 0)), head=(0.3 * k, 0, 0), jaw=jaw,
                       ears=((0.15 * k, 0, 0), (0.15 * k, 0, 0)), tail=tail_wave(0, 1, 0, 0, bias=(-0.05 * k, 0)))

    if m.design.S["eat_mesh"]:      # the body, head, ears and tail (not the legs) as skinned: none may reach the floor
        legs = [b for bones, _ in LEGS.values() for b in bones]
        body = skin_subset(m, lambda names: ~np.isin(names, legs))

    def nose_y(k):
        _, P = po.solve(down_body(k), {})
        y = po.point(P, "head", nose).z         # Blender z = up
        if m.design.S["eat_mesh"]:      # at the nibble's lowest bob with the jaw open
            y = min(y, lowest_skinned(po, po.solve(down_body(k, 0.04, 0.10), {})[1], body) + 0.038 * s)
        return y
    lo, hi = 0.2, 1.6
    target = 0.04 * s
    for _ in range(30):
        mid = (lo + hi) / 2
        if nose_y(mid) > target:
            lo = mid
        else:
            hi = mid
    kmax = (lo + hi) / 2
    out = []
    n = int(T * FPS)
    for f in range(n + 1):
        t = f / FPS
        k = kmax * smooth_pulse(t, 0.0, T, 0.75)
        nib = smooth_pulse(t, 0.8, 2.45, 0.1)
        jaw = 0.10 * nib * (0.5 - 0.5 * math.cos(2 * math.pi * (t - 0.8) * 2.5))
        bob = 0.04 * nib * math.sin(2 * math.pi * (t - 0.8) * 2.5)
        out.append(po.solve(down_body(k, bob, jaw), {})[0])
    return out


def look_frames(po):
    T = CLIPS["Look"]
    out = []
    n = int(T * FPS)
    for f in range(n + 1):
        t = f / FPS
        left = smooth_pulse(t, 0.0, 1.35, 0.45)
        right = smooth_pulse(t, 1.35, 3.0, 0.5)
        yaw = 0.55 * left - 0.55 * right
        tilt = 0.14 * left - 0.14 * right
        perk = -0.2 * max(left, right)
        out.append(po.solve(po.body(spine=((0, 0.03 * yaw, 0), (0, 0.05 * yaw, 0), (0, 0.08 * yaw, 0)),
                                    neck=((-0.04 * max(left, right), 0.15 * yaw, 0), (0, 0.3 * yaw, 0)),
                                    head=(0, 0.42 * yaw, tilt),
                                    ears=((perk, 0.1 * yaw, 0), (perk, 0.1 * yaw, 0)),
                                    tail=[tuple(smooth_pulse(t, 0, T, 0.4) * v for v in a)
                                          for a in tail_wave(t, 3.0, 0.05, 0.0)]), {})[0])
    return out


def sit_tilt(d):
    """How far the body tips back to sit (radians): the preset's `sit_tilt`, or if that is None as far as brings the
    rump (the lowest points of the torso and haunch ellipsoids, turned about the shoulder) as low as the fox's goes."""
    if d.S["sit_tilt"] is not None:
        return d.S["sit_tilt"]

    def low(S, th):
        Q = warp(np.array([0, 0.33, 0.17]), S["leg_stretch"], S["body_stretch"])
        out = []
        for key in ("torso", "haunch"):
            c, r = warp(np.array(S[key][0], float), S["leg_stretch"], S["body_stretch"]), S[key][1]
            yc = Q[1] - (c[2] - Q[2]) * math.sin(th) + (c[1] - Q[1]) * math.cos(th)
            out.append(yc - math.hypot(r[1] * math.cos(th), r[2] * math.sin(th)))
        return min(out)
    target = low(dict(DEFAULTS, **FOX), -0.62)
    lo, hi = -1.2, 0.0
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if low(d.S, mid) > target else (mid, hi)
    log(f"sit tilt {lo:.3f} rad")
    return lo


def sit_frames(po, m):
    """Sit down: the body pivots about the shoulders, the hind paws step in and fold flat, the tail curls round."""
    d = m.design
    s = d.s
    sk = po.skel
    T = CLIPS["Sit"]
    Q = Vector(bl(d.P((0, 0.33, 0.17))))
    H = sk.rest_head("hips")
    n = int(T * FPS)

    def hip_shift(th):
        dy, dz = np.array(d.S["spine"][0][1:]) - np.array([0.33, 0.17])
        return dz * math.cos(th) + dy * math.sin(th) - dz

    def pose(t, theta_max, fx=1.0):
        """fx: the share of sit_flex the hind feet fold by (the toes keep their angle)."""
        c = theta_max / -0.62               # 1 for the fox: the neck and head make up the body's tilt
        down = smooth_pulse(t, 0.0, T, 1.1)
        step = util.ease(min(1.0, max(0.0, (t - 0.15) / 0.8))) if t < 2.0 else \
            util.ease(min(1.0, max(0.0, (3.85 - t) / 0.8)))
        lift = math.sin(math.pi * step) * 0.03 * s
        th = theta_max * down
        R = Matrix.Rotation(th, 3, Vector((1, 0, 0)))
        off = (Q - H) - R @ (Q - H)
        breath = 0.01 * math.sin(2 * math.pi * t / 1.6) * smooth_pulse(t, 1.0, 3.0, 0.3)
        body = po.body(hips=(0, 0, 0), hips_rot=(th, 0, 0),
                       spine=((0.05 * down * c, 0, 0), (0.05 * down * c + breath, 0, 0), (0.08 * down * c, 0, 0)),
                       neck=((0.15 * down * c, 0, 0), (0.2 * down * c, 0, 0)), head=(0.27 * down * c, 0, 0),
                       ears=((-0.05 * down, 0, 0), (-0.05 * down, 0, 0)),
                       tail=[(d.S["sit_tail"] * down if i == 0 else 0.02 * down,
                              -0.3 * down if i > 0 else -0.1 * down, 0) for i in range(TAIL_BONES)])
        rest_rot = sk.rest["hips"].to_3x3()
        body["hips"] = Matrix.Translation(rest_rot.inverted() @ off) @ body["hips"]
        feet = {}
        step_len = d.S["sit_step"]
        if step_len is None:     # the paws keep up with the hips, which slide forward as the body tips back
            step_len = 0.11 + hip_shift(theta_max) - hip_shift(-0.62)
        for leg in ("LH", "RH"):
            r = po.rest[leg]
            D0 = r["D"]
            D_sit = D0 + Vector(bl((0, 0, step_len * s)))
            D = D0.lerp(D_sit, step) + Vector((0, 0, lift))
            if fx == 1.0:
                feet[leg] = dict(at=util.from_bl(D), flex=d.S["sit_flex"] * down, curl=1.0 * down)
            else:
                feet[leg] = dict(at=util.from_bl(D), flex=d.S["sit_flex"] * fx * down,
                                 curl=(1.0 + d.S["sit_flex"] * (1.0 - fx)) * down)
        return body, feet

    theta_max = sit_tilt(d)
    if d.S["sit_tilt"] is None:
        # tip back less if the folded hind leg would push its knee or hock through the floor
        r_leg = 0.044 * s * d.S["leg_r"]
        saved = dict(po.miss)

        def clear(th):
            P = po.solve(*pose(2.0, th))[1]
            knee_ahead = sk.frame(P, "thigh.L").translation.y - sk.frame(P, "shin.L").translation.y
            # the hock may sink as far as the fox's does (about 1.5 cm at the fox's size)
            low = sk.frame(P, "shin.L").translation.z
            if d.S["sit_ease_hock"]:
                low = min(low, sk.frame(P, "hindfoot.L").translation.z + 0.015 * s)
            return min(low - r_leg, knee_ahead)
        if clear(theta_max) < 0:
            lo, hi = theta_max, 0.0
            for _ in range(25):
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if clear(mid) < 0 else (lo, mid)
            theta_max = hi
            log(f"sit tilt eased to {hi:.3f} rad to keep the hind legs above the floor")
        po.miss = saved
    fx = 1.0
    if d.S["ground"]:
        # the hock lies on the floor, not in it: fold the hind feet less flat until the skinned hock clears it
        saved = dict(po.miss)
        hock = skin_subset(m, lambda names: np.isin(names, ["hindfoot.L"]))

        def low(f):
            return lowest_skinned(po, po.solve(*pose(2.0, theta_max, f))[1], hock)
        sink = low(1.0)
        if sink < 0 and low(0.0) >= 0:
            lo, hi = 0.0, 1.0
            for _ in range(20):
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if low(mid) >= 0 else (lo, mid)
            fx = lo
            log(f"sit hocks raised {-sink * 1000:.1f} mm onto the floor (feet fold {fx:.2f} of sit_flex)")
        po.miss = saved
    return [po.solve(*pose(f / FPS, theta_max, fx))[0] for f in range(n + 1)]


def skin_subset(m, pick):
    """The body's rest vertices whose strongest bone pick(names) keeps, in Blender space, with their bound weights,
    the bone names and the bones that move them: for lowest_skinned."""
    V, W = m.skin
    names = np.array(m.design.bone_names)
    sel = pick(names[W.argmax(1)])
    Ws = W[sel]
    return util.bl_np(V[sel]), Ws, names, np.nonzero(Ws.any(0))[0]


def lowest_skinned(po, P, sub):
    """The lowest point (Blender z) of a skin_subset in pose P, skinned as the exported file draws it."""
    Vb, Ws, names, used = sub
    out = np.zeros_like(Vb)
    for j in used:
        X = np.array(P[names[j]] @ po.skel.rest[names[j]].inverted())
        out += Ws[:, j:j + 1] * (Vb @ X[:3, :3].T + X[:3, 3])
    return out[:, 2].min()


# ---------------------------------------------------------------- checks

def check_spec(plan, m):
    sz = plan["size"]

    def measure(g, world, allp):
        body = next(x for x in g.skinned_meshes() if x[1].endswith(".body"))
        Mw = world[body[0]]
        Pw = body[2] @ Mw[:3, :3].T + Mw[:3, 3]
        names = [g.nodes[k]["name"] for k in g.json["skins"][0]["joints"]]
        dom = np.array(names)[body[3][np.arange(len(body[3])), body[4].argmax(1)]]
        pos = {g.nodes[i]["name"]: world[i][:3, 3] for i in range(len(g.nodes)) if "name" in g.nodes[i]}
        nose = Pw[:, 2].max()
        tail_base = pos["tail.1"][2]
        trunk = np.isin(dom, ["hips", "spine.1", "spine.2", "chest"])
        zc = pos["spine.2"][2]
        sel = trunk & (np.abs(Pw[:, 2] - zc) < 0.03 * sz["length_m"])
        shoulder = Pw[sel, 1].max()
        tj = [pos[f"tail.{i + 1}"] for i in range(TAIL_BONES)]
        last = Pw[dom == f"tail.{TAIL_BONES}"]
        far = last[np.linalg.norm(last - tj[-1], axis=1).argmax()]
        tail = sum(np.linalg.norm(b - a) for a, b in zip(tj[:-1], tj[1:])) + np.linalg.norm(far - tj[-1])
        return {"length_m": (nose - tail_base, sz["length_m"]), "height_m": (shoulder, sz["height_m"]),
                "tail_m": (tail, sz["tail_m"])}

    feet = []
    for clip in GAITS:
        for leg, (bones, _) in LEGS.items():
            feet.append((bones[3], clip, m.speeds[clip]))
    return dict(clips=CLIPS, gaits=GAITS, measure=measure, feet=feet, facing=("head", "hips"))


FLOOR_HZ = 120          # the floor check samples every clip this often, between the keyframes too
FLOOR_DEPTH = 0.005     # no skinned vertex deeper than this under the floor at any moment (m)


def extra_checks(path, m, report):
    """Every clip sampled at FLOOR_HZ from the exported file, all skinned vertices as an engine draws them: none
    more than FLOOR_DEPTH under the floor at any moment."""
    from common.glbcheck import GLB
    from common.pieces import skinned_positions
    g = GLB(path)
    for name, clip in g.clips().items():
        n = int(round(clip["duration"] * FLOOR_HZ))
        low, k = min((float(skinned_positions(g, g.pose_at(clip, k / FLOOR_HZ))[:, 1].min()), k) for k in range(n + 1))
        report.check(f"{name} within {FLOOR_DEPTH * 1000:.0f} mm of the floor at {FLOOR_HZ} Hz", low >= -FLOOR_DEPTH,
                     f"lowest point {low * 1000:+.1f} mm at {k / FLOOR_HZ:.3f} s over {n + 1} samples")


# ---------------------------------------------------------------- pictures

def real_outline(plan):
    """Side-view outline of a real red fox (facing +z) from its measurements: head-body length L from the tail base
    to the nose, shoulder height H, tail length. Points (z, y) in metres, z = 0 at the tail base."""
    L, H, Tl = plan["size"]["length_m"], plan["size"]["height_m"], plan["size"]["tail_m"]
    body = [(1.00, 1.06), (0.95, 1.13), (0.90, 1.21), (0.86, 1.28), (0.84, 1.34), (0.825, 1.58), (0.80, 1.36),
            (0.775, 1.29), (0.72, 1.17), (0.62, 1.00), (0.40, 0.98), (0.12, 0.97), (0.0, 0.95)]
    tail_top = [(-0.30, 0.86), (-0.62, 0.70), (-0.86, 0.56), (-1.0, 0.50)]
    tail_bot = [(-0.88, 0.40), (-0.62, 0.48), (-0.30, 0.62), (0.0, 0.74)]
    under = [(0.03, 0.62), (0.07, 0.40), (0.07, 0.25), (0.04, 0.08), (0.05, 0.0), (0.17, 0.0), (0.155, 0.10),
             (0.16, 0.30), (0.21, 0.52), (0.30, 0.58), (0.48, 0.56), (0.62, 0.52), (0.63, 0.10), (0.62, 0.0),
             (0.745, 0.0), (0.72, 0.08), (0.71, 0.48), (0.78, 0.60), (0.83, 0.80), (0.90, 0.97), (0.97, 1.01),
             (1.00, 1.06)]
    pts = [(z * L, y * H) for z, y in body]
    pts += [(z * Tl, y * H) for z, y in tail_top + tail_bot]
    pts += [(z * L, y * H) for z, y in under]
    return pts


def turned_centre(V, degrees):
    """Centre (Blender x, y) of the rest mesh's bounding box once the turntable has turned it by `degrees`."""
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
    for ob in m.meshes:     # Cycles shades a coarse smooth mesh in facets where light grazes it; this softens that
        try:
            ob.shadow_terminator_geometry_offset = 0.6
        except AttributeError:
            pass
    if m.outline is not None:
        m.outline.hide_render = True

    if "review" in only:
        sheet = render.load(os.path.join(util.REFERENCE, sid, "model-sheet.jpg"))
        sh, sw = sheet.shape[:2]
        boxes = render.figures(sheet)
        if len(boxes) != len(VIEWS):
            log(f"found {len(boxes)} figures on the sheet, expected {len(VIEWS)}: spacing them evenly")
            boxes = [(int(sw * i / len(VIEWS)), 190, int(sw * (i + 1) / len(VIEWS)), 558) for i in range(len(VIEWS))]
        ppm = float(np.median([(b[3] - b[1]) for b in boxes])) / H
        elev = 5.0

        def views_image(toon):
            canvas = render.blank(sw, sh, (1, 1, 1))
            undo = None
            if toon:
                if m.outline is not None:
                    m.outline.hide_render = False
                undo = render.toon_swap([m.body], m.outline)
            for (name, ang), b in zip(VIEWS, boxes):
                a = math.radians(ang)
                xb = V[:, 0] * math.cos(a) - (-V[:, 2]) * math.sin(a)
                cx = (xb.min() + xb.max()) / 2
                ox = (b[0] + b[2]) / 2 - cx * ppm
                oy = b[3]
                studio.turn(ang)
                studio.ortho((sw, sh), ppm, elev, (ox, oy))
                x0 = int(ox + xb.min() * ppm) - 30
                x1 = int(ox + xb.max() * ppm) + 30
                img = studio.shoot((max(0, x0), 40, min(sw, x1), sh - 10))
                render.over(canvas, img, max(0, x0), 40)
            studio.turn(0)
            if undo:
                undo()
            if m.outline is not None:
                m.outline.hide_render = True
            return canvas

        rows = []
        rows.append(("MODEL SHEET (REFERENCE)", sheet))
        rows.append(("BUILD, SAME VIEWS, PLAIN", views_image(False)))
        if m.outline is not None:
            rows.append(("BUILD WITH TOON OUTLINE, TOON SHADING", views_image(True)))
        # clip frames
        tiles = []
        picks = {"Idle": 1.3, "Walk": 0.2, "Run": 0.1, "Eat": 1.5, "Look": 0.7, "Sit": 2.0}
        tw = sw // len(CLIPS)
        for name in CLIPS:
            render.set_clip(m.armature, m.actions[name], int(round(picks[name] * FPS)))
            ang = -90 if name in GAITS else -38
            studio.turn(ang)
            cx, cy = turned_centre(V, ang)
            studio.persp((tw, tw), 0, 8, lens=60, fill=0.95, target=Vector((cx, cy, H * 0.42)))
            tiles.append((name, render.flatten(studio.shoot())))
        render.set_clip(m.armature, None, 0)
        studio.turn(0)
        clip_row = render.blank(sw, tw + 34)
        for i, (name, img) in enumerate(tiles):
            render.over(clip_row, img, i * tw, 34)
            render.text(clip_row, f"{name} {CLIPS[name]:.1f} S", i * tw + 10, 4, 2)
            if name in m.speeds:
                render.text(clip_row, f"{m.speeds[name]:.2f} M/S", i * tw + 10, 20, 2)
        # silhouette over a real fox outline
        sil_h = 420
        ppm2 = (sil_h - 90) / max(H, plan["size"]["height_m"] * 1.65)
        sil_w = sw
        studio.turn(-90)
        tb = m.design.tail_joints[0]
        zt = float(tb[2])
        zmid = (min(float(V[:, 2].min()), zt - plan["size"]["tail_m"]) + float(V[:, 2].max())) / 2
        ox = sil_w * 0.5 + zmid * ppm2                  # facing left: +z is screen-left
        studio.ortho((sil_w, sil_h), ppm2, 0.0, (ox, sil_h - 20))
        img = studio.shoot()
        studio.turn(0)
        sil = render.blank(sil_w, sil_h)
        a = img[..., 3:4]
        fill = np.array([0.93, 0.62, 0.48])
        sil[..., :3] = sil[..., :3] * (1 - a) + (fill * 0.55 + img[..., :3] * 0.45) * a
        pts = [(ox - (zt + z) * ppm2, sil_h - 20 - y * ppm2) for z, y in real_outline(plan)]
        render.line(sil, pts, (0.1, 0.25, 0.6), 3)
        render.line(sil, [(20, sil_h - 20), (sil_w - 20, sil_h - 20)], (0.6, 0.6, 0.6), 1)
        render.text(sil, "SIDE SILHOUETTE (FILLED) OVER A REAL RED FOX OUTLINE FROM ITS MEASUREMENTS (BLUE)", 16, 10, 2)
        sz = plan["size"]
        render.text(sil, f"PLAN: HEAD-BODY {sz['length_m']:.2f} M, SHOULDER {sz['height_m']:.2f} M, TAIL "
                         f"{sz['tail_m']:.2f} M.  BUILD: " + ", ".join(
                             f"{k.split('_')[0].upper()} {report.facts.get(k, 0):.3f} M"
                             for k in ("length_m", "height_m", "tail_m")), 16, 32, 2)
        # assemble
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
        render.text(sheet_img, "ONE FRAME FROM EACH CLIP", 16, y + 8, 2)
        render.over(sheet_img, clip_row, 0, y + 30)
        y += clip_row.shape[0] + 30
        render.over(sheet_img, sil, 0, y)
        render.save(sheet_img, os.path.join(out, "review.jpg"), 88)
        for label, img in rows[1:]:
            render.save(img, os.path.join(out, ("toon" if "TOON" in label else "plain") + ".jpg"), 90)
        log(f"review sheet {os.path.join(out, 'review.jpg')}")

    if "frames" in only:
        # contact strips for checking the motion: 8 frames of every clip, side and three-quarter
        studio.scene.cycles.samples = 8
        tw = 240
        strip = render.blank(tw * 8, (tw + 20) * len(CLIPS) * 2)
        y = 0
        for name in CLIPS:
            n = int(round(CLIPS[name] * FPS))
            for ang in (-90, -38):
                studio.turn(ang)
                studio.persp((tw, tw), 0, 6, lens=60, fill=0.75, target_z=H * 0.45)
                for i in range(8):
                    f = int(round(i * n / 8))
                    render.set_clip(m.armature, m.actions[name], f)
                    render.over(strip, render.flatten(studio.shoot()), i * tw, y + 20)
                    render.text(strip, f"{name} {f}", i * tw + 6, y + 4, 2)
                y += tw + 20
        render.set_clip(m.armature, None, 0)
        studio.turn(0)
        render.save(strip, os.path.join(out, "frames.jpg"), 85)
        # close-ups of the face, front and three-quarter
        studio.scene.cycles.samples = 24
        face = render.blank(1000, 500)
        for i, ang in enumerate((0, -38)):
            studio.turn(ang)
            studio.persp((500, 500), 0, 4, lens=60, fill=2.6, target=Vector((0, -0.3 * m.design.s, H * 0.62)))
            render.over(face, render.flatten(studio.shoot()), i * 500, 0)
        studio.turn(0)
        render.save(face, os.path.join(out, "face.jpg"), 90)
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

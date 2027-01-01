"""Hopper: frogs and toads. Pilot: the common frog.

The frog is an articulated moulded toy. The body (trunk, head, throat, eye sockets and the two ridges along the back)
is one smooth surface; each leg is built from separate pieces that meet at ball joints (hip, knee and ankle on the back
legs, shoulder on the front legs), so the long back legs fold tight against the sides and unfold into a straight line
without stretching any skin. A species preset (SHAPES) holds the shape numbers in metres for the preset's own
snout-vent length; the plan's real size scales it, so the sizes in the plan win.

The left legs are meshed once and mirrored, so the two sides match exactly.

Bones: root, hips, spine.1, chest, head, jaw, throat, and per leg upperarm, forearm, frontfoot, fronttoe (front) and
thigh, shin, hindfoot, hindtoe (back), .L and .R. hindfoot is the long ankle (tarsus), hindtoe the webbed foot. The
throat bone scales to blow up the pouch.
Clips: Idle, Hop, Croak, Swim. Hop plays in place like every clip in the pack: the app moves the frog forward at
m.speeds["Hop"] while it plays, and planted feet move back at exactly that speed, so they never slide. Swim loops; the
others start and end in the rest crouch.
"""
import math
import os
import time

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

from common import anim, materials, patterns, render, rig, shapes, util
from common.loft import pchip
from common.pieces import blade, smooth_loop
from common.refine import refine
from common.rig import Chain
from common.shapes import ellipsoid, tube
from common.util import FPS, bl, log

OUTLINE_DEFAULT = False          # decided at Gate 1 (2026-12-31): no toon outline on any model
CLIPS = {"Idle": 4.0, "Hop": 0.6, "Croak": 2.4, "Swim": 1.0}
GAITS = {"Swim"}                 # glbcheck: loops that close on themselves instead of starting at rest
LOOPS = {"Idle", "Hop", "Swim"}  # played on repeat
VIEWS = [("front", 0.0), ("side", -90.0), ("back", 180.0), ("three-quarter", -38.0)]
SIDES = (("L", 1.0), ("R", -1.0))
SUB_HZ = 120                     # engines blend between the 30 fps keys: the floor check samples this often too
SUB_LIMIT = 0.003                # ... and allows this much below the floor at any time (m)
# the ball joints the clash check leaves out: this many times the limb's radius at the hip, shoulder and knee
JOINT_BALL = 1.7
LEG_BONES = {"F": ("upperarm", "forearm", "frontfoot", "fronttoe"), "H": ("thigh", "shin", "hindfoot", "hindtoe")}
LEGS = {f"{side}{k}": (tuple(f"{b}.{side}" for b in LEG_BONES[k]), "chest" if k == "F" else "hips")
        for side, _ in SIDES for k in ("F", "H")}
YB = Vector((0.0, 1.0, 0.0))     # a bone's own axis

# ---------------------------------------------------------------- species shape presets
# Metres for an animal of snout-vent length `length`; x is the animal's left side, y up, z forward. Joints are the
# left side's; the right side is mirrored.

SHAPES = {
    "frog": dict(
        length=0.08,
        pitch=0.70,                                   # the trunk's nose-up tilt at rest (rad): the sheet's crouch
        body=dict(grid=0.0004, tris=4000, sigma=0.0022),
        # (name, centre, radii, blend): a narrow belly, a broad back rising to the hips, the chest; tilted by pitch
        trunk=[("abdomen", (0, 0.0240, -0.0175), (0.0170, 0.0185, 0.0255), 0.0),
               ("back", (0, 0.0360, -0.0150), (0.0225, 0.0130, 0.0210), 0.008),
               ("chest", (0, 0.0350, 0.0045), (0.0210, 0.0185, 0.0150), 0.007)],
        # the head, level: a skull and a rounded wedge of a snout (U-shaped from above), narrower than the body;
        # (name, centre, radii, blend, nose-up tilt)
        head=[("skull", (0, 0.0510, 0.0170), (0.0200, 0.0115, 0.0185), 0.007, 0.0),
              ("snout", (0, 0.0515, 0.0290), (0.0135, 0.0080, 0.0120), 0.005, -0.10)],
        # the lower jaw, joined with a small blend so its edge makes the crease of the lip line
        jaw=((0, 0.0440, 0.0200), (0.0190, 0.0065, 0.0185), 0.0025, 0.25),
        # round each eye: a bulge its lower half sinks into and a lid over the top, both cut round the eyeball
        # (offsets from the eye's centre, radii, blend)
        brow=dict(ofs=(-0.0025, -0.0025, -0.0015), r=(0.0095, 0.0080, 0.0090), k=0.004,
                  lid=((-0.0020, 0.0030, -0.0035), (0.0070, 0.0060, 0.0070), 0.002), gap=-0.0003, cut_k=0.0006),
        ridge=dict(r=0.0008, sink=0.35,
                   path=[(0.0120, 0.0590, 0.0090), (0.0135, 0.0570, 0.0000), (0.0140, 0.0520, -0.0100),
                         (0.0130, 0.0450, -0.0200), (0.0100, 0.0360, -0.0290)]),
        bones=dict(hips=((0, 0.0195, -0.0300), (0, 0.0290, -0.0150)), spine=(0, 0.0390, -0.0020),
                   chest=(0, 0.0460, 0.0090), head=(0, 0.0500, 0.0370), jaw=((0, 0.0440, 0.0080), (0, 0.0420, 0.0380)),
                   throat=((0, 0.0365, 0.0140), (0, 0.0345, 0.0270))),
        # front leg, propped straight under the chest: shoulder, elbow, wrist, knuckles, finger tips (fronttoe's tail)
        front=[(0.0150, 0.0300, 0.0110), (0.0190, 0.0220, 0.0060), (0.0180, 0.0030, 0.0135), (0.0195, 0.0011, 0.0180),
               (0.0205, 0.0007, 0.0230)],
        arm_r=[0.0042, 0.0037, 0.0033, 0.0028],       # shoulder, elbow, mid forearm, wrist
        palm=(0.0026, 0.0012, 0.0026),
        fingers=dict(r=0.00062, tip=0.00078, spread=0.0012,
                     toes=[(-38, 0.0034), (-12, 0.0046), (12, 0.0050), (36, 0.0036)]),
        # back leg folded in a Z: hip, knee (forward: the thigh lies along the flank), ankle (the heel, back: the shin
        # folds over the thigh), ball of the foot (forward beside the body); the webbed foot's bone runs along toe_axis
        hind=[(0.0165, 0.0235, -0.0280), (0.0262, 0.0150, 0.0030), (0.0300, 0.0110, -0.0320),
              (0.0335, 0.0017, -0.0175)],
        toe_axis=(0.0045, -0.0009, 0.0180),
        thigh_r=[0.0055, 0.0088, 0.0082, 0.0055],     # at 0, 0.3, 0.62, 1 of the thigh
        shin_r=[0.0052, 0.0048, 0.0034],
        tarsus_r=[0.0026, 0.0020],
        pad=(0.0032, 0.0012, 0.0030),
        toes=dict(r=0.00062, tip=0.00074, spread=0.0008,
                  toes=[(-32, 0.0080), (-15, 0.0110), (1, 0.0145), (16, 0.0180), (33, 0.0125)]),
        web=dict(reach=0.64, notch=0.36, half=0.00032),
        # the eyeball's centre (set into its socket), the way its dome faces, and its mesh
        eye=dict(at=(0.0175, 0.0555, 0.0205), r=0.0070, axis=(0.80, 0.35, 0.50), rings=11, segments=30, extent=1.9,
                 highlight=(-0.32, 0.55, 0.78), cap=0.24),
        eardrum=dict(at=(0.0205, 0.0455, 0.0060), r=0.0027, h=0.00022, rim=0.00018),
        nostril=dict(at=(0.0045, 0.0545, 0.0395), r=0.00062),
        # the throat pouch: a round patch under the chin (centre, radii), full below y[1], none above y[0]
        throat=dict(c=(0, 0.0370, 0.0215), r=(0.0118, 0.0062, 0.0115), y=(0.0425, 0.0385)),
        # painted zones, preset metres
        cream_line=[(-0.050, 0.0070), (-0.015, 0.0080), (0.000, 0.0120), (0.008, 0.0230), (0.012, 0.0320),
                    (0.016, 0.0390), (0.022, 0.0405), (0.045, 0.0405)],
        # the lip line: the cream's edge along the jaw's crease round the snout, (z, height) pairs, back and a little
        # down to end under the front of the eye
        lip=dict(line=[(0.0245, 0.0437), (0.0300, 0.0450), (0.0350, 0.0462), (0.0400, 0.0470), (0.0460, 0.0473)],
                 z_end=0.0245),
        mask=dict(c=(0.0070, 0.0475), r=(0.0085, 0.0068), tilt=1.0, x_min=0.0120),
        # a V at the back of the neck pointing back: its apex and the end of its left arm, laid onto the back
        chevron=dict(apex=(0, 0.0498, -0.0160), arm=(0.0089, 0.0575, -0.0040), half=0.0012),
        # blotches: (x, y, z, radius), laid onto the back, as the sheet's back and side views place them
        blotches=[(0.0064, 0.0428, -0.0240, 0.0036), (-0.0077, 0.0447, -0.0220, 0.0026), (-0.0070, 0.0345, -0.0310, 0.0042),
                  (0.0032, 0.0268, -0.0360, 0.0030), (-0.0064, 0.0211, -0.0380, 0.0022), (0.0150, 0.0480, -0.0120, 0.0024),
                  (-0.0160, 0.0400, -0.0200, 0.0026)],
        thigh_bars=dict(at=[0.40, 0.62, 0.84], half=0.0011, out=(0.55, 0.83, 0.0)),
        shin_bars=dict(at=[0.24, 0.50, 0.76], half=0.0009, out=(0.90, 0.35, 0.0)),
        tympanum_mix=0.25,                            # eardrum colour: this much of the body colour into the dark
        hop=dict(distance=0.26,
                 # (t s, forward as a fraction of the distance, up m, pitch rad: nose down +) of the hips, world
                 path=[(0.000, 0.000, 0.0000, 0.00), (0.033, 0.000, 0.0000, -0.04), (0.067, 0.090, 0.0085, -0.14),
                       (0.100, 0.250, 0.0160, -0.24), (0.133, 0.430, 0.0280, -0.26), (0.200, 0.640, 0.0370, -0.10),
                       (0.267, 0.780, 0.0340, 0.05), (0.333, 0.920, 0.0185, 0.15), (0.367, 0.975, 0.0075, 0.17),
                       (0.400, 0.991, 0.0030, 0.07), (0.433, 0.998, 0.0009, 0.012), (0.467, 1.000, 0.0002, 0.002),
                       (0.500, 1.000, -0.0004, -0.004), (0.533, 1.000, -0.0002, 0.0), (0.600, 1.000, 0.0, 0.0)],
                 front_up=0.045, front_down=0.367, hind_down=0.433, fold=(0.27, 0.34), knee_out=0.5,
                 roll=(0.033, 0.150),                    # the back feet roll over their toe tips over this time (s)
                 toe_lift=(0.004, 0.100, 0.133),         # ... and the tips rise this high (m) between these times
                 # the front feet in the air, chest frame (offset of the knuckles from rest, m; finger pitch rad)
                 trail=((0.0045, 0.0040, 0.0015), 0.9), reach=((0.0045, 0.0015, 0.0045), -0.15),
                 # the back feet half folded, hips frame: ball offset from rest, toe and ankle directions
                 mid=((-0.0071, 0.0036, -0.0364), (0.50, -0.05, -0.86), (-0.50, -0.30, -0.81))),
        swim=dict(lift=0.012, period=1.0, surge=0.0030,
                  # the level swimming frame: (ball relative to the hip, ankle-to-ball direction, toe direction)
                  glide=(0.12, -0.04),                  # leg line: (outward, upward) slope, back along -z
                  fold=((0.0360, -0.0060, -0.0240), (0.70, 0.00, -0.71), (0.60, 0.00, -0.80)),
                  spread=((0.0500, -0.0040, -0.0450), (0.55, 0.00, -0.84), (0.45, 0.00, -0.89)),
                  times=(0.08, 0.40, 0.55, 0.72),
                  tuck=((0.0105, 0.0035, -0.0260), (0.35, -0.62, -0.70), (0.75, -0.66, 0.0))),
    ),
}


def preset(plan):
    S = SHAPES[plan["id"]]
    return S, plan["size"]["length_m"] / S["length"]


# ---------------------------------------------------------------- the design: bones, parts, zones

class Design:
    pass


def tilt_axes(p):
    """Rows of an ellipsoid frame tipped nose-up by p radians."""
    return np.array([[1.0, 0, 0], [0, math.cos(p), -math.sin(p)], [0, math.sin(p), math.cos(p)]])


def mirror_x(p):
    return np.asarray(p, float) * np.array([-1.0, 1.0, 1.0])


def turn_y(v, deg):
    """Turn a horizontal animal-space direction about the vertical by deg (toward +x for positive)."""
    a = math.radians(deg)
    x, z = v[0], v[2]
    return np.array([x * math.cos(a) + z * math.sin(a), v[1], -x * math.sin(a) + z * math.cos(a)])


def design(plan):
    S, s = preset(plan)
    P = lambda p: np.asarray(p, float) * s                      # noqa: E731
    d = Design()
    d.S, d.s = S, s
    B = S["bones"]
    hips_h, hips_t = P(B["hips"][0]), P(B["hips"][1])
    spine_t, chest_t, head_t = P(B["spine"]), P(B["chest"]), P(B["head"])

    # bones ------------------------------------------------------------------
    up = (0, 1, 0)
    bones = [dict(name="root", head=(0, 0, 0), tail=(0, 0, 0.008 * s), up=up),
             dict(name="hips", head=hips_h, tail=hips_t, parent="root"),
             dict(name="spine.1", head=hips_t, tail=spine_t, parent="hips", connect=True),
             dict(name="chest", head=spine_t, tail=chest_t, parent="spine.1", connect=True),
             dict(name="head", head=chest_t, tail=head_t, parent="chest", connect=True, up=up),
             dict(name="jaw", head=P(B["jaw"][0]), tail=P(B["jaw"][1]), parent="head", up=up),
             dict(name="throat", head=P(B["throat"][0]), tail=P(B["throat"][1]), parent="jaw", up=up)]
    legs = {}
    toe_tail = P(S["hind"][3]) + P(S["toe_axis"])
    for side, sx in SIDES:
        m = (lambda p, sx=sx: P(p) * np.array([sx, 1, 1]))
        front = [m(p) for p in S["front"]]
        hind = [m(p) for p in S["hind"]] + [toe_tail * np.array([sx, 1, 1])]
        for key, J in (("F", front), ("H", hind)):
            nm = [f"{b}.{side}" for b in LEG_BONES[key]]
            legs[side + key] = (J, nm)
            for i in range(4):
                bones.append(dict(name=nm[i], head=J[i], tail=J[i + 1], parent=("chest" if key == "F" else "hips")
                                  if i == 0 else nm[i - 1], connect=i > 0, up=up if i >= 2 else None))
    d.bones = bones
    d.bone_names = [b["name"] for b in bones]
    d.legs = legs

    # the body: one moulded surface ------------------------------------------
    axis = Chain([hips_h, hips_t, spine_t, chest_t], ["hips", "spine.1", "chest"], 0.006 * s)
    R = tilt_axes(S["pitch"])
    trunk = [ellipsoid(n, P(c), P(r), axes=R, k=k * s, bind=axis) for n, c, r, k in S["trunk"]]
    head = [ellipsoid(n, P(c), P(r), axes=tilt_axes(p), k=k * s, bind={"head": 1}) for n, c, r, k, p in S["head"]]
    jc, jr, jk, jp = S["jaw"]
    jaw = ellipsoid("jaw", P(jc), P(jr), axes=tilt_axes(jp), k=jk * s, bind={"jaw": 1})
    # each eye sits in a socket: a bulge and a lid round it, then the eyeball's own shape cut out of them
    br, E = S["brow"], P(S["eye"]["at"])
    lo, lr, lk = br["lid"]
    sockets = []
    for side, sx in SIDES:
        f = np.array([sx, 1, 1])
        sockets += [ellipsoid(f"brow.{side}", (E + P(br["ofs"])) * f, P(br["r"]), k=br["k"] * s, bind={"head": 1}),
                    ellipsoid(f"lid.{side}", (E + P(lo)) * f, P(lr), k=lk * s, bind={"head": 1})]
    cuts = [ellipsoid(f"socket.{side}", E * np.array([sx, 1, 1]), np.full(3, (S["eye"]["r"] + br["gap"]) * s),
                      k=br["cut_k"] * s, op="subtract") for side, sx in SIDES]
    core = trunk + head + [jaw] + sockets + cuts
    d.core = core
    # the ridges along the back: a guide line laid onto the surface, then sunk a little into it
    rg = S["ridge"]
    guide = np.array([P(p) for p in rg["path"]])
    fine = np.array([a + (b - a) * u for a, b in zip(guide[:-1], guide[1:])
                     for u in np.linspace(0, 1, 4, endpoint=False)] + [guide[-1]])
    surf = shapes.project(core, fine, 12)
    nrm = shapes.normals(core, surf)
    r = rg["r"] * s
    line = surf - nrm * r * rg["sink"]
    radii = [r * (0.45 + 0.55 * min(1.0, 4 * u, 4 * (1 - u))) for u in np.linspace(0, 1, len(line))]
    ridges = [tube("ridge.L", list(line), radii, k=0.0009 * s, bind=axis),
              tube("ridge.R", list(mirror_x(line)), radii, k=0.0009 * s, bind=axis)]
    body_parts = core + ridges
    d.body_parts = body_parts
    # which bone carries each body part in the clash check
    d.clash_parts = [(p, "chest" if p.name == "chest" else "hips") for p in trunk] + [(p, "head") for p in head] + \
        [(jaw, "jaw")]

    # the legs: separate pieces (left side; the right is mirrored) ----------
    Jf, nf = legs["LF"]
    Jh, nh = legs["LH"]
    H, K, A, Bl = Jh[0], Jh[1], Jh[2], Jh[3]
    tr = [v * s for v in S["thigh_r"]]
    thigh_pts = [H, H + (K - H) * 0.3, H + (K - H) * 0.62, K]
    thigh = [tube("thigh", thigh_pts, tr, k_inner=0.002 * s, bind={nh[0]: 1})]
    shr = [v * s for v in S["shin_r"]]
    shin = [tube("shin", [K, K + (A - K) * 0.45, A], shr, bind={nh[1]: 1})]
    # the foot: tarsus, pad, five webbed toes
    foot_chain = Chain([A, Bl, Jh[4]], [nh[2], nh[3]], 0.002 * s)
    tar = [v * s for v in S["tarsus_r"]]
    foot = [tube("tarsus", [A, Bl], tar, bind=foot_chain)]
    pad_c = Bl * np.array([1, 0, 1]) + np.array([0, S["pad"][1] * s, 0])
    foot.append(ellipsoid("pad", pad_c, P(S["pad"]), k=0.0012 * s, bind=foot_chain))
    heading = np.asarray(S["toe_axis"], float) * np.array([1, 0, 1])
    heading /= np.linalg.norm(heading)
    side_dir = np.array([heading[2], 0, -heading[0]])          # across the foot, outward
    td = S["toes"]
    tips, bases = [], []
    toe_bind = {nh[3]: 1}
    nt = len(td["toes"])
    for i, (deg, ln) in enumerate(td["toes"]):
        base = pad_c + side_dir * td["spread"] * s * (i - (nt - 1) / 2) + heading * 0.0010 * s
        base[1] = td["r"] * s
        dirn = turn_y(heading, deg)
        tip = base + dirn * ln * s
        tip[1] = td["tip"] * s
        mid = base + dirn * ln * s * 0.5
        mid[1] = td["r"] * s * 0.95
        foot.append(tube(f"toe.{i + 1}", [base, mid, tip], [td["r"] * s, td["r"] * s * 0.85, td["tip"] * s],
                         k=0.0006 * s, bind=toe_bind))
        tips.append((base, dirn, ln * s))
        bases.append(base)
    wb = S["web"]
    outline = [bases[0] - side_dir * 0.0009 * s]
    for i, (base, dirn, ln) in enumerate(tips):
        outline.append(base + dirn * ln * wb["reach"])
        if i < nt - 1:
            nb, nd, nl = tips[i + 1]
            outline.append((base + dirn * ln * wb["notch"] + nb + nd * nl * wb["notch"]) / 2)
    outline.append(bases[-1] + side_dir * 0.0009 * s)
    outline.append(pad_c - heading * 0.0022 * s + side_dir * 0.0008 * s)
    outline.append(pad_c - heading * 0.0022 * s - side_dir * 0.0008 * s)
    loop = smooth_loop(np.array(outline)[:, [0, 2]], n=6)
    half = wb["half"] * s
    foot.append(blade("web", loop, half * 1.05, lambda x, z, h=half: np.full(len(x), h), k=0.0005 * s,
                      bind=toe_bind))
    # the front leg: arm, palm and four slender fingers
    S_, El, Wr, Kn, Ft = Jf
    ar = [v * s for v in S["arm_r"]]
    arm_chain = Chain(Jf, nf, 0.0018 * s)
    arm = [tube("arm", [S_, El, (El + Wr) / 2, Wr], ar, k_inner=0.001 * s, bind=arm_chain)]
    palm_c = (Wr + Kn) / 2 * np.array([1, 0, 1]) + np.array([0, S["palm"][1] * s * 1.15, 0])
    arm.append(ellipsoid("palm", palm_c, P(S["palm"]), k=0.0012 * s, bind=arm_chain))
    hh = (Kn - Wr) * np.array([1, 0, 1])
    hh /= np.linalg.norm(hh)
    hs = np.array([hh[2], 0, -hh[0]])
    fd = S["fingers"]
    nfg = len(fd["toes"])
    for i, (deg, ln) in enumerate(fd["toes"]):
        base = Kn * np.array([1, 0, 1]) + hs * fd["spread"] * s * (i - (nfg - 1) / 2) - hh * 0.0004 * s
        base[1] = fd["r"] * s
        dirn = turn_y(hh, deg)
        tip = base + dirn * ln * s
        tip[1] = fd["tip"] * s
        arm.append(tube(f"finger.{i + 1}", [base, tip], [fd["r"] * s, fd["tip"] * s], k=0.0005 * s,
                        bind={nf[3]: 1}))
    d.thigh_part, d.shin_part = thigh[0], shin[0]

    # painted zones ------------------------------------------------------------
    d.groups = [
        dict(name="body", parts=body_parts, grid=S["body"]["grid"] * s, tris=S["body"]["tris"],
             sigma=S["body"]["sigma"] * s, zones=body_zones(d), mirror=False),
        dict(name="thigh", parts=thigh, mirror=True, bone=nh[0],
             tube=(H, K, list(zip([0, 0.3, 0.62, 1], tr)), bars(S["thigh_bars"], H, K, s), S["thigh_bars"]["out"], 14,
                   [0.12, 0.25])),
        dict(name="shin", parts=shin, mirror=True, bone=nh[1],
             tube=(K, A, list(zip([0, 0.45, 1], shr)), bars(S["shin_bars"], K, A, s), S["shin_bars"]["out"], 12,
                   [0.12])),
        dict(name="foot", parts=foot, grid=0.00018 * s, tris=950, sigma=0.0012 * s, zones=[], mirror=True,
             floor=True),
        dict(name="arm", parts=arm, grid=0.00022 * s, tris=560, sigma=0.0012 * s, zones=[], mirror=True, floor=True),
    ]
    return d


def body_zones(d):
    S, s = d.S, d.s
    zc = np.array([p[0] for p in S["cream_line"]])
    yc = np.array([p[1] for p in S["cream_line"]])
    nos = S["nostril"]
    at = np.array(nos["at"]) * s
    nos_c = shapes.project(d.core, np.array([at, mirror_x(at)]), 10)
    d.nostrils = nos_c

    # the chevron at the back of the neck and the blotches on the back: points laid onto the surface, cut in 3D
    ch = S["chevron"]
    ends = shapes.project(d.core, np.array([ch["apex"], ch["arm"], mirror_x(ch["arm"])]) * s, 10)
    spots = S["blotches"]
    spot_c = shapes.project(d.core, np.array([q[:3] for q in spots]) * s, 10)
    spot_n = shapes.normals(d.core, spot_c)

    def seg(p, a, b):
        ab = b - a
        t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1)
        return np.linalg.norm(p - (a + t[:, None] * ab), axis=1)

    def dark(p):
        """The mask behind the eye, and the other dark marks (chevron, blotches, nostrils), as two fields."""
        x, y, z = p[:, 0] / s, p[:, 1] / s, p[:, 2] / s
        ax = np.abs(x)
        m = S["mask"]
        (mz, my), (az, ay) = m["c"], m["r"]
        yy = my + m["tilt"] * (z - mz)
        e = (np.sqrt(((z - mz) / az) ** 2 + ((y - yy) / ay) ** 2) - 1.0) * min(az, ay)
        mask = np.maximum(e, m["x_min"] - ax)
        chev = np.minimum(seg(p, ends[0], ends[1]), seg(p, ends[0], ends[2])) / s - ch["half"]
        blot = np.full(len(p), 1.0)
        for i, (q, c, n) in enumerate(zip(spots, spot_c, spot_n)):
            u = np.cross(n, (1.0, 0, 0)) if abs(n[0]) < 0.9 else np.cross(n, (0, 1.0, 0))
            u /= np.linalg.norm(u)
            v = np.cross(n, u)
            r = p - c
            th = np.arctan2(r @ v, r @ u)
            rr = q[3] * (1 + 0.16 * np.sin(3 * th + 1.3 * i) + 0.09 * np.sin(5 * th + 2.1 * i))
            blot = np.minimum(blot, np.linalg.norm(r, axis=1) / s - rr)
        nose = np.min(np.stack([np.linalg.norm(p - c0, axis=1) for c0 in nos_c]), 0) / s - nos["r"]
        return mask * s, np.minimum.reduce([chev, blot, nose]) * s

    def edge(p):
        """Height above the cream edge (preset metres)."""
        return p[:, 1] / s - pchip(zc, yc, np.clip(p[:, 2] / s, zc[0], zc[-1]))

    lip = S["lip"]
    lz, ly = (np.array([q[i] for q in lip["line"]]) for i in (0, 1))

    def cream(p):
        """Below the cream line, and on the head below the lip line: it follows the jaw's edge round the snout and runs
        back and a little down to end under the front of the eye."""
        z = p[:, 2] / s
        head = np.maximum(p[:, 1] / s - pchip(lz, ly, np.clip(z, lz[0], lz[-1])), lip["z_end"] - z)
        return np.minimum(edge(p), head) * s

    # the mask's edge runs across the mesh at a slant: refine it finer so it comes out smooth
    return [(1, lambda p: dark(p)[1], dict(min_len=0.00025 * s)),
            (1, lambda p: dark(p)[0], dict(min_len=0.00025 * s, tol=0.00006 * s)), (2, cream, dict(min_len=0.0003 * s))]


def banded_tube(a, b, radii, bars, out, n_around=14, under=0.30, cap_rings=3, extra=()):
    """A closed tube from joint a to joint b with rounded ends, as a plain ring mesh: radii are (u, r) pairs along it
    (u 0..1, pchip between them); bars are (u0, u1) dark bands across it, on the side facing `out` (cos of the angle
    from `out` above -under). Rings sit exactly on every bar edge, so the bars cost no extra triangles, and the edge
    along the limb follows the ring's own points. Returns V, F, M (0 body colour, 1 dark), N."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = float(np.linalg.norm(b - a))
    ax = (b - a) / L
    e1 = np.asarray(out, float) - ax * (np.asarray(out, float) @ ax)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(ax, e1)
    uk = np.array([u for u, _ in radii])
    rk = np.array([r for _, r in radii])
    rad = lambda u: float(pchip(uk, rk, np.clip(u, 0, 1)))     # noqa: E731
    us = sorted(set([0.0, 1.0] + [round(u, 6) for bar in bars for u in bar] + [round(u, 6) for u in extra]))
    th = np.linspace(0, 2 * np.pi, n_around, endpoint=False) + np.pi / n_around
    ring_dir = np.outer(np.cos(th), e1) + np.outer(np.sin(th), e2)
    rings = []           # (centre, radius) of each ring, caps included
    for k in range(cap_rings, 0, -1):
        phi = math.pi / 2 * k / (cap_rings + 1)
        r0 = rad(0)
        rings.append((a - ax * r0 * math.sin(phi), r0 * math.cos(phi), 0.0))
    for u in us:
        rings.append((a + ax * u * L, rad(u), u))
    for k in range(1, cap_rings + 1):
        phi = math.pi / 2 * k / (cap_rings + 1)
        r1 = rad(1)
        rings.append((b + ax * r1 * math.sin(phi), r1 * math.cos(phi), 1.0))
    V = [a - ax * rad(0)]
    for c, r, _ in rings:
        V.extend(c + ring_dir * r)
    V.append(b + ax * rad(1))
    V = np.array(V)
    nr, na = len(rings), n_around
    last = len(V) - 1
    F, M = [], []
    top = np.cos(th) > -under                              # ring points on the side facing `out`
    for j in range(na):
        F.append((0, 1 + (j + 1) % na, 1 + j))
        M.append(0)
    for i in range(nr - 1):
        u_mid = (rings[i][2] + rings[i + 1][2]) / 2
        dark = any(u0 < u_mid < u1 for u0, u1 in bars)
        for j in range(na):
            p, q = 1 + i * na + j, 1 + i * na + (j + 1) % na
            F += [(p, q, q + na), (p, q + na, p + na)]
            mj = 1 if dark and (top[j] and top[(j + 1) % na]) else 0
            M += [mj, mj]
    base = 1 + (nr - 1) * na
    for j in range(na):
        F.append((last, base + j, base + (j + 1) % na))
        M.append(0)
    F = np.array(F, dtype=np.int64)
    if shapes.signed_volume(V - V.mean(0), F) < 0:
        F = F[:, ::-1].copy()
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    N = np.zeros_like(V)
    for i in range(3):
        np.add.at(N, F[:, i], fn)
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    return V, F, np.array(M, dtype=np.int64), N


def bars(spec, a, b, s):
    """(u0, u1) of each dark bar along a limb piece."""
    L = float(np.linalg.norm(np.asarray(b) - np.asarray(a)))
    return [(u - spec["half"] * s / L, u + spec["half"] * s / L) for u in spec["at"]]


# ---------------------------------------------------------------- build

class Model:
    pass


def lens(parts, centre, normal, radius, height, rim, skirt, rings, segments):
    """A round, smooth disc on a curved surface (copied from the sprawler's cheek scale): `rings` rings of `segments`
    points laid on the surface round `centre`, lifted along the axis by a lens profile (`height` in the middle, `rim`
    at the edge, so the edge clears the coarser body mesh and stays a true circle), with a skirt `skirt` deep from the
    edge into the body to close the gap. Returns V, F, N."""
    uvw = shapes.frame(normal, (0, 1, 0))
    pts, rad = [np.asarray(centre, float)], [0.0]
    for k in range(1, rings + 1):
        r = radius * k / rings
        for j in range(segments):
            a = 2 * math.pi * j / segments
            pts.append(centre + (uvw[0] * math.cos(a) + uvw[1] * math.sin(a)) * r)
            rad.append(r)
    pts, rad = np.array(pts), np.array(rad)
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
    edge = V[-segments:]
    out = edge - centre
    out -= np.outer(out @ normal, normal)
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    n0 = len(V)
    V = np.concatenate([V, edge, edge - normal * skirt])
    N = np.concatenate([N, out, out])
    Sk = []
    for j in range(segments):
        a, b = n0 + j, n0 + (j + 1) % segments
        Sk += [(a, a + segments, b + segments), (a, b + segments, b)]
    Sk = np.array(Sk, dtype=np.int64)
    sn = np.cross(V[Sk[:, 1]] - V[Sk[:, 0]], V[Sk[:, 2]] - V[Sk[:, 0]])
    if (np.einsum("ij,ij->i", sn, N[Sk[:, 0]])).sum() < 0:
        Sk = Sk[:, ::-1].copy()
    return V, np.concatenate([F, Sk]), N


def mirror_index(names):
    """For each bone, the index of its mirror twin (.L <-> .R), or itself."""
    idx = {n: i for i, n in enumerate(names)}
    out = []
    for n in names:
        if n.endswith(".L"):
            out.append(idx[n[:-2] + ".R"])
        elif n.endswith(".R"):
            out.append(idx[n[:-2] + ".L"])
        else:
            out.append(idx[n])
    return np.array(out)


def throat_weight(d, V):
    """How much of the throat pouch each body vertex is: a round patch under the chin, falling off smoothly."""
    s, th = d.s, d.S["throat"]
    c = np.array(th["c"]) * s
    r = np.array(th["r"]) * s
    q = np.sqrt((((V - c) / r) ** 2).sum(1))
    w = util.smoothstep(1.0, 0.30, q)
    return w * util.smoothstep(th["y"][0] * s, th["y"][1] * s, V[:, 1])


def build(plan, with_outline=False):
    t0 = time.time()
    if with_outline:
        log("the hopper generator makes no toon outline (Gate 1): ignoring --outline on")
    d = design(plan)
    S, s = d.S, d.s
    sid = plan["id"]
    coll = bpy.data.collections.new(sid)
    bpy.context.scene.collection.children.link(coll)
    names = d.bone_names
    flip = mirror_index(names)
    n_pal = len(plan["colours"])
    TYMP, EYE, SHINE = n_pal, n_pal + 1, n_pal + 2
    Vs, Fs, Ms, Ns, Ws = [], [], [], [], []
    d.group_ranges = {}
    nv = 0

    def add(name, V, F, M, N, W):
        nonlocal nv
        d.group_ranges[name] = (nv, nv + len(V))
        Vs.append(V)
        Fs.append(F + nv)
        Ms.append(M)
        Ns.append(N)
        Ws.append(W)
        nv += len(V)

    for g in d.groups:
        parts = g["parts"]
        if "tube" in g:
            a, b, radii, bands, out, na, extra = g["tube"]
            V, F, M, N = banded_tube(a, b, radii, bands, out, n_around=na, extra=extra)
            W = np.zeros((len(V), len(names)))
            W[:, names.index(g["bone"])] = 1
            log(f"{g['name']}: {len(F)} triangles a side (ring tube)")
            add(g["name"] + ".L", V, F, M, N, W)
            add(g["name"] + ".R", mirror_x(V), F[:, ::-1].copy(), M.copy(), mirror_x(N), W[:, flip])
            continue
        V, F = shapes.body_mesh(parts, g["grid"], g["tris"])
        # the smooth unions bulge a little past their parts: stand the feet on the floor exactly
        lift = np.array([0.0, -V[:, 1].min() if g.get("floor") else 0.0, 0.0])
        M = np.zeros(len(F), dtype=np.int64)
        proj = (lambda q, parts=parts: shapes.project(parts, q, 3))
        for mat, fn, opt in g["zones"]:
            if opt is not None:
                V, F, M = refine(V, F, M, fn, proj, rounds=opt.get("rounds", 5), min_len=opt.get("min_len", 0.0),
                                 tol=opt.get("tol"))
            V, F, M = patterns.paint(V, F, M, fn(V), mat, project=proj)
        N = shapes.normals(parts, V)
        W = rig.skin(parts, V, names, g["sigma"])
        V = V + lift
        W /= np.maximum(W.sum(1, keepdims=True), 1e-12)
        if g["name"] == "body":
            wt = throat_weight(d, V)[:, None]
            W = W * (1 - wt)
            W[:, names.index("throat")] += wt[:, 0]
        log(f"{g['name']}: {len(F)} triangles{' a side' if g['mirror'] else ''}")
        if g["mirror"]:
            add(g["name"] + ".L", V, F, M, N, W)
            add(g["name"] + ".R", mirror_x(V), F[:, ::-1].copy(), M.copy(), mirror_x(N), W[:, flip])
        else:
            add(g["name"], V, F, M, N, W)

    # eyes: glossy domes, the lower half sunk into the socket and a lid over the top, with a painted highlight
    e = S["eye"]
    r = e["r"] * s
    c = np.array(e["at"]) * s
    n = np.array(e["axis"], float)
    n /= np.linalg.norm(n)
    hl = np.array(e["highlight"], float)
    hl /= np.linalg.norm(hl)
    Ve, Fe, Ne = shapes.dome(c, r, n, rings=e["rings"], segments=e["segments"], extent=e["extent"])
    Me = np.full(len(Fe), EYE)
    Ve, Fe, Me = patterns.paint(Ve, Fe, Me, math.cos(e["cap"]) - ((Ve - c) / r) @ hl, SHINE)
    Ne = np.concatenate([Ne, (Ve[len(Ne):] - c) / r])
    Ne /= np.linalg.norm(Ne, axis=1, keepdims=True)
    We = np.zeros((len(Ve), len(names)))
    We[:, names.index("head")] = 1
    add("eye.L", Ve, Fe, Me, Ne, We)
    add("eye.R", mirror_x(Ve), Fe[:, ::-1].copy(), Me.copy(), mirror_x(Ne), We.copy())
    d.eye = (c, r, n)
    # eardrums: round discs behind the eyes, inside the mask
    ed = S["eardrum"]
    at = np.array(ed["at"]) * s
    surf = shapes.project(d.body_parts, at[None, :], 12)[0]
    n = shapes.normals(d.body_parts, surf[None, :])[0]
    Vl, Fl, Nl = lens(d.body_parts, surf, n, ed["r"] * s, ed["h"] * s, ed["rim"] * s, 0.0006 * s, 3, 20)
    Wl = np.zeros((len(Vl), len(names)))
    Wl[:, names.index("head")] = 1
    add("eardrum.L", Vl, Fl, np.full(len(Fl), TYMP), Nl, Wl)
    add("eardrum.R", mirror_x(Vl), Fl[:, ::-1].copy(), np.full(len(Fl), TYMP), mirror_x(Nl), Wl.copy())
    d.eardrum = (surf, n)

    V_all, F_all, M_all, N_all = (np.concatenate(a) for a in (Vs, Fs, Ms, Ns))
    hexes = [c["hex"] for c in plan["colours"]]
    zone_names = ["body", "dark", "cream"][:n_pal] + [f"zone{i}" for i in range(3, n_pal)]
    mats = [materials.satin(f"{sid}.{k}", h) for k, h in zip(zone_names, hexes)]
    tb, td = util.hex_rgb(hexes[0]), util.hex_rgb(hexes[1])
    k = S["tympanum_mix"]
    tymp = "#" + "".join(f"{int(round((a * k + b * (1 - k)) * 255)):02x}" for a, b in zip(tb, td))
    mats += [materials.satin(f"{sid}.eardrum", tymp), materials.eye(f"{sid}.eye"),
             materials.vinyl(f"{sid}.eye.highlight", "#ffffff")]
    body = shapes.mesh_object(f"{sid}.body", V_all, F_all, M_all, N_all, mats, coll)
    arm = rig.make_armature(sid, d.bones, coll)
    W_bound = rig.bind(body, arm, np.concatenate(Ws), names)
    log(f"mesh and rig built in {time.time() - t0:.1f} s: {len(F_all)} triangles")

    m = Model()
    m.design, m.armature, m.body, m.outline, m.meshes = d, arm, body, None, [body]
    m.rest_V = V_all
    m.weights = W_bound
    m.plan = plan
    m.planted = {}            # clip -> {leg: set of planted frames (None: every frame)}
    m.speeds = {}
    m.actions = {}
    m.facts = {}
    make_clips(m)
    log(f"{sid} built in {time.time() - t0:.1f} s")
    return m


# ---------------------------------------------------------------- posing

class Poser:
    """Body bases plus leg IK. A leg's state is where the ball of its foot goes (paw), the world orientations of its
    foot and toe bones (qf, qt) and which way its knee or elbow points (pole), all in Blender axes, model space."""

    def __init__(self, m):
        self.m, self.d = m, m.design
        sk = self.skel = anim.Skeleton(m.armature)
        self.rest = {}
        for leg, (bones, parent) in LEGS.items():
            up, lo, ft, toe = bones
            A, B, C = sk.rest_head(up), sk.rest_head(lo), sk.rest_head(ft)
            D, E = sk.rest_head(toe), sk.rest_tail(toe)
            ac = (C - A).normalized()
            pole = ((B - A) - ac * (B - A).dot(ac)).normalized()
            self.rest[leg] = dict(paw=D, qf=sk.rest[ft].to_quaternion(), qt=sk.rest[toe].to_quaternion(), pole=pole,
                                  tip=E, hip=A)
        self.miss, self.calls, self.miss_at = {}, {}, {}
        self.clip = ""

    # states
    def rest_state(self, leg, shift=None):
        r = self.rest[leg]
        st = dict(paw=r["paw"].copy(), qf=r["qf"].copy(), qt=r["qt"].copy(), pole=r["pole"].copy())
        if shift is not None:
            st["paw"] = st["paw"] + shift
        return st

    @staticmethod
    def carry(st, M):
        """A state given in a bone's rest space, carried by the bone's pose matrix M = P[bone] @ rest[bone]^-1."""
        q = M.to_quaternion()
        return dict(paw=M @ st["paw"], qf=q @ st["qf"], qt=q @ st["qt"], pole=(M.to_3x3() @ st["pole"]).normalized())

    @staticmethod
    def mix(a, b, w):
        return dict(paw=a["paw"].lerp(b["paw"], w), qf=a["qf"].slerp(b["qf"], w), qt=a["qt"].slerp(b["qt"], w),
                    pole=a["pole"].lerp(b["pole"], w).normalized())

    def aimed(self, leg, paw=None, ankle=None, toe=None, frame_state=None):
        """A rest-space state: the ball moved by `paw` (animal m), the foot bone turned (least twist from rest) so the
        ankle-to-ball line runs along `ankle`, the toe bone along `toe` (animal directions)."""
        st = frame_state or self.rest_state(leg)
        if paw is not None:
            st["paw"] = self.rest[leg]["paw"] + Vector(bl(paw))
        for key, dv in (("qf", ankle), ("qt", toe)):
            if dv is None:
                continue
            q = st[key]
            cur = q.to_matrix() @ YB
            st[key] = cur.rotation_difference(Vector(bl(dv)).normalized()) @ q
        return st

    def frame(self, P, bone):
        return P[bone] @ self.skel.rest[bone].inverted()

    # body
    def body(self, hips=(0, 0, 0), hips_rot=(0, 0, 0), spine=(0, 0, 0), chest=(0, 0, 0), head=(0, 0, 0), jaw=0.0,
             throat=1.0):
        sk = self.skel
        b = {}
        rest_rot = sk.rest["hips"].to_3x3()
        b["hips"] = Matrix.Translation(rest_rot.inverted() @ Vector(bl(hips))) @ sk.pyr("hips", *hips_rot)
        b["spine.1"] = sk.pyr("spine.1", *spine)
        b["chest"] = sk.pyr("chest", *chest)
        b["head"] = sk.pyr("head", *head)
        b["jaw"] = sk.pyr("jaw", jaw)
        if abs(throat - 1.0) > 1e-9:
            b["throat"] = Matrix.Diagonal((throat, throat, throat, 1.0))
        return b

    def solve(self, body, legs):
        sk = self.skel
        basis = dict(body)
        P = sk.fk(basis)
        for leg, st in legs.items():
            bones = LEGS[leg][0]
            Rf, Rt = st["qf"].to_matrix(), st["qt"].to_matrix()
            err = anim.solve_leg(sk, P, basis, bones, st["paw"], -(Rf @ YB), Rt @ YB, st["pole"])
            # the IK aims the foot and toe bones with the least twist: give them the state's own roll instead
            for bone, Rw in ((bones[2], Rf), (bones[3], Rt)):
                Fm = sk.frame(P, bone)
                got = (P[bone].to_3x3() @ YB).normalized()
                Rc = (Rw @ YB).normalized().rotation_difference(got).to_matrix() @ Rw
                basis[bone] = Fm.inverted() @ (Matrix.Translation(Fm.translation) @ Rc.to_4x4())
                P[bone] = Fm @ basis[bone]
            key = f"{self.clip} {leg}"
            self.calls[key] = self.calls.get(key, -1) + 1
            if err > self.miss.get(key, 0.0):
                self.miss[key], self.miss_at[key] = err, self.calls[key]
        return basis, sk.fk(basis)


def smooth_pulse(t, a, b, ramp):
    """0 before a, eases to 1 over `ramp`, holds, eases back to 0 ending at b."""
    if t <= a or t >= b:
        return 0.0
    return min(util.ease((t - a) / ramp), util.ease((b - t) / ramp))


def ease_between(t, a, b):
    return util.ease((t - a) / (b - a)) if b > a else float(t >= b)


def make_clips(m):
    po = Poser(m)
    clips = {}
    for name, fn in (("Idle", idle), ("Hop", hop), ("Croak", croak), ("Swim", swim)):
        po.clip = name
        clips[name] = fn(po, m)
    log("leg reach misses over 0.2 mm: " + (", ".join(f"{k} {v * 1000:.1f} (call {po.miss_at[k]})" for k, v in po.miss.items()
                                                       if v > 2e-4)
                                             or "none"))
    m.reach_error = max(po.miss.values()) if po.miss else 0.0
    m.frames = clips
    for name, frames in clips.items():
        m.actions[name] = anim.write_clip(m.armature, name, frames, loop=name in LOOPS)


def planted_legs(po):
    return {leg: po.rest_state(leg) for leg in LEGS}


def idle(po, m):
    """Breathing with a quick flutter of the throat, a small tilt and turn of the head; every foot stays planted."""
    T = CLIPS["Idle"]
    n = int(round(T * FPS))
    out = []
    for f in range(n + 1):
        t = f / FPS
        env = smooth_pulse(t, 0.0, T, 0.5)
        flutter = 0.07 * env * (0.5 - 0.5 * math.cos(2 * math.pi * t * 3.5))
        breath = 0.5 - 0.5 * math.cos(2 * math.pi * t / 2.0)
        tilt = 0.075 * smooth_pulse(t, 0.7, 2.0, 0.35) - 0.06 * smooth_pulse(t, 2.5, 3.6, 0.3)
        turn = 0.05 * smooth_pulse(t, 1.2, 3.2, 0.5)
        body = po.body(spine=(-0.012 * breath, 0, 0), chest=(-0.008 * breath, 0, 0),
                       head=(0.02 * breath, turn, tilt), throat=1.0 + flutter)
        out.append(po.solve(body, planted_legs(po))[0])
    m.planted["Idle"] = {leg: None for leg in LEGS}
    return out


def croak(po, m):
    """Two croaks: the throat under the chin swells into a round pouch and goes down again; the mouth stays shut and
    the body keeps still apart from a small lift of the chest."""
    T = CLIPS["Croak"]
    n = int(round(T * FPS))
    out = []
    m.facts["croak_scale"] = 0.0
    for f in range(n + 1):
        t = f / FPS
        pouch = 0.0
        for a in (0.25, 1.25):
            if a <= t <= a + 0.95:
                u = t - a
                pouch = max(pouch, util.ease(u / 0.28) if u < 0.28 else 1.0 if u < 0.55 else
                            util.ease((0.95 - u) / 0.40))
        lift = smooth_pulse(t, 0.15, T - 0.1, 0.35)
        sc = 1.0 + 1.05 * pouch
        m.facts["croak_scale"] = max(m.facts["croak_scale"], sc)
        body = po.body(spine=(-0.03 * lift - 0.02 * pouch, 0, 0), chest=(-0.02 * lift, 0, 0),
                       head=(0.05 * lift + 0.02 * pouch, 0, 0), throat=sc)
        out.append(po.solve(body, planted_legs(po))[0])
    m.planted["Croak"] = {leg: None for leg in LEGS}
    return out


def hop(po, m):
    """One hop, in place: the back legs unfold fast into a straight line behind, the body flies forward and up in an
    arc, the front feet reach forward and land first, and the back legs fold in again as it settles into the crouch.
    Worked out in the world (the frog travels `distance`), then moved back by the app's steady speed."""
    d, sk = m.design, po.skel
    Hp = d.S["hop"]
    T = CLIPS["Hop"]
    n = int(round(T * FPS))
    D = Hp["distance"] * d.s
    U = D / T
    m.speeds["Hop"] = U
    m.facts["hop_distance"] = D
    key = np.array(Hp["path"], float)
    up = Vector((0, 0, 1))
    planted = {leg: set() for leg in LEGS}
    straight, lifted, facts = {}, {}, {}
    out = []
    for f in range(n + 1):
        t = f / FPS
        zf = float(pchip(key[:, 0], key[:, 1], t)) * D
        yw = float(pchip(key[:, 0], key[:, 2], t)) * d.s
        pitch = float(pchip(key[:, 0], key[:, 3], t))
        if f == n:
            zf, yw, pitch = D, 0.0, 0.0
        if "push_start" not in facts and zf > 0.002 * D:
            facts["push_start"] = t - 1.0 / FPS
        air = smooth_pulse(t, 0.07, 0.45, 0.08)
        body = po.body(hips=(0, yw, zf - U * t), hips_rot=(pitch, 0, 0),
                       spine=(0.06 * air, 0, 0), chest=(0.03 * air, 0, 0), head=(-0.45 * pitch - 0.06 * air, 0, 0))
        P = sk.fk(dict(body))
        Mh, Mc = po.frame(P, "hips"), po.frame(P, "chest")
        start = Vector(bl((0, 0, -U * t)))                 # a point on the floor where the hop starts
        end = Vector(bl((0, 0, D - U * t)))                # ... and where it lands
        legs = {}
        for side, sx in SIDES:
            # front feet: planted, in the air (trailing back, then reaching forward), planted again ahead
            leg = side + "F"
            t_up, t_dn = Hp["front_up"], Hp["front_down"]
            if t <= t_up:
                legs[leg] = po.rest_state(leg, start)
                planted[leg].add(f)
            elif t >= t_dn:
                legs[leg] = po.rest_state(leg, end)
                planted[leg].add(f)
            else:
                (ofs, ang) = Hp["trail"]
                trail = po.carry(po.aimed(leg, paw=tuple(o * d.s * np.array([sx, 1, 1])[i] for i, o in enumerate(ofs)),
                                          toe=(0.0, -math.sin(ang), math.cos(ang))), Mc)
                (ofs, ang) = Hp["reach"]
                reach = po.carry(po.aimed(leg, paw=tuple(o * d.s * np.array([sx, 1, 1])[i] for i, o in enumerate(ofs)),
                                          toe=(0.0, -math.sin(ang), math.cos(ang))), Mc)
                lift_from = po.rest_state(leg, Vector(bl((0, 0, -U * t_up))))
                land = po.rest_state(leg, end)
                if t < 0.13:
                    st = po.mix(lift_from, trail, ease_between(t, t_up, 0.10))
                elif t < 0.32:
                    st = po.mix(trail, reach, ease_between(t, 0.13, 0.27))
                else:
                    st = po.mix(reach, land, ease_between(t, 0.32, t_dn))
                # in the air the arm reaches toward its target, straight at most
                bones = LEGS[leg][0]
                sh = sk.frame(P, bones[0]).translation
                most = (sk.length[bones[0]] + sk.length[bones[1]]) * 0.995 + sk.length[bones[2]]
                if (st["paw"] - sh).length > most:
                    st["paw"] = sh + (st["paw"] - sh).normalized() * most
                legs[leg] = st
            # back feet: planted while they push (ball, then toe tips), straight in the air, fold, planted again
            leg = side + "H"
            bones = LEGS[leg][0]
            l1, l2, l3 = (sk.length[b] for b in bones[:3])
            l4 = sk.length[bones[3]]
            reach_ball = (l1 + l2) * 0.999 + l3
            A = sk.frame(P, bones[0]).translation
            if t >= Hp["hind_down"]:
                legs[leg] = po.rest_state(leg, end)
                planted[leg].add(f)
                continue
            if leg not in lifted:
                st = po.rest_state(leg, start)
                # the roll over the toe tips starts before the leg needs it, so it spreads over several keys:
                # engines blend between keys, and a big turn in one key swings the toe tips through the floor
                r0, r1 = Hp["roll"]
                early = min(1.0, max(0.0, (t - r0) / (r1 - r0)))      # an even share of the turn in each key
                if (A - st["paw"]).length <= reach_ball and early == 0.0:
                    legs[leg] = st                             # the heel lifts by itself in the IK
                    planted[leg].add(f)
                    continue
                tip = st["paw"] + (st["qt"].to_matrix() @ YB) * l4
                h, a, b = Hp["toe_lift"]                     # the tips start to leave the floor the key before
                tip = tip + up * h * d.s * min(1.0, max(0.0, (t - a) / (b - a)))
                line = (tip - A).normalized()
                toe0 = st["qt"].to_matrix() @ YB
                turn = toe0.rotation_difference(line)
                if (tip - A).length - l4 <= reach_ball:
                    lo_, hi_ = 0.0, 1.0
                    for _ in range(30):
                        mid = (lo_ + hi_) / 2
                        q = Quaternion().slerp(turn, mid)
                        ball = tip - (q @ toe0) * l4
                        if (A - ball).length > reach_ball:
                            lo_ = mid
                        else:
                            hi_ = mid
                    q = Quaternion().slerp(turn, max(hi_, early))
                    st["paw"] = tip - (q @ toe0) * l4
                    st["qt"] = q @ st["qt"]
                    legs[leg] = st                             # rolling over the toe tips
                    continue
                # the leg is straight: it leaves the floor. Keep that straight line in the hips' frame.
                lifted[leg] = t
                line_rest = (Mh.to_3x3().inverted() @ line).normalized()
                Hr = po.rest[leg]["hip"]
                r0 = po.rest_state(leg)
                qt = (r0["qt"].to_matrix() @ YB).rotation_difference(line_rest) @ r0["qt"]
                foot_y = r0["qf"].to_matrix() @ YB
                qf = foot_y.rotation_difference(line_rest) @ r0["qf"]
                straight[leg] = dict(paw=Hr + line_rest * reach_ball * 0.997, qf=qf, qt=qt, pole=r0["pole"].copy())
            f0, f1 = Hp["fold"]
            sx_v = np.array([sx, 1, 1])
            mo, mt, ma = Hp["mid"]
            mid = po.aimed(leg, paw=tuple(np.asarray(mo) * d.s * sx_v), ankle=tuple(np.asarray(ma) * sx_v),
                           toe=tuple(np.asarray(mt) * sx_v))
            mid["pole"] = (mid["pole"] + Vector(bl((Hp["knee_out"] * sx, 0, 0)))).normalized()   # knee out wide
            air_st = po.carry(straight[leg], Mh)
            mid_st = po.carry(mid, Mh)
            land = po.rest_state(leg, end)
            if t < f0:
                st = air_st
            elif t < f1:
                st = po.mix(air_st, mid_st, ease_between(t, f0, f1))
            else:
                st = po.mix(mid_st, land, ease_between(t, f1, Hp["hind_down"]))
            legs[leg] = st
        out.append(po.solve(body, legs)[0])
    m.planted["Hop"] = planted
    facts["lift_off"] = min(lifted.values()) if lifted else None
    m.facts["hop"] = facts
    return out


def swim(po, m):
    """Frog kick with the body level and raised off the floor: both back legs fold, spread, then drive back straight
    together and glide; the front legs stay tucked back along the body."""
    d = m.design
    Sw = d.S["swim"]
    T = CLIPS["Swim"]
    n = int(round(T * FPS))
    t_g, t_f, t_s, t_d = Sw["times"]
    v = po.skel.rest_tail("chest") - po.skel.rest_head("hips")
    p0 = math.atan2(v.z, math.hypot(v.x, v.y))            # turn the back (hips to chest) level
    m.speeds["Swim"] = 1.15 * d.s * d.S["length"] / T
    cp, sp0 = math.cos(p0), math.sin(p0)

    def unlevel(v):
        """A vector in the level swimming frame -> rest animal space (turned back nose-up by p0)."""
        return np.array([v[0], v[1] * cp + v[2] * sp0, -v[1] * sp0 + v[2] * cp])

    def animal(v):
        return np.array([v.x, v.z, -v.y])

    def kick(leg, spec, sxv):
        """A back-leg state from the ball's place relative to the hip and the foot and toe directions, all given in
        the level swimming frame."""
        pos, ankle, toe = (np.asarray(q, float) * sxv for q in spec)
        ofs = animal(po.rest[leg]["hip"]) + unlevel(pos * d.s) - animal(po.rest[leg]["paw"])
        return po.aimed(leg, paw=tuple(ofs), ankle=tuple(unlevel(ankle)), toe=tuple(unlevel(toe)))
    out = []
    for f in range(n + 1):
        t = f / FPS
        drive = smooth_pulse(t, t_s - 0.02, t_d + 0.10, 0.08)
        surge = Sw["surge"] * d.s * (math.sin(2 * math.pi * (t - t_s) / T))
        body = po.body(hips=(0, Sw["lift"] * d.s, surge), hips_rot=(p0 + 0.03 * drive, 0, 0),
                       head=(-p0 - 0.03 * drive, 0, 0))
        P = po.skel.fk(dict(body))
        Mh, Mc = po.frame(P, "hips"), po.frame(P, "chest")
        legs = {}
        for side, sx in SIDES:
            sxv = np.array([sx, 1, 1])
            leg = side + "F"
            ofs, toe, pole = Sw["tuck"]
            st = po.aimed(leg, paw=tuple(np.asarray(ofs) * d.s * sxv), toe=tuple(np.asarray(toe) * sxv),
                          ankle=tuple(np.asarray(toe) * sxv))
            st["pole"] = Vector(bl(np.asarray(pole) * sxv)).normalized()      # the elbow bends down and out
            legs[leg] = po.carry(st, Mc)
            leg = side + "H"
            sk = po.skel
            bones = LEGS[leg][0]
            reach_ball = (sk.length[bones[0]] + sk.length[bones[1]]) * 0.999 + sk.length[bones[2]]
            gx, gy = Sw["glide"]
            line = unlevel(np.array([gx * sx, gy, -1.0]))
            line /= np.linalg.norm(line)
            Hr = po.rest[leg]["hip"]
            r0 = po.rest_state(leg)
            lb = Vector(bl(line))
            glide = dict(paw=Hr + lb * reach_ball * 0.997,
                         qf=(r0["qf"].to_matrix() @ YB).rotation_difference(lb) @ r0["qf"],
                         qt=(r0["qt"].to_matrix() @ YB).rotation_difference(lb) @ r0["qt"], pole=r0["pole"].copy())
            fold, spread = kick(leg, Sw["fold"], sxv), kick(leg, Sw["spread"], sxv)
            if t < t_g or t >= t_d:
                st = glide
            elif t < t_f:
                st = po.mix(glide, fold, ease_between(t, t_g, t_f))
            elif t < t_s:
                st = po.mix(fold, spread, ease_between(t, t_f, t_s))
            else:
                st = po.mix(spread, glide, ease_between(t, t_s, t_d))
            legs[leg] = po.carry(st, Mh)
        out.append(po.solve(body, legs)[0])
    m.planted["Swim"] = {}
    return out


# ---------------------------------------------------------------- checks

def check_spec(plan, m):
    sz = plan["size"]

    def measure(g, world, allp):
        body = next(x for x in g.skinned_meshes() if x[1].endswith(".body"))
        Mw = world[body[0]]
        Pw = body[2] @ Mw[:3, :3].T + Mw[:3, 3]
        names = [g.nodes[k]["name"] for k in g.json["skins"][0]["joints"]]
        dom = np.array(names)[body[3][np.arange(len(body[3])), body[4].argmax(1)]]
        snout = Pw[dom == "head", 2].max()
        vent = Pw[dom == "hips", 2].min()
        return {"length_m": (float(snout - vent), sz["length_m"])}

    feet = [(LEGS[leg][0][3], "Hop", m.speeds["Hop"]) for leg in LEGS]
    return dict(clips=CLIPS, gaits=GAITS, measure=measure, feet=feet, facing=("head", "hips"))


def extra_checks(path, m, report):
    """The floor checks (common/floorcheck.py, and common/posecheck.py with a limit scaled to this small animal): no
    vertex below the floor in any frame, and every planted foot on it; sampled SUB_HZ times a second as well, since
    engines blend between the keys. Then nothing passes through: no leg piece that
    shows at rest goes into the body in any frame, and the shin and foot keep out of the thigh. Then the motion the
    brief asks for: the back legs unfold in about 0.1 s, the front feet land first, the legs are straight in the air,
    the body is level in Swim and the mouth stays shut."""
    from common import floorcheck, posecheck
    from common.glbcheck import GLB
    planted = {}
    for clip, legs in m.planted.items():
        planted[clip] = {leg: (list(LEGS[leg][0][2:]), None if frames is None else sorted(frames))
                         for leg, frames in legs.items()}
    rows = floorcheck.run(path, report, planted)
    g = GLB(path)
    skin = posecheck.Skin(g)
    P0 = skin.positions()[0]
    size = float((P0.max(0) - P0.min(0)).max())
    limit = min(0.003, 0.01 * size)
    start = len(report.rows)
    feet = [(LEGS[leg][0][3], clip) for clip in ("Idle", "Croak", "Hop") for leg in LEGS]
    posecheck.floor(report, g, list(CLIPS), limit, feet, skin=skin)
    rows += report.rows[start:]
    rows += subframe_floor(g, skin, report)
    rows += leg_clash(g, skin, m, report)
    rows += motion_checks(m, report)
    for name, ok, detail in rows:
        print(f"  {'PASS' if ok else 'FAIL'}  {name}: {detail}", flush=True)
    print("  ALL PASS" if report.ok else "  SOME CHECKS FAILED", flush=True)


def subframe_floor(g, skin, report, limit=SUB_LIMIT):
    """Engines blend between the 30 fps keys, and a foot turning fast can dip through the floor between them. Sample
    every clip SUB_HZ times a second over all skinned vertices: the lowest point stays within `limit` of the floor."""
    start = len(report.rows)
    for name, clip in g.clips().items():
        n = int(round(clip["duration"] * SUB_HZ))
        low = (np.inf, 0.0, None)
        for f in range(n + 1):
            t = min(f / SUB_HZ, clip["duration"])
            P = skin.positions(g.pose_at(clip, t))[0]
            i = int(P[:, 1].argmin())
            if P[i, 1] < low[0]:
                low = (float(P[i, 1]), t, P[i].copy())
        report.check(f"{name} stays above the floor between keys too ({SUB_HZ} Hz)", low[0] >= -limit,
                     f"lowest point {low[0] * 1000:+.1f} mm at {low[1]:.3f} s (x {low[2][0]:+.3f}, z {low[2][2]:+.3f}); "
                     f"limit -{limit * 1000:.1f} mm")
    return report.rows[start:]


def leg_clash(g, skin, m, report, limit=None):
    """Skins every frame of every clip from the .glb. Each leg vertex that lies outside the body at rest must stay out
    of it: the body's parts are measured in the frames of the bones that carry them. The shin and foot likewise keep
    out of the thigh. The ball joints are left out: the thigh and upper arm within JOINT_BALL of their hip or shoulder,
    and the shin within it of the knee, turn inside the socket they sit in."""
    from common.glbcheck import FPS as GFPS
    d = m.design
    limit = limit or 0.0006 * d.s
    P0, main = skin.positions()
    W0 = g.world()
    parts = d.clash_parts
    leg_bones = [b for bones, _ in LEGS.values() for b in bones]
    movers = np.isin(main, leg_bones)
    head0 = {b: W0[g.node_index(b)][:3, 3] for bones, _ in LEGS.values() for b in bones[:2]}
    S_ = d.S
    ball = {"thigh": JOINT_BALL * S_["thigh_r"][0] * d.s, "upperarm": JOINT_BALL * S_["arm_r"][0] * d.s,
            "shin": JOINT_BALL * S_["thigh_r"][-1] * d.s}

    def in_ball(sel):
        """True for the vertices of sel that sit within the ball of their bone's head."""
        out = np.zeros(int(sel.sum()), bool)
        names, pts = main[sel], P0[sel]
        for b, h in head0.items():
            r = ball.get(b.split(".")[0])
            if r is None:
                continue
            on = names == b
            out[on] = np.linalg.norm(pts[on] - h, axis=1) < r
        return out

    def body_field(P, W):
        out = np.full(len(P), np.inf)
        for part, bone in parts:
            k = g.node_index(bone)
            M = W0[k] @ np.linalg.inv(W[k])
            q = P @ M[:3, :3].T + M[:3, 3]
            out = np.minimum(out, part.fn(q))
        return out

    thigh_checks = []
    for side, sx in SIDES:
        tb = f"thigh.{side}"
        sel = np.isin(main, [f"shin.{side}", f"hindfoot.{side}", f"hindtoe.{side}"])
        thigh_checks.append((tb, sel, sx))
    def joint_gap(sel, i):
        """How far vertex i of sel sits from the head of its bone at rest."""
        b = str(main[sel][i])
        h = W0[g.node_index(b)][:3, 3]
        return float(np.linalg.norm(P0[sel][i] - h))

    f_body0 = body_field(P0[movers], W0)
    vis = (f_body0 > -0.0003 * d.s) & ~in_ball(movers)
    f_thigh0 = {}
    for tb, sel, sx in thigh_checks:
        f_thigh0[tb] = (d.thigh_part.fn(P0[sel] * np.array([sx, 1, 1])) > -0.0003 * d.s) & ~in_ball(sel)
    start = len(report.rows)
    for name, clip in g.clips().items():
        n = int(round(clip["duration"] * GFPS))
        worst = (0.0, 0, "", 0.0)
        worst_t = (0.0, 0, "", 0.0)
        for f in range(n + 1):
            trs = g.pose_at(clip, f / GFPS)
            P = skin.positions(trs)[0]
            W = g.world(trs)
            depth = np.where(vis, -body_field(P[movers], W), 0.0)
            i = int(depth.argmax())
            if depth[i] > worst[0]:
                worst = (float(depth[i]), f, str(main[movers][i]), joint_gap(movers, i))
            for tb, sel, sx in thigh_checks:
                k = g.node_index(tb)
                M = W0[k] @ np.linalg.inv(W[k])
                q = (P[sel] @ M[:3, :3].T + M[:3, 3]) * np.array([sx, 1, 1])
                dt = np.where(f_thigh0[tb], -d.thigh_part.fn(q), 0.0)
                j = int(dt.argmax())
                if dt[j] > worst_t[0]:
                    worst_t = (float(dt[j]), f, str(main[sel][j]), joint_gap(sel, j))
        report.check(f"{name}: no leg passes through the body (outside the hip and shoulder balls)", worst[0] <= limit,
                     f"deepest {worst[0] * 1000:.2f} mm" + (f" ({worst[2]} at {worst[1] / GFPS:.2f} s, "
                                                            f"{worst[3] * 1000:.1f} mm from its joint)" if worst[0] > 0
                                                            else "") + f"; limit {limit * 1000:.1f} mm")
        report.check(f"{name}: shin and foot keep out of the thigh (outside the knee ball)", worst_t[0] <= limit,
                     f"deepest {worst_t[0] * 1000:.2f} mm" + (f" ({worst_t[2]} at {worst_t[1] / GFPS:.2f} s, "
                                                              f"{worst_t[3] * 1000:.1f} mm from its joint)"
                                                              if worst_t[0] > 0 else "") +
                     f"; limit {limit * 1000:.1f} mm")
    return report.rows[start:]


def motion_checks(m, report):
    sk = anim.Skeleton(m.armature)
    start = len(report.rows)
    hf = m.facts.get("hop", {})
    push, lift = hf.get("push_start"), hf.get("lift_off")
    found = push is not None and lift is not None
    report.check("Hop: the back legs unfold fast", found and lift - push <= 0.17,
                 f"the body moves off at {push:.3f} s, the back feet leave the floor at {lift:.3f} s "
                 f"({lift - push:.3f} s)" if found else "no push found")
    Hp = m.design.S["hop"]
    report.check("Hop: the front feet land first", Hp["front_down"] < Hp["hind_down"],
                 f"front feet down at {Hp['front_down']:.2f} s, back feet at {Hp['hind_down']:.2f} s")
    # straight legs in the air: the widest knee and ankle angles while both back feet are off the floor
    best = 180.0
    for f, basis in enumerate(m.frames["Hop"]):
        t = f / FPS
        if not (lift is not None and lift + 0.02 <= t <= Hp["fold"][0]):
            continue
        P = sk.fk(basis)
        for side, _ in SIDES:
            a = [sk.head(P, f"{b}.{side}") for b in ("thigh", "shin", "hindfoot", "hindtoe")]
            for i in range(2):
                u, v = (a[i] - a[i + 1]), (a[i + 2] - a[i + 1])
                best = min(best, math.degrees(u.angle(v)))
    report.check("Hop: the back legs are straight in the air", best >= 165.0, f"knee and ankle open to {best:.0f} deg")
    worst = 0.0
    for basis in m.frames["Swim"]:
        P = sk.fk(basis)
        v = sk.tail(P, "chest") - sk.head(P, "hips")
        worst = max(worst, abs(math.degrees(math.atan2(v.z, math.hypot(v.x, v.y)))))
    report.check("Swim: the body is level", worst <= 8.0, f"back tilts at most {worst:.1f} deg from level")
    jaw = max(abs(basis.get("jaw", Matrix()).to_quaternion().angle) for fr in m.frames.values() for basis in fr)
    report.check("the mouth stays shut", jaw < 1e-4, f"jaw turns at most {math.degrees(jaw):.2f} deg")
    report.check("Croak: the throat blows up", m.facts.get("croak_scale", 1) >= 1.8,
                 f"pouch scale up to {m.facts.get('croak_scale', 1):.2f}")
    return report.rows[start:]


# ---------------------------------------------------------------- pictures

def real_outline(plan):
    """Side outline of a crouching common frog (facing +z) from its snout-vent length L, in proportions measured from
    photographs of sitting frogs (sitting height about 0.55 L). Points (z, y) in metres, z = 0 at the vent."""
    L = plan["size"]["length_m"]
    pts = [(0.00, 0.20), (0.02, 0.32), (0.10, 0.42), (0.25, 0.47), (0.45, 0.50), (0.62, 0.53), (0.70, 0.56),
           (0.76, 0.56), (0.82, 0.52), (0.92, 0.42), (1.00, 0.30), (0.98, 0.22), (0.86, 0.16), (0.72, 0.12),
           (0.66, 0.05), (0.66, 0.0), (0.80, 0.0), (0.56, 0.0), (0.40, 0.03), (0.30, 0.0), (-0.02, 0.0),
           (-0.05, 0.06), (-0.02, 0.15), (0.00, 0.20)]
    return [(z * L, y * L) for z, y in pts]


def turned_centre(V, degrees):
    a = math.radians(degrees)
    xb, yb = V[:, 0], -V[:, 2]
    x = xb * math.cos(a) - yb * math.sin(a)
    y = xb * math.sin(a) + yb * math.cos(a)
    return (x.min() + x.max()) / 2, (y.min() + y.max()) / 2


def posed_target(m, height):
    """The chest's posed position (Blender), so travelling frames stay centred."""
    arm = m.armature
    bpy.context.view_layer.update()
    c = arm.matrix_world @ arm.pose.bones["chest"].head
    return Vector((c.x, c.y, max(c.z, height * 0.45)))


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

    if "review" in only:
        sheet = render.load(os.path.join(util.REFERENCE, sid, "model-sheet.jpg"))
        sh, sw = sheet.shape[:2]
        boxes = render.figures(sheet)
        if len(boxes) != len(VIEWS):
            log(f"found {len(boxes)} figures on the sheet, expected {len(VIEWS)}: spacing them evenly")
            boxes = [(int(sw * i / len(VIEWS)), int(sh * 0.36), int(sw * (i + 1) / len(VIEWS)), int(sh * 0.72))
                     for i in range(len(VIEWS))]
        ppm = float(np.median([(b[3] - b[1]) for b in boxes])) / H
        for (name, ang), b in zip(VIEWS, boxes):            # ... and no wider than its figure on the sheet
            a = math.radians(ang)
            xb = V[:, 0] * math.cos(a) - (-V[:, 2]) * math.sin(a)
            ppm = min(ppm, (b[2] - b[0]) / float(xb.max() - xb.min()))
        canvas = render.blank(sw, sh, (1, 1, 1))
        for (name, ang), b in zip(VIEWS, boxes):
            a = math.radians(ang)
            xb = V[:, 0] * math.cos(a) - (-V[:, 2]) * math.sin(a)
            cx = (xb.min() + xb.max()) / 2
            ox = (b[0] + b[2]) / 2 - cx * ppm
            oy = b[3]
            studio.turn(ang)
            studio.ortho((sw, sh), ppm, 5.0, (ox, oy))
            x0 = int(ox + xb.min() * ppm) - 30
            x1 = int(ox + xb.max() * ppm) + 30
            img = studio.shoot((max(0, x0), 20, min(sw, x1), sh - 10))
            render.over(canvas, img, max(0, x0), 20)
        studio.turn(0)
        rows = [("MODEL SHEET (REFERENCE)", sheet), ("BUILD, SAME VIEWS", canvas)]
        tiles = []
        picks = {"Idle": (1.4, -38), "Hop": (0.2, -90), "Croak": (0.6, -30), "Swim": (0.5, -90)}
        tw = sw // len(CLIPS)
        for name in CLIPS:
            tp, ang = picks[name]
            render.set_clip(m.armature, m.actions[name], int(round(tp * FPS)))
            studio.turn(ang)
            studio.persp((tw, tw), 0, 8, lens=60, fill=0.85, target=posed_target(m, H))
            tiles.append((name, render.flatten(studio.shoot())))
        render.set_clip(m.armature, None, 0)
        studio.turn(0)
        clip_row = render.blank(sw, tw + 34)
        for i, (name, img) in enumerate(tiles):
            render.over(clip_row, img, i * tw, 34)
            render.text(clip_row, f"{name} {CLIPS[name]:.1f} S", i * tw + 10, 4, 2)
            if name in m.speeds:
                render.text(clip_row, f"{m.speeds[name]:.2f} M/S", i * tw + 10, 20, 2)
        # side silhouette over a crouching frog's outline
        sil_h = 420
        ppm2 = (sil_h - 90) / (H * 1.25)
        studio.turn(-90)
        L = plan["size"]["length_m"]
        vent = float(V[:, 2].min())
        zmid = (vent + float(V[:, 2].max())) / 2
        ox = sw * 0.5 + zmid * ppm2
        studio.ortho((sw, sil_h), ppm2, 0.0, (ox, sil_h - 20))
        img = studio.shoot()
        studio.turn(0)
        sil = render.blank(sw, sil_h)
        a = img[..., 3:4]
        fill = np.array([0.93, 0.62, 0.48])
        sil[..., :3] = sil[..., :3] * (1 - a) + (fill * 0.55 + img[..., :3] * 0.45) * a
        snout = float(V[:, 2].max())
        pts = [(ox - (snout - L + z) * ppm2, sil_h - 20 - y * ppm2) for z, y in real_outline(plan)]
        render.line(sil, pts, (0.1, 0.25, 0.6), 3)
        render.line(sil, [(20, sil_h - 20), (sw - 20, sil_h - 20)], (0.6, 0.6, 0.6), 1)
        render.text(sil, "SIDE SILHOUETTE (FILLED) OVER A CROUCHING FROG OUTLINE FROM ITS SNOUT-VENT LENGTH (BLUE)",
                    16, 10, 2)
        render.text(sil, f"PLAN: SNOUT-VENT {L:.3f} M.  BUILD: {report.facts.get('length_m', 0):.3f} M.  "
                         f"HOP TRAVELS {m.facts.get('hop_distance', 0):.2f} M", 16, 32, 2)
        title_h = 56
        heights = [title_h] + [r_[1].shape[0] + 30 for r_ in rows] + [clip_row.shape[0] + 30, sil_h + 10]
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
        studio.scene.cycles.samples = 8
        tw = 240
        strip = render.blank(tw * 8, (tw + 20) * len(CLIPS) * 2)
        y = 0
        for name in CLIPS:
            nfr = int(round(CLIPS[name] * FPS))
            for ang in (-90, -38):
                studio.turn(ang)
                for i in range(8):
                    f = int(round(i * nfr / 8))
                    render.set_clip(m.armature, m.actions[name], f)
                    studio.persp((tw, tw), 0, 6, lens=60, fill=0.7, target=posed_target(m, H))
                    render.over(strip, render.flatten(studio.shoot()), i * tw, y + 20)
                    render.text(strip, f"{name} {f}", i * tw + 6, y + 4, 2)
                y += tw + 20
        render.set_clip(m.armature, None, 0)
        studio.turn(0)
        render.save(strip, os.path.join(out, "frames.jpg"), 85)
        studio.scene.cycles.samples = 24
        log(f"contact strips {os.path.join(out, 'frames.jpg')}")

    if "frames" in only or "face" in only:
        face = render.blank(1500, 500)
        for i, ang in enumerate((0, -38, -90)):
            studio.turn(ang)
            studio.persp((500, 500), 0, 4, lens=60, fill=2.2, target=Vector((0, -0.022 * m.design.s, H * 0.72)))
            render.over(face, render.flatten(studio.shoot()), i * 500, 0)
        studio.turn(0)
        render.save(face, os.path.join(out, "face.jpg"), 90)
        log(f"face close-ups {os.path.join(out, 'face.jpg')}")

    if "gallery" in only:
        studio.scene.cycles.samples = int(96 * q)
        studio.turn(-38)
        cx, cy = turned_centre(V, -38)
        studio.persp((1200, 1500), 0, 10, lens=80, fill=1.0, target=Vector((cx, cy, H * 0.42)))
        img = render.flatten(studio.shoot())
        studio.turn(0)
        path = os.path.join(util.ROOT, plan["folder"], "screenshots", sid + ".jpg")
        render.save(img, path, 92)
        log(f"gallery picture {path}")
    log(f"pictures in {time.time() - t0:.1f} s")

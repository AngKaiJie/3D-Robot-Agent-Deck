"""Upright: apes, monkeys, lemurs, kangaroos, meerkats and climbers (koala, sloth). Pilot: the chimpanzee.

An upright animal stands on four limbs or two, and its arms end in hands that grip. Its hip can stand it up (a
kangaroo, a meerkat on watch) or hold it on all fours with the shoulders above the hips (the apes). The chimpanzee's
rest pose is the knuckle-walking stance: long, nearly straight arms resting on the knuckles of curled fingers, flat
feet, the back sloping down from the shoulders to the rump.

The body is built as separately meshed groups joined into one skinned mesh, so pieces that overlap never fuse:
  - body: one moulded surface of the trunk, neck, head and face, arms and legs (the face mask painted on);
  - ears: round cups that stand out from the sides of the head (finer grid);
  - hands: a palm, four fingers of three segments and a thumb each (finer grid);
  - feet: a sole, four toes and a big toe each (finer grid).
The eyes are glossy domes and the nostrils small decals. A species preset (SHAPES) holds metres read off its model
sheet for an animal of the preset's head-body `length`; the plan's real sizes then scale it, so the sizes in the plan
win.

Bones: root, hips, spine.1, spine.2, chest, neck.1, neck.2, head, jaw, ear.L/R, tail.1 ... tail.K (species with a tail;
none for the apes), and per side shoulder (the clavicle), upperarm, forearm, hand, fingers.1 (the four proximal
phalanges together), fingers.2 (the middle and end phalanges, together), thumb; thigh, shin, foot, toes (the four
small toes together), bigtoe. Each limb ends in a planted point: the head of fingers.2 (the knuckles a knuckle-walker
stands on) and the head of toes (the ball of the foot).
Clips: Idle, Walk (a knuckle-walk for the apes), Sit, Look; Hop for kangaroos (later).
"""
import math
import os
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

from common import anim, beads, materials, patterns, render, rig, shapes, util
from common.refine import refine
from common.rig import Chain
from common.shapes import ellipsoid, round_cone, tube
from common.util import FPS, bl, log

OUTLINE_DEFAULT = False          # decided at Gate 1 (2026-12-31): no toon outline on any model
SIDES = (("L", 1.0), ("R", -1.0))
LIMB_BONES = {"F": ("upperarm", "forearm", "hand", "fingers.1", "fingers.2", "thumb"),
              "H": ("thigh", "shin", "foot", "toes", "bigtoe")}
LIMBS = {f"{side}{k}": tuple(f"{b}.{side}" for b in LIMB_BONES[k]) for side, _ in SIDES for k in "FH"}
CONTACT = {"F": 4, "H": 3}       # the limb bone whose head is the planted point: fingers.2 (knuckles), toes (ball)
TRUNK = ("hips", "spine.1", "spine.2", "chest")

# ---------------------------------------------------------------- species shape presets
# Metres, read off the model sheet for an animal of head-body length `length` (the rest pose's extent from the lips
# to the rump); x is the animal's left, y up, z forward; the origin is on the floor between the hands and the feet.
# Parts are (name, centre, radii, blend); a name ending in ".L" is mirrored to ".R".

SHAPES = {
    "chimpanzee": dict(
        length=0.78, tail_bones=0,
        grid=0.004, body_tris=5500, ears_grid=0.0018, ears_tris=1700, hands_grid=0.002, hands_tris=1760,
        feet_grid=0.002, feet_tris=1400, sigma=0.012,
        # the trunk chain, back to front: hips (pelvis centre), spine.1, spine.2, chest, neck base
        spine=[(0, 0.345, -0.215), (0, 0.380, -0.125), (0, 0.415, -0.045), (0, 0.445, 0.025), (0, 0.480, 0.080)],
        neck=[(0, 0.480, 0.080), (0, 0.525, 0.100), (0, 0.570, 0.120)],
        head=((0, 0.570, 0.120), (0, 0.600, 0.400)),
        jaw=((0, 0.520, 0.220), (0, 0.475, 0.380)),
        trunk_parts=[("chest", (0, 0.455, 0.025), (0.172, 0.130, 0.145), 0.0),
                     ("belly", (0, 0.375, -0.095), (0.158, 0.122, 0.140), 0.09),
                     ("rump", (0, 0.368, -0.212), (0.148, 0.106, 0.122), 0.09)],
        haunch=("haunch.L", (0.094, 0.318, -0.212), (0.074, 0.085, 0.090), 0.07),
        deltoid=("deltoid.L", (0.200, 0.470, 0.055), (0.078, 0.082, 0.078), 0.07),
        neck_part=("neck", (0, 0.510, 0.090), (0.130, 0.090, 0.100), 0.05),
        # the head: a big round skull with the face in front of it, soft brows over the eyes, a small nose, one
        # rounded muzzle, the chin (on the jaw) under it, the black cheeks
        skull=[("cranium", (0, 0.700, 0.132), (0.212, 0.198, 0.200), 0.05),
               ("jowl.L", (0.118, 0.578, 0.165), (0.082, 0.070, 0.088), 0.04),
               ("face", (0, 0.658, 0.245), (0.200, 0.160, 0.125), 0.04),
               ("brow.L", (0.088, 0.752, 0.320), (0.082, 0.028, 0.042), 0.035),
               ("cheek.L", (0.100, 0.600, 0.290), (0.075, 0.065, 0.065), 0.03),
               ("muzzle", (0, 0.548, 0.335), (0.128, 0.098, 0.118), 0.045),
               ("nose", (0, 0.632, 0.374), (0.042, 0.030, 0.030), 0.02)],
        chin=[("chin", (0, 0.470, 0.315), (0.095, 0.050, 0.065), 0.04)],
        # the face mask: the skin is where the surface lies inside two brow lobes and a lower (muzzle and chin) lobe,
        # ellipsoids (centre, radii) joined smoothly (k: the brow lobes to each other, then to the lower one), so its
        # edge is one smooth curve: two arches over the brows, down the cheeks and under the jaw
        mask=dict(brow=((0.08, 0.70, 0.42), (0.125, 0.095, 0.30)), lower=((0.0, 0.565, 0.40), (0.118, 0.16, 0.22)),
                  k=(0.02, 0.035)),
        eye=dict(at=(0.104, 0.685, 0.36), r=0.044, sink=0.38, highlight=(0.35, 0.55, 0.75), cap=0.25),
        nostril=dict(at=(0.0145, 0.622, 0.41), size=(0.0085, 0.0055), hint=(0.4, 1.0, 0.0)),
        mouth=dict(at=(0.0, 0.503, 0.46), size=(0.062, 0.0042), hint=(1.0, 0.0, 0.0)),
        # ears (left): the root (bone head) inside the head, the cup's centre, the way its hollow faces, its radii
        # (across, up, thickness), the hollow's radii and how far it is set into the front face, the stalk
        ear=dict(root=(0.190, 0.690, 0.125), centre=(0.278, 0.692, 0.108), normal=(0.62, 0.05, 0.78),
                 radii=(0.075, 0.112, 0.022), hollow=(0.056, 0.086, 0.024), set=0.024,
                 stalk=((0.212, 0.686, 0.128), (0.034, 0.072, 0.032))),
        # arms (left): the clavicle, then shoulder, elbow, wrist; radii along the arm
        clavicle=((0.050, 0.500, 0.070), (0.205, 0.485, 0.055)),
        arm=[(0.205, 0.485, 0.055), (0.228, 0.305, 0.058), (0.240, 0.125, 0.172)],
        arm_r=(0.072, 0.066, 0.060),
        # the knuckle-walking fist (left): the knuckle line (MCP), the PIP knuckles resting on the floor, the curled
        # finger tips; the palm's radius at the wrist and the knuckles and its squash (across, depth); per finger
        # (index to little): offset across the hand (+ toward the outside), radius, extra length; how far the middle
        # segment runs back along the floor and how the tip curls up (back, up); the thumb (base, tip, radii)
        hand=dict(mcp=(0.243, 0.070, 0.190), pip=(0.245, 0.019, 0.212), tip=(0.245, 0.045, 0.176),
                  palm=(0.046, 0.044, (1.32, 0.98)),
                  fingers=[(-0.050, 0.0178, 0.000), (-0.017, 0.0186, 0.006), (0.017, 0.0182, 0.003),
                           (0.049, 0.0166, -0.007)],
                  back=0.032, curl=(0.004, 0.026),
                  thumb=((0.192, 0.095, 0.162), (0.184, 0.052, 0.198), 0.0185, 0.0158)),
        # legs (left): hip, knee, ankle; radii along the leg
        leg=[(0.115, 0.340, -0.205), (0.122, 0.205, -0.140), (0.112, 0.068, -0.190)],
        leg_r=(0.078, 0.066, 0.052),
        # the foot (left): the ball (toes bone head), the toe tips, the heel; the sole's radii at the heel and the
        # ball and its squash (across, up); the ankle bulb; per toe (second to fifth): offset across from the ball
        # (+ outside), radius, length; the big toe (base, tip, radii)
        foot=dict(ball=(0.105, 0.0285, -0.108), tip=(0.100, 0.016, -0.068), heel=(0.112, 0.033, -0.270),
                  sole=(0.036, 0.032, (1.45, 0.88)), instep=((0.112, 0.055, -0.188), (0.108, 0.038, -0.128),
                                                               0.042, 0.033),
                  toes=[(-0.010, 0.0125, 0.040), (0.010, 0.0122, 0.038), (0.029, 0.0115, 0.034),
                        (0.045, 0.0105, 0.028)],
                  bigtoe=((0.078, 0.019, -0.140), (0.050, 0.017, -0.092), 0.0175, 0.0150)),
        palette=dict(hair=0, skin=1),
        # Walk: frames per cycle, ground speed, stance frames (fore, hind), touch-down frame of each limb (a
        # diagonal-sequence walk), swing lift (hand, foot), where the stance is centred from the rest spot (hand,
        # foot), how much of the shoulders' and hips' vault to use
        walk=dict(frames=28, speed=0.24, stance=(18, 18), touchdown={"LH": 0, "RF": 4, "RH": 14, "LF": 18},
                  lift=(0.050, 0.034), centre=(-0.060, 0.0), vault=0.7, heel=0.35, knees=0.35),
        # sit: how far the hips roll back, the curl of spine.1, spine.2 and the chest (a rounded back), how far the
        # neck lifts (up, forward in the chest's frame) and bends with the head to face forward, where the feet step
        # (out, forward), the knees' and elbows' spread, where the hands rest (half spread, ahead of the feet) and
        # how far they tip over their knuckles
        sit=dict(length=4.5, pitch=0.75, curl=(0.05, 0.25, 0.40), lift=(0.05, 0.0), neck=0.0, head=0.0,
                 feet=(0.07, 0.16), knees=0.3, elbows=0.4, hands=(0.30, 0.08), tilt=-0.25),
    ),
}


def preset(plan):
    S = SHAPES[plan["id"]]
    return S, plan["size"]["length_m"] / S["length"]


def clip_lengths(plan):
    S, _ = preset(plan)
    return {"Idle": 4.0, "Walk": S["walk"]["frames"] / FPS, "Sit": S["sit"]["length"], "Look": 3.0}


GAITS = {"Walk"}
LOOPS = {"Idle", "Walk"}


# ---------------------------------------------------------------- small helpers

def smooth_pulse(t, a, b, ramp):
    """0 before a, eases to 1 over `ramp`, holds, eases back to 0 ending at b."""
    if t <= a or t >= b:
        return 0.0
    return min(util.ease((t - a) / ramp), util.ease((b - t) / ramp))


def mix(a, b, t):
    ca, cb = util.hex_rgb(a), util.hex_rgb(b)
    return "#" + "".join(f"{int(round((x + (y - x) * t) * 255)):02x}" for x, y in zip(ca, cb))


def mirror_x(p, sx):
    return np.asarray(p, float) * np.array([sx, 1.0, 1.0])


def sided(specs):
    """Expand (name, centre, radii, blend) specs: a name ending in '.L' gets its mirrored '.R' twin."""
    out = []
    for name, c, r, k in specs:
        out.append((name, np.asarray(c, float), np.asarray(r, float), k))
        if name.endswith(".L"):
            out.append((name[:-2] + ".R", mirror_x(c, -1), np.asarray(r, float), k))
    return out


def rot(axis, angle):
    """Blender 3x3 rotation about an animal-space axis."""
    if abs(angle) < 1e-12:
        return Matrix.Identity(3)
    return Matrix.Rotation(angle, 3, Vector(bl(axis)).normalized())


def periodic_lowpass(v, harmonics):
    """A periodic sequence (one value per frame, the last frame excluded) keeping its first `harmonics` harmonics."""
    v = np.asarray(v, float)
    c = np.fft.rfft(v)
    c[harmonics + 1:] = 0
    return np.fft.irfft(c, len(v))


# ---------------------------------------------------------------- the design: bones, mesh groups, zones

class Design:
    pass


def design(plan):
    S, s = preset(plan)
    d = Design()
    d.S, d.s = S, s
    P = lambda p: np.asarray(p, float) * s                              # noqa: E731
    d.P = P
    sp = [P(p) for p in S["spine"]]
    nk = [P(p) for p in S["neck"]]
    hd = [P(p) for p in S["head"]]
    jw = [P(p) for p in S["jaw"]]
    F = (0, 0, 1)

    # bones -----------------------------------------------------------------
    bones = [dict(name="root", head=(0, 0, 0), tail=(0, 0, 0.1 * s), up=(0, 1, 0))]
    for i, name in enumerate(TRUNK):
        bones.append(dict(name=name, head=sp[i], tail=sp[i + 1], parent="root" if i == 0 else TRUNK[i - 1],
                          connect=i > 0))
    bones += [dict(name="neck.1", head=nk[0], tail=nk[1], parent="chest", up=F),
              dict(name="neck.2", head=nk[1], tail=nk[2], parent="neck.1", connect=True, up=F),
              dict(name="head", head=hd[0], tail=hd[1], parent="neck.2", connect=True),
              dict(name="jaw", head=jw[0], tail=jw[1], parent="head")]
    e = S["ear"]
    for side, sx in SIDES:
        bones.append(dict(name=f"ear.{side}", head=mirror_x(e["root"], sx) * s, tail=mirror_x(e["centre"], sx) * s,
                          parent="head", up=(0, 1, 0)))
    d.tail_names = [f"tail.{i + 1}" for i in range(S["tail_bones"])]
    d.limbs = {}
    h, ft = S["hand"], S["foot"]
    for side, sx in SIDES:
        m = lambda p, sx=sx: mirror_x(p, sx) * s                      # noqa: E731
        cl = [m(p) for p in S["clavicle"]]
        sh, el, wr = (m(p) for p in S["arm"])
        J = dict(shoulder=sh, elbow=el, wrist=wr, mcp=m(h["mcp"]), pip=m(h["pip"]), tip=m(h["tip"]),
                 thumb=(m(h["thumb"][0]), m(h["thumb"][1])))
        d.limbs[side + "F"] = J
        bones += [dict(name=f"shoulder.{side}", head=cl[0], tail=cl[1], parent="chest", up=(0, 1, 0)),
                  dict(name=f"upperarm.{side}", head=sh, tail=el, parent=f"shoulder.{side}", connect=True, up=F),
                  dict(name=f"forearm.{side}", head=el, tail=wr, parent=f"upperarm.{side}", connect=True, up=F),
                  dict(name=f"hand.{side}", head=wr, tail=J["mcp"], parent=f"forearm.{side}", connect=True, up=F),
                  dict(name=f"fingers.1.{side}", head=J["mcp"], tail=J["pip"], parent=f"hand.{side}", connect=True,
                       up=F),
                  dict(name=f"fingers.2.{side}", head=J["pip"], tail=J["tip"], parent=f"fingers.1.{side}",
                       connect=True, up=(0, 1, 0)),
                  dict(name=f"thumb.{side}", head=J["thumb"][0], tail=J["thumb"][1], parent=f"hand.{side}", up=F)]
        hip, knee, ankle = (m(p) for p in S["leg"])
        J = dict(hip=hip, knee=knee, ankle=ankle, ball=m(ft["ball"]), tip=m(ft["tip"]), heel=m(ft["heel"]),
                 bigtoe=(m(ft["bigtoe"][0]), m(ft["bigtoe"][1])))
        d.limbs[side + "H"] = J
        bones += [dict(name=f"thigh.{side}", head=hip, tail=knee, parent="hips", up=F),
                  dict(name=f"shin.{side}", head=knee, tail=ankle, parent=f"thigh.{side}", connect=True, up=F),
                  dict(name=f"foot.{side}", head=ankle, tail=J["ball"], parent=f"shin.{side}", connect=True),
                  dict(name=f"toes.{side}", head=J["ball"], tail=J["tip"], parent=f"foot.{side}", connect=True),
                  dict(name=f"bigtoe.{side}", head=J["bigtoe"][0], tail=J["bigtoe"][1], parent=f"foot.{side}")]
    d.bones = bones
    d.bone_names = [b["name"] for b in bones]

    body_groups(plan, d)
    return d


def cuff(name, pts, radii, top, up, pad, bind):
    """The end of a limb tube of the body (through pts with radii) below the plane through `top` square to `up`, as
    a sleeve `pad` thicker, for the hand or foot mesh: the body's black limb goes into it there, so the line between
    the black and the skin is that plane's, crisp."""
    sleeve = tube(name, pts, [r + pad for r in radii])
    edge = 0.25 * pad

    def fn(p):
        return shapes.smax(sleeve.fn(p), (p - top) @ up, edge)
    return shapes.Part(name, fn, sleeve.bbox, bind=bind)


def body_groups(plan, d):
    S, s, P = d.S, d.s, d.P
    pal = S["palette"]
    sp = [P(p) for p in S["spine"]]
    nk = [P(p) for p in S["neck"]]
    trunk_chain = Chain(sp, list(TRUNK), 0.05 * s)
    neck_chain = Chain([sp[3]] + nk, ["chest", "neck.1", "neck.2"], 0.03 * s)

    def E(spec, bind):
        name, c, r, k = spec
        return ellipsoid(name, np.asarray(c) * s, np.asarray(r) * s, k=k * s, bind=bind)

    # the trunk and neck
    parts = [E((n, c, r, k), trunk_chain) for n, c, r, k in sided(S["trunk_parts"])]
    for spec in sided([S["haunch"]]):
        side = spec[0][-1]
        parts.append(E(spec, {f"thigh.{side}": 0.45, "hips": 0.55}))
    for spec in sided([S["deltoid"]]):
        side = spec[0][-1]
        parts.append(E(spec, {f"upperarm.{side}": 0.2, f"shoulder.{side}": 0.8}))
    parts.append(E(S["neck_part"], neck_chain))
    # the head: skull and face on `head`, the chin on `jaw`
    head_parts = [E(spec, {"head": 1}) for spec in sided(S["skull"])]
    chin_parts = [E(spec, {"jaw": 1}) for spec in sided(S["chin"])]
    parts += head_parts + chin_parts
    d.head_parts = head_parts + chin_parts
    # arms and legs: tubes from inside the shoulder and hip down into the hand and foot
    arm_chain, leg_chain, arm_tube, leg_tube = {}, {}, {}, {}
    for side, sx in SIDES:
        J = d.limbs[side + "F"]
        nm = [f"upperarm.{side}", f"forearm.{side}", f"hand.{side}"]
        r = [v * s for v in S["arm_r"]]
        # the forearm ends just past the wrist in a small round tip, well inside the hand
        a0 = J["shoulder"] + (J["shoulder"] - J["elbow"]) * 0.08
        a1 = J["wrist"] + (J["mcp"] - J["wrist"]) / np.linalg.norm(J["mcp"] - J["wrist"]) * 0.024 * s
        up = (J["elbow"] - J["wrist"]) / np.linalg.norm(J["elbow"] - J["wrist"])
        top = J["wrist"] + up * 0.03 * s
        r_top = r[1] + (r[2] - r[1]) * (1 - 0.03 * s / np.linalg.norm(J["elbow"] - J["wrist"]))
        # the chain starts at the clavicle, so the top of the arm (above the shoulder joint) goes with the shoulder and
        # doesn't swing back into the neck as the arm swings forward
        clav = mirror_x(S["clavicle"][0], sx) * s
        arm_chain[side] = Chain([clav, J["shoulder"], J["elbow"], J["wrist"], J["mcp"]], [f"shoulder.{side}"] + nm,
                                0.03 * s)
        arm_tube[side] = ([top, J["wrist"], a1], [r_top, r[2], 0.034 * s])
        parts.append(tube(f"arm.{side}", [a0, J["elbow"], J["wrist"], a1], r + [0.034 * s], k=0.04 * s,
                          bind=arm_chain[side]))
        J = d.limbs[side + "H"]
        nm = [f"thigh.{side}", f"shin.{side}", f"foot.{side}"]
        r = [v * s for v in S["leg_r"]]
        a0 = J["hip"] + (J["hip"] - J["knee"]) * 0.10
        a1 = J["ankle"] + (J["ball"] - J["ankle"]) / np.linalg.norm(J["ball"] - J["ankle"]) * 0.020 * s
        up = (J["knee"] - J["ankle"]) / np.linalg.norm(J["knee"] - J["ankle"])
        top = J["ankle"] + up * 0.03 * s
        r_top = r[1] + (r[2] - r[1]) * (1 - 0.03 * s / np.linalg.norm(J["knee"] - J["ankle"]))
        leg_chain[side] = Chain([J["hip"], J["knee"], J["ankle"], J["ball"]], nm, 0.03 * s)
        leg_tube[side] = ([top, J["ankle"], a1], [r_top, r[2], 0.032 * s])
        parts.append(tube(f"leg.{side}", [a0, J["knee"], J["ankle"], a1], r + [0.032 * s], k=0.05 * s,
                          bind=leg_chain[side]))
    d.body_parts = parts

    # the face mask (negative inside): the skin is where the surface lies inside the smooth union of the lobes
    M = S["mask"]
    (bc, br), (lc, lr), (kb, kl) = M["brow"], M["lower"], M["k"]
    lobes = [ellipsoid(f"mask.brow.{side}", mirror_x(bc, sx) * s, np.asarray(br) * s) for side, sx in SIDES]
    lower = ellipsoid("mask.lower", np.asarray(lc) * s, np.asarray(lr) * s)

    def face(p):
        brows = shapes.smin(lobes[0].fn(p), lobes[1].fn(p), kb * s)
        return shapes.smin(brows, lower.fn(p), kl * s)

    # ears ------------------------------------------------------------------------
    e = S["ear"]
    ears = []
    for side, sx in SIDES:
        n = mirror_x(e["normal"], sx)
        n = n / np.linalg.norm(n)
        u = np.cross([0, 1.0, 0], n)
        u /= np.linalg.norm(u)
        v = np.cross(n, u)
        c = mirror_x(e["centre"], sx) * s
        ax = np.stack([u, v, n])
        ears.append(ellipsoid(f"ear.{side}", c, np.asarray(e["radii"]) * s, axes=ax, bind={f"ear.{side}": 1}))
        ears.append(ellipsoid(f"ear.{side}.hollow", c + n * e["set"] * s, np.asarray(e["hollow"]) * s, axes=ax,
                              k=0.010 * s, op="subtract"))
        sc, sr = e["stalk"]
        ears.append(ellipsoid(f"ear.{side}.stalk", mirror_x(sc, sx) * s, np.asarray(sr) * s, k=0.012 * s,
                              bind={f"ear.{side}": 1}))
    d.ear_parts = ears

    # hands: the knuckle-walking fist, with the end of the forearm as a black cuff ---------------------------------
    h = S["hand"]
    hands = []
    for side, sx in SIDES:
        J = d.limbs[side + "F"]
        wrist, mcp, pip = J["wrist"], J["mcp"], J["pip"]
        up = (J["elbow"] - wrist) / np.linalg.norm(J["elbow"] - wrist)
        hands.append(cuff(f"cuff.{side}", *arm_tube[side], wrist + up * 0.006 * s, up, 0.0012 * s, arm_chain[side]))
        down = (mcp - wrist) / np.linalg.norm(mcp - wrist)
        across = np.array([sx, 0.0, 0.0])                       # toward the outside of the hand
        fwd = np.array([0.0, 0.0, 1.0])                         # the back of the hand faces forward
        r_w, r_m, sq = h["palm"]
        hands.append(round_cone(f"palm.{side}", wrist - up * 0.008 * s, mcp, r_w * s, r_m * s, squash=sq,
                                ref=(0, 0, 1), k=0.008 * s, bind=arm_chain[side]))
        n1, n2 = f"fingers.1.{side}", f"fingers.2.{side}"
        for i, (off, r, extra) in enumerate(h["fingers"]):
            o = across * off * s
            a = mcp + o - down * 0.006 * s
            b = pip + o + fwd * extra * s
            c = b - fwd * (h["back"] + extra) * s
            c[1] = r * s + 0.0006 * s
            t = c - fwd * h["curl"][0] * s + np.array([0, h["curl"][1] * s, 0])
            hands.append(tube(f"finger.{side}.{i}", [a, b, c, t], [r * 1.05 * s, r * s, r * 0.97 * s, r * 0.92 * s],
                              k=0.005 * s, k_inner=0.006 * s, bind=Chain([a, b, t], [n1, n2], 0.006 * s)))
        tb, tt, tr0, tr1 = h["thumb"]
        hands.append(round_cone(f"thumb.{side}", mirror_x(tb, sx) * s, mirror_x(tt, sx) * s, tr0 * s, tr1 * s,
                                k=0.007 * s, bind={f"thumb.{side}": 1}))
    d.hand_parts = hands

    # feet, with the end of the shin as a black cuff ------------------------------------------------------------
    f = S["foot"]
    feet = []
    for side, sx in SIDES:
        J = d.limbs[side + "H"]
        up = (J["knee"] - J["ankle"]) / np.linalg.norm(J["knee"] - J["ankle"])
        feet.append(cuff(f"cuff.{side}", *leg_tube[side], J["ankle"] + up * 0.008 * s, up, 0.0012 * s,
                         leg_chain[side]))
        rh, rb, sq = f["sole"]
        heel, ball = J["heel"], J["ball"]
        feet.append(round_cone(f"sole.{side}", heel, ball, rh * s, rb * s, squash=sq, ref=(0, 1, 0), k=0.01 * s,
                               bind={f"foot.{side}": 1}))
        i0, i1, ir0, ir1 = f["instep"]
        feet.append(round_cone(f"instep.{side}", mirror_x(i0, sx) * s, mirror_x(i1, sx) * s, ir0 * s, ir1 * s,
                               squash=(1.1, 1.0), ref=(0, 1, 0), k=0.012 * s, bind=leg_chain[side]))
        fwd = (J["tip"] - ball) * np.array([1, 0, 1])
        fwd /= np.linalg.norm(fwd)
        across = np.cross([0, 1.0, 0], fwd) * -sx
        across = np.array([sx * abs(across[0]), 0.0, across[2]])
        for i, (off, r, length) in enumerate(f["toes"]):
            a = ball + across * off * s - fwd * 0.012 * s
            a[1] = r * s + 0.0005 * s
            b = a + fwd * (length + 0.012) * s
            b[1] = r * 0.92 * s + 0.0005 * s
            feet.append(round_cone(f"toe.{side}.{i}", a, b, r * s, r * 0.92 * s, k=0.005 * s,
                                   bind={f"toes.{side}": 1}))
        tb, tt, tr0, tr1 = f["bigtoe"]
        a, b = mirror_x(tb, sx) * s, mirror_x(tt, sx) * s
        a[1], b[1] = tr0 * s + 0.0005 * s, tr1 * s + 0.0005 * s
        feet.append(round_cone(f"bigtoe.{side}", a, b, tr0 * s, tr1 * s, k=0.008 * s, bind={f"bigtoe.{side}": 1}))
    d.foot_parts = feet

    d.groups = [
        dict(name="body", parts=parts, grid=S["grid"] * s, tris=S["body_tris"], mat=pal["hair"],
             zones=[(pal["skin"], face)], sigma=S["sigma"] * s),
        dict(name="ears", parts=ears, grid=S["ears_grid"] * s, tris=S["ears_tris"], mat=pal["skin"], zones=[],
             sigma=0.004 * s),
        dict(name="hands", parts=hands, grid=S["hands_grid"] * s, tris=S["hands_tris"], mat=pal["skin"],
             zones=[], sigma=0.004 * s),
        dict(name="feet", parts=feet, grid=S["feet_grid"] * s, tris=S["feet_tris"], mat=pal["skin"],
             zones=[], sigma=0.004 * s),
    ]
    d.eye_parts = head_parts
    d.colours = dict(dark=mix(plan["colours"][pal["skin"]]["hex"], plan["colours"][pal["hair"]]["hex"], 0.6))


# ---------------------------------------------------------------- build

class Model:
    pass


def build(plan, with_outline=False):
    t0 = time.time()
    if with_outline:
        log("the upright generator makes no toon outline (Gate 1): ignoring --outline on")
    d = design(plan)
    S, s = d.S, d.s
    sid = plan["id"]
    coll = bpy.data.collections.new(sid)
    bpy.context.scene.collection.children.link(coll)
    names = d.bone_names
    head = names.index("head")
    Vs, Fs, Ms, Ns, Ws = [], [], [], [], []
    nv = 0
    d.group_ranges = {}

    def add(V, F, M, N, W, name):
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
        V, F = shapes.body_mesh(parts, g["grid"], g["tris"])
        M = np.full(len(F), g["mat"], dtype=np.int64)
        proj = lambda q, parts=parts: shapes.project(parts, q, 2)        # noqa: E731
        for mat, fn in g["zones"]:
            # split the edges the zone's edge crosses first, so the line between the colours is smooth
            V, F, M = refine(V, F, M, fn, proj, rounds=5, min_len=1.0 * d.s, tol=0.2 * d.s)
            V, F, M = patterns.paint(V, F, M, fn(V), mat, project=proj)
        N = shapes.normals(parts, V)
        W = rig.skin(parts, V, names, g["sigma"])
        log(f"{g['name']}: {len(F)} triangles")
        add(V, F, M, N, W, g["name"])

    n_mats = len(plan["colours"]) + len(d.colours)
    dark = len(plan["colours"])
    # eyes: inserted glossy domes with a painted highlight
    e = S["eye"]
    hl = np.array(e["highlight"], float)
    hl /= np.linalg.norm(hl)
    for side, sx in SIDES:
        at = mirror_x(e["at"], sx) * s
        surf = shapes.project(d.eye_parts, at[None, :], 10)[0]
        n = shapes.normals(d.eye_parts, surf[None, :])[0]
        r = e["r"] * s
        c = surf - n * r * e["sink"]
        Ve, Fe, Ne = shapes.dome(c, r, n, rings=8, segments=20, extent=2.0)
        Me = np.full(len(Fe), n_mats)
        We = np.zeros((len(Ve), len(names)))
        We[:, head] = 1
        add(Ve, Fe, Me, Ne / np.linalg.norm(Ne, axis=1, keepdims=True), We, f"eye.{side}")
        # the highlight: a round white decal on the dome
        on_eye = lambda q, c=c, r=r: c + (q - c) * (r / np.linalg.norm(q - c, axis=1, keepdims=True))  # noqa: E731
        eye_n = lambda q, c=c: (q - c) / np.linalg.norm(q - c, axis=1, keepdims=True)                  # noqa: E731
        rh = r * math.sin(e["cap"])
        Vh, Fh, Nh, Mh = beads.decal(on_eye, eye_n, c + hl * r, (rh, rh), rings=3, segments=18,
                                     lift=0.0004 * s, sink=0.0008 * s, mat=n_mats + 1)
        Wh = np.zeros((len(Vh), len(names)))
        Wh[:, head] = 1
        add(Vh, Fh, Mh, Nh, Wh, f"eye.highlight.{side}")
    # nostrils: small dark decals on the nose
    no = S["nostril"]
    proj = lambda q: shapes.project(d.head_parts, q, 6)                  # noqa: E731
    norm = lambda q: shapes.normals(d.head_parts, q)                     # noqa: E731
    for side, sx in SIDES:
        Vn, Fn, Nn, Mn = beads.decal(proj, norm, mirror_x(no["at"], sx) * s, np.asarray(no["size"]) * s,
                                     hint=mirror_x(no["hint"], sx), rings=3, segments=14, lift=0.0006 * s,
                                     sink=0.0012 * s, mat=dark)
        Wn = np.zeros((len(Vn), len(names)))
        Wn[:, head] = 1
        add(Vn, Fn, Mn, Nn, Wn, f"nostril.{side}")
    # the mouth: a thin dark line across the muzzle
    mo = S["mouth"]
    Vn, Fn, Nn, Mn = beads.decal(proj, norm, np.asarray(mo["at"]) * s, np.asarray(mo["size"]) * s, hint=mo["hint"],
                                 rings=3, segments=24, lift=0.0005 * s, sink=0.0012 * s, mat=dark)
    Wn = np.zeros((len(Vn), len(names)))
    Wn[:, head] = 1
    add(Vn, Fn, Mn, Nn, Wn, "mouth")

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
    m.planted = {}        # clip -> {limb: frames planted (None: every frame)}
    m.speeds = {}
    m.actions = {}
    make_clips(m)
    log(f"{sid} built in {time.time() - t0:.1f} s")
    return m


# ---------------------------------------------------------------- posing

class Poser:
    """FK for the body, and IK for each limb: its end (hand and fingers, or foot and toes) is placed rigidly by a
    planted point and world rotations, the two long bones reach the wrist or ankle, and the elbow bends back and the
    knee forward, as at rest."""

    def __init__(self, m):
        self.m, self.d = m, m.design
        sk = self.skel = anim.Skeleton(m.armature)
        self.rest = {}
        for leg, bones in LIMBS.items():
            up, lo, end = bones[:3]
            A, B, C = sk.rest_head(up), sk.rest_head(lo), sk.rest_head(end)
            ac = (C - A).normalized()
            pole = (B - A) - ac * (B - A).dot(ac)
            self.rest[leg] = dict(D=sk.rest_head(bones[CONTACT[leg[1]]]), pole=pole.normalized(),
                                  parent=sk.parent[up], reach=(C - A).length,
                                  full=sk.length[up] + sk.length[lo])
        self.miss = {}
        self.clip = ""

    def body(self, hips=(0, 0, 0), hips_rot=(0, 0, 0), trunk=((0, 0, 0),) * 3, neck=((0, 0, 0),) * 2,
             head=(0, 0, 0), jaw=0.0, ears=((0, 0, 0), (0, 0, 0)), shoulders=((0, 0, 0), (0, 0, 0)), tail=(),
             neck_shift=(0, 0, 0)):
        """Bases for the body bones. hips: translation (animal axes, m); rotations are (pitch, yaw, roll), with nose
        down, to the animal's left and its left side up positive. trunk: spine.1, spine.2, chest. shoulders: the
        clavicles, left and right. neck_shift: how far the neck's base moves (the animal's axes at rest, turned with
        the chest, m), so the neck can lengthen and lift the head clear of the shoulders."""
        sk = self.skel
        b = {}
        rest_rot = sk.rest["hips"].to_3x3()
        b["hips"] = Matrix.Translation(rest_rot.inverted() @ Vector(bl(hips))) @ sk.pyr("hips", *hips_rot)
        for name, a in zip(TRUNK[1:], trunk):
            b[name] = sk.pyr(name, *a)
        for name, a in zip(["neck.1", "neck.2"], neck):
            b[name] = sk.pyr(name, *a)
        if any(neck_shift):
            t = sk.rest["neck.1"].to_3x3().inverted() @ Vector(bl(neck_shift))
            b["neck.1"] = Matrix.Translation(t) @ b["neck.1"]
        b["head"] = sk.pyr("head", *head)
        b["jaw"] = sk.pyr("jaw", jaw)
        for name, a in zip(["ear.L", "ear.R"], ears):
            b[name] = sk.pyr(name, *a)
        for name, a in zip(["shoulder.L", "shoulder.R"], shoulders):
            b[name] = sk.pyr(name, *a)
        for name, a in zip(self.d.tail_names, tail):
            b[name] = sk.pyr(name, *a)
        return b

    def solve(self, body, limbs):
        """Pose the limbs. limbs[leg]: dict(d=(dx, dy, dz) from the rest planted point | at=(x, y, z), rot={bone:
        Blender 3x3 world rotation from its rest orientation} for the end bones (a bone not given turns with its
        parent), spread=how far the knee or elbow turns out to the side, as a part of the rest pole), or
        dict(fk={bone: basis}) for a limb posed directly."""
        sk = self.skel
        basis = dict(body)
        P = sk.fk(basis)
        for leg, bones in LIMBS.items():
            f = limbs.get(leg, {})
            if "fk" in f:
                basis.update(f["fk"])
                P = sk.fk(basis)
                continue
            r = self.rest[leg]
            up_b, lo_b = bones[:2]
            ends = bones[2:]
            D = Vector(bl(f["at"])) if "at" in f else r["D"] + Vector(bl(f.get("d", (0, 0, 0))))
            given = f.get("rot", {})
            Rw = {}
            for b in ends:
                Rw[b] = given.get(b, Rw.get(sk.parent[b], Matrix.Identity(3)))
            # back from the planted point to the wrist or ankle, along the turned rest bones
            W = D.copy()
            b = bones[CONTACT[leg[1]]]
            while b != ends[0]:
                p = sk.parent[b]
                W -= Rw[p] @ (sk.rest_head(b) - sk.rest_head(p))
                b = p
            A = sk.frame(P, up_b).translation
            Q = P[r["parent"]].to_3x3() @ sk.rest[r["parent"]].to_3x3().inverted()
            out = Vector(bl((f.get("spread", 0.0) * (1.0 if leg[0] == "L" else -1.0), 0, 0)))
            pole = Q @ (r["pole"] + out).normalized()
            B, Wr, err = anim.two_bone(A, W, sk.length[up_b], sk.length[lo_b], pole)
            basis[up_b] = sk.aim(P, up_b, B - A)
            basis[lo_b] = sk.aim(P, lo_b, Wr - sk.frame(P, lo_b).translation)
            for b in ends:
                Fm = sk.frame(P, b)
                want = Rw[b] @ sk.rest[b].to_3x3()
                basis[b] = (Fm.to_3x3().inverted() @ want).to_4x4()
                P[b] = Fm @ basis[b]
            key = f"{self.clip} {leg}"
            self.miss[key] = max(self.miss.get(key, 0.0), err)
        P = sk.fk(basis)
        return basis, P

    def reach(self, P, leg, D):
        """How far the wrist or ankle for a planted point D (Blender) would be from the shoulder or hip, as a
        fraction of the limb's full length, with the end in its rest orientation."""
        sk = self.skel
        bones = LIMBS[leg]
        W = D - (self.rest[leg]["D"] - sk.rest_head(bones[2]))
        return (W - sk.frame(P, bones[0]).translation).length / self.rest[leg]["full"]

    def point(self, P, bone, rest_point):
        """Where a rest-pose point (animal space) carried by `bone` is in pose P (Blender vector)."""
        sk = self.skel
        return P[bone] @ (sk.rest[bone].inverted() @ Vector(bl(rest_point)))

    def skinned(self, P, rng=None):
        """The skinned mesh in pose P (Blender axes), with the bound weights; rng: (start, end) vertex range."""
        sk, m = self.skel, self.m
        lo, hi = rng or (0, len(m.rest_V))
        Vb = util.bl_np(m.rest_V[lo:hi])
        Wt = m.weights[lo:hi]
        out = np.zeros_like(Vb)
        for j, n in enumerate(self.d.bone_names):
            idx = np.nonzero(Wt[:, j] > 0)[0]
            if len(idx):
                Mx = np.array(P[n] @ sk.rest[n].inverted())
                out[idx] += Wt[idx, j:j + 1] * (Vb[idx] @ Mx[:3, :3].T + Mx[:3, 3])
        return out


def make_clips(m):
    po = Poser(m)
    clips = {}
    makers = dict(Idle=idle_frames, Walk=walk_frames, Sit=sit_frames, Look=look_frames)
    for name in m.clips:
        po.clip = name
        clips[name] = makers[name](po, m)
    log("limb reach misses over 0.5 mm: " + (", ".join(f"{k} {v * 1000:.1f}" for k, v in po.miss.items() if v > 5e-4)
                                             or "none"))
    m.reach_error = max(po.miss.values()) if po.miss else 0.0
    m.frames = clips
    for name, frames in clips.items():
        m.actions[name] = anim.write_clip(m.armature, name, frames, loop=name in LOOPS)


# ---------------------------------------------------------------- clips

def idle_frames(po, m):
    """Breathing, the weight shifting from side to side, a slow look round with the head tilted, and the right hand
    lifted and set down again a little further forward and back."""
    d = m.design
    s = d.s
    T = m.clips["Idle"]
    n = int(round(T * FPS))
    out = []
    planted = {leg: None for leg in LIMBS}
    lifted = set()
    for f in range(n + 1):
        t = f / FPS
        br = math.sin(2 * math.pi * t / 2.0)                        # two breaths
        env = smooth_pulse(t, 0.0, T, 0.6)
        sway = env * math.sin(2 * math.pi * t / T)                  # the weight over the left hand, then the right
        look = smooth_pulse(t, 0.5, 2.3, 0.5)
        yaw = 0.18 * look
        tilt = 0.06 * look
        body = po.body(hips=(0.008 * s * sway, 0.001 * s * br, 0), hips_rot=(0, 0, 0.004 * sway),
                       trunk=((-0.002 * br, 0, 0.003 * sway), (-0.004 * br, 0.02 * yaw, 0.003 * sway),
                              (-0.005 * br, 0.04 * yaw, 0.003 * sway)),
                       neck=((0.006 * br, 0.25 * yaw, 0), (0.0, 0.3 * yaw, 0.3 * tilt)),
                       head=(0.04 * look - 0.03 * smooth_pulse(t, 2.6, 3.6, 0.3), 0.35 * yaw, 0.7 * tilt),
                       ears=((0, 0, 0), (0, 0, 0)))
        # the right hand: lifted 4 cm and set down again, between 2.6 s and 3.3 s
        lift = smooth_pulse(t, 2.6, 3.3, 0.35)
        limbs = {}
        if lift > 0:
            lifted.add(f)
            limbs["RF"] = dict(d=(0, 0.04 * s * math.sin(math.pi * util.ease((t - 2.6) / 0.7)), 0.0),
                               rot={"hand.R": rot((1, 0, 0), 0.25 * lift)})
        out.append(po.solve(body, limbs)[0])
    planted["RF"] = set(range(n + 1)) - lifted
    m.planted["Idle"] = planted
    return out


def look_frames(po, m):
    T = m.clips["Look"]
    n = int(round(T * FPS))
    out = []
    for f in range(n + 1):
        t = f / FPS
        left = smooth_pulse(t, 0.0, 1.4, 0.45)
        right = smooth_pulse(t, 1.4, 3.0, 0.5)
        yaw = 0.38 * left - 0.38 * right
        perk = max(left, right)
        # the head comes up a little as it turns, so the jaw clears the shoulder
        # the shoulders turn with the head, so the jaw clears them
        body = po.body(trunk=((0, 0.10 * yaw, 0), (0, 0.15 * yaw, 0), (0, 0.20 * yaw, -0.02 * yaw)),
                       neck=((-0.06 * perk, 0.20 * yaw, 0), (-0.02 * perk, 0.18 * yaw, 0)),
                       head=(-0.035 * perk, 0.17 * yaw, -0.05 * yaw))
        out.append(po.solve(body, {})[0])
    m.planted["Look"] = {leg: None for leg in LIMBS}
    return out


def walk_frames(po, m):
    """A knuckle-walk: a diagonal-sequence walk (left hind, right fore, right hind, left fore). Each hand lands on
    the knuckles of its curled fingers and each foot flat; while planted, they keep their orientation and move back
    at exactly the ground speed. The shoulders and hips vault over the planted limbs, the shoulders reach forward
    with each arm, and the head stays steady."""
    d = m.design
    S, s = d.S, d.s
    G = S["walk"]
    N = G["frames"]
    U = G["speed"] * s
    m.speeds["Walk"] = U
    sk = po.skel

    def state(leg, f):
        """(dz, dy, planted, phase) of a limb's planted point from its rest spot at frame f; phase is the fraction
        of the stance, or of the swing."""
        k = 0 if leg[1] == "F" else 1
        n_st = G["stance"][k]
        travel = U * n_st / FPS
        c = G["centre"][k] * s
        ph = (f - G["touchdown"][leg]) % N
        if ph <= n_st:
            return c + travel / 2 - U * ph / FPS, 0.0, True, ph / n_st
        sw = (ph - n_st) / (N - n_st)
        return (c - travel / 2 + travel * util.ease(sw), G["lift"][k] * s * math.sin(math.pi * sw) ** 0.6,
                False, sw)

    # the vault: how high the shoulders and hips would ride to keep each planted limb at its rest reach
    P0 = sk.fk({})
    vault = {"F": [], "H": []}
    for f in range(N):
        for k in "FH":
            hs = []
            for side, _ in SIDES:
                leg = side + k
                dz, _, planted, _ = state(leg, f)
                if not planted:
                    continue
                r = po.rest[leg]
                A = sk.frame(P0, LIMBS[leg][0]).translation
                W0 = sk.rest_head(LIMBS[leg][2])
                W = W0 + Vector(bl((0, 0, dz)))
                flat = (A.x - W.x) ** 2 + (A.y - W.y) ** 2
                hs.append(math.sqrt(max(r["reach"] ** 2 - flat, 0.0)) - (A.z - W0.z))
            vault[k].append(sum(hs) / len(hs) if hs else 0.0)
    vf = periodic_lowpass(vault["F"], 4) * G["vault"]
    vh = periodic_lowpass(vault["H"], 4) * G["vault"]
    gap = float(np.linalg.norm(d.limbs["LF"]["shoulder"] - d.limbs["LH"]["hip"]) * np.cos(0.5))

    out = []
    planted = {leg: set() for leg in LIMBS}
    for f in range(N + 1):
        t = f / FPS
        w = 2 * math.pi * f / N
        limbs = {}
        fore_off = {}
        for leg, bones in LIMBS.items():
            dz, dy, on, ph = state(leg, f)
            if on:
                planted[leg].add(f)
            if leg[1] == "F":
                fore_off[leg[0]] = dz
                # swinging, the wrist flexes so the curled fingers trail back under it
                flex = 0.0 if on else 0.55 * math.sin(math.pi * ph)
                limbs[leg] = dict(d=(0, dy, dz), rot={bones[2]: rot((1, 0, 0), flex)})
            else:
                # the heel peels up over the last part of the stance, the foot swings with its toes curled and lands
                # flat
                if on:
                    heel = G["heel"] * util.smoothstep(0.62, 1.0, ph)
                    curl = 0.0
                else:
                    heel = G["heel"] * (1 - util.smoothstep(0.0, 0.55, ph)) - 0.12 * math.sin(math.pi * ph) ** 2
                    curl = 0.45 * math.sin(math.pi * ph)
                Rf = rot((1, 0, 0), heel)
                Rt = rot((1, 0, 0), curl)          # the toes (and the big toe) stay flat while the heel peels up
                # the knee swings forward a little out to the side, clear of the belly
                spread = 0.0 if on else G["knees"] * math.sin(math.pi * ph)
                limbs[leg] = dict(d=(0, dy, dz), rot={bones[2]: Rf, bones[3]: Rt, bones[4]: Rt}, spread=spread)
        i = f % N
        lift_f, lift_h = float(vf[i]), float(vh[i])
        pitch = -(lift_f - lift_h) / gap
        # the girdles turn with the limbs: each shoulder reaches forward with its arm
        reach_l = fore_off["L"] / (U * G["stance"][0] / FPS)
        reach_r = fore_off["R"] / (U * G["stance"][0] / FPS)
        chest_yaw = 0.06 * (reach_l - reach_r)
        body = po.body(hips=(0, lift_h, 0), hips_rot=(0, -0.3 * chest_yaw, 0),
                       trunk=((pitch / 3, 0.3 * chest_yaw, 0), (pitch / 3, 0.4 * chest_yaw, 0),
                              (pitch / 3, 0.6 * chest_yaw, 0)),
                       neck=((-pitch * 0.5, -0.4 * chest_yaw, 0), (-pitch * 0.5, -0.4 * chest_yaw, 0)),
                       head=(0.015 * math.sin(2 * w), -0.2 * chest_yaw, 0),
                       shoulders=((0, -0.10 * reach_l, 0), (0, 0.10 * reach_r, 0)))
        out.append(po.solve(body, limbs)[0])
    m.planted["Walk"] = planted
    return out


def sit_frames(po, m):
    """Sits back on its rump: the hips drop and roll back under the body until the rump is on the floor and the
    trunk rises, its back rounded; the neck lifts the head clear of the shoulders and the head tips to face forward;
    the feet step forward and a little apart and the knees come up, spread outside the belly; the hands walk in and
    rest on their knuckles just ahead of the feet, the arms hanging nearly straight down; it holds, breathing, then
    stands up again the same way."""
    d = m.design
    S, s = d.S, d.s
    G = S["sit"]
    T = G["length"]
    sk = po.skel
    n = int(round(T * FPS))
    body_rng = d.group_ranges["body"]

    def body_at(k, extra=0.0):
        c1, c2, c3 = G["curl"]
        return po.body(hips=(0, -extra, -0.06 * s * k), hips_rot=(-G["pitch"] * k, 0, 0),
                       trunk=((c1 * k, 0, 0), (c2 * k, 0, 0), (c3 * k, 0, 0)),
                       neck=((G["neck"] * k, 0, 0), (G["neck"] * k, 0, 0)), head=(G["head"] * k, 0, 0),
                       neck_shift=(0, G["lift"][0] * s * k, G["lift"][1] * s * k))

    # how far down the hips go at full sit: until the rump touches the floor
    W_body = m.weights[body_rng[0]:body_rng[1]]
    trunk_v = np.isin(np.array(d.bone_names)[W_body.argmax(1)], TRUNK)

    def lowest(k, drop):
        _, P = po.solve(body_at(k, drop), {leg: dict(fk={}) for leg in LIMBS})
        return float(po.skinned(P, body_rng)[trunk_v, 2].min())
    lo, hi = 0.0, 0.4 * s
    for _ in range(25):
        mid = (lo + hi) / 2
        if lowest(1.0, mid) > 0.003 * s:
            lo = mid
        else:
            hi = mid
    drop = (lo + hi) / 2
    log(f"Sit: the hips drop {drop * 1000:.0f} mm")
    _, P_sit = po.solve(body_at(1.0, drop), {leg: dict(fk={}) for leg in LIMBS})
    targets = {}
    for side, sx in SIDES:
        r = util.from_bl(po.rest[side + "H"]["D"])
        targets[side + "H"] = (r[0] + sx * G["feet"][0] * s, r[1], r[2] + G["feet"][1] * s)
        # each hand rests on its knuckles just ahead of its foot
        leg = side + "F"
        D0 = util.from_bl(po.rest[leg]["D"])
        targets[leg] = (sx * G["hands"][0] * s, D0[1], targets[side + "H"][2] + G["hands"][1] * s)
        A = np.array(util.from_bl(sk.frame(P_sit, f"upperarm.{side}").translation))
        lean = math.degrees(math.atan2(math.hypot(targets[leg][0] - A[0], targets[leg][2] - A[2]),
                                       A[1] - targets[leg][1]))
        log(f"Sit: the {side} arm leans {lean:.0f} deg from upright, shoulder to knuckles "
            f"{np.linalg.norm(np.array(targets[leg]) - A) / po.rest[leg]['full']:.2f} of its full reach")

    out = []
    planted = {leg: set() for leg in LIMBS}
    for f in range(n + 1):
        t = f / FPS
        k = smooth_pulse(t, 0.2, T - 0.2, 1.4)
        breath = 0.012 * math.sin(2 * math.pi * (t - 1.6) / 1.4) * smooth_pulse(t, 1.6, T - 1.6, 0.3)
        body = body_at(k, drop * k)
        body["spine.2"] = body["spine.2"] @ sk.pyr("spine.2", -breath)
        P = sk.fk(body)
        limbs = {}
        for leg in LIMBS:
            r = util.from_bl(po.rest[leg]["D"])
            goal = targets[leg]
            # each limb steps once on the way down and once on the way up: the feet first, then the hands
            if leg[1] == "H":
                down, up = (0.25, 0.75), (T - 0.75, T - 0.25)
                height = 0.03 * s
            else:
                down, up = (0.45, 1.30), (T - 1.30, T - 0.45)
                height = 0.035 * s
            if t <= down[0] or t >= up[1]:
                u, lift = 0.0, 0.0
            elif t < down[1]:
                u = util.ease((t - down[0]) / (down[1] - down[0]))
                lift = math.sin(math.pi * (t - down[0]) / (down[1] - down[0]))
            elif t <= up[0]:
                u, lift = 1.0, 0.0
            else:
                u = util.ease((up[1] - t) / (up[1] - up[0]))
                lift = math.sin(math.pi * (t - up[0]) / (up[1] - up[0]))
            at = tuple(r[i] + (goal[i] - r[i]) * u for i in range(3))
            at = (at[0], at[1] + height * lift, at[2])
            if lift == 0.0:
                planted[leg].add(f)
            spec = dict(at=at)
            if leg[1] == "F":
                # the hand and the first finger bones tip forward over the knuckles, the middle finger bones stay
                # flat on the floor; lifted, the whole hand flexes
                flex = 0.35 * lift
                spec["rot"] = {LIMBS[leg][2]: rot((1, 0, 0), G["tilt"] * u + flex),
                               LIMBS[leg][4]: rot((1, 0, 0), flex)}
                # the elbows stay out, clear of the knees
                spec["spread"] = G["elbows"] * k
            else:
                # the knees spread outside the belly as they come up
                spec["spread"] = G["knees"] * k
            limbs[leg] = spec
        out.append(po.solve(body, limbs)[0])
    m.planted["Sit"] = planted
    return out


# ---------------------------------------------------------------- checks

def check_spec(plan, m):
    sz = plan["size"]

    def measure(g, world, allp):
        return {"length_m": (float(allp[:, 2].max() - allp[:, 2].min()), sz["length_m"])}

    feet = [(LIMBS[leg][CONTACT[leg[1]]], "Walk", m.speeds["Walk"]) for leg in LIMBS]
    return dict(clips=m.clips, gaits=GAITS, measure=measure, feet=feet, facing=("head", "hips"))


def extra_checks(path, m, report):
    """The floor check (common/floorcheck.py): no vertex below the floor in any frame of any clip, and every hand's
    knuckles and every foot's sole on it while planted. Then nothing passes through the body (clash())."""
    from common import floorcheck
    planted = {}
    for clip, legs in m.planted.items():
        spec = {}
        for leg, frames in legs.items():
            bones = list(LIMBS[leg][3:5]) if leg[1] == "F" else list(LIMBS[leg][2:])
            spec[leg] = (bones, None if frames is None else sorted(frames))
        planted[clip] = spec
    rows = floorcheck.run(path, report, planted)
    rows += clash(path, m, report)
    for name, ok, detail in rows:
        print(f"  {'PASS' if ok else 'FAIL'}  {name}: {detail}", flush=True)
    print("  ALL PASS" if report.ok else "  SOME CHECKS FAILED", flush=True)


def skinned_vertices(g):
    """Every skinned vertex of a .glb once (the primitives of a mesh share one vertex buffer): positions, normals,
    joints and weights, in mesh space."""
    seen, out = set(), []
    for n in g.nodes:
        if "mesh" not in n:
            continue
        for prim in g.json["meshes"][n["mesh"]]["primitives"]:
            at = prim["attributes"]
            if "JOINTS_0" not in at or at["POSITION"] in seen:
                continue
            seen.add(at["POSITION"])
            out.append((g.accessor(at["POSITION"]), g.accessor(at["NORMAL"]), g.accessor(at["JOINTS_0"]).astype(int),
                        g.accessor(at["WEIGHTS_0"])))
    return [np.concatenate(x) for x in zip(*out)]


CLASH_GROUPS = {
    "head": ("head", "jaw", "ear.L", "ear.R"),
    "trunk": TRUNK,
}
for _side, _ in SIDES:
    CLASH_GROUPS[f"arm.{_side}"] = tuple(b for b in LIMBS[_side + "F"])
    CLASH_GROUPS[f"forearm.{_side}"] = tuple(b for b in LIMBS[_side + "F"][1:])
    CLASH_GROUPS[f"leg.{_side}"] = tuple(b for b in LIMBS[_side + "H"])
    CLASH_GROUPS[f"shin.{_side}"] = tuple(b for b in LIMBS[_side + "H"][1:])
CLASH_PAIRS = [("arm.L", "head"), ("arm.R", "head"), ("forearm.L", "trunk"), ("forearm.R", "trunk"),
               ("arm.L", "leg.L"), ("arm.R", "leg.R"), ("shin.L", "trunk"), ("shin.R", "trunk"),
               ("arm.L", "arm.R"), ("leg.L", "leg.R"), ("head", "trunk")]


def clash(path, m, report, limit=0.005, apart=0.012, near=0.05):
    """Nothing passes through the body: every frame of every clip is skinned from the .glb as an engine draws it, and
    for each pair of parts (an arm and the head, a forearm and the trunk, an arm and the leg on its side, the two
    arms, the two legs, a shin and the trunk, the head and the trunk) each vertex of the first that stands at least
    `apart` clear of the second at rest is tested against the second's surface: it has gone in as deep as it stands
    behind the tangent planes of all four of its nearest vertices there (if within `near`), so a point beside a sharp
    curve of the surface (under the jaw, say) isn't taken for one inside it. Reports the deepest, per clip."""
    from common.glbcheck import FPS as GFPS, GLB
    s = m.design.s
    apart, near = apart * s, near * s
    g = GLB(path)
    Pm, Nm, J, W = skinned_vertices(g)
    skin = g.json["skins"][0]
    joints = skin["joints"]
    ibm = g.accessor(skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
    names = np.array([g.nodes[k]["name"] for k in joints])
    main = names[J[np.arange(len(J)), W.argmax(1)]]
    Ph = np.c_[Pm, np.ones(len(Pm))]

    def pose(trs):
        world = g.world(trs)
        Mj = np.stack([world[k] @ ibm[i] for i, k in enumerate(joints)])
        pos = np.zeros((len(Pm), 3))
        nrm = np.zeros((len(Pm), 3))
        for c in range(J.shape[1]):
            Mc = Mj[J[:, c]]
            pos += W[:, c:c + 1] * np.einsum("nij,nj->ni", Mc, Ph)[:, :3]
            nrm += W[:, c:c + 1] * np.einsum("nij,nj->ni", Mc[:, :3, :3], Nm)
        return pos, nrm / np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)

    sel = {k: np.nonzero(np.isin(main, v))[0] for k, v in CLASH_GROUPS.items()}

    def depths(pos, nrm, a, b):
        """How far each vertex a is inside the surface of b (> 0 inside), and how far from b's nearest vertex."""
        tree = KDTree(len(b))
        for i, j in enumerate(b):
            tree.insert(pos[j], i)
        tree.balance()
        dep, dist, near_b = np.zeros(len(a)), np.zeros(len(a)), np.zeros(len(a), int)
        for i, j in enumerate(a):
            hits = tree.find_n(pos[j], 4)
            dep[i] = min(-float((pos[j] - pos[b[k]]) @ nrm[b[k]]) for _, k, _ in hits)
            dist[i] = hits[0][2]
            near_b[i] = b[hits[0][1]]
        return dep, dist, near_b

    pos0, nrm0 = pose(None)
    test = {}
    for a, b in CLASH_PAIRS:
        dep, dist, _ = depths(pos0, nrm0, sel[a], sel[b])
        test[(a, b)] = sel[a][(dep < 0) & (dist > apart)]
    start = len(report.rows)
    for name, clip in g.clips().items():
        nf = int(round(clip["duration"] * GFPS))
        worst = (0.0, 0, "")
        for f in range(nf + 1):
            pos, nrm = pose(g.pose_at(clip, f / GFPS))
            for a, b in CLASH_PAIRS:
                va = test[(a, b)]
                if not len(va):
                    continue
                dep, dist, nb = depths(pos, nrm, va, sel[b])
                dep[dist > near] = 0.0
                i = int(dep.argmax())
                if dep[i] > worst[0]:
                    x, y, z = pos0[va[i]] / s
                    px, py, pz = pos[va[i]] / s
                    bx, by, bz = pos0[nb[i]] / s
                    worst = (float(dep[i]), f, f"{a} into {b}, the {a} point at rest ({x:+.3f}, {y:.3f}, {z:+.3f}), "
                                               f"then at ({px:+.3f}, {py:.3f}, {pz:+.3f}), by the {b} point at rest "
                                               f"({bx:+.3f}, {by:.3f}, {bz:+.3f}) ({main[nb[i]]})")
        report.check(f"{name}: nothing passes through the body", worst[0] <= limit,
                     f"deepest {worst[0] * 1000:.1f} mm" + (f" ({worst[2]}, at {worst[1] / GFPS:.2f} s)"
                                                             if worst[0] > 0 else "") +
                     f"; limit {limit * 1000:.0f} mm")
    return report.rows[start:]


# ---------------------------------------------------------------- pictures

VIEWS = [("front", 0), ("side", -90), ("back", 180), ("three-quarter", -38)]


def turned_centre(V, degrees):
    """Centre (Blender x, y) of a rest mesh's bounding box once the turntable has turned it by `degrees`."""
    a = math.radians(degrees)
    xb, yb = V[:, 0], -V[:, 2]
    x = xb * math.cos(a) - yb * math.sin(a)
    y = xb * math.sin(a) + yb * math.cos(a)
    return (x.min() + x.max()) / 2, (y.min() + y.max()) / 2


def real_outline(plan):
    """Side view of a real adult chimpanzee in the knuckle-walking stance, facing +z, from its head-body length L
    (lips to rump): the shoulders about 0.70 L above the ground and the hips about 0.55 L, so the back slopes down to
    the rump; the head is carried forward of the shoulders, the arms nearly straight, the legs bent. Points (z, y) in
    units of L with z = 0 at the rump."""
    L = plan["size"]["length_m"]
    pts = [(0.00, 0.42), (0.02, 0.53), (0.08, 0.58), (0.25, 0.64), (0.45, 0.70), (0.58, 0.74), (0.66, 0.80),
           (0.72, 0.90), (0.80, 0.95), (0.88, 0.93), (0.93, 0.87), (0.97, 0.79), (1.00, 0.70), (0.99, 0.64),
           (0.94, 0.59), (0.86, 0.56), (0.80, 0.55), (0.78, 0.40), (0.80, 0.20), (0.85, 0.08), (0.86, 0.0),
           (0.72, 0.0), (0.70, 0.08), (0.64, 0.30), (0.60, 0.44), (0.45, 0.40), (0.36, 0.38), (0.30, 0.24),
           (0.33, 0.06), (0.32, 0.0), (0.10, 0.0), (0.10, 0.04), (0.17, 0.08), (0.15, 0.25), (0.06, 0.34),
           (0.00, 0.42)]
    return [(z * L, y * L) for z, y in pts]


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
    clip_names = list(m.clips)

    def aim(ang, up=0.45):
        cx, cy = turned_centre(V, ang)
        return Vector((cx, cy, H * up))

    if "review" in only:
        sheet = render.load(os.path.join(util.REFERENCE, sid, "model-sheet.jpg"))
        sh, sw = sheet.shape[:2]
        boxes = render.figures(sheet)
        if len(boxes) != len(VIEWS):
            log(f"found {len(boxes)} figures on the sheet, expected {len(VIEWS)}: spacing them evenly")
            boxes = [(int(sw * i / len(VIEWS)), 200, int(sw * (i + 1) / len(VIEWS)), 573) for i in range(len(VIEWS))]
        ppm = float(np.median([(b[3] - b[1]) for b in boxes])) / H
        elev = 5.0
        canvas = render.blank(sw, sh, (1, 1, 1))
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

        # one frame from each clip, from the side and from three-quarter
        picks = {"Idle": 1.4, "Walk": 0.3, "Sit": 2.2, "Look": 0.7}
        tw = sw // (2 * len(clip_names))
        tiles = []
        for name in clip_names:
            for ang in (-90, -38):
                render.set_clip(m.armature, m.actions[name], int(round(picks[name] * FPS)))
                studio.turn(ang)
                studio.persp((tw, tw), 0, 8, lens=60, fill=0.95, target=aim(ang, 0.42))
                tiles.append((name, ang, render.flatten(studio.shoot())))
        render.set_clip(m.armature, None, 0)
        studio.turn(0)
        clip_row = render.blank(sw, tw + 34)
        for i, (name, ang, img) in enumerate(tiles):
            render.over(clip_row, img, i * tw, 34)
            render.text(clip_row, f"{name} {m.clips[name]:.1f} S {'SIDE' if ang == -90 else '3/4'}", i * tw + 8, 4, 2)
            if name in m.speeds:
                render.text(clip_row, f"{m.speeds[name]:.2f} M/S", i * tw + 8, 20, 2)

        # silhouette over a real chimpanzee's outline from its proportions
        sil_h = 420
        L = plan["size"]["length_m"]
        ppm2 = (sil_h - 90) / max(H, 1.0 * L)
        studio.turn(-90)
        zr, zf = float(V[:, 2].min()), float(V[:, 2].max())
        ox = sw * 0.5 + (zr + zf) / 2 * ppm2              # facing left: +z is screen-left
        studio.ortho((sw, sil_h), ppm2, 0.0, (ox, sil_h - 20))
        img = studio.shoot()
        studio.turn(0)
        sil = render.blank(sw, sil_h)
        a = img[..., 3:4]
        fill = np.array([0.93, 0.62, 0.48])
        sil[..., :3] = sil[..., :3] * (1 - a) + (fill * 0.55 + img[..., :3] * 0.45) * a
        pts = [(ox - (zr + z) * ppm2, sil_h - 20 - y * ppm2) for z, y in real_outline(plan)]
        render.line(sil, pts, (0.1, 0.25, 0.6), 3)
        render.line(sil, [(20, sil_h - 20), (sw - 20, sil_h - 20)], (0.6, 0.6, 0.6), 1)
        render.text(sil, "SIDE SILHOUETTE (FILLED) OVER A REAL CHIMPANZEE OUTLINE FROM ITS PROPORTIONS (BLUE)", 16, 10, 2)
        render.text(sil, f"PLAN: HEAD-BODY {L:.2f} M.  BUILD: LIPS TO RUMP {report.facts.get('length_m', 0):.3f} M, "
                         f"STANDS {H:.3f} M TALL", 16, 32, 2)

        rows = [("MODEL SHEET (REFERENCE)", sheet), ("BUILD, SAME VIEWS AND SCALE", canvas)]
        title_h = 56
        heights = [title_h] + [r[1].shape[0] + 30 for r in rows] + [clip_row.shape[0] + 30, sil_h + 10]
        sheet_img = render.blank(sw, sum(heights))
        render.text(sheet_img, f"{plan['name'].upper()} ({plan['scientific_name'].upper()}) - REVIEW", 16, 12, 3)
        render.text(sheet_img, f"{report.facts.get('triangles', 0):,} TRIANGLES, "
                               f"{report.facts.get('bytes', 0) / 1000:.0f} KB, "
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
        # contact strips for checking the motion: 8 frames of every clip, side and three-quarter
        studio.scene.cycles.samples = 8
        tw = 240
        strip = render.blank(tw * 8, (tw + 20) * len(clip_names) * 2)
        y = 0
        for name in clip_names:
            n = int(round(m.clips[name] * FPS))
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
        # close-ups: the face (front, three-quarter, side), a hand and a foot (front, three-quarter, side)
        studio.scene.cycles.samples = 24
        d = m.design
        Lf = d.limbs["LF"]
        Lh = d.limbs["LH"]
        spots = [("FACE", (0.0, 0.66 * d.s, 0.30 * d.s), 2.4),
                 ("LEFT HAND", tuple(0.5 * (Lf["mcp"] + Lf["wrist"])), 5.0),
                 ("LEFT FOOT", tuple(0.5 * (Lh["ball"] + Lh["heel"]) + np.array([0, 0.03, 0]) * d.s), 5.0)]
        cw = 400
        close = render.blank(cw * 3, (cw + 24) * len(spots))
        for r_i, (label, at, fill) in enumerate(spots):
            for c_i, ang in enumerate((0, -38, -90)):
                studio.turn(ang)
                a = math.radians(ang)
                p = Vector(util.bl(at))
                tgt = Vector((p.x * math.cos(a) - p.y * math.sin(a), p.x * math.sin(a) + p.y * math.cos(a), p.z))
                studio.persp((cw, cw), 0, 6, lens=60, fill=fill, target=tgt)
                render.over(close, render.flatten(studio.shoot()), c_i * cw, r_i * (cw + 24) + 24)
            render.text(close, f"{label}: FRONT, 3/4, SIDE", 8, r_i * (cw + 24) + 4, 2)
        studio.turn(0)
        render.save(close, os.path.join(out, "closeups.jpg"), 90)
        log(f"contact strips {os.path.join(out, 'frames.jpg')}")

    if "gallery" in only:
        studio.scene.cycles.samples = int(96 * q)
        studio.turn(-38)
        studio.persp((1200, 1500), 0, 9, lens=80, fill=1.2, target=aim(-38, 0.45))
        img = render.flatten(studio.shoot())
        studio.turn(0)
        path = os.path.join(util.ROOT, plan["folder"], "screenshots", sid + ".jpg")
        render.save(img, path, 92)
        log(f"gallery picture {path}")
    log(f"pictures in {time.time() - t0:.1f} s")

"""Quadruped: dogs, cats, bears, hoofed animals, elephants, rodents, rabbits. Pilot: the red fox.

The body is one moulded surface: smooth unions of a torso, chest, haunches, neck, a big chibi head with cheeks, muzzle,
nose and ears, four legs with paws and a tail. A species preset (SHAPES) holds the shape numbers read off its model
sheet, in metres for the preset's own head-body length; the plan's real sizes then scale it, so the sizes in the plan
always win.

Bones: root, hips, spine.1, spine.2, chest, neck.1, neck.2, head, jaw, ear.L/R, tail.1-6, and per leg
upperarm, forearm, frontfoot, fronttoe (front) and thigh, shin, hindfoot, hindtoe (hind), .L and .R.
Clips: Idle, Walk, Run, Eat, Look, Sit (Hop for rabbits, later).
"""
import math
import os
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

from common import anim, materials, patterns, render, rig, shapes, util
from common import outline as outline_kit
from common.patterns import zigzag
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
    P = lambda p: np.asarray(p, float) * s                  # noqa: E731  scale a preset point
    M = lambda p: np.asarray(p, float) * np.array([-1, 1, 1]) * s   # noqa: E731  mirrored to the right side
    d = Design()
    d.S, d.s = S, s
    sp = [P(p) for p in S["spine"]]
    nk = [P(p) for p in S["neck"]]
    hd = [P(p) for p in S["head"]]
    jw = [P(p) for p in S["jaw"]]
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
        ellipsoid("torso", P((0, 0.30, 0.02)), P((0.105, 0.12, 0.235)), bind=spine_chain),
        ellipsoid("chest", P((0, 0.315, 0.15)), P((0.115, 0.13, 0.115)), k=0.06 * s, bind=spine_chain),
    ]
    for side, m in (("L", P), ("R", M)):
        parts.append(ellipsoid(f"haunch.{side}", m((0.07, 0.30, -0.135)), P((0.085, 0.115, 0.10)), k=0.05 * s,
                               bind={f"thigh.{side}": 0.55, "hips": 0.45}))
    parts += [
        ellipsoid("neck", P((0, 0.43, 0.16)), P((0.09, 0.10, 0.09)), k=0.06 * s, bind=neck_chain),
        ellipsoid("skull", P((0, 0.595, 0.19)), P((0.205, 0.172, 0.16)), k=0.05 * s, bind={"head": 1}),
    ]
    for side, m in (("L", P), ("R", M)):
        parts.append(ellipsoid(f"cheek.{side}", m((0.10, 0.50, 0.255)), P((0.115, 0.085, 0.10)), k=0.05 * s,
                               bind={"head": 1}))
        parts.append(round_cone(f"ruff.{side}", m((0.15, 0.48, 0.225)), m((0.2, 0.45, 0.21)), 0.04 * s, 0.018 * s,
                                k=0.04 * s, bind={"head": 1}))
    parts += [
        round_cone("muzzle", P((0, 0.535, 0.30)), P((0, 0.505, 0.445)), 0.075 * s, 0.028 * s, k=0.04 * s,
                   bind={"head": 1}),
        ellipsoid("chin", P((0, 0.475, 0.36)), P((0.055, 0.035, 0.07)), k=0.03 * s, bind={"jaw": 1}),
    ]
    nose = ellipsoid("nose", P((0, 0.506, 0.458)), P((0.032, 0.024, 0.022)), k=0.006 * s, bind={"head": 1})
    parts.append(nose)
    d.ears = []
    for side, m in (("L", P), ("R", M)):
        base, tip = m(S["ear"][0]), m(S["ear"][1])
        parts.append(round_cone(f"ear.{side}", base, tip, 0.088 * s, 0.012 * s, squash=(1.0, 0.52), ref=(0, 0, 1),
                                k=0.03 * s, bind={f"ear.{side}": 1}))
        hb = base + P((0, 0.0, 0.03)) + (tip - base) * 0.32
        parts.append(round_cone(f"ear.{side}.hollow", hb, tip + P((0, -0.014, 0.014)), 0.055 * s, 0.004 * s,
                                squash=(0.85, 0.4), ref=(0, 0, 1), k=0.012 * s, op="subtract"))
        d.ears.append((base, tip))
    for side, m in (("L", P), ("R", M)):
        J, nm = legs[side + "F"]
        ch = Chain(J, nm, 0.022 * s)
        parts.append(tube(f"foreleg.{side}", [m((0.075, 0.28, 0.165)), m((0.08, 0.16, 0.17)), m((0.085, 0.06, 0.175))],
                          [0.05 * s, 0.045 * s, 0.043 * s], k=0.035 * s, bind=ch))
        parts.append(ellipsoid(f"forepaw.{side}", m((0.086, 0.03, 0.19)), P((0.046, 0.03, 0.056)), k=0.02 * s,
                               bind=ch))
        J, nm = legs[side + "H"]
        ch = Chain(J, nm, 0.022 * s)
        parts.append(tube(f"hindleg.{side}", [m((0.085, 0.22, -0.12)), m((0.088, 0.13, -0.18)), m((0.09, 0.10, -0.2)),
                                              m((0.09, 0.05, -0.178))],
                          [0.055 * s, 0.047 * s, 0.044 * s, 0.042 * s], k=0.04 * s, bind=ch))
        parts.append(ellipsoid(f"hindpaw.{side}", m((0.09, 0.03, -0.163)), P((0.046, 0.03, 0.056)), k=0.02 * s,
                               bind=ch))
    parts.append(tube("tail", [P((0, 0.36, -0.17))] + tail, [0.035 * s] + tr, squash=(1.12, 1.0), k=0.04 * s,
                      bind=tail_chain))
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
    d.zones = [("white", white), ("black", black), ("brown", brown)]
    return d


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
    zone_mats = [z[0] for z in d.zones]
    for i, (name, fn) in enumerate(d.zones):
        V, F, Mi = patterns.paint(V, F, Mi, fn(V), i + 1, project=lambda q: shapes.project(d.parts, q, 2))
    N = shapes.normals(d.parts, V)
    log(f"zones painted: {len(F)} triangles")

    # eyes: inserted glossy domes with a painted highlight
    e = S["eye"]
    eyes_V, eyes_F, eyes_N, eyes_M = [], [], [], []
    base = len(zone_mats) + 1
    for side in (1, -1):
        at = np.array(e["at"]) * np.array([side, 1, 1]) * s
        surf = shapes.project(d.parts, at[None, :], 8)[0]
        n = shapes.normals(d.parts, surf[None, :])[0]
        c = surf - n * e["r"] * s * e["sink"]
        hl = np.array(e["highlight"], float)
        hl /= np.linalg.norm(hl)
        # a dome facing out of the head (its back half would be buried), the highlight painted on as a zone
        Ve, Fe, Ne = shapes.dome(c, e["r"] * s, n, rings=11, segments=24, extent=2.0)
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
    hexes = [c["hex"] for c in plan["colours"]]
    mats = [materials.vinyl(f"{sid}.{name}", h) for name, h in zip(["body"] + zone_mats, hexes)]
    mats += [materials.eye(f"{sid}.eye"), materials.vinyl(f"{sid}.eye.highlight", "#ffffff")]
    body = shapes.mesh_object(f"{sid}.body", V_all, F_all, M_all, N_all, mats, coll)

    # rig and skin
    arm = rig.make_armature(sid, d.bones, coll)
    W = rig.skin(d.parts, V, d.bone_names, S["sigma"] * s)
    We = np.zeros((len(V_all) - len(V), len(d.bone_names)))
    We[:, d.bone_names.index("head")] = 1
    rig.bind(body, arm, np.concatenate([W, We]), d.bone_names)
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
    gait = anim.Gait(T, 1.50 * s, 0.28, {"LH": 0.0, "RH": 0.92, "LF": 0.6, "RF": 0.52}, 0.07 * s)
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
    nose = np.array([0, 0.505, 0.472]) * s

    # a bow: the body tips forward over planted front paws (the elbows bend), then the short neck and the big head
    # tip down the rest of the way
    def down_body(k, t_nib=0.0, jaw=0.0):
        return po.body(hips_rot=(0.22 * k, 0, 0),
                       spine=((0.03 * k, 0, 0), (0.04 * k, 0, 0), (0.05 * k, 0, 0)),
                       neck=((0.35 * k, 0, 0), (0.3 * k + t_nib, 0, 0)), head=(0.3 * k, 0, 0), jaw=jaw,
                       ears=((0.15 * k, 0, 0), (0.15 * k, 0, 0)), tail=tail_wave(0, 1, 0, 0, bias=(-0.05 * k, 0)))

    def nose_y(k):
        _, P = po.solve(down_body(k), {})
        return po.point(P, "head", nose).z         # Blender z = up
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


def sit_frames(po, m):
    """Sit down: the body pivots about the shoulders, the hind paws step in and fold flat, the tail curls round."""
    d = m.design
    s = d.s
    sk = po.skel
    T = CLIPS["Sit"]
    Q = Vector(bl(np.array([0, 0.33, 0.17]) * s))
    H = sk.rest_head("hips")
    out = []
    n = int(T * FPS)
    theta_max = -0.62
    for f in range(n + 1):
        t = f / FPS
        down = smooth_pulse(t, 0.0, T, 1.1)
        step = util.ease(min(1.0, max(0.0, (t - 0.15) / 0.8))) if t < 2.0 else \
            util.ease(min(1.0, max(0.0, (3.85 - t) / 0.8)))
        lift = math.sin(math.pi * step) * 0.03 * s
        th = theta_max * down
        R = Matrix.Rotation(th, 3, Vector((1, 0, 0)))
        off = (Q - H) - R @ (Q - H)
        breath = 0.01 * math.sin(2 * math.pi * t / 1.6) * smooth_pulse(t, 1.0, 3.0, 0.3)
        body = po.body(hips=(0, 0, 0), hips_rot=(th, 0, 0),
                       spine=((0.05 * down, 0, 0), (0.05 * down + breath, 0, 0), (0.08 * down, 0, 0)),
                       neck=((0.15 * down, 0, 0), (0.2 * down, 0, 0)), head=(0.27 * down, 0, 0),
                       ears=((-0.05 * down, 0, 0), (-0.05 * down, 0, 0)),
                       tail=[(1.15 * down if i == 0 else 0.02 * down, -0.3 * down if i > 0 else -0.1 * down, 0)
                             for i in range(TAIL_BONES)])
        rest_rot = sk.rest["hips"].to_3x3()
        body["hips"] = Matrix.Translation(rest_rot.inverted() @ off) @ body["hips"]
        feet = {}
        for leg in ("LH", "RH"):
            r = po.rest[leg]
            D0 = r["D"]
            D_sit = D0 + Vector(bl((0, 0, 0.11 * s)))
            D = D0.lerp(D_sit, step) + Vector((0, 0, lift))
            feet[leg] = dict(at=util.from_bl(D), flex=-1.0 * down, curl=1.0 * down)
        out.append(po.solve(body, feet)[0])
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

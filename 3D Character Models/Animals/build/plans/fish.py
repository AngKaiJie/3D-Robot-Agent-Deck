"""Fish: bony fish, sharks, rays, eels, seahorses. Pilot: the ocellaris clownfish.

The body is one moulded surface: a loft through cross-sections read off the model sheet (the side view gives the back
and belly, the top and front views the width), fins as thick plates with round rims, a mouth line and a chin on the
jaw. A species preset (SHAPES) holds those numbers in model-sheet pixels, measured on the side view with x to the
right and y down, the way a picture is read; the plan's total length then scales them, so the plan's size wins.

What a preset can say, so later species plug in without new code: how many spine bones (6-12), its body stations,
any list of fins (midline fins in the side view's plane, paired fins as a base point, a direction and an outline in
their own plane), its colour bands, and its swimming numbers. Sharks, eels and seahorses are presets plus at most a
new clip style; rays will need pectoral chains (`pectoral.L.1` ...) added to the fin list.

Bones: root, spine.1-N (the body, front to back; spine.1 is the only bone that moves as well as turns), head (forward
from the front of spine.1), jaw, tailfin, and the fins the species has: pectoral.L/R, pelvic.L/R, dorsal.1, dorsal.2,
anal. Clips: Swim (a side-to-side body wave, loop), Idle (hover, loop), Dart (a C-start burst).
"""
import math
import os
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

from common import anim, materials, patterns, render, rig, shapes, util
from common import outline as outline_kit
from common.loft import fin, loft
from common.refine import refine
from common.rig import Chain
from common.sheets import find_views
from common.shapes import ellipsoid, tube
from common.util import FPS, bl, log

OUTLINE_DEFAULT = False          # decided at Gate 1 (2026-12-31): no toon outline on any model
CLIPS = {"Swim": 0.5, "Idle": 4.0, "Dart": 1.2}
GAITS = {"Swim"}                 # a swim cycle can't start in the rest pose: it closes on itself instead
LOOPS = {"Swim", "Idle"}
STROUHAL = 0.3                   # swimming fish cruise at tail-beat frequency x tail amplitude / speed of about 0.3
# the model sheet's views, left to right: name, turntable angle (the animal faces the camera at 0), camera elevation
VIEWS = [("side", -90.0, 0.0), ("front", 0.0, 0.0), ("top", -90.0, 89.9), ("three-quarter", -38.0, 6.0)]

# ---------------------------------------------------------------- species shape presets
# Model-sheet pixels on the side view (x right = toward the tail, y down), for a fish of total length `length`.
# `centre` is the middle of the side view's box, which becomes the origin. Widths and paired-fin bases are pixels
# out from the midline; paired-fin outlines are (along the fin, across it) in the fin's own plane.

SHAPES = {
    "clownfish": dict(
        length=393.0, centre=(227.5, 422.0),
        grid=1.8, body_tris=4600, outline_tris=2500, outline_t=1.2, sigma=2.5, blend=14.0,
        # x, back, belly, half width
        body=[(31, 443, 451, 4), (36, 428, 462, 22), (42, 414, 470, 33), (50, 400, 480, 43), (60, 386, 489, 51),
              (75, 371, 497, 58), (90, 361, 503, 62), (110, 349, 510, 65), (130, 338, 516, 67), (150, 330, 521, 68),
              (175, 325, 524, 68), (200, 323, 524, 66), (225, 324, 521, 62), (250, 328, 514, 56),
              (275, 337, 503, 48), (300, 352, 490, 38), (320, 372, 478, 29), (335, 388, 470, 24),
              (352, 396, 464, 16)],
        egg=0.06,
        spine=((145, 426), (340, 426)), spine_bones=6, snout=(31, 447), head_tip=(35, 440),
        tail_tip=(424, 430),
        jaw=((52, 458), (33, 459)), chin=dict(at=(44, 462), r=(17, 6, 8)),
        mouth=dict(y=455, half=19, r=2.2, depth=0.6),
        # sink: how deep the eye's centre sits under the surface (in radii); it looks along the surface normal plus
        # tilt, and is pushed that way by `push` radii, so it can face forward from the side of the head
        eye=dict(at=(80, 420), r=26, sink=0.5, tilt=(0, 0.15, 0.75), push=0.35, highlight=(0.35, 0.6, 0.7), cap=0.2),
        fins=[
            # midline fins: outline in side-view pixels; `follow`: the fin's root rides the spine chain
            dict(name="dorsal.1", parent="spine.2", bone=((185, 335), (185, 298)), follow=True, height=40,
                 outline=[(135, 352), (138, 332), (146, 313), (160, 300), (183, 294), (208, 296), (226, 304),
                          (236, 318), (240, 336), (238, 352), (185, 356)],
                 core=6.0, edge=3.5, depth=12, rim=9.0),
            dict(name="dorsal.2", parent="spine.5", bone=((282, 346), (288, 331)), follow=True, height=30,
                 outline=[(244, 350), (246, 336), (256, 330), (275, 329), (298, 333), (314, 344), (324, 362),
                          (330, 384), (326, 400), (300, 384), (262, 362)],
                 core=6.0, edge=3.5, depth=12, rim=9.0),
            dict(name="anal", parent="spine.5", bone=((292, 500), (296, 519)), follow=True, height=28,
                 outline=[(254, 492), (256, 506), (266, 516), (284, 521), (302, 519), (316, 511), (324, 497),
                          (328, 480), (322, 462), (300, 474), (270, 486)],
                 core=6.0, edge=3.5, depth=12, rim=9.0),
            dict(name="tailfin", parent=None, bone=None,
                 outline=[(326, 400), (342, 388), (360, 380), (384, 376), (404, 381), (417, 394), (424, 413),
                          (425, 432), (421, 452), (410, 470), (392, 482), (370, 485), (350, 478), (336, 468),
                          (326, 458), (320, 430)],
                 core=9.0, edge=4.0, depth=30, rim=8.5, rim_beyond=380),
            # paired fins: base (x, y) and how far out from the midline; direction (out, up, forward); `face`:
            # roughly which way the fin's flat side faces (out, up, forward)
            dict(name="pectoral", parent="spine.1", base=(166, 446), out=58, dir=(30, -38, -45), face=(0.85, 0, 0.55),
                 outline=[(-12, -10), (10, -21), (38, -29), (60, -27), (76, -14), (81, 0), (76, 14), (60, 27),
                          (38, 29), (10, 21), (-12, 10)],
                 core=5.5, edge=3.2, depth=10, rim=7.0, rim_beyond=40),
            dict(name="pelvic", parent="spine.1", base=(168, 512), out=24, dir=(12, -40, -22), face=(0.75, 0, 0.66),
                 outline=[(-12, -9), (10, -15), (28, -17), (40, -12), (46, 0), (41, 12), (28, 16), (10, 14),
                          (-12, 9)],
                 core=5.0, edge=3.2, depth=8, rim=6.5, rim_beyond=26),
        ],
        # white bands: front and rear edge, (x, y) from top to bottom; colours by order (zone i = colours[i])
        bands=[
            dict(front=[(92, 330), (100, 380), (107, 427), (104, 470), (98, 520)],
                 rear=[(118, 330), (135, 380), (142, 437), (136, 480), (122, 520)]),
            dict(front=[(240, 318), (228, 350), (210, 380), (196, 405), (192, 420), (196, 440), (210, 470),
                        (222, 500), (232, 528)],
                 rear=[(262, 325), (256, 380), (252, 430), (252, 470), (258, 520)]),
            dict(front=[(312, 380), (314, 430), (312, 480)], rear=[(338, 385), (340, 430), (338, 476)]),
        ],
        line=2.3,                  # half width of the black line round each band
        # swimming: joint yaw amplitudes front and back of the spine, tail fin, head recoil, phase lag per joint
        # pectoral: (yaw, roll) amplitudes; fin limits (pitch, yaw, roll ranges, radians) keep every fin outside the
        # body in every clip: measured by sweeping each fin against the rest body
        swim=dict(amp=(0.04, 0.30), tail=0.46, head=0.04, lag=0.13, pectoral=(0.25, 0.1)),
        fin_limits={"pectoral": dict(yaw=(-0.4, 0.15), roll=(-0.05, 0.25)), "pelvic": dict(pitch=(-0.3, 0.4)),
                    "dorsal": dict(pitch=(-0.25, 0.2)), "anal": dict(pitch=(-0.2, 0.18))},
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
        """Side-view pixels (and pixels out from the midline) -> animal space, metres."""
        return np.array([out, CY - y, CX - x], float) * s

    d = Design()
    d.S, d.s, d.P = S, s, P
    n = S["spine_bones"]
    spine = [f"spine.{i + 1}" for i in range(n)]
    d.spine = spine
    (x0, y0), (x1, y1) = S["spine"]
    joints = [P(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n) for i in range(n + 1)]
    d.joints = joints

    # bones -----------------------------------------------------------------
    F = (0, 0, 1)
    bones = [dict(name="root", head=(0, 0, 0), tail=(0, 0, 10 * s), up=(0, 1, 0))]
    for i, name in enumerate(spine):
        bones.append(dict(name=name, head=joints[i], tail=joints[i + 1], parent=spine[i - 1] if i else "root",
                          connect=i > 0))
    bones += [dict(name="head", head=joints[0], tail=P(*S["head_tip"]), parent=spine[0]),
              dict(name="jaw", head=P(*S["jaw"][0]), tail=P(*S["jaw"][1]), parent="head"),
              dict(name="tailfin", head=joints[-1], tail=P(*S["tail_tip"]), parent=spine[-1], connect=True)]

    # shape parts -----------------------------------------------------------
    body = loft("body", [((CX - x) * s, (CY - t) * s, (CY - b) * s, w * s) for x, t, b, w in S["body"]],
                egg=S["egg"], bind=Chain([P(*S["snout"])] + joints, ["head"] + spine, S["blend"] * s))
    c = S["chin"]
    chin = ellipsoid("chin", P(*c["at"]), np.array(c["r"], float) * s, k=3 * s, bind={"jaw": 1})
    parts = [body, chin]
    d.body_parts = [body, chin]
    d.fins = []
    for f in S["fins"]:
        kw = dict(core=f["core"] * s, edge=f["edge"] * s, depth=f["depth"] * s, k=4 * s)
        if "base" not in f:
            # a midline fin: the side view's plane, u forward, v up
            outline = [((CX - x) * s, (CY - y) * s) for x, y in f["outline"]]
            bone = f["name"]
            if f["bone"] is not None:
                bones.append(dict(name=bone, head=P(*f["bone"][0]), tail=P(*f["bone"][1]), parent=f["parent"],
                                  up=F))
            fn = fin(f["name"], (0, 0, 0), (0, 0, 1), (0, 1, 0), outline, bind={bone: 1}, **kw)
            cut = None
            if "rim_beyond" in f:
                lim = (CX - f["rim_beyond"]) * s
                cut = lambda u, lim=lim: u - lim                       # noqa: E731  rim only behind x = rim_beyond
            d.fins.append(dict(fin=fn, bone=bone, rim=f["rim"] * s, cut=cut, follow=f.get("follow", False),
                               height=f.get("height", 0) * s, thick=(f["core"] + 2) * s))
            parts.append(fn.part)
            continue
        # a pair of fins: the left one from the preset, the right one mirrored
        u = np.array(f["dir"], float)
        u /= np.linalg.norm(u)
        n0 = np.array(f.get("face", (1, 0, 0)), float)
        nrm = n0 - u * (n0 @ u)
        nrm /= np.linalg.norm(nrm)
        v = np.cross(nrm, u)
        outline = [(a * s, b * s) for a, b in f["outline"]]
        length = max(a for a, _ in f["outline"]) * 0.85 * s
        for side, m in (("L", 1.0), ("R", -1.0)):
            M = np.array([m, 1, 1])
            o = P(*f["base"], f["out"]) * M
            bone = f"{f['name']}.{side}"
            bones.append(dict(name=bone, head=o, tail=o + u * M * length, parent=f["parent"]))
            fn = fin(bone, o, u * M, v * M, outline, bind={bone: 1}, **kw)
            lim = f["rim_beyond"] * s
            d.fins.append(dict(fin=fn, bone=bone, rim=f["rim"] * s, cut=lambda q, lim=lim: lim - q, follow=False,
                               height=0, thick=(f["core"] + 2) * s))
            parts.append(fn.part)
    # mouth: a groove across the front of the snout, following its curve
    mo = S["mouth"]
    xs = np.linspace(-mo["half"], mo["half"], 7)
    pts = np.array([P(S["snout"][0] - 6, mo["y"], x) for x in xs])
    surf = shapes.project([body], pts, 10)
    nrm = shapes.normals([body], surf)
    groove = surf - nrm * mo["depth"] * mo["r"] * s
    parts.append(tube("mouth", list(groove), [mo["r"] * s] * len(groove), k=1.0 * s, op="subtract"))
    d.parts = parts
    d.bones = bones
    d.bone_names = [b["name"] for b in bones]
    d.chain = body.bind

    # colour zones (negative inside), in the plan's colour order -------------------
    bands = []
    for b in S["bands"]:
        edges = []
        for key in ("front", "rear"):
            pts = sorted(((CY - y) * s, (CX - x) * s) for x, y in b[key])
            edges.append((np.array([p[0] for p in pts]), np.array([p[1] for p in pts])))
        bands.append(edges)

    def band_field(p):
        out = np.full(len(p), np.inf)
        for (yf, zf), (yr, zr) in bands:
            out = np.minimum(out, np.maximum(p[:, 2] - np.interp(p[:, 1], yf, zf),
                                             np.interp(p[:, 1], yr, zr) - p[:, 2]))
        return out

    def on_body(p):
        """Negative where the surface belongs to the body rather than to a fin."""
        fins_d = np.min([f["fin"].part.fn(p) for f in d.fins], 0)
        return shapes.field(d.body_parts, p) - fins_d

    # Each band edge is a black line with white inside it. Painting the black first over the band widened by the
    # line, then the white over the band narrowed by it, cuts the mesh twice per edge instead of three times.
    def white(p):
        return np.maximum(band_field(p) + S["line"] * s, on_body(p))

    def black(p):
        out = np.maximum(band_field(p) - S["line"] * s, on_body(p))
        body_d = shapes.field(d.body_parts, p)
        for f in d.fins:
            dd, t, u = f["fin"].plane(p)
            # the rim: near the fin's outline, off the body, and on this fin's plate (not another part beside it)
            rim = np.maximum.reduce([-dd - f["rim"], dd - s, 2 * s - body_d, t - f["thick"]])
            if f["cut"] is not None:
                rim = np.maximum(rim, f["cut"](u))
            out = np.minimum(out, rim)
        return out

    d.zones = [("white", white), ("black", black)]      # by colour: zone i is colours[i]
    d.paint_order = ["black", "white"]
    return d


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
    onto = lambda q: shapes.project(d.parts, q, 2)                  # noqa: E731
    for name in d.paint_order:
        i = zone_mats.index(name)
        fn = d.zones[i][1]
        # fin rims are narrower than the fin's triangles, and a band's field has a ridge down its middle
        V, F, Mi = refine(V, F, Mi, fn, onto, min_len=1.5 * s, tol=0.5 * s)
        V, F, Mi = patterns.paint(V, F, Mi, fn(V), i + 1, project=onto)
        log(f"painted {name}: {len(F)} triangles")
    N = shapes.normals(d.parts, V)

    # eyes: inserted glossy domes with a painted highlight, mirrored so each catches the light from above and ahead
    e = S["eye"]
    eyes_V, eyes_F, eyes_N, eyes_M = [], [], [], []
    base = len(zone_mats) + 1
    for side in (1, -1):
        surf = side_surface(d, d.P(*e["at"])) * np.array([side, 1, 1])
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
    hexes = [c["hex"] for c in plan["colours"]]
    mats = [materials.vinyl(f"{sid}.{name}", h) for name, h in zip(["body"] + zone_mats, hexes)]
    mats += [materials.eye(f"{sid}.eye"), materials.vinyl(f"{sid}.eye.highlight", "#ffffff")]
    body = shapes.mesh_object(f"{sid}.body", V_all, F_all, M_all, N_all, mats, coll)

    # rig and skin
    arm = rig.make_armature(sid, d.bones, coll)
    W = skin(d, V)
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
        rig.bind(shell_obj, arm, skin(d, Vs), d.bone_names)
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


def side_surface(d, p):
    """The body's surface straight out to the animal's left of point p (found by bisection along +x), so a part
    placed from the side view lands exactly where the side view shows it."""
    lo, hi = 0.0, 1.0
    while shapes.field(d.body_parts, np.array([[hi, p[1], p[2]]]))[0] < 0:
        hi *= 2
    for _ in range(40):
        mid = (lo + hi) / 2
        if shapes.field(d.body_parts, np.array([[mid, p[1], p[2]]]))[0] < 0:
            lo = mid
        else:
            hi = mid
    return np.array([(lo + hi) / 2, p[1], p[2]])


def skin(d, V):
    """Smooth weights from the parts; then the long midline fins (dorsal, anal) hand their root over to the spine
    chain, so the fin's base bends with the body and only its upper part follows the fin's own bone."""
    W = rig.skin(d.parts, V, d.bone_names, d.S["sigma"] * d.s)
    index = {n: i for i, n in enumerate(d.bone_names)}
    body_d = None
    for f in d.fins:
        if not f["follow"]:
            continue
        if body_d is None:
            body_d = shapes.field(d.body_parts, V)
            C = d.chain.weights(V, index)
            C /= np.maximum(C.sum(1, keepdims=True), 1e-12)
        j = index[f["bone"]]
        wf = W[:, j].copy()
        g = util.smoothstep(0.0, 0.6 * f["height"], body_d)
        W[:, j] = wf * g
        W += (wf * (1 - g))[:, None] * C
    return W


# ---------------------------------------------------------------- posing

class Poser:
    def __init__(self, arm, d):
        self.skel = anim.Skeleton(arm)
        self.d = d
        self.names = set(d.bone_names)

    def pose(self, rot, move=(0, 0, 0)):
        """rot: {bone: (pitch, yaw, roll)} in animal axes (pair() fills in a .L/.R fin pair); bones the species doesn't
        have are skipped. move: spine.1 offset (animal space, metres)."""
        sk = self.skel
        b = {}
        limits = self.d.S.get("fin_limits", {})
        for name, a in rot.items():
            if name not in self.names:
                continue
            lim = limits.get(name.split(".")[0])
            if lim:
                # limits are for the left fin: mirror a right fin's angles into left terms, clamp, mirror back
                m = -1.0 if name.endswith(".R") else 1.0
                a = [a[0], a[1] * m, a[2] * m]
                for k, axis in enumerate(("pitch", "yaw", "roll")):
                    if axis in lim:
                        a[k] = min(max(a[k], lim[axis][0]), lim[axis][1])
                a = (a[0], a[1] * m, a[2] * m)
            b[name] = sk.pyr(name, *a)
        if any(abs(x) > 0 for x in move):
            r = sk.rest["spine.1"].to_3x3()
            b["spine.1"] = Matrix.Translation(r.inverted() @ Vector(bl(move))) @ b.get("spine.1", Matrix.Identity(4))
        return b


def pair(rot, name, left, right=None):
    """Pose a pair of fins: `left` (pitch, yaw, roll) on name.L; right defaults to the mirror of left. Mirroring
    across the midline keeps pitch and negates yaw and roll."""
    right = left if right is None else right
    rot[f"{name}.L"] = left
    rot[f"{name}.R"] = (right[0], -right[1], -right[2])


def pulse(t, a, b, rise, fall=None):
    """0 before a, eases to 1 over `rise`, holds, eases back to 0 ending at b over `fall`."""
    fall = rise if fall is None else fall
    if t <= a or t >= b:
        return 0.0
    return min(util.ease((t - a) / rise), util.ease((b - t) / fall))


def wave_amps(sw, n):
    lo, hi = sw["amp"]
    return [lo + (hi - lo) * (i / max(n - 1, 1)) ** 1.5 for i in range(n)]


def make_clips(m):
    d = m.design
    s = d.s
    sw = d.S["swim"]
    po = Poser(m.armature, d)
    n = len(d.spine)
    amps = wave_amps(sw, n)
    clips = {}

    # Swim: a wave travelling down the body, side to side, growing toward the tail; the head recoils a little against
    # it, the pectoral fins row, the dorsal and anal fins trail the wave like flags
    T = CLIPS["Swim"]
    w = 2 * math.pi / T
    fr = []
    for f in range(int(round(T * FPS)) + 1):
        t = f / FPS
        rot = {}
        for i, name in enumerate(d.spine):
            rot[name] = (0, amps[i] * math.sin(w * t - 2 * math.pi * sw["lag"] * i), 0)
        rot["tailfin"] = (0, sw["tail"] * math.sin(w * t - 2 * math.pi * sw["lag"] * (n + 0.5)), 0)
        rot["head"] = (0, -sw["head"] * math.sin(w * t + 0.4), 0)
        pa, pr = sw["pectoral"]
        pair(rot, "pectoral", (0, -0.12 + pa * math.sin(w * t), pr * (0.9 + math.cos(w * t))))
        pair(rot, "pelvic", (0.06 * math.sin(w * t), 0.1 * math.sin(w * t), 0))
        rot["dorsal.1"] = (0, 0, -0.10 * math.sin(w * t - 2 * math.pi * sw["lag"] * 2 - 0.6))
        rot["dorsal.2"] = (0, 0, -0.16 * math.sin(w * t - 2 * math.pi * sw["lag"] * 4.5 - 0.6))
        rot["anal"] = (0, 0, 0.16 * math.sin(w * t - 2 * math.pi * sw["lag"] * 4.5 - 0.6))
        rot["jaw"] = (0.05 * (1 - math.cos(w * t)) / 2, 0, 0)
        fr.append(po.pose(rot))
    clips["Swim"] = fr
    # cruising speed from the tail beat (Strouhal number): frequency x the tail tip's side-to-side travel / 0.3
    tip = []
    for b in fr:
        P = po.skel.fk(b)
        tip.append(po.skel.tail(P, "tailfin").x)
    m.tail_amplitude = max(tip) - min(tip)
    m.speeds["Swim"] = (1 / T) * m.tail_amplitude / STROUHAL

    # Idle: hovering in place. The pectoral fins scull in figure eights, left and right in turn; the body sways and
    # bobs gently, the tail fin flutters, the mouth breathes. Every motion is a whole number of cycles in the clip and
    # zero at its start, so the clip starts and ends in the rest pose and still loops smoothly.
    T = CLIPS["Idle"]
    fr = []
    for f in range(int(round(T * FPS)) + 1):
        t = f / FPS
        sway = math.sin(2 * math.pi * t / T)
        rot = {name: (0.012 * sway * (i == 0), 0.01 * (i + 1) / n * sway, 0) for i, name in enumerate(d.spine)}
        rot["tailfin"] = (0, 0.12 * math.sin(2 * math.pi * t / 2.0), 0)
        rot["head"] = (0.02 * math.sin(2 * math.pi * t / 2.0), -0.025 * sway, 0)
        ws = 2 * math.pi * 1.5
        lift = 0.1 * (1 - math.cos(2 * ws * t)) / 2            # up at both ends of the stroke, a figure eight
        rot["pectoral.L"] = (0, 0.18 * math.sin(ws * t), lift)
        rot["pectoral.R"] = (0, 0.18 * math.sin(ws * t), -lift)  # the other stroke: yaw mirrored twice
        pair(rot, "pelvic", (0.12 * math.sin(2 * math.pi * t), 0.08 * math.sin(2 * math.pi * 0.5 * t), 0))
        rot["dorsal.1"] = (0, 0, 0.05 * math.sin(2 * math.pi * t / 2.0))
        rot["dorsal.2"] = (0, 0, 0.08 * math.sin(2 * math.pi * t / 2.0 - 0.0))
        rot["anal"] = (0, 0, -0.08 * math.sin(2 * math.pi * t / 2.0))
        rot["jaw"] = (0.10 * (1 - math.cos(2 * math.pi * t)) / 2, 0, 0)
        fr.append(po.pose(rot, move=(0, 1.0 * s * math.sin(2 * math.pi * t / T), 0)))
    clips["Idle"] = fr

    # Dart: a C-start. The body curls into a C (head and tail to the same side) with the fins folded, whips back the
    # other way, beats the tail fast a few times as it shoots off, then glides and spreads its fins again.
    T = CLIPS["Dart"]
    C_amp = [0.10, 0.14, 0.17, 0.19, 0.21, 0.22]
    C_amp = [C_amp[min(int(i * len(C_amp) / n), len(C_amp) - 1)] for i in range(n)]
    t0, t1, fb = 0.12, 0.95, 3.5

    def beat(t):
        if t <= t0 or t >= t1:
            return 0.0
        env = util.ease((t - t0) / 0.08) * ((1 - util.ease((t - 0.5) / (t1 - 0.5))) if t > 0.5 else 1.0)
        return -env * math.sin(2 * math.pi * fb * (t - t0))

    fr = []
    lag = 0.02
    for f in range(int(round(T * FPS)) + 1):
        t = f / FPS
        c = pulse(t, 0.0, 0.32, 0.12, 0.14)
        rot = {}
        for i, name in enumerate(d.spine):
            rot[name] = (0, C_amp[i] * c + 0.9 * amps[i] * beat(t - lag * i), 0)
        rot["tailfin"] = (0, 0.25 * c + 0.42 * beat(t - lag * (n + 0.5)), 0)
        rot["head"] = (0, -0.22 * c - 0.05 * beat(t + 0.03), 0)
        fold = pulse(t, 0.02, 0.9, 0.08, 0.3)
        pair(rot, "pectoral", (0, 0.12 * fold, 0.08 * fold))
        pair(rot, "pelvic", (0.35 * fold, 0, 0))
        tuck = pulse(t, 0.14, 1.05, 0.12, 0.3)
        rot["dorsal.1"] = (0.12 * pulse(t, 0.0, 0.26, 0.08, 0.1) - 0.2 * tuck, 0, 0.12 * beat(t - 0.06))
        rot["dorsal.2"] = (-0.18 * tuck, 0, 0.15 * beat(t - 0.1))
        rot["anal"] = (0.15 * tuck, 0, -0.15 * beat(t - 0.1))
        fr.append(po.pose(rot))
    clips["Dart"] = fr

    for name, frames in clips.items():
        m.actions[name] = anim.write_clip(m.armature, name, frames, loop=name in LOOPS)
    log(f"Swim tail travel {m.tail_amplitude * 1000:.1f} mm, cruising speed {m.speeds['Swim']:.3f} m/s")


# ---------------------------------------------------------------- checks

def check_spec(plan, m):
    sz = plan["size"]

    def measure(g, world, allp):
        body = next(x for x in g.skinned_meshes() if x[1].endswith(".body"))
        Mw = world[body[0]]
        Pw = body[2] @ Mw[:3, :3].T + Mw[:3, 3]
        return {"length_m": (Pw[:, 2].max() - Pw[:, 2].min(), sz["length_m"]),
                "height_m": (Pw[:, 1].max() - Pw[:, 1].min(), sz["height_m"])}

    return dict(clips=CLIPS, gaits=GAITS, measure=measure, feet=[], facing=("head", "tailfin"), swimmer=True)


# ---------------------------------------------------------------- pictures

def real_outline(plan):
    """Side-view outline of a real ocellaris clownfish (facing +z) from its measurements: total length from the plan,
    standard length TL / 1.326 and body depth SL / 2.25 (FishBase: depth 2.1-2.4 in SL; TL = 1.326 SL), with a
    rounded tail fin making up the rest. The shape between those numbers is a typical damselfish profile. Points
    (z, y) in metres, z = 0 at the snout, y = 0 on the body's axis."""
    TL = plan["size"]["length_m"]
    SL = TL / 1.326
    D = SL / 2.25
    top = [(0.0, 0.05), (0.03, 0.22), (0.08, 0.34), (0.15, 0.43), (0.25, 0.49), (0.35, 0.50), (0.50, 0.48),
           (0.65, 0.40), (0.78, 0.27), (0.88, 0.19), (1.0, 0.18)]
    tail = [(1.05, 0.33), (1.15, 0.42), (1.25, 0.40), (1.31, 0.25), (1.326, 0.0), (1.31, -0.25), (1.25, -0.40),
            (1.15, -0.42), (1.05, -0.33)]
    bottom = [(1.0, -0.18), (0.88, -0.19), (0.74, -0.30), (0.60, -0.42), (0.45, -0.49), (0.32, -0.50),
              (0.20, -0.44), (0.10, -0.32), (0.04, -0.18), (0.0, -0.03), (0.0, 0.05)]
    return [(-x * SL, y * D) for x, y in top + tail + bottom]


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
    lift = float(-V[:, 1].min())                       # the origin is mid-body: sit the fish on the studio floor
    m.armature.location = (0, 0, lift)
    Vb = util.bl_np(V) + np.array([0, 0, lift])
    H = float(V[:, 1].max() - V[:, 1].min())
    R = float(np.linalg.norm(V - V.mean(0), axis=1).max())
    q = 0.4 if args.quick else 1.0
    studio = render.Studio(m.armature, m.meshes, R, H, samples=int(48 * q))
    if m.outline is not None:
        m.outline.hide_render = True
    L = float(V[:, 2].max() - V[:, 2].min())

    if "review" in only:
        sheet = render.load(os.path.join(util.REFERENCE, sid, "model-sheet.jpg"))
        sh, sw = sheet.shape[:2]
        boxes = find_views(sheet, len(VIEWS))
        if boxes is None:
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
                k = (b[2] - b[0]) / (u.max() - u.min())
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

        # clip frames: a swimmer reads best from above (the body wave) and from three-quarter (the fins)
        picks = {"Swim": 0.1, "Idle": 0.35, "Dart": 0.13}
        tw = sw // (2 * len(CLIPS))
        tiles = []
        for name in CLIPS:
            for ang, elev in ((-90, 89.9), (-38, 14)):
                render.set_clip(m.armature, m.actions[name], int(round(picks[name] * FPS)))
                studio.turn(ang)
                studio.floor.hide_render = elev > 45
                studio.persp((tw, tw), 0, elev, lens=60, fill=1.25, target=Vector((0, 0, lift)))
                tiles.append((name, ang, render.flatten(studio.shoot())))
        render.set_clip(m.armature, None, 0)
        studio.floor.hide_render = False
        studio.turn(0)
        clip_row = render.blank(sw, tw + 34)
        for i, (name, ang, img) in enumerate(tiles):
            render.over(clip_row, img, i * tw, 34)
            render.text(clip_row, f"{name} {CLIPS[name]:.1f} S, {'TOP' if ang == -90 else '3/4'}", i * tw + 10, 4, 2)
            if name in m.speeds:
                render.text(clip_row, f"{m.speeds[name]:.2f} M/S", i * tw + 10, 20, 2)

        # side silhouette over a real clownfish outline
        sil_h = 420
        ppm2 = (sil_h - 90) / max(H, L * 0.62)
        studio.turn(-90)
        zmid = (float(V[:, 2].min()) + float(V[:, 2].max())) / 2
        ox = sw * 0.5 + zmid * ppm2                     # facing left: +z is screen-left
        studio.ortho((sw, sil_h), ppm2, 0.0, (ox, sil_h - 20))
        img = studio.shoot()
        studio.turn(0)
        sil = render.blank(sw, sil_h)
        a = img[..., 3:4]
        fill = np.array([0.93, 0.62, 0.48])
        sil[..., :3] = sil[..., :3] * (1 - a) + (fill * 0.55 + img[..., :3] * 0.45) * a
        snout = float(V[:, 2].max())
        axis = float(d_axis(m)) + lift
        pts = [(ox - (snout + z) * ppm2, sil_h - 20 - (y + axis) * ppm2) for z, y in real_outline(plan)]
        render.line(sil, pts, (0.1, 0.25, 0.6), 3)
        render.line(sil, [(20, sil_h - 20), (sw - 20, sil_h - 20)], (0.6, 0.6, 0.6), 1)
        render.text(sil, "SIDE SILHOUETTE (FILLED) OVER A REAL CLOWNFISH OUTLINE FROM ITS MEASUREMENTS (BLUE)", 16, 10, 2)
        sz = plan["size"]
        SL = sz["length_m"] / 1.326
        depth = body_depth(m)
        render.text(sil, f"PLAN: TOTAL LENGTH {sz['length_m']:.3f} M.  FISHBASE: STANDARD LENGTH {SL:.3f} M, BODY DEPTH "
                         f"{SL / 2.4:.3f}-{SL / 2.1:.3f} M", 16, 32, 2)
        render.text(sil, f"BUILD: {report.facts.get('length_m', 0):.3f} M LONG, BODY {depth:.3f} M DEEP (CHIBI, AS THE "
                         f"MODEL SHEET DRAWS IT)", 16, 52, 2)

        # assemble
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
        render.text(sheet_img, "ONE FRAME FROM EACH CLIP, FROM ABOVE AND FROM THREE-QUARTER", 16, y + 8, 2)
        render.over(sheet_img, clip_row, 0, y + 30)
        y += clip_row.shape[0] + 30
        render.over(sheet_img, sil, 0, y)
        render.save(sheet_img, os.path.join(out, "review.jpg"), 88)
        render.save(canvas, os.path.join(out, "plain.jpg"), 90)
        log(f"review sheet {os.path.join(out, 'review.jpg')}")

    if "frames" in only:
        # contact strips for checking the motion: 8 frames of every clip, from above and from three-quarter
        studio.scene.cycles.samples = 8
        tw = 240
        strip = render.blank(tw * 8, (tw + 20) * len(CLIPS) * 2)
        y = 0
        for name in CLIPS:
            nf = int(round(CLIPS[name] * FPS))
            for ang, elev in ((-90, 89.9), (-38, 14)):
                studio.turn(ang)
                studio.floor.hide_render = elev > 45
                studio.persp((tw, tw), 0, elev, lens=60, fill=1.1, target=Vector((0, 0, lift)))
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
        # close-ups of the face, front and three-quarter
        studio.scene.cycles.samples = 24
        face = render.blank(1000, 500)
        for i, ang in enumerate((0, -38)):
            studio.turn(ang)
            studio.persp((500, 500), 0, 4, lens=60, fill=1.8, target=Vector((0, -0.25 * L, lift)))
            render.over(face, render.flatten(studio.shoot()), i * 500, 0)
        studio.turn(0)
        render.save(face, os.path.join(out, "face.jpg"), 90)
        # from below and from above-behind: the throat, belly and fin roots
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
    rx = np.minimum(np.arange(w), np.arange(w)[::-1]) / width
    ramp = np.clip(np.minimum(ry[:, None], rx[None, :]), 0, 1)
    out = img.copy()
    out[..., 3] *= ramp * ramp * (3 - 2 * ramp)
    return out


def body_depth(m):
    """Deepest cross-section of the body without its fins, from the preset's stations (metres)."""
    d = m.design
    return max(b - t for _, t, b, _ in d.S["body"]) * d.s


def d_axis(m):
    """Height (animal y) of the body's axis: the spine."""
    return float(np.mean([j[1] for j in m.design.joints]))

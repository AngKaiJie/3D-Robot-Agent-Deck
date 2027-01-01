"""Limbless: snakes, worms and caterpillars. Pilot: the king cobra (option `hood`).

A limbless animal is one long chain. The head (with the jaw and the tongue) and a few neck bones are one smooth,
moulded surface skinned along the chain; behind them the body and tail are a row of rigid flexi beads, each fully on
its own bone like the segments of an articulated toy, so nothing stretches. Bead lengths follow the body's width, so
the tail's beads are shorter, and their ends overlap a little so the joints show as small grooves that close on the
inside of a bend and open on the outside.

Everything is modelled straight in a design space (the snout tip at the origin, the body along -z, belly on the floor)
and then laid into the rest pose, a gentle S on the ground, by the bones themselves: each vertex moves with the bones
it is bound to, from the straight chain to the S.

Painting:
  - the pale belly and throat, and the pale lower jaw below a straight mouth line;
  - chevron bands (pale, with thin dark edges) pointing toward the head. On the beads the band's edges are rows of
    the bead's own mesh, bent into the chevron, so they cost no extra triangles; on the moulded neck they are exact
    cuts (common/lines.py);
  - the big head plates outlined in black, along the walls of a Voronoi of hand-placed plate centres.

The cobra's hood (option `hood`) is the neck itself. The neck is a tube of rings (dense round the sides) zipped
onto the head; folded, it is a plain round neck. On each side of each neck bone along the hood an upper and a lower
hood bone ride on that neck bone and take a share of the neck's side: opening, the upper one turns the upper side up
and out, the lower one the lower side down and out, and both carry the side's middle out to the rim, so each ring
flattens into a wide, thin lens with the neck inside it. How much each ring opens follows the hood's outline: from
just behind the head, widest a third of the way down, back into the round neck. The pale front and the olive back,
with its chevrons, stretch unbroken from the neck to the rim.

Bones: root; spine.1 (the hub: the only bone that translates, the first bead behind the neck) ... spine.K, then
tail.1 ... tail.M behind the vent; neck.1 (at spine.1) ... neck.4 (behind the head), head, jaw, tongue;
hood.up.1-3.L/R and hood.low.1-3.L/R (option `hood`). Clips: Slither (serpentine, a gait loop), Idle (the rest pose with a head lift, tongue flicks and slow
breaths), Strike (rears the front third, spreads the hood, strikes and lowers again). Crawl (worms, caterpillars) is
planned, not written.
"""
import math
import os
import time

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

from common import anim, beads, lines, materials, patterns, render, rig, shapes, util
from common.loft import loft, pchip, polygon_sdf
from common.rig import Chain
from common.shapes import Part, ellipsoid
from common.util import FPS, bl, log, smoothstep

OUTLINE_DEFAULT = False          # decided at Gate 1 (2026-12-31): no toon outline on any model
SIDES = (("L", 1.0), ("R", -1.0))
I4 = Matrix.Identity(4)
C_BL = np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]])      # animal -> Blender axes

# ---------------------------------------------------------------- species presets
# Metres for an animal of total length `length` (snout tip to tail tip, along the body); s, the distance from the snout
# tip along the body, is the coordinate everything is placed by. x is the animal's left, y up; the belly lies on y = 0.

SHAPES = {
    "king-cobra": dict(
        length=3.6,
        # the head and the front of the neck: (s, top, bottom, half width), an elliptical section at each
        head=[(0.020, 0.0450, 0.0040, 0.0360), (0.028, 0.0520, 0.0015, 0.0440),
              (0.052, 0.0590, 0.0, 0.0530), (0.080, 0.0635, 0.0, 0.0575), (0.105, 0.0640, 0.0, 0.0580),
              (0.128, 0.0632, 0.0, 0.0530), (0.150, 0.0625, 0.0, 0.0430), (0.172, 0.0620, 0.0, 0.0360)],
        snout=dict(c=(0.0, 0.0240, 0.0300), r=(0.0430, 0.0230, 0.0300), k=0.008),   # c is (x, y, s): the round snout
        # the body behind the head: (s, half width, half height)
        body=[(0.20, 0.0345, 0.0310), (0.30, 0.0345, 0.0315), (0.45, 0.0365, 0.0322), (0.60, 0.0380, 0.0330),
              (1.00, 0.0395, 0.0338), (1.60, 0.0400, 0.0340), (2.20, 0.0385, 0.0330), (2.60, 0.0345, 0.0300),
              (2.85, 0.0300, 0.0265), (3.10, 0.0225, 0.0200), (3.35, 0.0140, 0.0128), (3.52, 0.0075, 0.0070),
              (3.60, 0.0040, 0.0038)],
        head_tip=0.02,                              # where the head bone ends
        neck=[0.135, 0.195, 0.285, 0.375, 0.465],   # joints from the back of the head to the first bead (neck.4 is
        # short: the reared neck bends there, into the head, so the hood behind it stays upright)
        beads=dict(count=35, exponent=0.65, overlap=0.065, roundness=8.0,
                   segments=[(12, 14), (26, 12), (30, 10), (99, 8)]),     # (up to bead n, segments round)
        vent=2.85,
        belly=35.0,                  # degrees below the middle of the side where the pale belly starts
        mouth=[(0.0, 0.0225), (0.105, 0.0172), (0.15, 0.0140)],     # the mouth line, then down to the belly line
        jaw=dict(hinge=(0.011, 0.105), tip=(0.009, 0.012), back=0.115),
        eye=dict(s=0.060, y=0.0345, r=0.0160, sink=0.76, turn=0.20, highlight=0.30, cap=0.26),   # y: 57% up the head
        nostril=None,                # two dots on the snout read as a face from the front: none
        tongue=dict(back=0.074, fork=0.031, tip=0.010, y=0.0212, r=(0.0026, 0.0021, 0.0017, 0.0005), spread=0.0062,
                    reach=0.044),
        # (x, s) of the plates' centres seen from above, left side: internasal, prefrontal, frontal, supraocular,
        # parietal and the king cobra's big occipital; the outer ring closes the outline of the shield
        plates=dict(inner=[(0.0065, 0.012), (0.012, 0.031), (0.0, 0.064), (0.026, 0.063), (0.017, 0.104),
                           (0.016, 0.139)],
                    outer=[(0.0, -0.006), (0.022, 0.006), (0.030, 0.028), (0.050, 0.060), (0.044, 0.100),
                           (0.040, 0.140), (0.016, 0.172)],
                    width=0.0021, up=0.45, back=0.165),
        bands=dict(neck=[0.205, 0.285, 0.365], slope=0.42, width=0.30, edge=0.07, neck_width=0.16),
        # band half widths as fractions of the body's half width: the beads' pale band and dark edges; the neck's line
        # the hood: the neck's own rings flatten into a lens when it opens. front, widest, back: where it starts,
        # is widest and ends (s); rim: its half width open; turn: how far each side's upper and lower surface turn
        # (degrees) as they fold out; hold, split: the angles round the section (from the side) where the hood bones
        # take all the weight and where the upper and lower ones share it; pale: the pale front's upper edge on the
        # hood's section at rest (degrees above the side's middle; the body's belly edge is -belly)
        hood=dict(front=0.195, widest=0.270, back=0.430, rim=0.090, turn=70.0, hold=10.0, split=12.0, pale=-2.5,
                  breath=0.04),
        # the head-and-neck tube: rings at `front` (dense at the snout's tip), then every `step` from `start`; cut:
        # where the head's distance field hands over to the neck's plain elliptical sections (normals, painting)
        tube=dict(cut=0.180, front=[0.0015, 0.004, 0.0075, 0.012, 0.0175, 0.024, 0.031, 0.039, 0.048], start=0.057,
                  step=0.010,
                  cols=[90, 78, 62, 45, 30, 19, 11, 5, 0, -5, -11, -19, -30, -45, -62, -78, -90]),
        rest=dict(straight=0.60, wavelength=2.2, yaw=32.0, ramp=0.35),
        slither=dict(wavelength=1.6, amplitude=0.20, period=2.0, steady=0.5),
        idle=dict(length=5.0, lift=0.04, turn=0.22, flicks=(1.55, 2.55), breaths=2),
        strike=dict(length=3.6, lift=1.25, bend=0.50, top=0.20, pitch=5.0, lean=52.0, sway=0.07),
    ),
}

Z = dict(body=0, band=1, edge=2, belly=3, eye=4, highlight=5)      # material slots: plan colours by order, then eyes


def preset(plan):
    if plan["id"] not in SHAPES:
        raise KeyError(f"no limbless preset for {plan['id']} yet")
    return SHAPES[plan["id"]]


def clip_lengths(plan):
    S = preset(plan)
    return {"Slither": S["slither"]["period"], "Idle": S["idle"]["length"], "Strike": S["strike"]["length"]}


# ---------------------------------------------------------------- small maths

def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def frame_matrix(head, direction, up):
    """4x4 animal-space bone frame: x lateral, y along the bone, z toward `up`, origin at the head."""
    y = unit(direction)
    z = np.asarray(up, float) - y * (np.asarray(up, float) @ y)
    z = unit(z)
    x = np.cross(y, z)
    M = np.eye(4)
    M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = x, y, z, head
    return M


def to_blender(M):
    """Animal-space 4x4 frame -> Blender armature-space mathutils Matrix."""
    B = np.eye(4)
    B[:3, :3] = C_BL @ M[:3, :3]
    B[:3, 3] = C_BL @ M[:3, 3]
    return Matrix(B.tolist())


def rot_z(a):
    """Rotation about the animal's long axis (z): counter-clockwise seen from the front, from +x (left) to up."""
    c, sn = math.cos(a), math.sin(a)
    return np.array([[c, -sn, 0.0], [sn, c, 0.0], [0.0, 0.0, 1.0]])


def ease(x):
    return util.ease(float(x))


def window(t, a, b, ramp):
    """1 between a and b, easing in and out over `ramp` seconds outside them, 0 elsewhere."""
    if t <= a - ramp or t >= b + ramp:
        return 0.0
    if t < a:
        return ease((t - (a - ramp)) / ramp)
    if t > b:
        return ease(((b + ramp) - t) / ramp)
    return 1.0


def seg_seg(a, b, c, d):
    """Closest distances between segments a-b and c-d, vectorised over rows."""
    u, v, w = b - a, d - c, a - c
    A, B, C = (u * u).sum(-1), (u * v).sum(-1), (v * v).sum(-1)
    D, E = (u * w).sum(-1), (v * w).sum(-1)
    den = A * C - B * B
    sN = np.where(den > 1e-12, (B * E - C * D) / np.maximum(den, 1e-12), 0.0)
    sN = np.clip(sN, 0, 1)
    tN = np.clip((B * sN + E) / np.maximum(C, 1e-12), 0, 1)
    sN = np.clip((B * tN - D) / np.maximum(A, 1e-12), 0, 1)
    p = a + u * sN[..., None]
    q = c + v * tN[..., None]
    return np.linalg.norm(p - q, axis=-1)


def point_seg(p, a, b):
    ab = b - a
    t = np.clip(((p - a) * ab).sum(-1) / np.maximum((ab * ab).sum(-1), 1e-12), 0, 1)
    return np.linalg.norm(p - (a + ab * t[..., None]), axis=-1)


# ---------------------------------------------------------------- design

class Design:
    pass


def design(plan):
    S = preset(plan)
    d = Design()
    d.S = S
    d.s = s = plan["size"]["length_m"] / S["length"]
    d.L = L = S["length"] * s
    d.hood = "hood" in plan.get("options", [])
    d.beta = math.radians(S["belly"])

    # the body's sections along s: top, bottom, half width (monotone cubic between stations)
    st = [(a * s, t * s, b * s, w * s) for a, t, b, w in S["head"]]
    st += [(a * s, 2 * h * s, 0.0, w * s) for a, w, h in S["body"] if a * s > st[-1][0] + 1e-6]
    st = np.array(st)
    d.stations = st

    def col(i):
        return lambda x: pchip(st[:, 0], st[:, i], np.clip(np.asarray(x, float), st[0, 0], st[-1, 0]))
    top, bot, d.hw = col(1), col(2), col(3)
    d.hc = lambda x: (top(x) + bot(x)) / 2
    d.hh = lambda x: (top(x) - bot(x)) / 2

    # the pale zone's upper edge: the mouth line on the head, then the belly line
    mo = np.array([(a * s, y * s) for a, y in S["mouth"]])

    H = S["hood"] if d.hood else None

    def pale_angle(x):
        """The pale zone's upper edge round the section (radians from the side's middle): the belly's edge, raised
        on the hood so that its front is pale when it opens."""
        x = np.asarray(x, float)
        a = np.full_like(x, -d.beta)
        if H:
            on = smoothstep(H["front"] * s, (H["front"] + 0.03) * s, x) * \
                (1 - smoothstep((H["back"] - 0.06) * s, H["back"] * s, x))
            a = a + (d.beta + math.radians(H["pale"])) * on
        return a

    def belly_line(x):
        return d.hc(x) + d.hh(x) * np.sin(pale_angle(x))
    s_join = 0.20 * s
    mo = np.vstack([mo, [(s_join, float(belly_line(s_join)))]])

    def pale_top(x):
        x = np.asarray(x, float)
        return np.where(x < s_join, pchip(mo[:, 0], mo[:, 1], np.clip(x, 0, s_join)), belly_line(x))
    d.pale_top = pale_top
    d.belly_line = belly_line

    # ------------------------------------------------ joints along the chain (head tip, head, neck, beads, tail tip)
    neck = [x * s for x in S["neck"]]
    B = S["beads"]
    s_e = neck[-1]
    q = B["exponent"]

    def march(a):
        out = [s_e]
        for _ in range(B["count"]):
            x = out[-1]
            ln = a * float(d.hw(x + a * float(d.hw(x)) ** q / 2)) ** q
            out.append(x + ln)
        return out
    lo, hi = 0.01, 5.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if march(mid)[-1] > L:
            hi = mid
        else:
            lo = mid
    bj = march((lo + hi) / 2)
    bj = [s_e + (x - s_e) * (L - s_e) / (bj[-1] - s_e) for x in bj]
    js = [S["head_tip"] * s] + neck + bj[1:]
    d.js = np.array(js)
    d.jh = d.hc(d.js)
    vent = S["vent"] * s
    n_spine = sum(1 for x in bj[:-1] if x < vent)
    beads_names = [f"spine.{i + 1}" for i in range(n_spine)] + \
                  [f"tail.{i + 1}" for i in range(len(bj) - 1 - n_spine)]
    d.chain = ["head", "neck.4", "neck.3", "neck.2", "neck.1"] + beads_names
    d.forward = [True] * 5 + [False] * len(beads_names)
    d.bead_names = beads_names
    d.first_bead = 5
    d.n_joints = len(js)
    D = np.stack([np.zeros(len(js)), d.jh, -d.js], 1)
    d.design_joints = D
    d.bone_len = np.linalg.norm(np.diff(D, axis=0), axis=1)
    # the widest half width of each chain segment, for the pass-through checks
    d.seg_r = np.array([float(d.hw(np.linspace(js[k], js[k + 1], 9)).max()) for k in range(len(js) - 1)])
    d.seg_r[0] = 0.050 * s                    # the head: wide and flat, a capsule a little narrower than it

    # ------------------------------------------------ the rest pose: a gentle S on the ground, head straight ahead
    R = S["rest"]
    sig = np.linspace(0, L + 0.5, 6001)
    a = sig - R["straight"] * s
    psi = np.where(a > 0, math.radians(R["yaw"]) * smoothstep(0, R["ramp"] * s, a) *
                   np.sin(2 * math.pi * np.maximum(a, 0) / (R["wavelength"] * s)), 0.0)
    dsig = np.diff(sig)
    x = -np.concatenate([[0], np.cumsum((np.sin(psi[1:]) + np.sin(psi[:-1])) / 2 * dsig)])
    z = -np.concatenate([[0], np.cumsum((np.cos(psi[1:]) + np.cos(psi[:-1])) / 2 * dsig)])
    d.rest_line = np.stack([x, d.hc(sig), z], 1)          # the centreline, 3D, from the snout tip back
    d.rest_sig = sig
    J = np.zeros((len(js), 3))
    J[1] = curve_at(d.rest_line, sig, js[1])
    J[0] = J[1] + (D[0] - D[1])                            # the head lies straight ahead
    J[1:] = chain_on(d.rest_line, J[1], d.bone_len[1:])
    d.rest_joints = J

    # ------------------------------------------------ bones
    names = ["root"] + beads_names + ["neck.1", "neck.2", "neck.3", "neck.4", "head", "jaw", "tongue"]
    hood_bones = []
    if d.hood:
        for i, nk in enumerate(("neck.3", "neck.2", "neck.1")):
            for part in ("up", "low"):
                for side, sx in SIDES:
                    hood_bones.append((f"hood.{part}.{i + 1}.{side}", nk, sx, part))
        names += [b[0] for b in hood_bones]
    d.names = names
    d.hood_bones = hood_bones

    def chain_bone(k, Jp):
        head, tail = (Jp[k + 1], Jp[k]) if d.forward[k] else (Jp[k], Jp[k + 1])
        return head, tail

    parent = {"head": "neck.4", "neck.4": "neck.3", "neck.3": "neck.2", "neck.2": "neck.1", "neck.1": beads_names[0],
              beads_names[0]: "root"}
    for i in range(1, len(beads_names)):
        parent[beads_names[i]] = beads_names[i - 1]
    d.parent = parent

    # design-space frames of every bone (straight chain), and the same bones in the rest pose
    F0, F1, heads0, tails0 = {}, {}, {}, {}
    for k, name in enumerate(d.chain):
        h0, t0 = chain_bone(k, D)
        h1, t1 = chain_bone(k, J)
        F0[name] = frame_matrix(h0, t0 - h0, (0, 1, 0))
        F1[name] = frame_matrix(h1, t1 - h1, (0, 1, 0))
        heads0[name], tails0[name] = h0, t0
    jw = S["jaw"]
    to = S["tongue"]
    extra = {"jaw": ("head", (0, jw["hinge"][0] * s, -jw["hinge"][1] * s), (0, jw["tip"][0] * s, -jw["tip"][1] * s)),
             "tongue": ("head", (0, to["y"] * s, -to["back"] * s), (0, to["y"] * s, -(to["fork"] - 0.004) * s))}
    d.neck_range = {"neck.4": (neck[0], neck[1]), "neck.3": (neck[1], neck[2]), "neck.2": (neck[2], neck[3]),
                    "neck.1": (neck[3], neck[4])}
    for name, nk, sx, part in hood_bones:           # on the neck's axis, along the neck bone they ride on
        a0, a1 = d.neck_range[nk]
        extra[name] = (nk, (0, float(d.hc(a0)), -a0), (0, float(d.hc(a1)), -a1))
    for name, (par, h0, t0) in extra.items():
        h0, t0 = np.array(h0, float), np.array(t0, float)
        F0[name] = frame_matrix(h0, t0 - h0, (0, 1, 0))
        F1[name] = F1[par] @ np.linalg.inv(F0[par]) @ F0[name]
        heads0[name], tails0[name] = h0, t0
        parent[name] = par
    F0["root"] = F1["root"] = frame_matrix(np.zeros(3), (0, 0, 1), (0, 1, 0))
    heads0["root"], tails0["root"] = np.zeros(3), np.array([0, 0, 0.1 * s])
    d.F0, d.F1, d.heads0, d.tails0 = F0, F1, heads0, tails0
    d.T = {n: F1[n] @ np.linalg.inv(F0[n]) for n in names}
    d.hood_dir = {}
    return d


def curve_at(line, sig, x):
    """The point at parameter x along a polyline sampled at parameters sig."""
    i = int(np.clip(np.searchsorted(sig, x) - 1, 0, len(sig) - 2))
    u = (x - sig[i]) / (sig[i + 1] - sig[i])
    return line[i] + (line[i + 1] - line[i]) * u


def chain_on(line, start, lengths, from_index=0):
    """Joints along a polyline from `start` (on it), each at exactly the given straight-line distance from the last,
    walking forward along the polyline. Returns (len(lengths) + 1, 3)."""
    out = [np.asarray(start, float)]
    d0 = np.linalg.norm(line - start, axis=1)
    i = max(from_index, int(np.argmin(d0)))
    for ln in lengths:
        p = out[-1]
        dist = np.linalg.norm(line[i:] - p, axis=1)
        k = int(np.argmax(dist >= ln))
        if dist[k] < ln:
            raise ValueError("the chain runs off the end of its line")
        k += i
        a, b = line[k - 1], line[k]
        # the point on a-b at distance ln from p
        ab = b - a
        ap = a - p
        A, Bq, C = ab @ ab, 2 * ab @ ap, ap @ ap - ln * ln
        t = (-Bq + math.sqrt(max(Bq * Bq - 4 * A * C, 0.0))) / (2 * A)
        out.append(a + ab * np.clip(t, 0, 1))
        i = k - 1
    return np.array(out)


# ---------------------------------------------------------------- the head and neck, and the hood

def section(d, p):
    """For points p: s, the section's centre height, half height, half width, and the elliptical coordinates."""
    s_ = -p[:, 2]
    c, a, w = d.hc(s_), d.hh(s_), d.hw(s_)
    qx, qy = p[:, 0] / w, (p[:, 1] - c) / a
    return s_, c, a, w, qx, qy


def arc_from_top(d, p):
    """Distance round the body from the dorsal midline, roughly (metres)."""
    s_, c, a, w, qx, qy = section(d, p)
    return (a + w) / 2 * (math.pi / 2 - np.arctan2(qy, np.abs(qx)))


ROUND_U = (0.0, 0.35, 0.55, 0.70, 0.80, 0.88, 0.94, 0.985)      # where the neck's rounded end is sampled


def hood_profile(d, x):
    """How far each ring of the neck spreads when the hood opens (0..1) at distance x from the snout: it starts just
    behind the head, is widest a third of the way down and tapers back into the round neck."""
    H, s = d.S["hood"], d.s
    f, m_, b = H["front"] * s, H["widest"] * s, H["back"] * s
    x = np.asarray(x, float)
    t = np.clip((x - f) / (m_ - f), 0, 1)
    return np.where(x < m_, 1 - (1 - t) ** 2, 1 - smoothstep(m_, b, x)) * (x > f)


def neck_rows(d):
    """Sections (s, top, bottom, half width) of the head-and-neck body: the head, the neck, then the back half of a
    rounded barrel whose end reaches just past the first bead's joint, like a bead's. Also the rounding's start and
    length."""
    S, s = d.S, d.s
    s_e = d.js[5]
    p = S["beads"]["roundness"]
    eps = S["beads"]["overlap"] * (d.js[6] - d.js[5])
    half = 0.055 * s + eps
    s_c = s_e + eps - half
    rows = [tuple(r) for r in d.stations if r[0] < s_c - 0.01 * s]
    for u in ROUND_U:
        x = s_c + u * half
        f = (1 - u ** p) ** (1 / p)
        c, a, w = float(d.hc(x)), float(d.hh(x)), float(d.hw(x))
        rows.append((x, c + a * f, c - a * f, w * f))
    return rows, s_c, half


def head_group(plan, d):
    """The head and neck: one closed, smooth tube of rings cast onto the head's distance field (the loft and the
    round snout), from the snout's tip to a bead-like rounded end, dense round the sides where the hood's edge will
    fold out."""
    S, s = d.S, d.s
    T = S["tube"]
    rows, s_c, half = neck_rows(d)
    R = np.array(sorted(rows))

    def sec(x):
        x = np.clip(np.asarray(x, float), R[0, 0], R[-1, 0])
        t, b, w = (pchip(R[:, 0], R[:, i], x) for i in (1, 2, 3))
        return (t + b) / 2, np.maximum((t - b) / 2, 1e-6), np.maximum(w, 1e-6)

    # the head's distance field: a loft through the same sections as the neck, and the round snout
    cut = T["cut"] * s
    body = loft("head", [(-x, t, b, w) for x, t, b, w in rows], samples=1200)
    sn = S["snout"]
    c = np.array(sn["c"]) * s
    parts = [body, ellipsoid("snout", (c[0], c[1], -c[2]), np.array(sn["r"]) * s, k=sn["k"] * s)]

    # rings of columns round the body (angles round the section from the animal's left, counter-clockwise seen from
    # the front), dense round both sides where the hood's edge folds out; each ring vertex is cast out from the
    # section's centre onto the surface, so the head and neck are one smooth tube from the snout to the rounded end
    th = np.radians(np.array(T["cols"], float))
    psi = np.sort(np.mod(np.concatenate([th, np.pi - th[1:-1]]), 2 * np.pi))
    xs = np.array([x * s for x in T["front"]] + list(np.arange(T["start"] * s, s_c - 0.5 * T["step"] * s,
                                                                T["step"] * s)) + [s_c + u * half for u in ROUND_U])
    K, J = len(xs), len(psi)
    x0 = float(R[0, 0])
    cc, aa, ww = sec(np.maximum(xs, x0))
    cc = np.where(xs < x0, c[1], cc)                    # ahead of the loft only the snout: cast from its centre
    dirs = np.stack([ww[:, None] * np.cos(psi)[None], aa[:, None] * np.sin(psi)[None]], 2)
    dirs /= np.linalg.norm(dirs, axis=2, keepdims=True)
    base = np.stack([np.zeros_like(xs), cc, -xs], 1)[:, None, :].repeat(J, 1).reshape(-1, 3)
    dv = np.concatenate([dirs, np.zeros((K, J, 1))], 2).reshape(-1, 3)
    lo, hi = np.zeros(len(base)), np.full(len(base), 0.2 * s)
    for _ in range(40):                                 # (the neck's rings are replaced below)
        mid = (lo + hi) / 2
        inside = shapes.field(parts, base + dv * mid[:, None]) < 0
        lo, hi = np.where(inside, mid, lo), np.where(inside, hi, mid)
    # behind the skull the loft is exactly the neck's elliptical sections: put those rings straight on them (the
    # loft's flat end cap would stop a cast at the last ring)
    ring = base + dv * ((lo + hi) / 2)[:, None]
    behind = np.repeat(xs > cut, J)
    ell = np.stack([ww[:, None] * np.cos(psi)[None], cc[:, None] + aa[:, None] * np.sin(psi)[None],
                    np.broadcast_to(-xs[:, None], (K, J))], 2).reshape(-1, 3)
    ring[behind] = ell[behind]
    # the snout's tip and the neck's end close the tube
    tip_lo, tip_hi = 0.0, 0.05 * s
    for _ in range(40):
        m_ = (tip_lo + tip_hi) / 2
        if shapes.field(parts, np.array([[0.0, c[1], -xs[0] + m_]]))[0] < 0:
            tip_lo = m_
        else:
            tip_hi = m_
    tip = np.array([0.0, c[1], -xs[0] + tip_lo])
    end = np.array([0.0, float(sec(s_c + half)[0]), -(s_c + half)])
    V = np.concatenate([ring, tip[None], end[None]])
    F = []
    for k in range(K - 1):
        for j in range(J):
            a0, a1 = k * J + j, k * J + (j + 1) % J
            b0, b1 = a0 + J, a1 + J
            F += [(a0, b1, a1), (a0, b0, b1)]
    p_tip, p_end = K * J, K * J + 1
    F += [(j, (j + 1) % J, p_tip) for j in range(J)]
    F += [((K - 1) * J + j, p_end, (K - 1) * J + (j + 1) % J) for j in range(J)]
    F = np.array(F, dtype=np.int64)
    if shapes.signed_volume(V, F) < 0:
        F = F[:, ::-1].copy()
    M = np.full(len(F), Z["body"], dtype=np.int64)
    log(f"head and neck tube: {K} rings of {J}, {len(F)} triangles")

    def on_neck(q):
        return -q[:, 2] > cut

    def proj(q):
        out = shapes.project(parts, q, 3)
        cq, aq, wq = sec(-q[:, 2])
        e = np.stack([q[:, 0] / wq, (q[:, 1] - cq) / aq], 1)
        e /= np.maximum(np.linalg.norm(e, axis=1, keepdims=True), 1e-9)
        tube = np.stack([e[:, 0] * wq, cq + e[:, 1] * aq, q[:, 2]], 1)
        tube = np.where((-q[:, 2] > xs[-1])[:, None], q, tube)     # the end's flat fan: cut points stay on it
        return np.where(on_neck(q)[:, None], tube, out)

    def grad_tube(q):
        def G(p):
            cq, aq, wq = sec(-p[:, 2])
            return np.sqrt((p[:, 0] / wq) ** 2 + ((p[:, 1] - cq) / aq) ** 2) - 1
        h = 1e-4 * s
        g = np.stack([(G(q + e) - G(q - e)) / (2 * h) for e in np.eye(3) * h], 1)
        return unit(g)

    # pale throat, belly and lower jaw (higher up the neck's sides where the hood is: its front is pale)
    V, F, M = patterns.paint(V, F, M, V[:, 1] - d.pale_top(-V[:, 2]), Z["belly"], project=proj)
    B = S["bands"]
    s_e = d.js[5]

    def neck_region(q):
        x = -q[:, 2]
        return (q[:, 1] > d.pale_top(x) + 0.0015 * s) & (x > 0.168 * s) & (x < s_e - 0.03 * s)
    # the neck's chevrons: thin pale lines, as the model sheet draws them (the beads' bands have dark edges too)
    for sk in B["neck"]:
        width = 2 * B["neck_width"] * float(d.hw(sk * s))

        def field(q, sk=sk):
            return -q[:, 2] - sk * s - B["slope"] * arc_from_top(d, q)
        V, F, M = lines.band(field, neck_region, width, Z["band"])(V, F, M, proj)
    # the head plates, outlined in black
    P = S["plates"]
    inner = [(x, y) for x, y in P["inner"]] + [(-x, y) for x, y in P["inner"] if x > 0]
    outer = [(x, y) for x, y in P["outer"]] + [(-x, y) for x, y in P["outer"] if x > 0]
    seeds = np.array(inner + outer) * s
    # outer[0] is the rostral plate, mostly off the top: its walls are left out (they would show as two stubs at
    # the end of the centre line)
    n_in = len(inner)

    def coords(q):
        return np.stack([q[:, 0], -q[:, 2]], 1)

    def plate_region(q):
        n = shapes.normals(parts, q)
        return (n[:, 1] > P["up"]) & (-q[:, 2] < P["back"] * s)
    V, F, M = lines.voronoi_lines(coords, seeds, plate_region, P["width"] * s, Z["edge"],
                                  pairs=lambda i, j: (i < n_in or j < n_in) and n_in not in (i, j))(V, F, M, proj)
    N = np.where(on_neck(V)[:, None], grad_tube(V), shapes.normals(parts, V))
    N[np.all(np.abs(V - end) < 1e-9, axis=1)] = (0.0, 0.0, -1.0)           # the end's pole, on the axis
    W = chain_weights(d, V)
    # the lower jaw rides on the jaw bone
    jw = S["jaw"]
    x = -V[:, 2]
    k = smoothstep(d.pale_top(x) + 0.004 * s, d.pale_top(x) - 0.002 * s, V[:, 1]) * \
        smoothstep(jw["back"] * s + 0.012 * s, jw["back"] * s - 0.012 * s, x)
    ih, ij = d.names.index("head"), d.names.index("jaw")
    move = W[:, ih] * k
    W[:, ih] -= move
    W[:, ij] += move
    if d.hood:
        W = hood_weights(d, V, W, sec)
    log(f"head and neck: {len(F)} triangles")
    d.head_parts = parts
    return Group("head", V, F, M, N, W), parts


def hood_weights(d, V, W, sec):
    """Hand the sides of the neck's hood section to the hood bones. Round each side, the upper and the lower hood bone
    share the weight near the side's middle (where the hood's edge will be), fading back to the neck bone toward the
    back and the belly; along the neck the share follows hood_profile, so the opened hood has a smooth outline. The
    hood bones sit on the neck bones whose weight they take, so the folded neck moves exactly as before."""
    H = d.S["hood"]
    index = {n: i for i, n in enumerate(d.names)}
    x = -V[:, 2]
    cq, aq, wq = sec(x)
    th = np.degrees(np.arctan2((V[:, 1] - cq) / aq, np.abs(V[:, 0]) / wq))     # 0 at the side, 90 on the back
    arc = 1 - smoothstep(H["hold"], 90.0, np.abs(th))
    up = smoothstep(-H["split"], H["split"], th)
    share = hood_profile(d, x) * arc
    side = np.where(V[:, 0] >= 0, "L", "R")
    W = W.copy()
    necks = ("neck.3", "neck.2", "neck.1")
    for i, nk in enumerate(necks):
        w = W[:, index[nk]].copy()
        W[:, index[nk]] = w * (1 - share)
        for sd in ("L", "R"):
            m = side == sd
            W[m, index[f"hood.up.{i + 1}.{sd}"]] += (w * share * up)[m]
            W[m, index[f"hood.low.{i + 1}.{sd}"]] += (w * share * (1 - up))[m]
    # at most four bones a vertex: near a neck joint, the lesser neck bone's hood share goes to the greater one's
    cols = [index[n] for n in necks]
    for v in np.nonzero((W > 1e-6).sum(1) > 4)[0]:
        wn = W[v, cols]
        big, small = int(np.argmax(wn)), None
        order = np.argsort(wn)[::-1]
        small = int(order[1])
        for part in ("up", "low"):
            sd = side[v]
            a, b = index[f"hood.{part}.{big + 1}.{sd}"], index[f"hood.{part}.{small + 1}.{sd}"]
            W[v, a] += W[v, b]
            W[v, b] = 0.0
    return W


class Group:

    """A mesh piece: V, F, M (material per face), N (vertex normals), W (dense bone weights)."""

    def __init__(self, name, V, F, M, N, W):
        self.name, self.V, self.F, self.M, self.N, self.W = name, V, F, M, N, W


def chain_weights(d, P, bones_map=None, blend=None):
    """Smooth weights along the head and neck bones (design space), optionally renamed (for the hood)."""
    s = d.s
    J = d.design_joints[:6]
    ch = Chain(J, d.chain[:5], blend if blend is not None else 0.035 * s)
    index = {n: i for i, n in enumerate(d.names)}
    local = {n: i for i, n in enumerate(d.chain[:5])}
    Wl = ch.weights(P, local)
    W = np.zeros((len(P), len(d.names)))
    for n, i in local.items():
        target = bones_map.get(n, n) if bones_map else n
        W[:, index[target]] += Wl[:, i]
    return W


def rigid(d, name, V, F, M, N, bone):
    W = np.zeros((len(V), len(d.names)))
    W[:, d.names.index(bone)] = 1.0
    return Group(name, V, F, M, N, W)


def eye_groups(d, parts):
    S, s = d.S, d.s
    e = S["eye"]
    out = []
    for side, sx in SIDES:
        x = -e["s"] * s
        sec_c, sec_a, sec_w = float(d.hc(e["s"] * s)), float(d.hh(e["s"] * s)), float(d.hw(e["s"] * s))
        qy = (e["y"] * s - sec_c) / sec_a
        at = np.array([sx * sec_w * math.sqrt(max(0.0, 1 - qy * qy)), e["y"] * s, x])
        surf = shapes.project(parts, at[None, :], 10)[0]
        n = shapes.normals(parts, surf[None, :])[0]
        # turn the eye a little forward, as the sheet draws it
        f = np.array([0, 0, 1.0])
        n = unit(n * math.cos(e["turn"]) + unit(f - n * (f @ n)) * math.sin(e["turn"]))
        r = e["r"] * s
        c = surf - n * r * e["sink"]
        up = unit(np.array([0.0, 1.0, 0.6]) - n * (np.array([0.0, 1.0, 0.6]) @ n))
        hl = unit(n * math.cos(e["highlight"]) + up * math.sin(e["highlight"]))     # up and forward of the middle
        Ve, Fe, Ne = shapes.dome(c, r, n, rings=6, segments=20, extent=math.acos(e["sink"]) + 0.35)
        Me = np.full(len(Fe), Z["eye"])
        Ve, Fe, Me = patterns.paint(Ve, Fe, Me, math.cos(e["cap"]) - ((Ve - c) / r) @ hl, Z["highlight"])
        Ne = np.concatenate([Ne, (Ve[len(Ne):] - c) / r])
        out.append(rigid(d, f"eye.{side}", Ve, Fe, Me, unit(Ne), "head"))
    # nostrils: small dark decals on the front of the snout (a preset may leave them out)
    nn = S.get("nostril")
    if not nn:
        return out

    def proj(q):
        return shapes.project(parts, q, 6)

    def nrm(q):
        return shapes.normals(parts, q)
    for side, sx in SIDES:
        at = np.array([sx * nn["x"] * s, nn["y"] * s, -nn["s"] * s + 0.01 * s])
        Vn, Fn, Nn, Mn = beads.decal(proj, nrm, at, np.array(nn["size"]) * s, hint=(0, 1, 0), rings=2, segments=12,
                                     lift=0.0004 * s, sink=0.0006 * s, mat=Z["edge"])
        out.append(rigid(d, f"nostril.{side}", Vn, Fn, Mn, Nn, "head"))
    return out


def tongue_group(d):
    S, s = d.S, d.s
    t = S["tongue"]
    y = t["y"] * s
    r = np.array(t["r"]) * s
    pc = beads.Pieces()
    a, b = np.array([0, y, -t["back"] * s]), np.array([0, y, -t["fork"] * s])
    pc.add(beads.Bead(a, b, r[0], r[1], rings=6, segments=8, mat=Z["edge"]), "tongue")
    for sx in (1, -1):
        tip = np.array([sx * t["spread"] * s, y, -t["tip"] * s])
        pc.add(beads.Bead(b + np.array([0, 0, -0.004 * s]), tip, r[2], r[3], rings=5, segments=7, mat=Z["edge"]),
               "tongue")
    V, F, N, M, _ = pc.mesh(["tongue"])
    return rigid(d, "tongue", V, F, M, N, "tongue")


def chevron_bead(d, k):
    """The flexi bead of chain segment k (design space), with its chevron band, dark band edges and pale belly as
    rows and columns of its own mesh."""
    S, s = d.S, d.s
    Bp, Bb = S["beads"], S["bands"]
    A, Bj = d.design_joints[k], d.design_joints[k + 1]
    ra, rb = float(d.hw(d.js[k])), float(d.hw(d.js[k + 1]))
    L = float(np.linalg.norm(Bj - A))
    w = unit(Bj - A)
    eps = Bp["overlap"] * L
    last = k == len(d.chain) - 1
    eb = 0.0 if last else eps
    Le = L + eps + eb
    a, b = A - w * eps, Bj + w * eb
    # radii extrapolated to the bead's extended ends; the tail tip comes to a small round point
    ra_e = ra + (ra - rb) * eps / L
    rb_e = max(rb - (ra - rb) * eb / L, 0.0025 * s) if not last else 0.0028 * s
    rmid = (ra + rb) / 2
    sy = float(d.hh(d.js[k] + L / 2) / d.hw(d.js[k] + L / 2))
    bd = beads.Bead(a, b, ra_e, rb_e, squash=(1.0, sy), ref=(0, 1, 0), roundness=Bp["roundness"], rings=3,
                    segments=6)
    segs = next(n for upto, n in Bp["segments"] if k - d.first_bead + 1 <= upto)
    n_b = 2 if segs <= 10 else 4
    n_t = (segs - n_b) // 2
    beta = math.degrees(d.beta)
    top = list(np.linspace(-beta, 90, n_t + 1)) + list(np.linspace(90, 180 + beta, n_t + 1))[1:]
    bel = list(np.linspace(180 + beta, 360 - beta, n_b + 1))[1:-1]
    phis = np.radians(np.array(top + bel))
    order = np.argsort(np.mod(phis, 2 * math.pi))
    phis = np.mod(phis, 2 * math.pi)[order]
    belly_col = np.zeros(len(phis), bool)          # column interval c -> c + 1 lies in the belly
    for c in range(len(phis)):
        mid = (phis[c] + (phis[(c + 1) % len(phis)] + (2 * math.pi if c == len(phis) - 1 else 0))) / 2
        mid = math.degrees(mid) % 360
        belly_col[c] = 180 + beta + 1e-6 < mid < 360 - beta - 1e-6
    # arc from the dorsal midline at each column (on the bead's middle section)
    fine = np.linspace(0, math.pi, 721)                  # angle from the top
    pts = np.stack([np.sin(fine) * rmid, np.cos(fine) * rmid * sy], 1)
    arc_f = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    from_top = np.abs(((phis - math.pi / 2) + math.pi) % (2 * math.pi) - math.pi)
    arc = np.interp(from_top, fine, arc_f)
    arc_b = float(np.interp(math.pi / 2 + d.beta, fine, arc_f))
    arc = np.minimum(arc, arc_b)
    # rows (t along the extended bead): the joint planes and the four band edges, bent into a chevron
    tj0 = eps / Le
    tj1 = 1 - eb / Le
    slope = Bb["slope"]
    span = slope * arc_b / Le
    t_mid = (tj0 + tj1) / 2
    tc = t_mid - span / 2 + slope * arc / Le
    hw_b, he = Bb["width"] * rmid / Le, Bb["edge"] * rmid / Le
    # (the ends are flat enough, roundness 8, that the barrel needs no rows of its own between them)
    rows = [np.full(len(phis), tj0), tc - hw_b - he, tc - hw_b, tc + hw_b, tc + hw_b + he]
    rows.append(np.full(len(phis), tj1) if not last else np.full(len(phis), 0.95))
    R = np.array(rows)
    assert (np.diff(R, axis=0) > 0).all(), f"bead {k}: rows cross"
    nr, nc = R.shape
    T, PH = R.ravel(), np.tile(phis, nr)
    Vr = bd.surface(T, PH)
    Nr = bd.normal_at(T, PH)
    V = np.concatenate([a[None], Vr, b[None]])
    N = np.concatenate([-w[None], Nr, w[None]])
    F, Mf = [], []

    def vid(r, c):
        return 1 + r * nc + (c % nc)
    band_mat = {1: Z["edge"], 2: Z["band"], 3: Z["edge"]}
    for c in range(nc):
        mat0 = Z["belly"] if belly_col[c] else Z["body"]
        F.append((0, vid(0, c + 1), vid(0, c)))
        Mf.append(mat0)
        for r in range(nr - 1):
            m_ = Z["belly"] if belly_col[c] else band_mat.get(r, Z["body"])
            F += [(vid(r, c), vid(r, c + 1), vid(r + 1, c + 1)), (vid(r, c), vid(r + 1, c + 1), vid(r + 1, c))]
            Mf += [m_, m_]
        last_v = len(V) - 1
        F.append((last_v, vid(nr - 1, c), vid(nr - 1, c + 1)))
        Mf.append(mat0)
    F = np.array(F, dtype=np.int64)
    if shapes.signed_volume(V - V.mean(0), F) < 0:
        F = F[:, ::-1].copy()
    return rigid(d, f"bead.{d.chain[k]}", V, F, np.array(Mf, dtype=np.int64), unit(N), d.chain[k])


# ---------------------------------------------------------------- build

class Model:
    pass


def build(plan, with_outline=False):
    t0 = time.time()
    if with_outline:
        log("the limbless generator makes no toon outline (Gate 1): ignoring --outline on")
    d = design(plan)
    sid = plan["id"]
    coll = bpy.data.collections.new(sid)
    bpy.context.scene.collection.children.link(coll)
    groups = []
    hg, parts = head_group(plan, d)
    groups.append(hg)
    groups += eye_groups(d, parts)
    groups.append(tongue_group(d))
    for k in range(d.first_bead, len(d.chain)):
        groups.append(chevron_bead(d, k))
    # lay the straight design into the rest pose: every vertex moves with the bones it is bound to
    Vs, Fs, Ms, Ns, Ws = [], [], [], [], []
    nv = 0
    Tm = np.stack([d.T[n] for n in d.names])
    d.group_ranges = {}
    for g in groups:
        Vh = np.c_[g.V, np.ones(len(g.V))]
        X = np.einsum("vb,bij,vj->vi", g.W, Tm, Vh)[:, :3]
        Rn = np.einsum("vb,bij,vj->vi", g.W, Tm[:, :3, :3], g.N)
        d.group_ranges[g.name] = (nv, nv + len(X))
        Vs.append(X)
        Fs.append(g.F + nv)
        Ms.append(g.M)
        Ns.append(unit(Rn))
        Ws.append(g.W)
        nv += len(X)
    V_all, F_all, M_all, N_all, W_all = (np.concatenate(a) for a in (Vs, Fs, Ms, Ns, Ws))
    # centre the rest pose over the origin (x and z); the belly is already on the floor
    lo, hi = V_all.min(0), V_all.max(0)
    shift = np.array([-(lo[0] + hi[0]) / 2, 0.0, -(lo[2] + hi[2]) / 2])
    V_all = V_all + shift
    d.shift = shift
    d.rest_joints = d.rest_joints + shift
    d.rest_line = d.rest_line + shift
    for n in d.names:
        if n != "root":
            d.F1[n] = d.F1[n].copy()
            d.F1[n][:3, 3] += shift
    log(f"rest pose: {hi[0] - lo[0]:.2f} m wide, {hi[2] - lo[2]:.2f} m long, {hi[1]:.3f} m high")

    hexes = [c["hex"] for c in plan["colours"]]
    mats = [materials.vinyl(f"{sid}.{k}", hexes[Z[k]]) for k in ("body", "band", "edge", "belly")]
    mats += [materials.eye(f"{sid}.eye"), materials.vinyl(f"{sid}.eye.highlight", "#ffffff")]
    body = shapes.mesh_object(f"{sid}.body", V_all, F_all, M_all, N_all, mats, coll)
    bones = []
    for n in d.names:
        F1 = d.F1[n]
        head = F1[:3, 3]
        if n == "root":
            tail = np.array([0, 0, 0.1 * d.s])
        else:
            tail = head + F1[:3, 1] * float(np.linalg.norm(d.tails0[n] - d.heads0[n]))
        bones.append(dict(name=n, head=tuple(head), tail=tuple(tail), parent=d.parent.get(n),
                          up=tuple(F1[:3, 2]), connect=n in ("head", "neck.4", "neck.3", "neck.2") or
                          (n in d.bead_names and n != d.bead_names[0])))
    arm = rig.make_armature(sid, bones, coll)
    W_bound = rig.bind(body, arm, W_all, d.names)
    log(f"mesh and rig built in {time.time() - t0:.1f} s: {len(F_all)} triangles, {len(d.names)} bones")

    m = Model()
    m.design, m.armature, m.body, m.outline, m.meshes = d, arm, body, None, [body]
    m.rest_V = V_all
    m.design_s = -np.concatenate([g.V[:, 2] for g in groups])     # each vertex's distance from the snout tip
    m.weights = W_bound
    m.plan = plan
    m.clips = clip_lengths(plan)
    m.speeds = {}
    m.actions = {}
    m.frames = {}
    make_clips(m)
    log(f"{sid} built in {time.time() - t0:.1f} s")
    return m


# ---------------------------------------------------------------- posing

class Poser:
    def __init__(self, m):
        self.m, self.d = m, m.design
        self.skel = anim.Skeleton(m.armature)
        d = self.d
        # check the armature's rest frames are the ones the poses are built from
        worst = max(np.abs(np.array(self.skel.rest[n]) - np.array(to_blender(d.F1[n]))).max() for n in d.names
                    if n != "root")
        if worst > 1e-4:
            raise ValueError(f"armature rest frames differ from the design by {worst:.2e}")
        # each hood bone's opening, in the rest pose: a turn about the neck's long axis through the section's centre,
        # and a shift that carries the side's middle out to the hood's rim
        self.hood_open = {}
        H = d.S["hood"] if d.hood else None
        for name, nk, sx, part in d.hood_bones:
            mid = sum(d.neck_range[nk]) / 2
            c = np.array([0.0, float(d.hc(mid)), -mid])                          # design space
            beta = math.radians(H["turn"]) * (1 if (part == "up") == (sx > 0) else -1)
            side = np.array([sx * float(d.hw(mid)), 0.0, 0.0])
            T = np.array([sx * H["rim"] * d.s, 0.0, 0.0]) - rot_z(beta) @ side
            Rm = np.eye(4)                                  # design space to rest: the neck bone's warp, then the shift
            Rm[:3] = d.T[nk][:3]
            Rm[:3, 3] += d.shift
            self.hood_open[name] = (beta, c, T, Rm)

    def bases(self, X=None, ups=None, extra=None):
        """Bases for every bone from the chain's joint positions X (animal space, head tip first) and one up vector
        per chain bone; bones not on the chain take `extra` bases (default rest)."""
        d, sk = self.d, self.skel
        extra = extra or {}
        want = {}
        if X is not None:
            for k, name in enumerate(d.chain):
                h, t = (X[k + 1], X[k]) if d.forward[k] else (X[k], X[k + 1])
                want[name] = to_blender(frame_matrix(h, t - h, ups[k]))
        P, B = {}, {}
        for n in sk.order:
            F = sk.frame(P, n)
            if n in want:
                B[n] = F.inverted() @ want[n]
                P[n] = want[n]
            else:
                B[n] = extra.get(n, I4)
                P[n] = F @ B[n]
        return B

    def hood(self, alpha):
        """Open the hood by alpha (0 folded, 1 open): each side's upper hood bone turns the upper side of the neck up
        and out, the lower one the lower side down and out, both carrying the side's middle out to the rim, so every
        ring of the hood section flattens into a wide, thin lens, pale in front and olive behind."""
        out = {}
        if alpha <= 0:
            return out
        for name, (beta, c, T, Rm) in self.hood_open.items():
            Rz = rot_z(alpha * beta)
            A = np.eye(4)
            A[:3, :3] = Rz
            A[:3, 3] = c + alpha * T - Rz @ c
            A = Rm @ A @ np.linalg.inv(Rm)                  # the same opening, in the rest pose
            Ab = np.eye(4)
            Ab[:3, :3] = C_BL @ A[:3, :3] @ C_BL.T
            Ab[:3, 3] = C_BL @ A[:3, 3]
            rest = self.skel.rest[name]
            out[name] = rest.inverted() @ Matrix(Ab.tolist()) @ rest
        return out

    def tongue(self, reach, pitch):
        t = Matrix.Translation((0.0, reach, 0.0))
        return t @ self.skel.rot("tongue", (1, 0, 0), pitch)


def make_clips(m):
    po = Poser(m)
    for name, fn in (("Slither", slither), ("Idle", idle), ("Strike", strike)):
        frames, loop = fn(po, m)
        m.frames[name] = frames
        m.actions[name] = anim.write_clip(m.armature, name, frames, loop)
        log(f"clip {name}: {len(frames)} frames")


def slither(po, m):
    """Serpentine locomotion: the body slides along one fixed S-shaped track on the ground, every joint following
    the head's path, so nothing slips sideways. The clip plays in place; the app moves the snake forward at the
    speed in m.speeds. One period moves it one wavelength, so the loop closes on itself exactly."""
    d = m.design
    S, s = d.S, d.s
    sl = S["slither"]
    lam, A, T = sl["wavelength"] * s, sl["amplitude"] * s, sl["period"]
    U = lam / T
    n = int(round(T * FPS))
    step = lam / 800
    zw = np.arange(-int(8 * s / step), int(8 * s / step)) * step         # the track, in world z
    track = np.stack([A * np.sin(2 * math.pi * zw / lam), np.zeros_like(zw), zw], 1)
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(track, axis=0), axis=1))])
    per = int(round(lam / step))
    Lam = arc[per] - arc[0]
    v = Lam / T
    hl = d.bone_len.copy()
    dh = np.diff(d.jh)
    flat = np.sqrt(np.maximum(hl ** 2 - dh ** 2, 0))       # each bone's length along the ground
    i0 = int(np.searchsorted(zw, 0.6 * s))
    sig0 = arc[i0]
    frames = []
    z_shift = None
    for f in range(n + 1):
        t = f / FPS
        sig = sig0 + v * t
        J1 = curve_at(track, arc, sig)
        back = track[: int(np.searchsorted(arc, sig))][::-1]
        back = np.vstack([J1, back])
        X = np.zeros((d.n_joints, 3))
        X[1:] = chain_on(back, J1, flat[1:])
        X[:, 1] = d.jh[:]
        i = int(np.searchsorted(arc, sig))
        tang = unit(track[min(i + 1, len(track) - 1)] - track[max(i - 1, 0)])
        head_dir = unit(tang * (1 - sl["steady"]) + np.array([0, 0, 1.0]) * sl["steady"])
        X[0] = X[1] + head_dir * flat[0]
        X[0, 1] = d.jh[0]
        if z_shift is None:
            z_shift = float(X[:, 2].mean())
        X[:, 2] -= U * t + z_shift
        X[:, 0] -= float(np.mean([A * math.sin(2 * math.pi * x / lam) for x in np.linspace(0, lam, 50)]))
        ups = [np.array([0, 1.0, 0])] * len(d.chain)
        frames.append(po.bases(X, ups))
    m.speeds["Slither"] = U
    log(f"Slither: {U:.2f} m/s, track wavelength {lam:.2f} m, half amplitude {A:.2f} m, {Lam / lam:.3f} m of body "
        f"per metre forward")
    return frames, True


def idle(po, m):
    """The rest pose, lying still: the head lifts a little, flicks its tongue twice and looks to one side; the hood
    flares very slightly with each slow breath. Starts and ends in the rest pose."""
    d = m.design
    S = d.S
    I = S["idle"]
    T = I["length"]
    n = int(round(T * FPS))
    sk = po.skel
    frames = []
    for f in range(n + 1):
        t = f / FPS
        up = window(t, 0.9, 3.9, 0.7)
        turn = window(t, 2.9, 3.4, 0.45) * I["turn"]
        ex = {}
        # lift the head by bending the neck up, keeping the head itself near level
        pitches = {"neck.1": -0.050, "neck.2": -0.085, "neck.3": -0.040, "neck.4": 0.055, "head": 0.105}
        yaws = {"neck.2": 0.15, "neck.3": 0.30, "neck.4": 0.30, "head": 0.25}
        for b in pitches:
            ex[b] = sk.rot(b, (0, 1, 0), yaws.get(b, 0) * turn) @ sk.rot(b, (1, 0, 0), pitches[b] * up * I["lift"] / 0.04)
        reach, wig = 0.0, 0.0
        for t0 in I["flicks"]:
            u = (t - t0) / 0.42
            if 0 <= u <= 1:
                reach = max(reach, smooth_pulse(u, 0.16, 0.84, 0.16))
                wig = math.sin(2 * math.pi * 2.0 * u) * 0.28 * smooth_pulse(u, 0.2, 0.8, 0.12)
        ex["tongue"] = po.tongue(reach * S["tongue"]["reach"] * d.s, wig)
        if d.hood:
            br = math.sin(math.pi * I["breaths"] * t / T) ** 2
            ex.update(po.hood(S["hood"]["breath"] * br))
        frames.append(po.bases(extra=ex))
    return frames, False


def smooth_pulse(u, a, b, ramp):
    if u <= a - ramp or u >= b + ramp:
        return 0.0
    if u < a:
        return ease((u - (a - ramp)) / ramp)
    if u > b:
        return ease(((b + ramp) - u) / ramp)
    return 1.0


def frame_quat(T, D):
    """Quaternion of the frame with lateral x = T x D, y = T (toward the head), z = D (dorsal)."""
    T, D = unit(T), unit(D)
    D = unit(D - T * (D @ T))
    X = np.cross(T, D)
    M = np.stack([X, T, D], 1)
    return Matrix(M.tolist()).to_quaternion()


def qvec(q, v):
    return np.array(q @ Vector(v))


def rot_x(a):
    return Quaternion((1, 0, 0), a)


def strike(po, m):
    """Rears the front third of the body up into a column, spreading the hood on the way up, sways, strikes forward
    and down (a closed-mouth bluff strike, as king cobras give), draws back, then lowers itself and folds the hood.
    The rest of the body stays where it lies. Starts and ends in the rest pose."""
    d = m.design
    S, s = d.S, d.s
    K = S["strike"]
    T = K["length"]
    n = int(round(T * FPS))
    # the lift joint: where the body leaves the ground
    l = int(np.argmin(np.abs(d.js - K["lift"] * s)))
    s_l = d.js[l]
    du = 0.002 * s
    u = np.arange(0, s_l + du, du)
    # the rest frames along the raised part (tangent toward the head, dorsal up)
    line, sig = d.rest_line, d.rest_sig
    rest_q = []
    for x in s_l - u:
        a = curve_at(line, sig, max(x - 0.004 * s, 0))
        b = curve_at(line, sig, x + 0.004 * s)
        rest_q.append(frame_quat(a - b, np.array([0, 1.0, 0])))
    u1 = K["bend"] * s
    u2 = s_l - K["top"] * s
    u3 = s_l - d.js[1]
    p = math.radians(K["pitch"])

    def ebend(x):
        x = min(max(x, 0.0), 1.0)
        return x - 0.5 * math.sin(2 * math.pi * x) / (2 * math.pi)

    def raised_q(lean, sway, nod):
        K0 = rest_q[0]
        yaw = Quaternion((0, 1, 0), sway)
        K1 = yaw @ rot_x(lean) @ frame_quat(np.array([0, 1.0, 0]), np.array([0, 0, -1.0]))
        K2 = yaw @ rot_x(lean * 0.55 + nod) @ frame_quat(np.array([0, -math.sin(p), math.cos(p)]),
                                                          np.array([0, math.cos(p), math.sin(p)]))
        out = []
        for x in u:
            if x <= u1:
                out.append(K0.slerp(K1, ebend(x / u1)))
            elif x <= u2:
                out.append(K1)
            elif x <= u3:
                out.append(K1.slerp(K2, ebend((x - u2) / (u3 - u2))))
            else:
                out.append(K2)
        return out

    frames = []
    for f in range(n + 1):
        t = f / FPS
        rise = ease((t - 0.20) / 0.85) if t < 2.45 else 1 - ease((t - 2.45) / 0.9)
        hood = ease((t - 0.55) / 0.5) if t < 2.45 else 1 - ease((t - 2.45) / 0.45)
        strike_k = (ease((t - 1.55) / 0.16) if t < 1.80 else 1 - ease((t - 1.80) / 0.45)) if 1.55 < t < 2.25 else 0.0
        sway = K["sway"] * math.sin(2 * math.pi * (t - 1.05) / 0.9) * window(t, 1.15, 1.45, 0.2)
        if rise <= 0.0 and hood <= 0.0:
            frames.append(po.bases())
            continue
        lean = math.radians(K["lean"]) * strike_k
        rq = raised_q(lean, sway, math.radians(10) * strike_k)
        Tn = np.array([qvec(rest_q[i].slerp(rq[i], rise), (0, 1, 0)) for i in range(len(u))])
        Dn = np.array([qvec(rest_q[i].slerp(rq[i], rise), (0, 0, 1)) for i in range(len(u))])
        C = d.rest_joints[l] + np.concatenate([[np.zeros(3)], np.cumsum((Tn[1:] + Tn[:-1]) / 2 * du, axis=0)])
        X = d.rest_joints.copy()
        lens = d.bone_len[:l][::-1]
        Xr = chain_on(C, d.rest_joints[l], lens)
        X[:l + 1] = Xr[::-1]
        ups = []
        for k in range(len(d.chain)):
            if k < l:
                um = s_l - (d.js[k] + d.js[k + 1]) / 2
                ups.append(Dn[int(np.clip(round(um / du), 0, len(u) - 1))])
            else:
                ups.append(np.array([0, 1.0, 0]))
        ex = po.hood(hood) if d.hood else {}
        frames.append(po.bases(X, ups, ex))
    m.lift_joint = l
    return frames, False


# ---------------------------------------------------------------- checks

def check_spec(plan, m):
    d = m.design

    def measure(g, world, allp):
        pos = {g.nodes[i]["name"]: world[i][:3, 3] for i in range(len(g.nodes)) if "name" in g.nodes[i]}
        J = [pos[n] for n in ["head", "neck.4", "neck.3", "neck.2", "neck.1"] + d.bead_names]
        tip = pos[d.bead_names[-1]] + (d.rest_joints[-1] - d.rest_joints[-2])
        snout = allp[allp[:, 2].argmax()]
        length = float(np.linalg.norm(snout - J[0]) + sum(np.linalg.norm(b - a) for a, b in zip(J[:-1], J[1:])) +
                       np.linalg.norm(tip - J[-1]))
        return {"length_m": (length, plan["size"]["length_m"])}

    return dict(clips=m.clips, gaits={"Slither"}, measure=measure, feet=[], facing=("head", d.bead_names[-1]))


def glb_joints(g, d, trs=None, rest_world=None):
    """The chain's joint positions (head tip first) from the .glb's nodes in a pose."""
    world = g.world(trs)
    idx = {g.nodes[i]["name"]: i for i in range(len(g.nodes)) if "name" in g.nodes[i]}
    rw = rest_world or g.world()
    X = np.zeros((d.n_joints, 3))
    for k, name in enumerate(d.chain):
        i = idx[name]
        h = world[i][:3, 3]
        if d.forward[k]:
            X[k + 1] = h
        else:
            X[k] = h
    # the two tips ride on their bones: the head tip on `head`, the tail tip on the last bead
    for name, k, ref in (("head", 0, d.rest_joints[0]), (d.chain[-1], d.n_joints - 1, d.rest_joints[-1])):
        i = idx[name]
        local = np.linalg.inv(rw[i]) @ np.r_[ref, 1.0]
        X[k] = (world[i] @ local)[:3]
    return X


def extra_checks(path, m, report):
    """The floor check (common/floorcheck.py): nothing below the floor in any frame of any clip, and every bead that
    lies on the ground stays on it (every bead all the time in Slither and Idle, the head and neck too in Slither;
    the beads behind the lift point in Strike). Then: Slither slides each bead along its own length (no sideways
    slip); nothing passes through the body; the folded hood keeps the neck no wider than the head; the spread hood's
    width."""
    import re

    from common import floorcheck
    from common.glbcheck import FPS as GFPS, GLB, Report
    d = m.design
    start = len(report.rows)
    planted = {}
    every = {b: ([b], None) for b in d.bead_names}
    planted["Slither"] = dict(every, **{"head and neck": (["head", "jaw", "neck.1", "neck.2", "neck.3", "neck.4"], None)})
    planted["Idle"] = dict(every)
    l = getattr(m, "lift_joint", d.first_bead)
    planted["Strike"] = {b: ([b], None) for k, b in enumerate(d.chain) if k >= l and b in d.bead_names}
    # floorcheck gives one row per planted bead: keep its rows for the clips and the head, and sum up the beads
    tmp = Report(path)
    floorcheck.run(path, tmp, planted)
    beads_rows = {}
    for name, ok, detail in tmp.rows:
        clip = name.split(" ")[0]
        bead = name[len(clip) + 1:].replace(" planted on the floor", "")
        if bead in d.bead_names:
            beads_rows.setdefault(clip, []).append((bead, ok, detail))
        else:
            report.check(name, ok, detail)
    for clip, rows_ in beads_rows.items():
        nums = [[float(x) for x in re.findall(r"[-+]\d+\.\d", det)[:2]] for _, _, det in rows_]
        lo, hi = min(a for a, _ in nums), max(b for _, b in nums)
        bad = [b for b, ok, _ in rows_ if not ok]
        report.check(f"{clip}: every bead lying on the ground stays on it (floorcheck)", not bad,
                     f"{len(rows_)} beads, lowest points {lo:+.1f} to {hi:+.1f} mm"
                     + (f"; off the floor: {', '.join(bad)}" if bad else ""))

    g = GLB(path)
    rest_world = g.world()
    clips = g.clips()

    # Slither: bead centres move along their bead's axis (in the world, adding the forward speed)
    c = clips["Slither"]
    nf = int(round(c["duration"] * GFPS))
    U = m.speeds["Slither"]
    Xs = [glb_joints(g, d, g.pose_at(c, f / GFPS), rest_world) for f in range(nf + 1)]
    worst, along = 0.0, []
    for f in range(nf):
        Xa, Xb = Xs[f], Xs[(f + 1) % nf]
        for k in range(d.first_bead, len(d.chain) - 1):
            ca = (Xa[k] + Xa[k + 1]) / 2
            cb = (Xb[k] + Xb[k + 1]) / 2
            vel = (cb - ca) * GFPS + np.array([0, 0, U])
            ax = (Xa[k] - Xa[k + 1]) + (Xb[k] - Xb[k + 1])
            ax[1], vel[1] = 0.0, 0.0          # in the floor plane: the tail's beads slope down as it tapers
            ax = unit(ax)
            lat = vel - ax * (vel @ ax)
            worst = max(worst, float(np.linalg.norm(lat)))
            along.append(float(vel @ ax))
    report.check("Slither: each bead slides along its own length (no sideways slip)", worst <= 0.05 * U,
                 f"largest sideways speed {worst * 1000:.0f} mm/s against {np.mean(along):.2f} m/s along the body "
                 f"({worst / max(np.mean(along), 1e-9) * 100:.1f}%); limit 5% of {U:.2f} m/s")

    # nothing passes through the body: capsules round the chain's segments, and the hood's vertices
    from common.posecheck import Skin
    skin = Skin(g)
    _, main = skin.positions()
    hood_v = np.isin(main, [b[0] for b in d.hood_bones]) if d.hood else np.zeros(len(main), bool)
    nseg = len(d.chain)
    I, Jj = np.triu_indices(nseg, 3)
    r = d.seg_r
    for name, clip in clips.items():
        n = int(round(clip["duration"] * GFPS))
        close = (np.inf, 0, "")
        hood_close = (np.inf, 0, "")
        for f in range(n + 1):
            trs = g.pose_at(clip, f / GFPS)
            X = glb_joints(g, d, trs, rest_world)
            a, b = X[:-1], X[1:]
            gap = seg_seg(a[I], b[I], a[Jj], b[Jj]) - r[I] - r[Jj]
            i = int(gap.argmin())
            if gap[i] < close[0]:
                close = (float(gap[i]), f, f"{d.chain[I[i]]} and {d.chain[Jj[i]]}")
            if d.hood:
                P = skin.positions(trs)[0][hood_v]
                for k in range(d.first_bead + 1, nseg):
                    gp = point_seg(P, a[k], b[k]) - r[k] * 0.97
                    j = int(gp.argmin())
                    if gp[j] < hood_close[0]:
                        hood_close = (float(gp[j]), f, d.chain[k])
        report.check(f"{name}: no part of the body passes through another", close[0] >= -0.002,
                     f"closest {close[0] * 1000:.0f} mm between {close[2]} at {close[1] / GFPS:.2f} s "
                     f"(capsules round the beads; neighbours two apart are joined and left out)")
        if d.hood:
            report.check(f"{name}: the hood keeps clear of the body", hood_close[0] >= 0,
                         f"closest {hood_close[0] * 1000:.0f} mm, to {hood_close[2]} at {hood_close[1] / GFPS:.2f} s")

    if d.hood:
        P0 = skin.positions()[0]
        head_v = np.isin(main, ["head", "jaw"])
        neck_v = np.isin(main, ["neck.1", "neck.2", "neck.3", "neck.4"] + [b[0] for b in d.hood_bones])
        hw_ = float(P0[head_v, 0].max() - P0[head_v, 0].min())
        nw_ = float(P0[neck_v, 0].max() - P0[neck_v, 0].min())
        report.check("rest: the folded hood keeps the neck no wider than the head", nw_ <= hw_,
                     f"neck {nw_ * 100:.1f} cm, head {hw_ * 100:.1f} cm")
        c = clips["Strike"]
        best = (0.0, 0, 0.0)
        idx = {g.nodes[i]["name"]: i for i in range(len(g.nodes)) if "name" in g.nodes[i]}
        ang = np.linspace(0, np.pi, 90, endpoint=False)
        for f in range(int(round(c["duration"] * GFPS)) + 1):
            trs = g.pose_at(c, f / GFPS)
            world = g.world(trs)
            ax = unit(world[idx["neck.1"]][:3, 3] - world[idx["neck.3"]][:3, 3])      # the neck's axis there
            e1 = unit(np.cross(ax, [0.0, 0.0, 1.0]) if abs(ax[2]) < 0.9 else np.cross(ax, [1.0, 0.0, 0.0]))
            e2 = np.cross(ax, e1)
            P = skin.positions(trs)[0][hood_v | neck_v]
            Q = np.stack([P @ e1, P @ e2], 1)
            ext = [np.ptp(Q @ np.array([math.cos(t), math.sin(t)])) for t in ang]
            k = int(np.argmax(ext))
            if ext[k] > best[0]:
                best = (ext[k], f, ext[(k + 45) % 90])
        report.check("Strike: the hood opens into a broad shield", best[0] >= 1.35 * hw_,
                     f"{best[0] * 100:.1f} cm across at {best[1] / GFPS:.2f} s ({best[0] / hw_:.2f} x the head's "
                     f"{hw_ * 100:.1f} cm), {best[2] * 100:.1f} cm thick through the neck")
        # one surface: weld the exported vertices by position (the file splits them by material) and count the edges
        # that only one triangle uses, round the head, neck and hood
        Ps, Fs, off = [], [], 0
        for n_ in g.nodes:
            if "mesh" not in n_:
                continue
            for prim in g.json["meshes"][n_["mesh"]]["primitives"]:
                Pp = g.accessor(prim["attributes"]["POSITION"])
                Fs.append(g.accessor(prim["indices"]).astype(np.int64).reshape(-1, 3) + off)
                Ps.append(Pp)
                off += len(Pp)
        Pa, Fa = np.concatenate(Ps), np.concatenate(Fs)
        _, weld = np.unique(np.round(Pa / 1e-6).astype(np.int64), axis=0, return_inverse=True)
        weld = weld.ravel()
        E = np.sort(np.concatenate([weld[Fa[:, [0, 1]]], weld[Fa[:, [1, 2]]], weld[Fa[:, [2, 0]]]]), axis=1)
        Eu, cnt = np.unique(E, axis=0, return_counts=True)
        vmain = np.empty(weld.max() + 1, dtype=object)
        vmain[weld] = main
        region = np.isin(vmain[Eu[:, 0]], ["head", "jaw", "neck.1", "neck.2", "neck.3", "neck.4"] +
                         [b[0] for b in d.hood_bones])
        open_ = cnt == 1
        report.check("the hood is one watertight surface with the neck and head", not open_[region].any(),
                     f"{int(open_[region].sum())} open edges round the head, neck and hood "
                     f"({int(open_.sum())} in the whole model; {int((cnt > 2).sum())} edges shared by 3+ triangles)")
    for name, ok, detail in report.rows[start:]:
        print(f"  {'PASS' if ok else 'FAIL'}  {name}: {detail}", flush=True)
    print("  ALL PASS" if report.ok else "  SOME CHECKS FAILED", flush=True)


# ---------------------------------------------------------------- pictures

def posed_points(m, action, frame):
    """Blender-space (armature, before the turntable) vertices of the skinned mesh at a frame of a clip."""
    render.set_clip(m.armature, action, frame)
    dg = bpy.context.evaluated_depsgraph_get()
    ev = m.body.evaluated_get(dg)
    me = ev.to_mesh()
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    ev.to_mesh_clear()
    return co.reshape(-1, 3)


def turned(Pb, degrees):
    a = math.radians(degrees)
    c, sn = math.cos(a), math.sin(a)
    return np.stack([Pb[:, 0] * c - Pb[:, 1] * sn, Pb[:, 0] * sn + Pb[:, 1] * c, Pb[:, 2]], 1)


def frame_on(studio, Pb, ang, elev, res, lens=60, pad=1.12):
    """Point the perspective camera at the points Pb (Blender, before the turn) after turning by `ang`, close enough
    that they fill the frame."""
    Q = turned(Pb, ang)
    c = (Q.min(0) + Q.max(0)) / 2
    r = float(np.linalg.norm(Q - c, axis=1).max())
    studio.persp(res, 0, elev, lens=lens, fill=studio.R / (r * pad), target=Vector(c.tolist()))


def render_all(plan, m, report, args):
    t0 = time.time()
    sid = plan["id"]
    d = m.design
    out = util.ensure_dir(os.path.join(util.RENDERS, sid))
    only = set(args.only.split(",")) if args.only else {"review", "gallery"}
    V = m.rest_V
    H = float(V[:, 1].max())
    R = float(np.linalg.norm(V - V.mean(0), axis=1).max())
    q = 0.4 if args.quick else 1.0
    studio = render.Studio(m.armature, m.meshes, R, H, samples=int(32 * q))
    names = list(m.clips)
    rest = posed_points(m, None, 0)
    ds = m.design_s
    front_pts = rest[ds < 0.20 * d.s]                    # the head, for the close-ups
    t_hold = 1.30
    f_hold = int(round(t_hold * FPS))
    hold = posed_points(m, m.actions["Strike"], f_hold)
    hood_pts = hold[ds < 0.42 * d.s]                     # the head and the spread hood
    raised = hold[util.from_bl_np(hold)[:, 1] > 0.12 * d.s]
    render.set_clip(m.armature, None, 0)

    def shot(action, frame, Pb, ang, elev, res, lens=60, pad=1.12, floor=True):
        render.set_clip(m.armature, action, frame)
        studio.turn(ang)
        studio.floor.hide_render = not floor
        frame_on(studio, Pb, ang, elev, res, lens, pad)
        img = render.flatten(studio.shoot())
        studio.turn(0)
        studio.floor.hide_render = False
        return img

    def row(tiles, label, cw):
        h = max(t[1].shape[0] for t in tiles) + 34
        img = render.blank(cw, h)
        x = 0
        for text, tile in tiles:
            render.over(img, tile, x, 34)
            render.text(img, text, x + 8, 8, 2)
            x += tile.shape[1]
        return img

    if "review" in only:
        sheet = render.load(os.path.join(util.REFERENCE, sid, "model-sheet.jpg"))
        sh, sw = sheet.shape[:2]
        cw = max(sw, 1500)
        tw = cw // 5
        act = m.actions["Strike"]
        build_tiles = [("FRONT", shot(None, 0, rest, 0, 6, (tw, tw))),
                       ("SIDE", shot(None, 0, rest, -90, 4, (tw, tw))),
                       ("TOP", shot(None, 0, rest, 180, 89.9, (tw, tw), floor=False)),
                       ("THREE-QUARTER", shot(None, 0, rest, -38, 12, (tw, tw))),
                       ("STRIKE, HOOD SPREAD", shot(act, f_hold, raised, -32, 8, (tw, tw)))]
        th = cw // 7
        head_tiles = [("HEAD FRONT", shot(None, 0, front_pts, 0, 8, (th, th), lens=80)),
                      ("HEAD 3/4", shot(None, 0, front_pts, -38, 16, (th, th), lens=80)),
                      ("HEAD SIDE", shot(None, 0, front_pts, -90, 5, (th, th), lens=80)),
                      ("HEAD TOP", shot(None, 0, front_pts, 180, 89.9, (th, th), lens=80, floor=False)),
                      ("HOOD FRONT", shot(act, f_hold, hood_pts, 0, 4, (th, th), lens=80)),
                      ("HOOD 3/4", shot(act, f_hold, hood_pts, -40, 10, (th, th), lens=80)),
                      ("HOOD SIDE", shot(act, f_hold, hood_pts, -90, 4, (th, th), lens=80))]
        picks = {"Slither": 0.5, "Idle": 1.75, "Strike": 1.70}
        cl = cw // (2 * len(names))
        clip_tiles = []
        for name in names:
            fr = int(round(picks[name] * FPS))
            P = posed_points(m, m.actions[name], fr)
            for ang, elev, lab in ((-90, 6, "SIDE"), (-38, 20, "3/4")):
                clip_tiles.append((f"{name} {m.clips[name]:.1f} S {lab}", shot(m.actions[name], fr, P, ang, elev,
                                                                              (cl, cl))))
        rows = [("MODEL SHEET (REFERENCE)", sheet),
                ("BUILD, REST POSE AND THE HOOD", row(build_tiles, "", cw)),
                ("HEAD AND HOOD CLOSE-UPS", row(head_tiles, "", cw)),
                ("ONE FRAME FROM EACH CLIP" + (f" (SLITHER {m.speeds['Slither']:.2f} M/S)" if "Slither" in m.speeds
                                               else ""), row(clip_tiles, "", cw))]
        title_h = 56
        heights = [title_h] + [r[1].shape[0] + 30 for r in rows]
        img = render.blank(cw, sum(heights))
        render.text(img, f"{plan['name'].upper()} ({plan['scientific_name'].upper()}) - REVIEW", 16, 12, 3)
        render.text(img, f"{report.facts.get('triangles', 0):,} TRIANGLES, {report.facts.get('bytes', 0) / 1000:.0f} KB,"
                         f" LENGTH {report.facts.get('length_m', 0):.2f} M ALONG THE BODY, "
                         f"{'ALL CHECKS PASS' if report.ok else 'SOME CHECKS FAIL'}", 16, 38, 2)
        y = title_h
        for label, r_img in rows:
            render.text(img, label, 16, y + 8, 2)
            render.over(img, r_img, 0, y + 30)
            y += r_img.shape[0] + 30
        render.save(img, os.path.join(out, "review.jpg"), 88)
        log(f"review sheet {os.path.join(out, 'review.jpg')}")

    if "frames" in only:
        studio.scene.cycles.samples = 8
        tw = 240
        strip = render.blank(tw * 8, (tw + 20) * len(names) * 3)
        y = 0
        for name in names:
            nf = int(round(m.clips[name] * FPS))
            for ang, elev in ((-90, 4), (-38, 18), (180, 89.9)):
                for i in range(8):
                    f = int(round(i * nf / 8))
                    P = posed_points(m, m.actions[name], f)
                    render.over(strip, shot(m.actions[name], f, P, ang, elev, (tw, tw), floor=elev < 45), i * tw,
                                y + 20)
                    render.text(strip, f"{name} {f}", i * tw + 6, y + 4, 2)
                y += tw + 20
        render.save(strip, os.path.join(out, "frames.jpg"), 85)
        log(f"contact strips {os.path.join(out, 'frames.jpg')}")

    if "gallery" in only:
        studio.scene.cycles.samples = int(96 * q)
        near = rest[ds < 0.9 * d.s]          # the head and the front of the body fill the frame; the rest winds away
        img = shot(None, 0, near, -28, 14, (1200, 1500), lens=40, pad=0.95)
        path = os.path.join(util.ROOT, plan["folder"], "screenshots", sid + ".jpg")
        render.save(img, path, 92)
        log(f"gallery picture {path}")
    render.set_clip(m.armature, None, 0)
    log(f"pictures in {time.time() - t0:.1f} s")

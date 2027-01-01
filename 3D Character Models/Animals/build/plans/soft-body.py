"""Soft bodies: the octopus, squid, cuttlefish, jellyfish, nautilus, snail, slug, starfish, sea urchin and sea anemone.
Pilot: the common octopus.

A soft body has no skeleton to show: it bends everywhere. So the whole animal is one moulded surface (shape parts
joined by smooth unions and meshed together, like the other generators' bodies), skinned smoothly to bone chains, and
every clip is posed by shaping those chains as curves.

Two layouts cover the family:
  - a hub with radial arm chains, `arm.<n>.<k>`: the octopus (8 arms, numbered 1-4 from the front on each side, as
    cephalopod biologists do), the squid and cuttlefish (8 arms plus two `tentacle` chains), the starfish (5 arms
    round a central disc, numbered 1-5 and not split into .L/.R), the jellyfish (oral arms and tentacles hanging from
    the bell) and the sea anemone (a ring of tentacles on a column);
  - a mantle on a muscular foot, `foot.1-N`, for the snail (with its `shell` rigid on the mantle) and the slug.
Both put a `mantle` over the hub: the octopus's body sac, the squid's and cuttlefish's finned mantle, the jellyfish's
bell, the snail's visceral hump under its shell. The mantle bone scales: it breathes, and it contracts for a jet or a
bell pulse, so it never has children of its own.

The octopus, the only kind written so far:
  - The body is a big round mantle tilted back over a short head, two bulging eyes on raised bumps, one short siphon
    under the left eye, a crown under the head where the eight arms leave it, and a short web between the arm bases.
    These and the first part of each arm are moulded as one surface (shape parts joined by smooth unions), so the
    arms grow out of the crown and web instead of being stuck on. Past a seam a little way out, each arm is its own
    smooth tapered tube along its rest curve (the arm lies flat on the floor, with a gentle sideways S, and its tip
    curls up and back): rings of vertices at fixed angles round it, stitched to the moulded stub at the seam. A tube
    bends evenly where a decimated moulding would leave long thin triangles, and its pale underside runs exactly along
    one column of vertices on each side.
  - Real measurements set its size: the plan's total length is the mantle (mouth to apex) plus the longest arm, and
    its span is the two longest opposite arms laid out straight (arm 2 on one side, arm 3 on the other). The mantle is
    at the top of the real range, the chibi part, so the arms are at the short end of what those two figures allow.
  - Two rows of round suckers run down the underside of each arm, staggered, as small pale cups that ride the arm's
    own skin weights. The undersides of the arms and the web are painted pale, and round light spots lie on the
    mantle, where the model sheet draws them, as thin discs skinned with the surface under them.
  - Every arm is posed as a curve: each bone's heading round the vertical and its height above the floor. A planted
    stretch of arm is fixed on the floor while the part between it and the body changes shape to reach it (a lateral
    bend and an arch, solved each frame), so arms grip without sliding.

Bones: root, body (the hub: the crown under the head, the only bone that moves as well as turns), head (eyes and
siphon base), mantle (scales), siphon, and arm.<n>.<k>.L/.R for n = 1-4 (front to back) and k = 1-9 (base to tip).
Clips: Idle (breathing on the seabed, the arm tips curling slowly), Swim (a jet: the mantle contracts as the arms
sweep back together behind the head, then refills as they open; the body turns so the mantle leads), Crawl (arms
reach forward and grip, the body glides over them, the rear arms push as they straighten, the tips curl as they
lift).

All coordinates are animal space (x the animal's left, y up, z forward), metres; the origin is on the floor under the
crown.
"""
import math
import os
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

from common import anim, materials, patterns, render, rig, shapes, util
from common.pieces import blade
from common.refine import refine, split
from common.rig import Chain
from common.shapes import Part, ellipsoid, round_cone
from common.util import FPS, bl, log

OUTLINE_DEFAULT = False          # decided at Gate 1 (2026-12-31): no toon outline on any model
CLIPS = {"Idle": 4.0, "Swim": 1.2, "Crawl": 1.6}
GAITS = {"Swim", "Crawl"}        # cycles that close on themselves instead of starting in the rest pose
SEABED = {"Idle", "Crawl"}       # clips on the floor: floorcheck holds their planted arms on it
UP = np.array([0.0, 1.0, 0.0])
# the model sheet's views, left to right: name, turntable angle (0 faces the camera, -90 faces screen left), elevation
VIEWS = [("front", 0.0, 0.0), ("side", 90.0, 0.0), ("top", 0.0, 89.9), ("three-quarter", -38.0, 6.0)]

# ---------------------------------------------------------------- species shape presets
# Metres for the plan's animal. Points are animal space. Arms: `angles` are each pair's direction round the crown in
# degrees from straight ahead, `lengths` each arm from the mouth to its tip, `bones` the share of the arm each bone
# takes (base to tip), `descend` how many bones it takes to come down from the crown to the floor, `curl` the last
# bones' rise in degrees (the curled tip), `wave` the sideways S each arm lies in (radians of heading).

SHAPES = {
    "octopus": dict(
        kind="octopus",
        mouth=(0.0, 0.036, 0.004),
        crown=dict(c=(0.0, 0.036, 0.0), r=(0.05, 0.02, 0.048), k=0.0),
        head=dict(c=(0.0, 0.066, 0.01), r=(0.054, 0.043, 0.047), k=0.02),
        neck=dict(a=(0.0, 0.075, 0.0), b=(0.0, 0.112, -0.032), ra=0.046, rb=0.056, k=0.022),
        # the mantle: an ellipsoid tilted back by `tilt` degrees; r = (across, along its axis, front to back)
        mantle=dict(c=(0.0, 0.128, -0.046), r=(0.071, 0.072, 0.067), tilt=30.0, k=0.024, neck=(0.0, 0.098, -0.018)),
        eye=dict(at=(0.041, 0.080, 0.031), bump=(0.021, 0.022, 0.020), k=0.012, r=0.0165, dir=(0.62, 0.14, 0.77),
                 sink=0.42, highlight=(0.25, 0.8, 0.55), cap=0.40),
        siphon=dict(a=(0.036, 0.064, 0.006), b=(0.078, 0.060, 0.000), ra=0.011, rb=0.0095, k=0.006, hole=0.0052),
        web=dict(depth=0.082, mid=0.054, half=0.0045, k=0.012),
        arms=dict(angles=(22.0, 64.0, 108.0, 152.0), lengths=(0.36, 0.435, 0.43, 0.38), root=0.012, r0=0.024,
                  tip=0.0042, taper=1.1, bones=(0.15, 0.14, 0.13, 0.12, 0.11, 0.10, 0.09, 0.08, 0.08), descend=2,
                  curl=(22.0, 75.0, 140.0), wave=(0.14, 0.12, 0.12, 0.13), k_root=0.016, k=0.0015, samples=3,
                  clear=0.0015, seam=0.095, stub=0.125, gap=0.008, spacing=0.33, min_ring=0.005, max_ring=0.016,
                  columns=(-158.0, -117.0, -76.0, -38.0, 0.0, 38.0, 76.0, 117.0, 158.0)),
        suckers=dict(angle=34.0, size=0.46, gap=3.0, start=0.06, end=0.012, segments=7, rim=0.72, height=0.30,
                     dimple=0.12, min_r=0.0018),
        spots=dict(seed=7, mantle=19, r=(0.0065, 0.0125), gap=0.009, arms=(), arm_r=0.0062, lift=0.0003,
                   segments=(14, 12)),
        pale=dict(band=0.24),
        eyes=dict(rings=10, segments=24),
        grid=0.0025, body_tris=3000, sigma=0.006, blend=0.016,
        idle=dict(breath=2, scale=0.035, curl=0.35, explore=("1.L", 0.55)),
        swim=dict(height=0.22, pitch=-5.0, root=75.0, closed=5.0, open=30.0, push=0.36, lag=0.22, flare=0.35,
                  squeeze=0.13, refill=0.05, surge=0.04, speed=0.40),
        crawl=dict(speed=0.05, duty=0.6, prox=4, planted=6, lift=0.03, arch=0.5, arch_from=0.08, curl=0.6,
                   phase={"1.L": 0 / 48, "3.L": 2 / 48, "2.R": 0 / 48, "4.R": 2 / 48, "1.R": 24 / 48,
                          "3.R": 26 / 48, "2.L": 24 / 48, "4.L": 26 / 48}),
    ),
}


def preset(plan):
    if plan["id"] not in SHAPES:
        raise KeyError(f"soft-body: no shape preset for {plan['id']} yet (only the octopus is written)")
    return SHAPES[plan["id"]]


def side_tag(side):
    return "L" if side > 0 else "R"


# ---------------------------------------------------------------- arms

class Arm:
    """One arm's rest shape: its bones as (heading, rise) per bone along the chain, laid out from its root on the
    crown. Headings are angles round the vertical from straight ahead toward the animal's left (+x); a right arm is
    the left arm mirrored, so its angles are negated."""

    def __init__(self, n, side, S):
        A = S["arms"]
        self.n, self.side = n, side
        self.tag = f"{n}.{side_tag(side)}"
        self.names = [f"arm.{n}.{k + 1}.{side_tag(side)}" for k in range(len(A["bones"]))]
        self.K = len(self.names)
        self.omega = side * math.radians(A["angles"][n - 1])
        self.e = np.array([math.sin(self.omega), 0.0, math.cos(self.omega)])
        self.r0, self.rt, self.taper = A["r0"], A["tip"], A["taper"]
        self.clear = A["clear"]
        mouth = np.array(S["mouth"], float)
        self.mouth = mouth
        self.root = A["root"]
        # the chain runs from the root on the crown to the centre of the tip's round end
        self.L = A["lengths"][n - 1] - A["root"] - A["tip"]
        fr = np.array(A["bones"], float)
        self.l = fr / fr.sum() * self.L
        self.s = np.concatenate([[0.0], np.cumsum(self.l)])
        self.u_mid = (self.s[:-1] + self.s[1:]) / 2 / self.L
        self.ncurl = len(A["curl"])
        self.curl = np.radians(A["curl"])
        self.descend = A["descend"]
        self.psi = side * A["wave"][n - 1] * np.sin(2 * math.pi * self.u_mid)
        self.H = self.omega + self.psi
        self.J0 = mouth + self.e * self.root
        self.floor = self.radius(self.s) + self.clear
        self.y = self.rest_heights()
        self.theta = self.rises(self.y, self.J0[1])
        self.theta[self.K - self.ncurl:] = self.curl
        self.J = self.lay(self.J0, self.H, self.theta)
        self.D = self.dirs(self.H, self.theta)
        self.seam = A["seam"]                   # where the moulded stub ends and the arm's own tube begins
        self.dense = self.frames(self.J, 8)

    def radius(self, s):
        u = np.clip(np.asarray(s, float) / self.L, 0, 1)
        return self.rt + (self.r0 - self.rt) * (1 - u) ** self.taper

    def slope(self, s):
        """d radius / d s."""
        u = np.clip(np.asarray(s, float) / self.L, 0, 1 - 1e-9)
        return -(self.r0 - self.rt) * self.taper * (1 - u) ** (self.taper - 1) / self.L

    def heading(self, s):
        """The arm's heading round the vertical at arc position s, smooth along the arm (each bone's heading at its
        middle), so the arm's side and back directions never jump at a joint or flip where the tip curls over."""
        mid = (self.s[:-1] + self.s[1:]) / 2
        return np.interp(s, mid, self.H)

    def at(self, s, tangent=True):
        """The rest centreline at arc position s: centre, tangent, radius, radius slope, side and back."""
        C, ss, r, T, side, back = self.dense
        s = float(np.clip(s, 0, self.L))
        i = int(np.clip(np.searchsorted(ss, s, side="right") - 1, 0, len(ss) - 2))
        t = (s - ss[i]) / max(ss[i + 1] - ss[i], 1e-12)
        c = C[i] + (C[i + 1] - C[i]) * t
        Tt = T[i] + (T[i + 1] - T[i]) * t
        Tt /= np.linalg.norm(Tt)
        h = self.heading(s)
        sd = np.cross(UP, [math.sin(h), 0.0, math.cos(h)])
        sd -= (sd @ Tt) * Tt
        sd /= np.linalg.norm(sd)
        bk = np.cross(Tt, sd)
        return c, Tt, float(self.radius(s)), float(self.slope(s)), sd, bk

    def rest_heights(self):
        """Joint heights: down from the crown to the floor over the first `descend` bones, then on the floor."""
        y0 = self.J0[1]
        sd = self.s[self.descend]
        drop = (y0 - self.floor[0]) * (1 - util.smoothstep(0, sd, self.s))
        return self.floor + drop

    def rises(self, y, y0):
        """Each bone's rise from joint heights (joint 0 at y0)."""
        yy = np.concatenate([[y0], y[1:]])
        return np.arcsin(np.clip(np.diff(yy) / self.l, -0.999, 0.999))

    def dirs(self, H, theta):
        c = np.cos(theta)
        return np.stack([c * np.sin(H), np.sin(theta), c * np.cos(H)], 1)

    def lay(self, J0, H, theta):
        return np.concatenate([[J0], J0 + np.cumsum(self.l[:, None] * self.dirs(H, theta), 0)])

    def frames(self, J, n_per=4):
        """A smooth centreline through the joints (Catmull-Rom), with arc position, radius, tangent, the arm's
        side (horizontal, to the left of its heading) and its back (dorsal) direction at every sample."""
        P = np.concatenate([[2 * J[0] - J[1]], J, [2 * J[-1] - J[-2]]])
        pts, ss = [], []
        for i in range(1, len(P) - 2):
            p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
            for t in np.linspace(0, 1, n_per, endpoint=False):
                pts.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                                  + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
                ss.append(self.s[i - 1] + t * self.l[i - 1])
        pts.append(J[-1])
        ss.append(self.s[-1])
        C, s = np.array(pts), np.array(ss)
        T = np.gradient(C, axis=0)
        T /= np.linalg.norm(T, axis=1, keepdims=True)
        H = self.heading(s)
        h = np.stack([np.sin(H), np.zeros(len(H)), np.cos(H)], 1)
        side = np.cross(UP, h)
        side -= np.einsum("ij,ij->i", side, T)[:, None] * T
        side /= np.linalg.norm(side, axis=1, keepdims=True)
        back = np.cross(T, side)
        back /= np.linalg.norm(back, axis=1, keepdims=True)
        return C, s, self.radius(s), T, side, back


class WebBind(Chain):
    """Skin for the web between the arm bases: a point rides on the two arms on either side of it, by its angle
    round the crown, each arm's share going to that arm's first bones."""

    def __init__(self, arms, blend):
        self.arms = sorted(arms, key=lambda a: a.omega)
        self.chains = [Chain(a.J[:3], a.names[:2], blend) for a in self.arms]
        self.om = np.array([a.omega for a in self.arms])
        self.bones = [n for a in self.arms for n in a.names[:2]]

    def weights(self, p, index):
        ang = np.arctan2(p[:, 0], p[:, 2])
        om = self.om
        n = len(om)
        i = np.searchsorted(om, ang) - 1                   # the arm just clockwise of the point (cyclic)
        i = np.where(i < 0, n - 1, i)
        j = (i + 1) % n
        span = (om[j] - om[i]) % (2 * math.pi)
        t = ((ang - om[i]) % (2 * math.pi)) / np.maximum(span, 1e-6)
        w = util.smoothstep(0, 1, t)
        W = np.zeros((len(p), len(index)))
        for a in range(n):
            Wa = None
            for sel, f in ((i == a, 1 - w), (j == a, w)):
                if sel.any():
                    Wa = self.chains[a].weights(p, index) if Wa is None else Wa
                    W[sel] += Wa[sel] * f[sel, None]
        return W


# ---------------------------------------------------------------- design

class Design:
    pass


def tilted(deg):
    """Rows (across, along, front) of an ellipsoid tilted back by deg about x."""
    t = math.radians(deg)
    return np.array([[1.0, 0, 0], [0, math.cos(t), -math.sin(t)], [0, math.sin(t), math.cos(t)]])


def design(plan):
    S = preset(plan)
    d = Design()
    d.S, d.plan = S, plan
    d.mouth = np.array(S["mouth"], float)
    d.arms = [Arm(n, side, S) for side in (1.0, -1.0) for n in (1, 2, 3, 4)]
    d.arm = {a.tag: a for a in d.arms}

    # body parts
    parts = []
    cr = S["crown"]
    parts.append(ellipsoid("crown", cr["c"], cr["r"], bind={"body": 1.0}))
    hd = S["head"]
    parts.append(ellipsoid("head", hd["c"], hd["r"], k=hd["k"], bind={"head": 1.0}))
    nk = S["neck"]
    parts.append(round_cone("neck", nk["a"], nk["b"], nk["ra"], nk["rb"], k=nk["k"],
                            bind={"head": 0.45, "mantle": 0.55}))
    mt = S["mantle"]
    d.mantle_axes = tilted(mt["tilt"])
    mantle = ellipsoid("mantle", mt["c"], mt["r"], axes=d.mantle_axes, k=mt["k"], bind={"mantle": 1.0})
    parts.append(mantle)
    d.apex = np.array(mt["c"]) + d.mantle_axes[1] * mt["r"][1]
    e = S["eye"]
    d.eye_bumps = []
    for sx in (1, -1):
        c = np.array(e["at"]) * np.array([sx, 1, 1])
        p = ellipsoid(f"eyebump.{side_tag(sx)}", c, e["bump"], k=e["k"], bind={"head": 1.0})
        parts.append(p)
        d.eye_bumps.append(p)
    sp = S["siphon"]
    a, b = np.array(sp["a"]), np.array(sp["b"])
    parts.append(round_cone("siphon", a, b, sp["ra"], sp["rb"], k=sp["k"], bind={"siphon": 1.0}))
    ax = (b - a) / np.linalg.norm(b - a)
    parts.append(round_cone("siphon.hole", b - ax * 0.008, b + ax * 0.01, sp["hole"], sp["hole"], k=0.002,
                            op="subtract"))
    d.head_parts = list(parts)

    # web: a thin flat slab between the arm bases, scalloped between the arms
    wb = S["web"]
    d.web_height = float(np.mean([a.radius(wb["depth"]) for a in d.arms]) * (1 - S["pale"]["band"])
                         + S["arms"]["clear"])
    om = sorted(a.omega for a in d.arms)
    outline = []
    for i in range(len(om)):
        a0, a1 = om[i], om[(i + 1) % len(om)] + (2 * math.pi if i == len(om) - 1 else 0)
        for t in np.linspace(0, 1, 12, endpoint=False):
            ang = a0 + (a1 - a0) * t
            rad = wb["mid"] + (wb["depth"] - wb["mid"]) * (0.5 + 0.5 * math.cos(2 * math.pi * t)) ** 1.5
            outline.append((d.mouth[0] + rad * math.sin(ang), d.mouth[2] + rad * math.cos(ang)))
    outline = np.array(outline)
    half = wb["half"]
    web = blade("web", outline, d.web_height, lambda x, z: np.full(len(x), half), k=wb["k"],
                bind=WebBind(d.arms, S["blend"]))
    parts.append(web)

    # arms: round cones along each arm's smooth rest curve, blended into the crown and web near their roots
    # (the whole arms skin the mesh; only their stubs, out past the seam, are moulded with the body: the rest of each
    # arm is its own tube, stitched on at the seam)
    A = S["arms"]
    d.arm_parts = {}
    stubs = []
    for arm in d.arms:
        C, s, r, _, _, _ = arm.frames(arm.J, A["samples"])
        chain = Chain(arm.J, arm.names, S["blend"])
        ps = []
        for i in range(len(C) - 1):
            k = A["k_root"] * (1 - util.smoothstep(0.0, 0.07, s[i])) + A["k"]
            ps.append(round_cone(f"arm.{arm.tag}.{i}", C[i], C[i + 1], r[i], r[i + 1], k=float(k), bind=chain))
            if s[i] < A["stub"]:
                stubs.append(ps[-1])
        d.arm_parts[arm.tag] = ps
        parts += ps
    d.parts = parts
    d.mesh_parts = [p for p in parts if not p.name.startswith("arm.")] + stubs
    d.body_parts = [p for p in d.head_parts if p.op == "union"]

    # bones
    hc = np.array(hd["c"], float)
    bones = [dict(name="root", head=(0, 0, 0), tail=(0, 0, 0.06)),
             dict(name="body", head=tuple(d.mouth), tail=tuple(hc), parent="root"),
             dict(name="head", head=tuple(hc), tail=tuple(hc + np.array([0, 0, 0.05])), parent="body"),
             dict(name="mantle", head=tuple(mt["neck"]), tail=tuple(d.apex), parent="body",
                  up=tuple(d.mantle_axes[2])),
             dict(name="siphon", head=tuple(a), tail=tuple(b), parent="head")]
    for arm in d.arms:
        for k in range(arm.K):
            h = np.array([math.sin(arm.H[k]), 0, math.cos(arm.H[k])])
            back = np.cross(arm.D[k], np.cross(UP, h))
            bones.append(dict(name=arm.names[k], head=tuple(arm.J[k]), tail=tuple(arm.J[k + 1]),
                              parent="body" if k == 0 else arm.names[k - 1], connect=k > 0,
                              up=tuple(back / np.linalg.norm(back))))
    d.bones = bones
    d.bone_names = [b["name"] for b in bones]
    d.length = float(np.linalg.norm(d.apex - d.mouth) + max(arm.root + arm.L + arm.rt for arm in d.arms))
    d.span = float(sum(a.root + a.L + a.rt for a in (d.arm["2.L"], d.arm["3.R"])))
    log(f"design: mantle {np.linalg.norm(d.apex - d.mouth):.3f} m mouth to apex, total length {d.length:.3f} m, "
        f"span {d.span:.3f} m")
    return d


# ---------------------------------------------------------------- meshing

def decimate(V, F, target_tris):
    """shapes.decimate without the mirror symmetry (the siphon sits on one side only)."""
    from common.util import bl_np, from_bl_np
    if len(F) <= target_tris:
        return V, F
    me = bpy.data.meshes.new("decimate_tmp")
    me.from_pydata(bl_np(V).tolist(), [], F.tolist())
    obj = bpy.data.objects.new("decimate_tmp", me)
    bpy.context.scene.collection.objects.link(obj)
    mod = obj.modifiers.new("dec", "DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = target_tris / len(F)
    mod.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get()
    m2 = bpy.data.meshes.new_from_object(obj.evaluated_get(dg))
    co = np.empty(len(m2.vertices) * 3)
    m2.vertices.foreach_get("co", co)
    m2.calc_loop_triangles()
    tri = np.empty(len(m2.loop_triangles) * 3, dtype=np.int64)
    m2.loop_triangles.foreach_get("vertices", tri)
    bpy.data.objects.remove(obj)
    bpy.data.meshes.remove(me)
    bpy.data.meshes.remove(m2)
    return from_bl_np(co.reshape(-1, 3)), tri.reshape(-1, 3)


def body_mesh(parts, h, target_tris):
    D, origin, h = shapes.sample_grid(parts, h)
    V, F = shapes.polygonise(D, origin, h)
    log(f"meshed {len(V)} vertices, {len(F)} triangles")
    V, F = decimate(V, F, target_tris)
    _, inv, cnt = np.unique(np.sort(F, axis=1), axis=0, return_inverse=True, return_counts=True)
    F = F[cnt[inv.ravel()] == 1]
    holes = shapes.open_edges(F)
    if holes:
        log(f"warning: {holes} open edges after decimation")
    V = shapes.project(parts, V)
    log(f"decimated to {len(V)} vertices, {len(F)} triangles")
    return V, F


def nearest_arm(d, P, s_min=None):
    """For every point: the nearest arm's index, arc position, radius, centreline offset and frame (side, back,
    tangent), whether it lies past the tip's centre, and the distance from the centreline in arm radii."""
    best = np.full(len(P), np.inf)
    out = dict(arm=np.zeros(len(P), int), s=np.zeros(len(P)), r=np.ones(len(P)), v=np.zeros((len(P), 3)),
               side=np.zeros((len(P), 3)), back=np.zeros((len(P), 3)), T=np.zeros((len(P), 3)),
               dr=np.zeros(len(P)), end=np.zeros(len(P), bool))
    for ai, arm in enumerate(d.arms):
        C, s, r, T, side, back = arm.dense
        for i in range(len(C) - 1):
            a, b = C[i], C[i + 1]
            ab = b - a
            t = np.clip(((P - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
            q = a + t[:, None] * ab
            rr = r[i] + (r[i + 1] - r[i]) * t
            dist = np.linalg.norm(P - q, axis=1) / rr
            sel = dist < best
            if not sel.any():
                continue
            best[sel] = dist[sel]
            out["arm"][sel] = ai
            out["s"][sel] = s[i] + (s[i + 1] - s[i]) * t[sel]
            out["r"][sel] = rr[sel]
            out["v"][sel] = P[sel] - q[sel]
            out["side"][sel] = side[i]
            out["back"][sel] = back[i]
            out["T"][sel] = ab / np.linalg.norm(ab)
            out["dr"][sel] = (r[i + 1] - r[i]) / max(s[i + 1] - s[i], 1e-9)
            out["end"][sel] = (i == len(C) - 2) & (t[sel] >= 1.0)
    out["rho"] = best
    return out


def pale_field(d):
    """Negative on the pale underside: the lower part of each arm (in the arm's own frame, so the curled tips show
    their pale undersides outward), the underside of the web and of the crown. Metres."""
    band = d.S["pale"]["band"]

    def f(P):
        na = nearest_arm(d, P)
        arm_f = np.einsum("ij,ij->i", na["v"], na["back"]) + band * na["r"]
        web_f = P[:, 1] - d.web_height
        w = util.smoothstep(1.15, 1.6, na["rho"])
        return arm_f * (1 - w) + web_f * w
    return f


def spot_centres(d, onto):
    """Round light spots: scattered over the mantle's back, top and sides (none low on its front, where it meets the
    head between the eyes), and on the tops of the arms at the preset's `arms` positions (none for the
    octopus, as its sheet draws none). Deterministic."""
    S = d.S
    sp = S["spots"]
    rng = np.random.default_rng(sp["seed"])
    mt = S["mantle"]
    R = d.mantle_axes
    c = np.array(mt["c"])
    r = np.array(mt["r"])
    cand = rng.normal(size=(4000, 3))
    cand /= np.linalg.norm(cand, axis=1, keepdims=True)
    # local (across, along, front): the upper part of the bulb, away from the head's front between the eyes
    keep = (cand[:, 1] > -0.2) & ~((cand[:, 2] > 0.4) & (cand[:, 1] < 0.4))
    pts = c + (cand[keep] * r) @ R
    out = []
    for p in pts:
        rad = rng.uniform(*sp["r"])
        if all(np.linalg.norm(p - q) > rad + rq + sp["gap"] for q, rq in out):
            out.append((p, rad))
        if len(out) >= sp["mantle"]:
            break
    C = list(onto(np.array([p for p, _ in out])))
    Rr = [rr for _, rr in out]
    for arm in d.arms:
        for i, u in enumerate(sp["arms"]):
            s = u * arm.L
            c0, _, rr, _, side, back = arm.at(s)
            off = side * rr * 0.28 * (1 if (i + arm.n) % 2 else -1)
            C.append(c0 + back * rr + off)
            Rr.append(sp["arm_r"] * rr / arm.r0 + 0.0018)
    return np.array(C), np.array(Rr)


def onto_mesh(P, N, V, F, reach=0.004):
    """Each point moved along its normal onto the mesh's own flat faces (its first crossing coming in from outside):
    the faces lie a little under the smooth surface the points were projected onto."""
    tri = V[F]
    cen = tri.mean(1)
    out = P.copy()
    for i, (p, n) in enumerate(zip(P, N)):
        cand = np.nonzero(np.linalg.norm(cen - p, axis=1) < 0.03)[0]
        if not len(cand):
            continue
        a, b, c = tri[cand, 0], tri[cand, 1], tri[cand, 2]
        o, dv = p + n * reach, -n
        e1, e2 = b - a, c - a
        h = np.cross(dv, e2)
        det = np.einsum("ij,ij->i", e1, h)
        ok = np.abs(det) > 1e-14
        inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
        sv = o - a
        u = np.einsum("ij,ij->i", sv, h) * inv
        q = np.cross(sv, e1)
        v = (q @ dv) * inv
        t = np.einsum("ij,ij->i", e2, q) * inv
        hit = ok & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & (t >= 0) & (t <= 2 * reach)
        if hit.any():
            out[i] = o + dv * t[hit].min()
    return out


def spot_decal(d, c, rr, segs, lift, V, F):
    """One round spot: a disc of colour laid on the skin a hair above the mesh's own faces (two rings, so it follows
    their curve), each vertex skinned where it lies, so it bends with the skin. Painting a spot onto the mesh would cut
    it along the mesh's edges, which are too long to give a round edge. Returns V, F, N."""
    c = d.onto(np.asarray(c, float)[None])[0]
    n = d.normal(c[None])[0]
    R = shapes.frame(n)
    ang = 2 * math.pi * np.arange(segs) / segs
    circ = np.cos(ang)[:, None] * R[0] + np.sin(ang)[:, None] * R[1]
    P = d.onto(np.concatenate([[c], c + 0.5 * rr * circ, c + rr * circ]))
    N = d.normal(P)
    Vd = onto_mesh(P, N, V, F) + N * lift
    Fd = [(0, 1 + i, 1 + (i + 1) % segs) for i in range(segs)]
    for i in range(segs):
        j = (i + 1) % segs
        a0, a1, b0, b1 = 1 + i, 1 + j, 1 + segs + i, 1 + segs + j
        Fd += [(a0, b0, b1), (a0, b1, a1)]
    Fd = np.array(Fd, dtype=np.int64)
    a, b, cc = Vd[Fd[:, 0]], Vd[Fd[:, 1]], Vd[Fd[:, 2]]
    if np.einsum("ij,ij->i", np.cross(b - a, cc - a), N[Fd[:, 0]]).sum() < 0:
        Fd = Fd[:, ::-1].copy()
    return Vd, Fd, N


def tube_project(d, P):
    """Points onto the arms' tube surfaces (radius r(s) round the centreline; the round end past the tip)."""
    na = nearest_arm(d, P)
    v = na["v"]
    vp = v - np.einsum("ij,ij->i", v, na["T"])[:, None] * na["T"]
    vp = np.where(na["end"][:, None], v, vp)
    n = np.linalg.norm(vp, axis=1, keepdims=True)
    return P - v + vp / np.maximum(n, 1e-12) * na["r"][:, None]


def tube_normals(d, P):
    na = nearest_arm(d, P)
    v = na["v"]
    vp = v - np.einsum("ij,ij->i", v, na["T"])[:, None] * na["T"]
    n = vp / np.maximum(np.linalg.norm(vp, axis=1, keepdims=True), 1e-12) - na["dr"][:, None] * na["T"]
    n = np.where(na["end"][:, None], v, n)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def on_tube(d, P):
    """True for points that belong to the arm tubes rather than the moulded body (past the seam)."""
    na = nearest_arm(d, P)
    s_cut = np.array([a.seam for a in d.arms])[na["arm"]]
    return (na["s"] > s_cut - 1e-4) & (na["rho"] < 1.8)


def ring_angles(S):
    return np.radians(np.array(S["arms"]["columns"], float))


def arm_tube(d, arm):
    """The arm from just past its seam to the tip: rings of vertices round its smooth centreline at fixed angles
    from the underside (one column on each pale band edge, so the pale underside is cut exactly along mesh edges),
    closed by a round cap. Returns V, F, N, M and the first ring's indices."""
    S = d.S
    A = S["arms"]
    phi = ring_angles(S)
    nseg = len(phi)
    edge = math.acos(S["pale"]["band"])
    s_list = [arm.seam + A["gap"]]
    while True:
        s = s_list[-1]
        k = min(int(np.searchsorted(arm.s, s, side="right") - 1), arm.K - 1)
        ds = float(np.clip(A["spacing"] * arm.l[k], A["min_ring"], A["max_ring"]))
        if s + ds >= arm.L - 1e-6:
            break
        s_list.append(s + ds)
    s_list.append(arm.L)
    V, N = [], []
    for s in s_list:
        c, T, r, dr, side, back = arm.at(s, tangent=True)
        ring = np.cos(phi)[:, None] * -back + np.sin(phi)[:, None] * side
        V.append(c + ring * r)
        n = ring - dr * T
        N.append(n / np.linalg.norm(n, axis=1, keepdims=True))
    # the round end: a hemisphere of the tip radius round the last centre
    c, T, r, dr, side, back = arm.at(arm.L, tangent=True)
    for b in np.radians((35.0, 65.0)):
        ring = np.cos(phi)[:, None] * -back + np.sin(phi)[:, None] * side
        n = ring * math.cos(b) + T * math.sin(b)
        V.append(c + n * r)
        N.append(n)
    V = np.concatenate(V)
    N = np.concatenate(N)
    nr = len(V) // nseg
    apex = len(V)
    V = np.concatenate([V, [c + T * r]])
    N = np.concatenate([N, [T]])
    pale = np.array([abs(phi[j]) <= edge + 1e-6 and abs(phi[(j + 1) % nseg]) <= edge + 1e-6 for j in range(nseg)])
    F, M = [], []
    for i in range(nr - 1):
        for j in range(nseg):
            a, b = i * nseg + j, i * nseg + (j + 1) % nseg
            F += [(a, b, b + nseg), (a, b + nseg, a + nseg)]
            M += [1 if pale[j] else 0] * 2
    last = (nr - 1) * nseg
    for j in range(nseg):
        F.append((last + j, last + (j + 1) % nseg, apex))
        M.append(1 if pale[j] else 0)
    F = np.array(F, dtype=np.int64)
    # outward
    tri = V[F]
    fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    if np.einsum("ij,ij->i", fn, N[F[:, 0]]).sum() < 0:
        F = F[:, ::-1].copy()
    return V, F, N, np.array(M, dtype=np.int64), np.arange(nseg)


def boundary_loops(F):
    """Closed loops of open edges, each as an ordered vertex list."""
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    key = np.sort(E, axis=1)
    _, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    open_e = E[cnt[inv.ravel()] == 1]
    nxt = {int(a): int(b) for a, b in open_e}
    loops, seen = [], set()
    for start in list(nxt):
        if start in seen:
            continue
        loop, v = [], start
        while v not in seen:
            seen.add(v)
            loop.append(v)
            v = nxt.get(v)
            if v is None:
                break
        loops.append(loop)
    return loops


def zipper(A, a_ang, B, b_ang):
    """Triangles joining two open vertex runs whose angles both run from the same start to the same end."""
    out = []
    i = j = 0
    while i < len(A) - 1 or j < len(B) - 1:
        if j == len(B) - 1 or (i < len(A) - 1 and a_ang[i + 1] <= b_ang[j + 1]):
            out.append((A[i], A[i + 1], B[j]))
            i += 1
        else:
            out.append((A[i], B[j + 1], B[j]))
            j += 1
    return out


def stitch(d, arm, V, F, M, loop, ring_idx, ring_V):
    """Triangles from the body's open seam loop round an arm to the first ring of its tube: zipped by angle round
    the arm, separately along the pale and the brown arcs, so the pale edge runs on through the seam."""
    c, T, r, dr, side, back = arm.at(arm.seam, tangent=True)

    def ang(P):
        v = P - c
        return np.arctan2(v @ side, -(v @ back))

    phi = ring_angles(d.S)
    edge = math.acos(d.S["pale"]["band"])
    la = ang(V[loop])
    # orient the loop with increasing angle
    if np.sum(np.sin(np.diff(np.concatenate([la, la[:1]])))) < 0:
        loop = loop[::-1]
        la = la[::-1]
    loop = list(loop)
    la = list(la)
    # material of each boundary edge: the material of its triangle
    emat = {}
    for t, m in zip(F, M):
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            emat[(int(a), int(b))] = m
            emat[(int(b), int(a))] = m
    n = len(loop)
    em = [emat.get((loop[i], loop[(i + 1) % n]), 0) for i in range(n)]
    changes = [i for i in range(n) if em[i - 1] != em[i]]

    def unwrap(x, start):
        x = np.array(x) - start
        return np.mod(x + 1e-9, 2 * math.pi)

    tris, mats = [], []
    j_lo = int(np.argmin(np.abs(phi + edge)))          # the ring's column on each pale edge
    j_hi = int(np.argmin(np.abs(phi - edge)))
    nseg = len(phi)
    if len(changes) == 2:
        i0, i1 = changes
        if em[i0] != 1:
            i0, i1 = i1, i0                             # i0 starts the pale arc
        for (ia, ib, ja, jb, mat) in ((i0, i1, j_lo, j_hi, 1), (i1, i0, j_hi, j_lo, 0)):
            A_ = [loop[(ia + k) % n] for k in range(((ib - ia) % n) + 1)]
            B_ = [ring_idx[(ja + k) % nseg] for k in range(((jb - ja) % nseg) + 1)]
            start = ang(V[A_[0]][None])[0]
            aa = unwrap(ang(V[A_]), start)
            bb = unwrap(phi[[(ja + k) % nseg for k in range(len(B_))]], phi[ja])
            span_a, span_b = aa[-1] if aa[-1] > 1e-6 else 2 * math.pi, bb[-1] if bb[-1] > 1e-6 else 2 * math.pi
            aa[-1], bb[-1] = span_a, span_b
            bb = bb * span_a / span_b
            for tri in zipper(A_, aa, B_, bb):
                tris.append(tri)
                mats.append(mat)
    else:
        log(f"arm {arm.tag}: seam has {len(changes)} colour changes, zipping by angle alone")
        k0 = int(np.argmin(np.abs(np.mod(np.array(la) - phi[0] + math.pi, 2 * math.pi) - math.pi)))
        A_ = loop[k0:] + loop[:k0 + 1]
        aa = unwrap(ang(V[A_]), la[k0])
        aa[-1] = 2 * math.pi
        B_ = list(ring_idx) + [ring_idx[0]]
        bb = unwrap(np.concatenate([phi, phi[:1]]), phi[0])
        bb[-1] = 2 * math.pi
        for tri in zipper(A_, aa, B_, bb):
            tris.append(tri)
            mats.append(-1)
    tris = np.array(tris, dtype=np.int64)
    mats = np.array(mats, dtype=np.int64)
    # outward: away from the arm's axis
    P = V[tris]
    fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    cen = P.mean(1) - c
    radial = cen - np.outer(cen @ T, T)
    if np.einsum("ij,ij->i", fn, radial).sum() < 0:
        tris = tris[:, ::-1].copy()
    if (mats < 0).any():
        pf = pale_field(d)
        mats = np.where(pf(V[tris].mean(1)) < 0, 1, 0)
    return tris, mats


def sucker_cups(d):
    """Two staggered rows of round cups down each arm's underside, from near the mouth almost to the tip, each a
    little under half the arm's thickness across and spaced by the arm's thickness (so they shrink toward the tip):
    centres, normals, radii, the arm each is on and its arc position."""
    sk = d.S["suckers"]
    alpha = math.radians(sk["angle"])
    cups = []
    for ai, arm in enumerate(d.arms):
        for row, sgn in enumerate((1, -1)):
            pos = sk["start"] + (0.5 * sk["gap"] * arm.radius(sk["start"]) if row else 0.0)
            while pos < arm.L - sk["end"]:
                c, T, r, dr, side, back = arm.at(pos)
                rs = sk["size"] * r
                if rs >= sk["min_r"]:
                    dirn = -math.cos(alpha) * back + sgn * math.sin(alpha) * side
                    cups.append((c + dirn * r * 1.3, rs, ai, pos))
                pos += sk["gap"] * r
    P = d.onto(np.array([c for c, _, _, _ in cups]))
    N = d.normal(P)
    return P, N, np.array([c[1] for c in cups]), np.array([c[2] for c in cups]), np.array([c[3] for c in cups])


def cup_mesh(c, n, rs, sk):
    """One sucker: a skirt sunk under the skin, a raised round rim and a shallow dimple in the middle."""
    segs = sk["segments"]
    R = shapes.frame(n)
    u, v = R[0], R[1]
    ang = 2 * math.pi * np.arange(segs) / segs
    ring = np.cos(ang)[:, None] * u + np.sin(ang)[:, None] * v
    outer = c + ring * rs - n * 0.0008
    rim = c + ring * rs * sk["rim"] + n * rs * sk["height"]
    centre = c + n * rs * sk["dimple"]
    V = np.concatenate([outer, rim, [centre]])
    N = np.concatenate([ring * 0.6 + n * 0.8, ring * 0.25 + n, [n]])
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    F = []
    for i in range(segs):
        j = (i + 1) % segs
        F += [(i, j, segs + j), (i, segs + j, segs + i), (segs + i, segs + j, 2 * segs)]
    F = np.array(F, dtype=np.int64)
    a, b, cc = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    if (np.einsum("ij,j->i", np.cross(b - a, cc - a), n)).sum() < 0:
        F = F[:, ::-1].copy()
    return V, F, N


def compact(V, F, keep_f):
    F = F[keep_f]
    used = np.unique(F)
    remap = -np.ones(len(V), dtype=np.int64)
    remap[used] = np.arange(len(used))
    return V[used], remap[F], used


def body_and_arms(d):
    """The moulded body (head, mantle, crown, web and arm stubs), cut at each arm's seam, painted, and joined to the
    arm tubes. Returns V, F, N, M."""
    S = d.S
    onto_body = d.onto_body
    V, F = body_mesh(d.mesh_parts, S["grid"], S["body_tris"])
    M = np.zeros(len(F), dtype=np.int64)
    # cut every arm stub at its seam plane and drop what lies beyond
    CUT = 99
    na = nearest_arm(d, V)
    for ai, arm in enumerate(d.arms):
        c, T, *_ = arm.at(arm.seam, tangent=True)
        near = (na["arm"] == ai) & (na["rho"] < 2.5)
        g = (V - c) @ T
        f = np.where(near, -g, 1.0)
        V, F, M = patterns.paint(V, F, M, f, CUT, project=onto_body)
        na = nearest_arm(d, V)
    keep = M != CUT
    V, F, _ = compact(V, F, keep)
    M = M[keep]
    log(f"body cut at the arm seams: {len(F)} triangles")
    # paint the body's pale underside (crown, web, stubs) and the mantle's spots
    pf = pale_field(d)
    V, F, M = refine(V, F, M, pf, onto_body, min_len=0.002, tol=0.0015)
    V, F, M = patterns.paint(V, F, M, pf(V), 1, project=onto_body)
    log(f"painted the body's underside: {len(F)} triangles")
    loops = boundary_loops(F)
    N = shapes.normals(d.mesh_parts, V)
    # arm tubes, stitched to the seam loops
    allV, allF, allN, allM = [V], [F], [N], [M]
    off = len(V)
    seam_tris, seam_mats = [], []
    na = nearest_arm(d, np.array([V[l].mean(0) for l in loops]))
    for ai, arm in enumerate(d.arms):
        Vt, Ft, Nt, Mt, ring = arm_tube(d, arm)
        mine = [l for l, a in zip(loops, na["arm"]) if a == ai]
        if len(mine) != 1:
            raise RuntimeError(f"arm {arm.tag}: {len(mine)} seam loops")
        Vcat = np.concatenate(allV + [Vt])
        Fcat = np.concatenate(allF)
        Mcat = np.concatenate(allM)
        tris, mats = stitch(d, arm, Vcat, Fcat, Mcat, mine[0], ring + off, Vt)
        seam_tris.append(tris)
        seam_mats.append(mats)
        allV.append(Vt)
        allF.append(Ft + off)
        allN.append(Nt)
        allM.append(Mt)
        off += len(Vt)
    V = np.concatenate(allV)
    F = np.concatenate(allF + seam_tris)
    M = np.concatenate(allM + seam_mats)
    N = np.concatenate(allN)
    holes = shapes.open_edges(F)
    log(f"body and arms joined: {len(F)} triangles, {holes} open edges")
    return V, F, N, M


# ---------------------------------------------------------------- build

class Model:
    pass


def build(plan, with_outline=False):
    t0 = time.time()
    d = design(plan)
    S = d.S
    sid = plan["id"]
    coll = bpy.data.collections.new(sid)
    bpy.context.scene.collection.children.link(coll)
    d.onto_body = lambda q: shapes.project(d.mesh_parts, q, 3)          # noqa: E731

    def onto(q):
        """Onto the skin: the arm tubes past their seams, the moulded body elsewhere."""
        tb = on_tube(d, q)
        out = d.onto_body(q) if (~tb).any() else q.copy()
        if tb.any():
            out[tb] = tube_project(d, q[tb])
        return out

    def normal(q):
        tb = on_tube(d, q)
        out = np.zeros_like(q)
        if (~tb).any():
            out[~tb] = shapes.normals(d.mesh_parts, q[~tb])
        if tb.any():
            out[tb] = tube_normals(d, q[tb])
        return out
    d.onto, d.normal = onto, normal

    V, F, N, M = body_and_arms(d)
    n_body = len(V)

    pieces_V, pieces_F, pieces_N, pieces_M, anchors = [], [], [], [], []
    off = len(V)

    def add(Vp, Fp, Np, Mp, anchor, per_vertex=False):
        """A piece set on the skin: rigid on the skin at its anchor, or skinned vertex by vertex."""
        nonlocal off
        pieces_V.append(Vp)
        pieces_F.append(Fp + off)
        pieces_N.append(Np)
        pieces_M.append(Mp)
        anchors.append(Vp.copy() if per_vertex else np.repeat(anchor[None], len(Vp), 0))
        off += len(Vp)

    # eyes: glossy black domes set into the eye bumps, each with a painted highlight up and ahead
    e = S["eye"]
    d.eyes = []
    for sx in (1, -1):
        dirn = np.array(e["dir"]) * np.array([sx, 1, 1])
        dirn /= np.linalg.norm(dirn)
        start = np.array(e["at"]) * np.array([sx, 1, 1]) + dirn * 0.04
        surf = shapes.project(d.mesh_parts, start[None], 12)[0]
        c = surf - dirn * e["r"] * e["sink"]
        hl = np.array(e["highlight"]) * np.array([sx, 1, 1])
        hl /= np.linalg.norm(hl)
        Ve, Fe, Ne = shapes.dome(c, e["r"], dirn, rings=S["eyes"]["rings"], segments=S["eyes"]["segments"],
                                 extent=2.4)
        Me = np.full(len(Fe), 3)
        Ve, Fe, Me = patterns.paint(Ve, Fe, Me, math.cos(e["cap"]) - ((Ve - c) / e["r"]) @ hl, 4)
        Ne = np.concatenate([Ne, (Ve[len(Ne):] - c) / e["r"]])
        Ne /= np.linalg.norm(Ne, axis=1, keepdims=True)
        add(Ve, Fe, Ne, Me, c)
        d.eyes.append((c, dirn))

    # round light spots on the mantle (and the tops of the arms, if a preset asks), each vertex skinned where it lies
    sp = S["spots"]
    sc, sr = spot_centres(d, d.onto)
    n_mantle = sp["mantle"]
    for i, (c, rr) in enumerate(zip(sc, sr)):
        Vs, Fs, Ns = spot_decal(d, c, rr, sp["segments"][0 if i < n_mantle else 1], sp["lift"], V, F)
        add(Vs, Fs, Ns, np.full(len(Fs), 2), None, per_vertex=True)
    log(f"{len(sc)} spots")

    # suckers
    sk = S["suckers"]
    cp, cn, cr, ca, cs = sucker_cups(d)
    for c, n, rs in zip(cp, cn, cr):
        Vc, Fc, Nc = cup_mesh(c, n, rs, sk)
        add(Vc, Fc, Nc, np.full(len(Fc), 1), c)
    d.cups = (cp, cn, cr, ca, cs)
    log(f"{len(cp)} suckers")

    V_all = np.concatenate([V] + pieces_V)
    F_all = np.concatenate([F] + pieces_F)
    M_all = np.concatenate([M] + pieces_M)
    N_all = np.concatenate([N] + pieces_N)
    cols = [c["hex"] for c in plan["colours"]]
    mats = [materials.vinyl(f"{sid}.body", cols[0]), materials.vinyl(f"{sid}.underside", cols[1]),
            materials.vinyl(f"{sid}.spots", cols[2]), materials.eye(f"{sid}.eye"),
            materials.vinyl(f"{sid}.eye.highlight", "#ffffff")]
    body = shapes.mesh_object(f"{sid}.body", V_all, F_all, M_all, N_all, mats, coll)

    # rig and skin: suckers and eyes take the weights of the skin they sit on
    arm_obj = rig.make_armature(sid, d.bones, coll)
    W = rig.skin(d.parts, V, d.bone_names, S["sigma"])
    Wp = rig.skin(d.parts, np.concatenate(anchors), d.bone_names, S["sigma"]) if anchors else None
    W_all = np.concatenate([W, Wp]) if Wp is not None else W
    m = Model()
    m.weights = rig.bind(body, arm_obj, W_all, d.bone_names)
    log(f"mesh and rig built in {time.time() - t0:.1f} s: {len(F_all)} triangles ({len(F)} body)")

    m.design, m.armature, m.body, m.outline, m.meshes = d, arm_obj, body, None, [body]
    m.rest_V = V_all
    m.n_body = n_body
    m.speeds = {}
    m.actions = {}
    m.planted = {}
    make_clips(m)
    log(f"{sid} built in {time.time() - t0:.1f} s")
    return m


# ---------------------------------------------------------------- posing

C_BL = np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]])        # animal -> Blender axes


def rx(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def ry(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rz(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def to_bl_matrix(R, t):
    """4x4 Blender-space matrix for the animal-space rigid move x -> R x + t."""
    Rb = C_BL @ R @ C_BL.T
    tb = C_BL @ t
    M = Matrix.Identity(4)
    for i in range(3):
        for j in range(3):
            M[i][j] = Rb[i, j]
        M[i][3] = tb[i]
    return M


class Pose:
    """One frame: the body's move (R about the crown, then t), turns of the head, mantle and siphon, the mantle's
    scale (across, along), and each arm's joint positions in animal space."""

    def __init__(self, d):
        self.R = np.eye(3)
        self.t = np.zeros(3)
        self.head = (0.0, 0.0, 0.0)
        self.mantle = (0.0, 0.0, 0.0)
        self.scale = (1.0, 1.0)
        self.siphon = (0.0, 0.0, 0.0)
        self.arms = {}
        self.d = d

    def move(self, p):
        """Where a rest point riding on the body goes."""
        return self.R @ (np.asarray(p, float) - self.d.mouth) + self.d.mouth + self.t


class Poser:
    def __init__(self, m):
        self.m, self.d = m, m.design
        self.skel = anim.Skeleton(m.armature)

    def basis(self, pose):
        sk, d = self.skel, self.d
        B, P = {}, {}
        G = to_bl_matrix(pose.R, pose.move(np.zeros(3)))
        Mb = G @ sk.rest["body"]
        B["body"] = sk.rest["body"].inverted() @ Mb
        P["root"] = sk.rest["root"]
        P["body"] = Mb
        for name, (p, y, r) in (("head", pose.head), ("siphon", pose.siphon)):
            B[name] = sk.pyr(name, p, y, r)
        sx, sy = pose.scale
        Rm = sk.pyr("mantle", *pose.mantle)
        B["mantle"] = Rm @ Matrix.Diagonal((sx, sy, sx, 1.0))
        sk.fk(B, P, only={"head", "mantle", "siphon"})
        for arm in d.arms:
            J = pose.arms.get(arm.tag)
            if J is None:
                J = np.array([pose.move(j) for j in arm.J])
            for k, name in enumerate(arm.names):
                B[name] = sk.aim(P, name, Vector(bl(J[k + 1] - J[k])))
        return B


def ease(x):
    x = np.clip(x, 0.0, 1.0)
    return 0.5 - 0.5 * np.cos(math.pi * x)


class ArmSolver:
    """Shapes one arm so that joint p (the start of its planted stretch) lands on a target while the bones before it
    keep their lengths: their headings bend sideways in one lobe (A) and their heights arch up (B), on top of the
    rest shape, with a small sideways S in proportion to the arch that leaves the end where it is to first order.
    Solved for (A, B) by damped least squares, starting from a guess that depends only on the target (the arch a
    sine bump needs to take up the shortfall in reach, the bend the sideways offset needs), so the same target
    always gives the same shape: a loop closes, and the rest target gives the rest arm exactly. The planted bones
    then follow given directions from that joint."""

    B_SCALE = 0.01                          # B in centimetres

    def __init__(self, arm, p, arch_s=0.5, arch_from=0.06):
        self.arm, self.p, self.arch_s = arm, p, arch_s
        self.u = (np.arange(p) + 0.5) / p
        self.uj = np.arange(1, p + 1) / p
        self.g = np.sin(math.pi * self.u)
        self.wl = arm.l[:p] * np.cos(arm.theta[:p])
        # the arch and its sideways S both start out past the web, clear of the head and mantle
        sa, sp = arch_from, arm.s[p]
        self.bump = np.sin(math.pi * np.clip((arm.s[1:p + 1] - sa) / (sp - sa), 0, 1))
        um = np.clip(((arm.s[:p] + arm.s[1:p + 1]) / 2 - sa) / (sp - sa), 0, 1)
        g2, s2 = np.sin(math.pi * um), np.sin(2 * math.pi * um)
        w = s2 - g2 * (self.wl @ s2) / (self.wl @ g2)
        self.w = w / np.abs(np.cumsum(self.wl * w)).max()  # unit sideways excursion

    def prox(self, J0, x, dH_base, dH_end, dy_base, lift):
        arm, p = self.arm, self.p
        A, B = x[0], max(x[1], 0.0) * self.B_SCALE
        h = util.smoothstep(0, 1, self.u)
        H = arm.H[:p] + dH_base * (1 - h) + dH_end * h + A * self.g + arm.side * self.arch_s * B * self.w
        y = (arm.y[1:p + 1] + dy_base * (1 - util.smoothstep(0, 1, self.uj))
             + B * self.bump + lift * util.smoothstep(0, 1, self.uj))
        yy = np.concatenate([[J0[1]], y])
        th = np.arcsin(np.clip(np.diff(yy) / arm.l[:p], -0.999, 0.999))
        cth = np.cos(th)
        steps = arm.l[:p, None] * np.stack([cth * np.sin(H), np.sin(th), cth * np.cos(H)], 1)
        return np.concatenate([[J0], J0 + np.cumsum(steps, 0)])

    def solve(self, J0, target, dH_base=0.0, dH_end=0.0, dy_base=0.0, lift=0.0):
        args = (dH_base, dH_end, dy_base, lift)

        def res(x):
            return (self.prox(J0, x, *args)[-1] - target)[[0, 2]]

        # the guess: the end with no bend and no arch, and how far the target is short of it and off to the side
        J_flat = self.prox(J0, np.zeros(2), *args)
        chord = (J_flat[-1] - J0)[[0, 2]]
        reach = np.linalg.norm(chord)
        ax = chord / max(reach, 1e-9)
        off = (target - J0)[[0, 2]]
        short = reach - off @ ax
        lat = off @ np.array([ax[1], -ax[0]])
        span = float(self.arm.l[:self.p].sum())
        B0 = math.sqrt(4 * span * max(short, 0.0)) / math.pi / self.B_SCALE
        A0 = -lat / float(self.wl @ self.g)
        best = None
        for scale in (1.0, 0.7, 1.4, 0.4, 2.0):
            x = np.array([A0, B0 * scale])
            r = res(x)
            cost = r @ r
            lam = 1e-3
            for _ in range(100):
                if math.sqrt(cost) < 1e-7:
                    break
                Jm = np.zeros((2, 2))
                for i in range(2):
                    e = np.zeros(2)
                    e[i] = 1e-6
                    Jm[:, i] = (res(x + e) - r) / 1e-6
                JtJ = Jm.T @ Jm
                g = Jm.T @ r
                moved = False
                while lam < 1e8:
                    step = -np.linalg.solve(JtJ + lam * (np.diag(np.diag(JtJ)) + 1e-12 * np.eye(2)), g)
                    xn = x + step
                    xn[1] = max(xn[1], 0.0)
                    rn = res(xn)
                    cn = rn @ rn
                    if cn < cost:
                        x, r, cost = xn, rn, cn
                        lam = max(lam * 0.3, 1e-9)
                        moved = True
                        break
                    lam *= 10
                if not moved:
                    break
            if best is None or cost < best[1]:
                best = (x, cost)
            if math.sqrt(cost) < 1e-6:
                break
        x = best[0]
        J = self.prox(J0, x, *args)
        return J, float(np.abs((J[-1] - target)[[0, 2]]).max()), x


def lay_from(arm, Jstart, k0, H, theta):
    """Joints from joint k0 on, along bones k0.. with headings H and rises theta (arrays over those bones)."""
    c = np.cos(theta)
    steps = arm.l[k0:k0 + len(H), None] * np.stack([c * np.sin(H), np.sin(theta), c * np.cos(H)], 1)
    return Jstart + np.cumsum(steps, 0)


# ---------------------------------------------------------------- clips

def make_clips(m):
    poser = Poser(m)
    d = m.design
    m.poser = poser
    for name, maker in (("Idle", idle), ("Swim", swim), ("Crawl", crawl)):
        frames = maker(m, poser)
        m.actions[name] = anim.write_clip(m.armature, name, [poser.basis(p) for p in frames], loop=True)
        log(f"{name}: {len(frames)} frames")
    m.clips = dict(CLIPS)


def rest_arm(arm, pose, dcurl=None):
    """The arm in its rest shape, carried by the body, with the curled tip curling more by dcurl (radians per tip
    bone)."""
    J0 = pose.move(arm.J0)
    H = arm.H.copy()
    th = arm.theta.copy()
    if dcurl is not None:
        th[arm.K - arm.ncurl:] += dcurl
    D = arm.dirs(H, th)
    D = D @ pose.R.T
    return np.concatenate([[J0], J0 + np.cumsum(arm.l[:, None] * D, 0)])


def idle(m, poser):
    """Breathing on the seabed: the mantle swells and eases twice, the body lifts a hair with each breath, the
    siphon puffs, every arm tip curls and uncurls slowly in its own time, and one front arm lifts its tip to feel
    about. Starts and ends in the rest pose."""
    d = m.design
    I = d.S["idle"]
    T = CLIPS["Idle"]
    n = int(round(T * FPS))
    frames = []
    rng = np.random.default_rng(3)
    phases = {a.tag: rng.uniform(0, 2 * math.pi) for a in d.arms}
    for f in range(n + 1):
        t = f / FPS
        env = math.sin(math.pi * t / T) ** 2
        b = 0.5 - 0.5 * math.cos(2 * math.pi * I["breath"] * t / T)
        p = Pose(d)
        p.t = np.array([0.0, 0.0015 * b, 0.0])
        p.R = rx(-0.01 * b)
        p.scale = (1 + I["scale"] * b, 1 + 0.25 * I["scale"] * b)
        p.mantle = (-0.04 * b, 0.02 * env * math.sin(2 * math.pi * t / T), 0.0)
        p.siphon = (0.0, 0.12 * b, 0.0)
        for arm in d.arms:
            w = env * (0.55 + 0.45 * math.sin(2 * math.pi * 2 * t / T + phases[arm.tag]))
            dc = I["curl"] * w * np.array([0.3, 0.7, 1.0])
            if arm.tag == I["explore"][0]:
                x = util.smoothstep(0.25, 0.5, t / T) * (1 - util.smoothstep(0.6, 0.85, t / T))
                dc = dc + I["explore"][1] * x * np.array([0.6, 0.9, 0.6])
            p.arms[arm.tag] = rest_arm(arm, p, dc)
        frames.append(p)
    m.planted["Idle"] = {a.tag: (a.names[2:6], None) for a in d.arms}
    return frames


def swim(m, poser):
    """A jet, mantle first. The body turns so the mantle points ahead and lifts clear of the floor; each cycle the
    arms sweep back together into a bundle behind the head while the mantle squeezes (the push, with a surge
    forward), then the mantle refills as the arms open out again like an umbrella. Loops on itself."""
    d = m.design
    W = d.S["swim"]
    T = CLIPS["Swim"]
    n = int(round(T * FPS))
    axis = (d.apex - d.mouth) / np.linalg.norm(d.apex - d.mouth)
    a_rest = math.atan2(axis[1], axis[2])
    target = math.radians(W["pitch"])
    R0 = rx(a_rest - target)
    pivot = np.array(d.S["head"]["c"], float)
    b0 = -axis                                                      # where the arms trail, in the body's rest frame
    x0 = np.array([1.0, 0, 0])
    f0 = np.cross(x0, b0)                                           # the ring's "front" round the bundle axis
    f0 = -f0 if f0[2] < 0 else f0
    m.speeds["Swim"] = W["speed"]

    def open_at(ph):
        ph = ph % 1.0
        push = W["push"]
        return float(1 - ease(ph / push)) if ph < push else float(ease((ph - push) / (1 - push)))

    frames = []
    for f in range(n + 1):
        ph = f / n
        p = Pose(d)
        o_body = open_at(ph - 0.04)
        surge = W["surge"] * (0.5 - o_body)
        p.R = R0 @ rx(0.04 * (o_body - 0.5))
        lift = np.array([0.0, W["height"] - pivot[1], surge])
        p.t = lift + pivot - p.R @ pivot + p.R @ d.mouth - d.mouth  # turn about the head's centre
        om = open_at(ph + 0.02)
        p.scale = (1 - W["squeeze"] * (1 - om) + W["refill"] * om, 1 + 0.03 * (1 - om))
        p.siphon = (0.0, -0.35 * (1 - om), 0.0)
        for arm in d.arms:
            ring = arm.omega
            er = math.cos(ring) * f0 + math.sin(ring) * x0
            J0 = p.move(arm.J0)
            dirs = []
            for k in range(arm.K):
                u = arm.u_mid[k]
                ok = open_at(ph - W["lag"] * u)
                b_tip = math.radians(W["closed"] + (W["open"] - W["closed"]) * ok)
                beta = b_tip + (math.radians(W["root"]) - b_tip) * (1 - u) ** 2.5
                beta += W["flare"] * ok * util.smoothstep(0.65, 1.0, u)
                dirs.append(math.cos(beta) * b0 + math.sin(beta) * er)
            D = np.array(dirs) @ p.R.T
            p.arms[arm.tag] = np.concatenate([[J0], J0 + np.cumsum(arm.l[:, None] * D, 0)])
        frames.append(p)
    return frames


def crawl(m, poser):
    """Crawling on the seabed. Each arm in turn reaches forward and sets a stretch of itself on the floor, where it
    grips without sliding while the body glides on over it: the front arms pull (the part between grip and body
    bends and arches as it shortens), the rear arms push (it straightens), the side arms swing past. Then the arm
    lets go, lifts with its tip curling, and reaches for its next grip. Arms alternate round the crown, so a lifted
    arm's neighbours are down. Loops on itself; the planted stretches move back at exactly the crawl speed."""
    d = m.design
    C = d.S["crawl"]
    T = CLIPS["Crawl"]
    n = int(round(T * FPS))
    U, duty = C["speed"], C["duty"]
    m.speeds["Crawl"] = U
    p_, q_ = C["prox"], C["planted"]
    delta = U * T * duty
    solvers = {a.tag: ArmSolver(a, p_, C["arch"], C["arch_from"]) for a in d.arms}
    planted = {a.tag: [] for a in d.arms}
    worst = 0.0
    frames = []
    for f in range(n + 1):
        t = f / FPS
        ph_body = t / T
        p = Pose(d)
        p.t = np.array([0.0, 0.0012 * (0.5 - 0.5 * math.cos(4 * math.pi * ph_body)), 0.0])
        yaw = 0.025 * math.sin(2 * math.pi * ph_body)
        p.R = ry(yaw) @ rz(0.012 * math.sin(2 * math.pi * ph_body + 0.6))
        p.mantle = (0.03 * math.sin(4 * math.pi * ph_body - 0.8), -0.6 * yaw, 0.0)
        b = 0.5 - 0.5 * math.cos(2 * math.pi * ph_body)
        p.scale = (1 + 0.02 * b, 1.0)
        for arm in d.arms:
            ph = (ph_body + C["phase"][arm.tag]) % 1.0
            # the grip runs back past the body: an arm reaching forward grips at its rest reach and is drawn in, an arm
            # reaching back grips drawn in and pushes out to its rest reach, so no arm has to stretch
            start = delta if arm.e[2] < 0 else 0.0
            if ph < duty:
                sig = ph / duty
                dz = start - delta * sig
                lift, swing = 0.0, 0.0
                planted[arm.tag].append(f)
            else:
                sig = (ph - duty) / (1 - duty)
                dz = start - delta + delta * float(ease(sig))
                swing = math.sin(math.pi * sig)
                lift = C["lift"] * swing ** 0.4
            shift = np.array([0.0, 0.0, dz])
            J0 = p.move(arm.J0)
            target = arm.J[p_] + shift + np.array([0, lift, 0])
            sv = solvers[arm.tag]
            dy0 = J0[1] - arm.J0[1]
            Jp, err, _ = sv.solve(J0, target, dH_base=yaw, dH_end=0.0, dy_base=dy0, lift=lift)
            worst = max(worst, err)
            # the planted stretch: flat on the floor while gripping; lifted at its near end and reaching down to its
            # far end in the swing
            ks = np.arange(p_, q_)
            yj = arm.y[p_ + 1:q_ + 1] + lift * (1 - 0.65 * (np.arange(1, q_ - p_ + 1) / (q_ - p_)))
            yy = np.concatenate([[Jp[-1][1]], yj])
            th = np.arcsin(np.clip(np.diff(yy) / arm.l[ks], -0.999, 0.999))
            Jq = lay_from(arm, Jp[-1], p_, arm.H[ks], th)
            # the tip: its rest curl, tilted with the stretch before it, curling more while the arm is lifted
            kt = np.arange(q_, arm.K)
            dc = C["curl"] * swing * np.linspace(0.5, 1.0, len(kt))
            tht = arm.theta[kt] + (th[-1] - arm.theta[q_ - 1]) + dc
            Jt = lay_from(arm, Jq[-1], q_, arm.H[kt], tht)
            p.arms[arm.tag] = np.concatenate([Jp, Jq, Jt])
        frames.append(p)
    log(f"Crawl: worst reach error {worst * 1000:.3f} mm, planted stretch {delta * 1000:.0f} mm per step")
    m.planted["Crawl"] = {a.tag: (a.names[p_:q_], sorted(set(fr))) for a, fr in
                          ((d.arm[k], v) for k, v in planted.items())}
    m.crawl_bones = (p_, q_)
    return frames


# ---------------------------------------------------------------- checks

def arm_length_glb(g, world, tag, d):
    """An arm's length in the file: mouth to the root, along its bones, and on to the far end of its tip."""
    arm = d.arm[tag]
    pos = [world[g.node_index(nm)][:3, 3] for nm in arm.names]
    mouth = world[g.node_index("body")][:3, 3]
    L = np.linalg.norm(pos[0] - mouth) + sum(np.linalg.norm(b - a) for a, b in zip(pos[:-1], pos[1:]))
    return L + arm.l[-1] + arm.rt


def check_spec(plan, m):
    sz = plan["size"]
    d = m.design

    def measure(g, world, allp):
        body = next(x for x in g.skinned_meshes() if x[1].endswith(".body"))
        Mw = world[body[0]]
        Pw = body[2] @ Mw[:3, :3].T + Mw[:3, 3]
        names = [g.nodes[k]["name"] for k in g.json["skins"][0]["joints"]]
        dom = np.array(names)[body[3][np.arange(len(body[3])), body[4].argmax(1)]]
        mouth = world[g.node_index("body")][:3, 3]
        mantle = Pw[dom == "mantle"]
        ml = float(np.linalg.norm(mantle - mouth, axis=1).max())
        arms = {a.tag: arm_length_glb(g, world, a.tag, d) for a in d.arms}
        return {"length_m": (ml + max(arms.values()), sz["length_m"]),
                "span_m": (arms["2.L"] + arms["3.R"], sz["span_m"])}

    p_, q_ = m.crawl_bones
    feet = [(a.names[p_], "Crawl", m.speeds["Crawl"]) for a in d.arms]
    return dict(clips=m.clips, gaits=GAITS, measure=measure, feet=feet, facing=("head", "mantle"))


def extra_checks(path, m, report):
    """The floor check (common/floorcheck.py) for every clip, with each arm's floor stretch held on the floor all
    through Idle and on its gripping frames in Crawl. Then nothing passes through anything: no arm goes into another
    arm (or a far part of itself, the curled tip) or into the head and mantle, in any frame, beyond what already
    touches at rest."""
    from common import floorcheck
    planted = {clip: {f"arm {tag}": (list(bones), frames) for tag, (bones, frames) in arms.items()}
               for clip, arms in m.planted.items()}
    rows = floorcheck.run(path, report, planted)
    rows += clashes(path, m, report)
    for name, ok, detail in rows:
        print(f"  {'PASS' if ok else 'FAIL'}  {name}: {detail}", flush=True)
    print("  ALL PASS" if report.ok else "  SOME CHECKS FAILED", flush=True)


def clashes(path, m, report, limit=0.003):
    """Skins every frame of every clip from the .glb. For each arm, its vertices past the web (the bones after the
    first) are tested against every arm's posed capsules (bones between posed joints, the rest radius at each
    joint): how deep any vertex lies inside another arm, or inside its own arm more than two bones away. And against
    the head and mantle's own shape fields, moved with their bones (the mantle's scale included). Depths are counted
    beyond the same vertex's depth at rest."""
    from common.glbcheck import FPS as GFPS, GLB
    from common.posecheck import Skin
    g = GLB(path)
    d = m.design
    skin = Skin(g)
    P0, main = skin.positions()
    names = list(main)
    start = len(report.rows)
    idx = {a.tag: [g.node_index(nm) for nm in a.names] for a in d.arms}
    rad = {a.tag: a.radius(a.s) for a in d.arms}
    groups = {}
    for a in d.arms:
        for k in range(1, a.K):
            groups[(a.tag, k)] = np.nonzero(main == a.names[k])[0]
    head_parts = [p for p in d.head_parts if p.op == "union" and p.name not in ("crown",)]
    mantle_parts = [p for p in head_parts if p.name in ("mantle", "neck")]
    other_parts = [p for p in head_parts if p.name not in ("mantle", "neck")]
    hi, mi = g.node_index("head"), g.node_index("mantle")
    rest_world = g.world()
    rest_h, rest_m = rest_world[hi], rest_world[mi]
    all_v = np.concatenate([v for v in groups.values()])

    owner_arm = np.concatenate([[t] * len(v) for (t, k), v in groups.items()])
    owner_bone = np.concatenate([[k] * len(v) for (t, k), v in groups.items()])

    def depths(P, world):
        """Per vertex in all_v: how deep it lies inside any arm's capsules (leaving out its own arm's bones within
        two of its own, and every first bone, which meet in the crown and web), and inside the head or mantle."""
        Pv = P[all_v]
        arm_d = np.zeros(len(all_v))
        for a in d.arms:
            Ja = np.array([world[i][:3, 3] for i in idx[a.tag]])
            tail = Ja[-1] + (Ja[-1] - Ja[-2]) / np.linalg.norm(Ja[-1] - Ja[-2]) * a.l[-1]
            Jall = np.concatenate([Ja, [tail]])
            mine = owner_arm == a.tag
            for s in range(1, a.K):
                A_, B_ = Jall[s], Jall[s + 1]
                ab = B_ - A_
                t = np.clip(((Pv - A_) @ ab) / (ab @ ab), 0, 1)
                dist = np.linalg.norm(Pv - (A_ + t[:, None] * ab), axis=1)
                r = rad[a.tag][s] + (rad[a.tag][s + 1] - rad[a.tag][s]) * t
                dd = r - dist
                dd[mine & (np.abs(owner_bone - s) <= 2)] = 0.0
                arm_d = np.maximum(arm_d, dd)
        Mh = world[hi] @ np.linalg.inv(rest_h)
        Mm = world[mi] @ np.linalg.inv(rest_m)
        Ph = np.c_[Pv, np.ones(len(Pv))]
        Qh = (Ph @ np.linalg.inv(Mh).T)[:, :3]
        Qm = (Ph @ np.linalg.inv(Mm).T)[:, :3]
        body_d = np.maximum(-np.minimum(shapes.field(other_parts, Qh), shapes.field(mantle_parts, Qm)), 0)
        return arm_d, body_d

    base_a, base_b = depths(P0, rest_world)
    worst_rows = []
    for name, clip in g.clips().items():
        nf = int(round(clip["duration"] * GFPS))
        wa, wb = (0.0, 0, ""), (0.0, 0, "")
        for f in range(nf + 1):
            trs = g.pose_at(clip, f / GFPS)
            P, _ = skin.positions(trs)
            da, db = depths(P, g.world(trs))
            ea, eb = da - base_a, db - base_b
            ia, ib = int(ea.argmax()), int(eb.argmax())
            if ea[ia] > wa[0]:
                wa = (float(ea[ia]), f, names[all_v[ia]])
            if eb[ib] > wb[0]:
                wb = (float(eb[ib]), f, names[all_v[ib]])
        report.check(f"{name}: no arm passes through another arm", wa[0] <= limit,
                     f"deepest {wa[0] * 1000:.1f} mm (frame {wa[1]}, {wa[2] or '-'}); limit {limit * 1000:.0f} mm")
        report.check(f"{name}: no arm passes into the head or mantle", wb[0] <= limit,
                     f"deepest {wb[0] * 1000:.1f} mm (frame {wb[1]}, {wb[2] or '-'}); limit {limit * 1000:.0f} mm")
    return report.rows[start:]


# ---------------------------------------------------------------- pictures

def project_view(Vb, ang, elev):
    """Screen (right, up) coordinates in metres of Blender points Vb once the turntable has turned by `ang` degrees
    and the camera looks down by `elev` degrees."""
    a, e = math.radians(ang), math.radians(elev)
    x = Vb[:, 0] * math.cos(a) - Vb[:, 1] * math.sin(a)
    y = Vb[:, 0] * math.sin(a) + Vb[:, 1] * math.cos(a)
    return x, y * math.sin(e) + Vb[:, 2] * math.cos(e)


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


def render_all(plan, m, report, args):
    from common.sheets import find_views
    t0 = time.time()
    sid = plan["id"]
    d = m.design
    out = util.ensure_dir(os.path.join(util.RENDERS, sid))
    only = set(args.only.split(",")) if args.only else {"review", "gallery"}
    V = m.rest_V
    lift = float(max(-V[:, 1].min(), 0.0))            # the origin is on the floor: lift the lowest point onto it
    m.armature.location = (0, 0, lift)
    Vb = util.bl_np(V) + np.array([0, 0, lift])
    H = float(V[:, 1].max() - V[:, 1].min())
    R = float(np.linalg.norm(V - V.mean(0), axis=1).max())
    q = 0.4 if args.quick else 1.0
    studio = render.Studio(m.armature, m.meshes, R, H, samples=int(48 * q))
    picks = {"Idle": 1.6, "Swim": 0.3, "Crawl": 0.5}
    head = Vector(util.bl_np(np.array([d.S["head"]["c"]]))[0].tolist()) + Vector((0, 0, lift))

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
        u0, _ = project_view(Vb, VIEWS[0][1], VIEWS[0][2])
        ppm = (boxes[0][2] - boxes[0][0]) / float(u0.max() - u0.min())     # the front view's width sets the scale
        canvas = render.blank(sw, sh, (1, 1, 1))
        notes = []
        for (name, ang, elev), b in zip(VIEWS, boxes):
            u, v = project_view(Vb, ang, elev)
            k = ppm
            if name == "top":
                k = min((b[3] - b[1]) / float(v.max() - v.min()), (b[2] - b[0]) / float(u.max() - u.min()))
                notes.append(f"TOP VIEW AT {k / ppm * 100:.0f}% (FITTED TO THE SHEET'S)")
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

        # one frame of each clip, from the side and from three-quarter
        tw = sw // (2 * len(CLIPS))
        tiles = []
        for name in CLIPS:
            f = int(round(picks[name] * FPS))
            lo, hi = clip_box(name, f)
            target = Vector(((lo + hi) / 2).tolist())
            fill = 0.92 * R / max(R * 0.3, float(np.linalg.norm(hi - lo)) / 2)
            for ang, elev in ((90, 6), (-38, 18)):
                render.set_clip(m.armature, m.actions[name], f)
                studio.turn(ang)
                studio.floor.hide_render = True
                studio.persp((tw, tw), 0, elev, lens=60, fill=fill, target=target)
                tiles.append((name, ang, render.flatten(studio.shoot())))
        render.set_clip(m.armature, None, 0)
        studio.floor.hide_render = False
        studio.turn(0)
        clip_row = render.blank(sw, tw + 34)
        for i, (name, ang, img) in enumerate(tiles):
            render.over(clip_row, img, i * tw, 34)
            render.text(clip_row, f"{name} {CLIPS[name]:.1f} S, {'SIDE' if ang == 90 else '3/4'}", i * tw + 10, 4, 2)
            if name in m.speeds:
                render.text(clip_row, f"{m.speeds[name]:.2f} M/S", i * tw + 10, 20, 2)

        # the top view's outline with the plan's span beside the arms' own
        sil_h = 520
        ppm2 = (sil_h - 110) / float(V[:, 2].max() - V[:, 2].min() + 0.05)
        studio.turn(0)
        studio.floor.hide_render = True
        ox, oy = sw * 0.5, sil_h * 0.5 + 30
        zc = float(V[:, 2].min() + V[:, 2].max()) / 2
        studio.ortho((sw, sil_h), ppm2, 89.9, (ox, oy + zc * ppm2))
        img = studio.shoot()
        studio.floor.hide_render = False
        sil = render.blank(sw, sil_h)
        a = img[..., 3:4]
        fillc = np.array([0.62, 0.70, 0.80])
        sil[..., :3] = sil[..., :3] * (1 - a) + (fillc * 0.55 + img[..., :3] * 0.45) * a
        sz = plan["size"]
        yb = sil_h - 24
        for span, col, lab in ((sz["span_m"], (0.75, 0.2, 0.1), "PLAN"),
                               (report.facts.get("span_m", d.span), (0.2, 0.35, 0.7), "BUILD")):
            half = span / 2 * ppm2
            render.line(sil, [(ox - half, yb), (ox + half, yb)], col, 3)
            yb -= 10
        render.text(sil, "TOP VIEW. BARS: THE SPAN, ARM 2 ON ONE SIDE PLUS ARM 3 ON THE OTHER LAID OUT STRAIGHT "
                         "(RED: PLAN, BLUE: BUILD, ALONG ITS BONES)", 16, 10, 2)
        render.text(sil, f"PLAN: LENGTH {sz['length_m']:.2f} M (MANTLE PLUS LONGEST ARM), SPAN {sz['span_m']:.2f} M.  "
                         f"BUILD: LENGTH {report.facts.get('length_m', d.length):.2f} M, SPAN "
                         f"{report.facts.get('span_m', d.span):.2f} M", 16, 32, 2)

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
        # contact strips: 8 frames of every clip from the side, three-quarter and top, framed on the whole clip
        studio.scene.cycles.samples = 8
        tw = 240
        views = ((90, 4), (-38, 18), (0, 89.9))
        strip = render.blank(tw * 8, (tw + 20) * len(CLIPS) * len(views))
        y = 0
        for name in CLIPS:
            nf = int(round(CLIPS[name] * FPS))
            bx = [clip_box(name, f) for f in range(0, nf + 1, 3)]
            lo = np.min([b[0] for b in bx], 0)
            hi = np.max([b[1] for b in bx], 0)
            target = Vector(((lo + hi) / 2).tolist())
            fill = 0.92 * R / max(R * 0.3, float(np.linalg.norm(hi - lo)) / 2)
            for ang, elev in views:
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
        # close-ups of the head (front, three-quarter, side) and of the underside
        studio.scene.cycles.samples = 24
        face = render.blank(1500, 500)
        for i, (ang, elev) in enumerate(((0, 6), (-38, 10), (90, 6))):
            studio.turn(ang)
            studio.persp((500, 500), 0, elev, lens=60, fill=R / 0.11, target=head)
            render.over(face, render.flatten(studio.shoot()), i * 500, 0)
        studio.turn(0)
        render.save(face, os.path.join(out, "face.jpg"), 90)
        under = render.blank(1500, 500)
        for i, (ang, elev, fill, tgt) in enumerate(((-38, -40, 1.1, Vector((0, 0, lift))),
                                                     (0, -70, 1.1, Vector((0, 0, lift))),
                                                     (60, -25, R / 0.12, Vector((0.12, -0.12, lift + 0.01))))):
            studio.turn(ang)
            studio.floor.hide_render = True
            studio.persp((500, 500), 0, elev, lens=60, fill=fill, target=tgt)
            render.over(under, render.flatten(studio.shoot()), i * 500, 0)
        studio.floor.hide_render = False
        studio.turn(0)
        render.save(under, os.path.join(out, "under.jpg"), 90)
        log(f"contact strips {os.path.join(out, 'frames.jpg')}")

    if "gallery" in only:
        studio.scene.cycles.samples = int(96 * q)
        studio.turn(-38)
        studio.persp((1200, 1500), 0, 22, lens=80, fill=0.97, target=Vector((0, 0, lift + 0.03)))
        img = render.flatten(studio.shoot())
        studio.turn(0)
        path = os.path.join(util.ROOT, plan["folder"], "screenshots", sid + ".jpg")
        render.save(img, path, 92)
        log(f"gallery picture {path}")
    m.armature.location = (0, 0, 0)
    log(f"pictures in {time.time() - t0:.1f} s")

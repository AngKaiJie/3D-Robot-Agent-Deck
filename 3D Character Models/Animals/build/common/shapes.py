"""Building blocks: smooth signed-distance shapes, meshed into one moulded surface.

A body is a list of Parts (ellipsoids, round cones, tubes along a curve), joined by smooth unions so the seams fill
in like a moulded vinyl toy. The field is sampled on a grid, meshed with OpenVDB, decimated (mirror-symmetric) to the
triangle budget, and its vertices projected back onto the exact surface. Normals come from the field's gradient, so
the gloss stays smooth whatever the triangulation. Every Part also says which bone(s) it rides on; rig weights come
from how close each vertex is to each part.

Small separate pieces (eyes, flexi beads) are plain numpy meshes: uv_sphere() and friends.
All coordinates are animal space (x left, y up, z forward), metres.
"""
import math

import numpy as np

from .util import log


# ================================================================ field primitives (vectorised over (N, 3) points)

def _len(v):
    return np.sqrt(np.einsum("ij,ij->i", v, v))


def smin(a, b, k):
    if k <= 0:
        return np.minimum(a, b)
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * k * 0.25


def smax(a, b, k):
    return -smin(-a, -b, k)


def frame(axis, ref=(0, 1, 0)):
    """Orthonormal rows (u, v, w) with w along axis and u as close to ref x axis as possible."""
    w = np.asarray(axis, float)
    w = w / np.linalg.norm(w)
    r = np.asarray(ref, float)
    if abs(np.dot(r, w)) > 0.95:
        r = np.array([1.0, 0, 0]) if abs(w[0]) < 0.9 else np.array([0, 0, 1.0])
    u = np.cross(r, w)
    u /= np.linalg.norm(u)
    v = np.cross(w, u)
    return np.stack([u, v, w])


class Part:
    """One shape. fn(points) -> signed distance; bbox (lo, hi) bounds where it can matter; op 'union' or 'subtract';
    k: smooth-blend radius with what came before; bind: {bone: weight} or a Chain (see rig.Chain); None for carving
    parts that hold no skin of their own."""

    def __init__(self, name, fn, bbox, k=0.0, op="union", bind=None):
        self.name, self.fn, self.k, self.op, self.bind = name, fn, k, op, bind
        self.bbox = (np.asarray(bbox[0], float), np.asarray(bbox[1], float))

    def __call__(self, p):
        return self.fn(p)


def ellipsoid(name, c, r, axes=None, **kw):
    """Ellipsoid at c with semi-axes r; axes: optional rows (3x3) giving its local x, y, z directions."""
    c, r = np.asarray(c, float), np.asarray(r, float)
    R = np.eye(3) if axes is None else np.asarray(axes, float)

    def fn(p):
        q = (p - c) @ R.T
        k0 = _len(q / r)
        k1 = _len(q / (r * r))
        return np.where(k1 > 1e-9, k0 * (k0 - 1.0) / np.maximum(k1, 1e-9), -r.min())

    ext = np.abs(R.T) @ r
    return Part(name, fn, (c - ext, c + ext), **kw)


def _round_cone(p, a, b, r1, r2):
    ba = b - a
    l2 = float(ba @ ba)
    rr = r1 - r2
    a2 = l2 - rr * rr
    il2 = 1.0 / l2
    pa = p - a
    y = pa @ ba
    z = y - l2
    q = pa * l2 - y[:, None] * ba[None, :]
    x2 = np.einsum("ij,ij->i", q, q)
    y2 = y * y * l2
    z2 = z * z * l2
    k = math.copysign(1.0, rr) * rr * rr * x2
    d_mid = (np.sqrt(np.maximum(x2 * a2 * il2, 0)) + y * rr) * il2 - r1
    d_b = np.sqrt(x2 + z2) * il2 - r2
    d_a = np.sqrt(x2 + y2) * il2 - r1
    return np.where(np.sign(z) * a2 * z2 > k, d_b, np.where(np.sign(y) * a2 * y2 < k, d_a, d_mid))


def round_cone(name, a, b, r1, r2, squash=None, ref=(0, 1, 0), **kw):
    """Capsule from a (radius r1) to b (radius r2). squash = (sx, sy) scales the cross-section in the frame
    frame(b - a): sx across (toward the up-reference's side), sy up."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if squash is None:
        def fn(p):
            return _round_cone(p, a, b, r1, r2)
    else:
        F = frame(b - a, ref)
        s = np.array([squash[0], squash[1], 1.0])
        a0 = np.zeros(3)
        b0 = np.array([0, 0, np.linalg.norm(b - a)])
        m = min(squash)

        def fn(p):
            q = ((p - a) @ F.T) / s
            return _round_cone(q, a0, b0, r1, r2) * m
    r = max(r1, r2) * (max(squash) if squash else 1.0)
    return Part(name, fn, (np.minimum(a, b) - r, np.maximum(a, b) + r), **kw)


def tube(name, points, radii, squash=None, k_inner=0.0, ref=(0, 1, 0), **kw):
    """Round cones through a polyline with a radius at each point, as one part."""
    pts = [np.asarray(p, float) for p in points]
    segs = [round_cone(name, pts[i], pts[i + 1], radii[i], radii[i + 1], squash=squash, ref=ref)
            for i in range(len(pts) - 1)]

    def fn(p):
        d = segs[0].fn(p)
        for s in segs[1:]:
            d = smin(d, s.fn(p), k_inner)
        return d
    lo = np.min([s.bbox[0] for s in segs], 0)
    hi = np.max([s.bbox[1] for s in segs], 0)
    return Part(name, fn, (lo, hi), **kw)


# ================================================================ evaluating a body

def field(parts, p):
    """The whole body's signed distance at points p."""
    d = None
    for part in parts:
        di = part.fn(p)
        if d is None:
            d = di
        elif part.op == "union":
            d = smin(d, di, part.k)
        else:
            d = smax(d, -di, part.k)
    return d


def gradient(parts, p, eps=1e-4):
    g = np.zeros_like(p)
    for i in range(3):
        e = np.zeros(3)
        e[i] = eps
        g[:, i] = (field(parts, p + e) - field(parts, p - e)) / (2 * eps)
    return g


def normals(parts, p):
    g = gradient(parts, p)
    return g / np.maximum(_len(g)[:, None], 1e-12)


def project(parts, p, steps=4):
    """Newton steps onto the zero level set."""
    p = p.copy()
    for _ in range(steps):
        d = field(parts, p)
        g = gradient(parts, p)
        gg = np.maximum(np.einsum("ij,ij->i", g, g), 1e-12)
        step = (d / gg)[:, None] * g
        n = _len(step)
        cap = 0.01 * np.ones_like(n)
        step *= np.minimum(1.0, cap / np.maximum(n, 1e-12))[:, None]
        p -= step
    return p


def sample_grid(parts, h, margin=None):
    """Sample the field on a grid symmetric about x = 0. Returns (values (nx, ny, nz) float32, origin, h)."""
    margin = 3 * h if margin is None else margin
    lo = np.min([p.bbox[0] for p in parts if p.op == "union"], 0) - margin
    hi = np.max([p.bbox[1] for p in parts if p.op == "union"], 0) + margin
    xm = max(abs(lo[0]), abs(hi[0]))
    lo[0], hi[0] = -xm, xm
    n = np.ceil((hi - lo) / h).astype(int) + 1
    n[0] = n[0] + (1 - n[0] % 2)                # odd count: a grid plane on x = 0 keeps the mesh symmetric
    lo[0] = -(n[0] - 1) / 2 * h
    axes = [lo[i] + np.arange(n[i]) * h for i in range(3)]
    D = np.full(tuple(n), 10.0 * h + 1.0, dtype=np.float32)
    log(f"field grid {n[0]}x{n[1]}x{n[2]} = {np.prod(n) / 1e6:.1f} M samples at {h * 1000:.1f} mm")
    for part in parts:
        bl, bh = part.bbox[0] - part.k - 2 * h, part.bbox[1] + part.k + 2 * h
        ix = [(max(0, int(np.floor((bl[i] - lo[i]) / h))), min(n[i], int(np.ceil((bh[i] - lo[i]) / h)) + 1))
              for i in range(3)]
        if any(a >= b for a, b in ix):
            continue
        X, Y, Z = np.meshgrid(axes[0][ix[0][0]:ix[0][1]], axes[1][ix[1][0]:ix[1][1]], axes[2][ix[2][0]:ix[2][1]],
                              indexing="ij")
        P = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)
        di = part.fn(P).reshape(X.shape).astype(np.float32)
        blk = D[ix[0][0]:ix[0][1], ix[1][0]:ix[1][1], ix[2][0]:ix[2][1]]
        if part.op == "union":
            blk[...] = smin(blk, di, part.k)
        else:
            blk[...] = smax(blk, -di, part.k)
    return D, lo, h


def polygonise(D, origin, h):
    """OpenVDB level-set meshing. Returns vertices (animal space) and triangles, outward facing."""
    import openvdb
    grid = openvdb.FloatGrid(float(D.max()))
    grid.copyFromArray(D)
    pts, tris, quads = grid.convertToPolygons(0.0, 0.0)
    V = np.asarray(pts, float) * h + origin
    F = [np.asarray(tris, np.int64).reshape(-1, 3)] if len(tris) else []
    if len(quads):
        q = np.asarray(quads, np.int64)
        d02 = _len(V[q[:, 0]] - V[q[:, 2]])
        d13 = _len(V[q[:, 1]] - V[q[:, 3]])
        a = np.where((d02 <= d13)[:, None], q[:, [0, 1, 2]], q[:, [0, 1, 3]])
        b = np.where((d02 <= d13)[:, None], q[:, [0, 2, 3]], q[:, [1, 2, 3]])
        F += [a, b]
    F = np.concatenate(F)
    if signed_volume(V, F) < 0:
        F = F[:, ::-1].copy()
    return V, F


def signed_volume(V, F):
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6)


def decimate(V, F, target_tris):
    """Blender's quadric collapse, mirror-symmetric in X, to about target_tris triangles."""
    import bpy
    from .util import bl_np, from_bl_np
    if len(F) <= target_tris:
        return V, F
    me = bpy.data.meshes.new("decimate_tmp")
    me.from_pydata(bl_np(V).tolist(), [], F.tolist())
    obj = bpy.data.objects.new("decimate_tmp", me)
    bpy.context.scene.collection.objects.link(obj)
    mod = obj.modifiers.new("dec", "DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = target_tris / len(F)
    mod.use_symmetry = True
    mod.symmetry_axis = "X"
    mod.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    m2 = bpy.data.meshes.new_from_object(ev)
    co = np.empty(len(m2.vertices) * 3)
    m2.vertices.foreach_get("co", co)
    m2.calc_loop_triangles()
    tri = np.empty(len(m2.loop_triangles) * 3, dtype=np.int64)
    m2.loop_triangles.foreach_get("vertices", tri)
    bpy.data.objects.remove(obj)
    bpy.data.meshes.remove(me)
    bpy.data.meshes.remove(m2)
    bpy.context.view_layer.update()
    return from_bl_np(co.reshape(-1, 3)), tri.reshape(-1, 3)


def body_mesh(parts, h, target_tris):
    """Field -> grid -> mesh -> decimated, projected mesh. Returns (V, F)."""
    D, origin, h = sample_grid(parts, h)
    V, F = polygonise(D, origin, h)
    log(f"meshed {len(V)} vertices, {len(F)} triangles")
    V, F = decimate(V, F, target_tris)
    # decimation can leave the odd back-to-back pair of triangles (a fin): drop both
    _, inv, cnt = np.unique(np.sort(F, axis=1), axis=0, return_inverse=True, return_counts=True)
    F = F[cnt[inv.ravel()] == 1]
    holes = open_edges(F)
    if holes:
        log(f"warning: {holes} open edges after decimation")
    V = project(parts, V)
    log(f"decimated to {len(V)} vertices, {len(F)} triangles")
    return V, F


def mesh_object(name, V, F, M, N, mats, collection):
    """A smooth-shaded Blender mesh from animal-space arrays, with custom normals N and per-triangle materials M."""
    import bpy
    from .util import bl_np
    me = bpy.data.meshes.new(name)
    me.from_pydata(bl_np(V).tolist(), [], np.asarray(F).tolist())
    me.polygons.foreach_set("material_index", np.asarray(M, dtype=np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(F), dtype=bool))
    for m in mats:
        me.materials.append(m)
    me.update()
    if me.validate(verbose=True, clean_customdata=False):
        log(f"{name}: mesh needed cleaning")
    me.normals_split_custom_set_from_vertices(bl_np(N).tolist())
    obj = bpy.data.objects.new(name, me)
    collection.objects.link(obj)
    return obj


# ================================================================ small numpy meshes

def uv_sphere(center, radius, pole, rings=10, segments=18, cap=None, scale=(1, 1, 1)):
    """A sphere whose north pole points along `pole`. cap: angle (radians) of a ring placed exactly there, so the polar
    cap can take its own material. Returns V, F and a boolean per face: inside the cap."""
    angles = list(np.linspace(0, math.pi, rings + 1)[1:-1])
    if cap is not None:
        angles = sorted(set([a for a in angles if abs(a - cap) > 0.08] + [cap * 0.55, cap]))
    R = frame(pole, ref=(0, 1, 0) if abs(pole[1]) < 0.9 else (0, 0, 1))
    pts = [np.array([0, 0, 1.0])]
    for a in angles:
        for s in range(segments):
            ph = 2 * math.pi * s / segments
            pts.append(np.array([math.sin(a) * math.cos(ph), math.sin(a) * math.sin(ph), math.cos(a)]))
    pts.append(np.array([0, 0, -1.0]))
    P = np.array(pts)
    F, in_cap = [], []
    nr = len(angles)
    for s in range(segments):
        F.append((0, 1 + s, 1 + (s + 1) % segments))
        in_cap.append(cap is not None)
    for r in range(nr - 1):
        for s in range(segments):
            a = 1 + r * segments + s
            b = 1 + r * segments + (s + 1) % segments
            c, d = a + segments, b + segments
            F += [(a, c, d), (a, d, b)]
            ic = cap is not None and angles[r + 1] <= cap + 1e-9
            in_cap += [ic, ic]
    last = len(P) - 1
    base = 1 + (nr - 1) * segments
    for s in range(segments):
        F.append((last, base + (s + 1) % segments, base + s))
        in_cap.append(False)
    N = P.copy()
    V = (P * np.asarray(scale)) @ R * radius + np.asarray(center, float)
    Nw = (N / np.asarray(scale)) @ R
    Nw /= _len(Nw)[:, None]
    F = np.array(F, dtype=np.int64)
    # faces wind outward
    if signed_volume(V - np.asarray(center), F) < 0:
        F = F[:, ::-1].copy()
    return V, F, Nw, np.array(in_cap)


def open_edges(F):
    """Edges used by exactly one triangle (0 for a closed surface)."""
    e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
    _, cnt = np.unique(e, axis=0, return_counts=True)
    return int((cnt == 1).sum())


def dome(center, radius, axis, rings=12, segments=24, extent=2.1):
    """A sphere cap around `axis` out to `extent` radians from it (the rest would be buried), closed by a flat
    disc. Returns V, F, N."""
    R = frame(axis, ref=(0, 1, 0) if abs(axis[1]) < 0.9 else (0, 0, 1))
    angles = np.linspace(0, extent, rings + 1)[1:]
    pts = [np.array([0, 0, 1.0])]
    for a in angles:
        for s in range(segments):
            ph = 2 * math.pi * s / segments
            pts.append(np.array([math.sin(a) * math.cos(ph), math.sin(a) * math.sin(ph), math.cos(a)]))
    pts.append(np.array([0, 0, math.cos(extent)]))
    P = np.array(pts)
    F = [(0, 1 + s, 1 + (s + 1) % segments) for s in range(segments)]
    for r in range(rings - 1):
        for s in range(segments):
            a = 1 + r * segments + s
            b = 1 + r * segments + (s + 1) % segments
            F += [(a, a + segments, b + segments), (a, b + segments, b)]
    last = len(P) - 1
    base = 1 + (rings - 1) * segments
    F += [(last, base + (s + 1) % segments, base + s) for s in range(segments)]
    F = np.array(F, dtype=np.int64)
    N = P.copy()
    N[last] = (0, 0, -1)
    V = P @ R * radius + np.asarray(center, float)
    N = N @ R
    if signed_volume(V - np.asarray(center, float), F) < 0:
        F = F[:, ::-1].copy()
    return V, F, N

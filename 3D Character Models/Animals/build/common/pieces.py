"""Rigid pieces: shape parts moved or mirrored as a whole, rotations built from two directions, flat blades cut from one
outline (wings, fins, feather groups), and skinned vertex positions read back from a .glb in any pose.

A rigid piece (a wing paddle, a tail feather group, a bill) is drawn where it is easiest to draw, for example a wing laid
flat and spread out, then moved into the rest pose with moved(). A moved part evaluates the original field in its own
frame, so meshing, normals, projection, painting and skinning all work on it unchanged. Pieces that overlap without
fusing (feathers lying on feathers) are meshed in separate shapes.body_mesh() calls and joined afterwards.

All coordinates are animal space (x left, y up, z forward), metres. Added with the bird generator (2026-12-31).
"""
import numpy as np

from .shapes import Part

MIRROR = np.diag([-1.0, 1.0, 1.0])


def moved(part, R, t, name=None, bind=None):
    """The part turned by the rotation R (3x3, about the origin) and then shifted by t: a point q of the original
    lands at R q + t."""
    R, t = np.asarray(R, float), np.asarray(t, float)
    fn0 = part.fn

    def fn(p):
        return fn0((p - t) @ R)
    lo, hi = part.bbox
    corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    c = corners @ R.T + t
    return Part(name or part.name, fn, (c.min(0), c.max(0)), k=part.k, op=part.op,
                bind=part.bind if bind is None else bind)


def mirrored(part, name, bind):
    """The part mirrored to the other side (x -> -x), with its own name and binding."""
    fn0 = part.fn

    def fn(p):
        return fn0(p * np.array([-1.0, 1.0, 1.0]))
    lo, hi = part.bbox
    return Part(name, fn, ((-hi[0], lo[1], lo[2]), (-lo[0], hi[1], hi[2])), k=part.k, op=part.op, bind=bind)


def frame(axis, normal):
    """Columns (axis, normal made square to it, axis x normal): a right-handed orthonormal frame."""
    a = np.asarray(axis, float)
    a = a / np.linalg.norm(a)
    n = np.asarray(normal, float)
    n = n - a * (n @ a)
    n = n / np.linalg.norm(n)
    return np.stack([a, n, np.cross(a, n)], 1)


def turn_between(axis0, normal0, axis1, normal1):
    """The rotation taking the frame (axis0, normal0) onto the frame (axis1, normal1)."""
    return frame(axis1, normal1) @ frame(axis0, normal0).T


def rx(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def ry(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rz(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def smooth_loop(points, n=8):
    """A closed Catmull-Rom curve through 2D points, n samples per span."""
    P = np.asarray(points, float)
    out = []
    for i in range(len(P)):
        p0, p1, p2, p3 = P[i - 1], P[i], P[(i + 1) % len(P)], P[(i + 2) % len(P)]
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    return np.array(out)


def polygon_distance(q, poly):
    """Signed distance from 2D points q (N, 2) to a closed polygon (M, 2), negative inside."""
    d = np.full(len(q), np.inf)
    inside = np.zeros(len(q), dtype=bool)
    for i in range(len(poly)):
        a, b = poly[i], poly[i - 1]
        e, w = b - a, q - a
        t = np.clip((w @ e) / (e @ e), 0.0, 1.0)
        d = np.minimum(d, np.linalg.norm(w - t[:, None] * e, axis=1))
        c1, c2 = q[:, 1] >= a[1], q[:, 1] < b[1]
        c3 = e[0] * w[:, 1] > e[1] * w[:, 0]
        inside ^= (c1 & c2 & c3) | (~c1 & ~c2 & ~c3)
    return np.where(inside, -d, d)


def distance_grid(poly, cells=600):
    """polygon_distance() sampled once on a fine grid round the polygon and read back bilinearly (much faster when a
    shape is evaluated millions of times). Outside the grid it adds the distance to the grid's edge."""
    lo, hi = poly.min(0), poly.max(0)
    h = float((hi - lo).max()) / cells
    lo, hi = lo - 20 * h, hi + 20 * h
    nx, nz = (np.ceil((hi - lo) / h).astype(int) + 1)
    X, Z = np.meshgrid(lo[0] + np.arange(nx) * h, lo[1] + np.arange(nz) * h, indexing="ij")
    D = polygon_distance(np.stack([X.ravel(), Z.ravel()], 1), poly).reshape(nx, nz)

    def f(q):
        g = (q - lo) / h
        c = np.clip(g, 0, [nx - 1.001, nz - 1.001])
        i, k = c.astype(int).T
        u, v = (c - np.floor(c)).T
        d = (D[i, k] * (1 - u) * (1 - v) + D[i + 1, k] * u * (1 - v) + D[i, k + 1] * (1 - u) * v
             + D[i + 1, k + 1] * u * v)
        return d + np.linalg.norm((g - c) * h, axis=1)
    return f


def blade(name, outline, height, half_thickness, region=None, cut_round=0.0, k=0.0, op="union", bind=None):
    """A flat slab with fully rounded edges lying in the plane y = height: a wing, a fin, a feather group. outline:
    closed polygon (M, 2) of its (x, z) shape; half_thickness(x, z) -> array; region(x, z) -> signed distance (negative
    inside) of a piece to cut out of it, for blades made of several rigid pieces (cut edges rounded by cut_round)."""
    poly = np.asarray(outline, float)
    dist2 = distance_grid(poly)

    def fn(p):
        q = p[:, [0, 2]]
        h = half_thickness(q[:, 0], q[:, 1])
        r = 0.9 * h
        dx = dist2(q) + r
        dy = np.abs(p[:, 1] - height) - h + r
        d = np.sqrt(np.maximum(dx, 0) ** 2 + np.maximum(dy, 0) ** 2) + np.minimum(np.maximum(dx, dy), 0) - r
        if region is not None:
            d = smax(d, region(q[:, 0], q[:, 1]), cut_round)
        return d
    h = float(np.max(half_thickness(poly[:, 0], poly[:, 1])))
    lo, hi = poly.min(0), poly.max(0)
    return Part(name, fn, ((lo[0], height - h, lo[1]), (hi[0], height + h, hi[1])), k=k, op=op, bind=bind)


def smax(a, b, k):
    if k <= 0:
        return np.maximum(a, b)
    hh = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.maximum(a, b) + hh * hh * k * 0.25


def skinned_positions(g, trs=None):
    """World positions of every skinned vertex of a glbcheck.GLB, posed by the node overrides trs (from
    GLB.pose_at(); None for the rest pose), with the same linear blend skinning engines use."""
    world = g.world(trs)
    skin = g.json["skins"][0]
    joints = skin["joints"]
    ibm = g.accessor(skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)   # stored column-major
    Mj = np.stack([world[k] @ ibm[i] for i, k in enumerate(joints)])
    out = []
    for node, name, P, J, W, tris, sk in g.skinned_meshes():
        if J is None:
            continue
        Ph = np.c_[P, np.ones(len(P))]
        acc = np.zeros((len(P), 4))
        for c in range(J.shape[1]):
            acc += W[:, c:c + 1] * np.einsum("nij,nj->ni", Mj[J[:, c]], Ph)
        out.append(acc[:, :3])
    return np.concatenate(out)

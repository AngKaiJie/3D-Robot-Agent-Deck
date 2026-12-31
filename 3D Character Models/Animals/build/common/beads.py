"""Flexi segments: rounded rigid beads, inset decals, and a parts list for meshes bound one piece to one bone.

The flexi-toy parts of an animal (insect, spider and crab legs, antennae, a snake's body, octopus arms) are rows of
small closed beads with visible joints. Each bead is a lathe between two points with its own radius at each end, a
rounded profile and an optional flattened cross-section, so the same function makes a leg segment, a pointed claw
tip or a thin wing. Every piece rides fully on one bone (rig.bind_rigid), so nothing stretches and no weights need
painting.

- Bead(a, b, ra, rb, ...): one bead, with exact normals, colour bands at set positions along it, and project()/
  normal() so patterns.paint can cut painted zones into it (Bead.paint).
- chain(joints, radii, ...): beads along a polyline, one or more per segment, with joint balls between segments.
- decal(project, normal, at, ...): a dot or dash laid on any surface (an SDF body, a bead), slightly raised and
  sunk at its rim, so small markings stay round however coarse the surface mesh is.
- Pieces: collects closed meshes with a material and a bone each and returns one mesh plus the bone of every vertex
  for rig.bind_rigid.

Coordinates are animal space (x left, y up, z forward). Nothing here depends on units, so build at whatever scale
suits the caller and scale the result.
"""
import math

import numpy as np

from . import patterns, shapes

ROUND = 2.6          # default end roundness: 2 is an ellipsoid, higher is fuller, like a rounded barrel


def _len(v):
    return np.sqrt(np.einsum("ij,ij->i", v, v))


class Bead:
    """A rounded lathe from a to b. ra and rb are the radii the bead would have at a and b if its ends were not
    rounded (rb = 0 makes a pointed tip); roundness shapes the ends (2 = ellipsoid). squash = (sx, sy) scales the
    cross-section in shapes.frame(b - a, ref): sx across (sideways from ref), sy toward ref. bands = [(t, mat)]: from
    position t (0 at a, 1 at b) on the bead has material mat; mat is the material before the first band.
    Attributes V, F, N (vertex normals) and M (material per face)."""

    def __init__(self, a, b, ra, rb=None, squash=(1.0, 1.0), ref=(0, 1, 0), roundness=ROUND, rings=8, segments=12,
                 mat=0, bands=()):
        self.a, self.b = np.asarray(a, float), np.asarray(b, float)
        self.ra = float(ra)
        self.rb = float(ra if rb is None else rb)
        self.L = float(np.linalg.norm(self.b - self.a))
        self.R = shapes.frame(self.b - self.a, ref)
        self.u, self.v, self.w = self.R
        self.sx, self.sy = float(squash[0]), float(squash[1])
        self.p = float(roundness)
        ts = list((1 - np.cos(np.pi * np.arange(rings + 1) / rings)) / 2)
        edges = [t for t, _ in bands if 0 < t < 1]
        if edges:
            ts = sorted(set([t for t in ts if min(abs(t - e) for e in edges) > 0.35 / rings] + edges))
        ts = np.array(ts)
        inner = ts[1:-1]
        S = segments
        phi = 2 * np.pi * np.arange(S) / S
        T, PH = np.meshgrid(inner, phi, indexing="ij")
        ring_pts = self.surface(T.ravel(), PH.ravel())
        ring_n = self.normal_at(T.ravel(), PH.ravel())
        V = np.concatenate([self.a[None], ring_pts, self.b[None]])
        N = np.concatenate([-self.w[None], ring_n, self.w[None]])
        K = len(inner)
        F, tm = [], []
        for s in range(S):
            F.append((0, 1 + (s + 1) % S, 1 + s))
            tm.append(inner[0] / 2)
        for r in range(K - 1):
            for s in range(S):
                i = 1 + r * S + s
                j = 1 + r * S + (s + 1) % S
                F += [(i, j, j + S), (i, j + S, i + S)]
                tm += [(inner[r] + inner[r + 1]) / 2] * 2
        last = len(V) - 1
        base = 1 + (K - 1) * S
        for s in range(S):
            F.append((last, base + s, base + (s + 1) % S))
            tm.append((inner[-1] + 1) / 2)
        F = np.array(F, dtype=np.int64)
        if shapes.signed_volume(V - V.mean(0), F) < 0:
            F = F[:, ::-1].copy()
        tm = np.array(tm)
        M = np.full(len(F), mat, dtype=np.int64)
        for t, m in sorted(bands):
            M[tm >= t] = m
        self.V, self.F, self.N, self.M = V, F, N, M

    # profile -----------------------------------------------------------------
    def _shape(self, u):
        au = np.clip(np.abs(u), 0, 1)
        return np.maximum(1 - au ** self.p, 0) ** (1 / self.p)

    def radius(self, t):
        t = np.asarray(t, float)
        return (self.ra + (self.rb - self.ra) * t) * self._shape(2 * t - 1)

    def _dradius(self, t, h=1e-4):
        lo, hi = np.clip(t - h, 0, 1), np.clip(t + h, 0, 1)
        return (self.radius(hi) - self.radius(lo)) / np.maximum(hi - lo, 1e-12)

    def _e(self, phi):
        return (np.cos(phi)[:, None] * self.u * self.sx + np.sin(phi)[:, None] * self.v * self.sy)

    def surface(self, t, phi):
        t, phi = np.atleast_1d(t).astype(float), np.atleast_1d(phi).astype(float)
        return self.a + self.w * (t * self.L)[:, None] + self._e(phi) * self.radius(t)[:, None]

    def normal_at(self, t, phi):
        t, phi = np.atleast_1d(t).astype(float), np.atleast_1d(phi).astype(float)
        e = self._e(phi)
        de = -np.sin(phi)[:, None] * self.u * self.sx + np.cos(phi)[:, None] * self.v * self.sy
        n = np.cross(de, self.w * self.L + e * self._dradius(t)[:, None])
        n /= np.maximum(_len(n), 1e-12)[:, None]
        flip = np.einsum("ij,ij->i", n, e) < 0
        n[flip] *= -1
        n[t <= 1e-6] = -self.w
        n[t >= 1 - 1e-6] = self.w
        return n

    # surface queries (for painting) -------------------------------------------
    def coords(self, p):
        q = np.asarray(p, float) - self.a
        t = np.clip((q @ self.w) / self.L, 0, 1)
        phi = np.arctan2((q @ self.v) / self.sy, (q @ self.u) / self.sx)
        return t, phi

    def project(self, p):
        return self.surface(*self.coords(p))

    def normal(self, p):
        return self.normal_at(*self.coords(p))

    def local(self, p):
        """(along, across, up) of points in the bead's frame: along from a in length units, across toward u."""
        q = np.asarray(p, float) - self.a
        return q @ self.w, q @ self.u, q @ self.v

    def paint(self, values_fn, mat):
        """Cut a painted zone (values_fn(points) < 0) into the bead with material mat."""
        self.V, self.F, self.M = patterns.paint(self.V, self.F, self.M, values_fn(self.V), mat, project=self.project)
        self.N = np.concatenate([self.N, self.normal(self.V[len(self.N):])])
        return self

    def strip(self, path, width, lift, mat=0, faces=(1, -1), steps=4):
        """A thin raised line along the surface of a flat bead (a wing's veins), on its top face (+1, toward v) and
        bottom face (-1). path: [(t, c)] with c the offset across toward u as a fraction of the local half-width
        (keep |c| below about 0.85). width and lift in model units. Returns V, F, N, M."""
        P = np.asarray(path, float)
        dense = [P[0]]
        for a, b in zip(P[:-1], P[1:]):
            for k in range(1, steps + 1):
                dense.append(a + (b - a) * k / steps)
        P = np.array(dense)
        Vs, Fs, Ns = [], [], []
        off = 0
        for face in faces:
            rows = []
            for t, c in P:
                rt = max(float(self.radius(t)) * self.sx, 1e-9)
                dc = width / 2 / rt
                ph = [face * math.acos(np.clip(c + e, -0.98, 0.98)) for e in (-dc, dc)]
                pts = self.surface([t, t], ph)
                nn = self.normal_at([t, t], ph)
                rows.append((pts + nn * lift, nn))
            V = np.concatenate([r[0] for r in rows])
            N = np.concatenate([r[1] for r in rows])
            F = []
            for i in range(len(rows) - 1):
                a, b, c2, d = 2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 3
                F += [(a, c2, d), (a, d, b)]
            F = np.array(F, dtype=np.int64)
            tri = V[F]
            if (np.einsum("ij,ij->i", np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), N[F[:, 0]])).sum() < 0:
                F = F[:, ::-1].copy()
            Vs.append(V)
            Fs.append(F + off)
            Ns.append(N)
            off += len(V)
        F = np.concatenate(Fs)
        return np.concatenate(Vs), F, np.concatenate(Ns), np.full(len(F), mat, dtype=np.int64)

    def mesh(self):
        return self.V, self.F, self.N, self.M


def ball(c, r, rings=5, segments=10, mat=0, pole=(0, 1, 0)):
    """A sphere (V, F, N, M), for joint balls and eyes on stalks."""
    V, F, N, _ = shapes.uv_sphere(c, r, np.asarray(pole, float), rings=rings, segments=segments)
    return V, F, N, np.full(len(F), mat, dtype=np.int64)


def _per(x, i, k):
    """x for segment i: a list with one entry per segment, or anything else (a number, a tuple) for every segment."""
    return x[i] if isinstance(x, list) and len(x) == k else x


def chain(joints, radii, beads=1, gap=0.22, inner_gap=0.1, joint=0.72, mats=0, joint_mat=None, bands=(),
          squash=(1.0, 1.0), ref=(0, 1, 0), roundness=ROUND, rings=7, segments=11, joint_rings=4, joint_segments=9,
          first_gap=False):
    """Beads along a polyline. joints: K + 1 points for K segments; radii: one per joint (0 at the end for a point).
    gap: how far a bead stops short of a joint between segments, as a fraction of the radius there; inner_gap: the
    same between the beads that share one segment. joint: radius of the ball at each inner joint as a fraction of the
    radius there (0 for none). Per-segment settings (beads, mats, bands, squash, roundness) take a list with one entry
    per segment, or one value (a number or a tuple) for all; bands as in Bead.
    Returns [(segment index, piece)]: the beads (Bead objects, so callers can paint or decal them), then the joint
    balls as (V, F, N, M) (a ball goes with the segment after it). Pieces.add takes either."""
    J = [np.asarray(p, float) for p in joints]
    K = len(J) - 1
    out = []
    for i in range(K):
        a, b = J[i], J[i + 1]
        ra, rb = radii[i], radii[i + 1]
        d = b - a
        L = float(np.linalg.norm(d))
        n = _per(beads, i, K)
        start = gap * ra if (i > 0 or first_gap) else 0.0
        end = gap * rb if i < K - 1 else 0.0
        ig = inner_gap * (ra + rb) / 2
        blen = (L - start - end - ig * (n - 1)) / n
        for k in range(n):
            t0 = (start + k * (blen + ig)) / L
            t1 = t0 + blen / L
            bd = Bead(a + d * t0, a + d * t1, ra + (rb - ra) * t0, ra + (rb - ra) * t1, squash=_per(squash, i, K),
                      ref=ref, roundness=_per(roundness, i, K), rings=rings, segments=segments,
                      mat=_per(mats, i, K), bands=_per(bands, i, K) or ())
            out.append((i, bd))
    if joint:
        jm = joint_mat if joint_mat is not None else mats
        for i in range(1, K):
            out.append((i, ball(J[i], joint * radii[i], joint_rings, joint_segments, _per(jm, i, K),
                                pole=J[i + 1] - J[i])))
    return out


def decal(project, normal, at, size, hint=(0, 0, 1), rings=3, segments=12, lift=0.004, sink=0.004, mat=0):
    """A dot or dash laid on a surface: an ellipse of semi-axes size = (along hint, across) around the surface point
    nearest `at`, its centre raised by `lift` and its rim sunk by `sink` (both in model units), so it shows a crisp
    round edge on any mesh. project(points) and normal(points) describe the surface. Returns V, F, N, M."""
    c = project(np.asarray(at, float)[None])[0]
    n = normal(c[None])[0]
    h = np.asarray(hint, float)
    t1 = h - n * (h @ n)
    if np.linalg.norm(t1) < 1e-9:
        t1 = shapes.frame(n)[0]
    t1 /= np.linalg.norm(t1)
    t2 = np.cross(n, t1)
    pts = [c]
    rho = np.linspace(0, 1, rings + 1)[1:]
    for r in rho:
        for s in range(segments):
            a = 2 * math.pi * s / segments
            pts.append(c + (t1 * math.cos(a) * size[0] + t2 * math.sin(a) * size[1]) * r)
    P = project(np.array(pts))
    Nn = normal(P)
    rr = np.concatenate([[0.0], np.repeat(rho, segments)])
    V = P + Nn * (lift * (1 - rr ** 2) - sink * rr ** 2)[:, None]
    F = [(0, 1 + s, 1 + (s + 1) % segments) for s in range(segments)]
    for r in range(rings - 1):
        for s in range(segments):
            i = 1 + r * segments + s
            j = 1 + r * segments + (s + 1) % segments
            F += [(i, i + segments, j + segments), (i, j + segments, j)]
    F = np.array(F, dtype=np.int64)
    # wind the faces to face along the surface normal
    a, b, cc = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    if (np.einsum("ij,ij->i", np.cross(b - a, cc - a), Nn[F[:, 0]])).sum() < 0:
        F = F[:, ::-1].copy()
    return V, F, Nn, np.full(len(F), mat, dtype=np.int64)


def mirror(V, F, N):
    """The same mesh mirrored to the other side (x -> -x), still facing outward."""
    s = np.array([-1.0, 1.0, 1.0])
    return V * s, F[:, ::-1].copy(), N * s


class Pieces:
    """Closed meshes, each with a material per face and one bone. mesh(bone_names) joins them into one mesh and
    returns the bone index of every vertex, for rig.bind_rigid."""

    def __init__(self):
        self.items = []

    def add(self, mesh, bone, mat=None):
        """mesh: (V, F, N, M) or a Bead; mat overrides its materials."""
        V, F, N, M = mesh.mesh() if hasattr(mesh, "mesh") else mesh
        M = np.full(len(F), mat, dtype=np.int64) if mat is not None else np.asarray(M, dtype=np.int64)
        self.items.append((np.asarray(V, float), np.asarray(F, np.int64), np.asarray(N, float), M, bone))
        return self

    @property
    def triangles(self):
        return sum(len(it[1]) for it in self.items)

    def by_bone(self):
        out = {}
        for it in self.items:
            out[it[4]] = out.get(it[4], 0) + len(it[1])
        return out

    def mesh(self, bone_names):
        index = {n: i for i, n in enumerate(bone_names)}
        V, F, N, M, B = [], [], [], [], []
        off = 0
        for v, f, n, m, bone in self.items:
            V.append(v)
            F.append(f + off)
            N.append(n / np.maximum(_len(n), 1e-12)[:, None])
            M.append(m)
            B.append(np.full(len(v), index[bone], dtype=np.int64))
            off += len(v)
        return np.concatenate(V), np.concatenate(F), np.concatenate(N), np.concatenate(M), np.concatenate(B)

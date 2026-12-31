"""Refining a mesh where a colour zone is narrower than its triangles, before patterns.paint() cuts it.

paint() reads a zone field only at the vertices, so it misses a zone edge that crosses a triangle edge twice, or a
zone that falls inside a triangle whose corners all lie on one side: a thin black rim along a fin's edge, where the
flat fin face was decimated into a few big triangles, comes out as solid black. refine() probes every edge's midpoint
and every triangle's centre; wherever the field there disagrees with corners that agree with each other, it splits
that edge (the midpoint goes back onto the surface), and repeats. Only the triangles a zone edge really passes
through get smaller, so the triangle count grows little.
"""
import numpy as np

from .util import log


def split(V, F, M, edges, project):
    """Split the given edges (array of (a, b) vertex pairs, a < b) at their midpoints, keeping the mesh conforming.
    M: material per triangle, carried to the pieces. Returns new V, F, M."""
    n = len(V)
    key = edges[:, 0] * (n + 1) + edges[:, 1]
    order = np.argsort(key)
    key, edges = key[order], edges[order]
    mids = project((V[edges[:, 0]] + V[edges[:, 1]]) / 2)
    V2 = np.concatenate([V, mids])

    def mid(a, b):
        lo, hi = np.minimum(a, b), np.maximum(a, b)
        k = lo * (n + 1) + hi
        i = np.searchsorted(key, k)
        i = np.minimum(i, len(key) - 1)
        hit = key[i] == k
        return np.where(hit, n + i, -1)

    a, b, c = F[:, 0], F[:, 1], F[:, 2]
    mab, mbc, mca = mid(a, b), mid(b, c), mid(c, a)
    flags = (mab >= 0).astype(int) + (mbc >= 0) + (mca >= 0)
    out_F, out_M = [F[flags == 0]], [M[flags == 0]]
    # one edge split: rotate so the split edge is (a, b)
    for sel, (x, y, z, mm) in (((flags == 1) & (mab >= 0), (a, b, c, mab)),
                              ((flags == 1) & (mbc >= 0), (b, c, a, mbc)),
                              ((flags == 1) & (mca >= 0), (c, a, b, mca))):
        x, y, z, mm = x[sel], y[sel], z[sel], mm[sel]
        out_F += [np.stack([x, mm, z], 1), np.stack([mm, y, z], 1)]
        out_M += [M[sel]] * 2
    # two edges split: rotate so the unsplit edge is (c, a); split edges (a, b) and (b, c)
    for sel, (x, y, z, m1, m2) in (((flags == 2) & (mca < 0), (a, b, c, mab, mbc)),
                                  ((flags == 2) & (mab < 0), (b, c, a, mbc, mca)),
                                  ((flags == 2) & (mbc < 0), (c, a, b, mca, mab))):
        x, y, z, m1, m2 = x[sel], y[sel], z[sel], m1[sel], m2[sel]
        out_F += [np.stack([m1, y, m2], 1), np.stack([x, m1, m2], 1), np.stack([x, m2, z], 1)]
        out_M += [M[sel]] * 3
    sel = flags == 3
    x, y, z, m1, m2, m3 = a[sel], b[sel], c[sel], mab[sel], mbc[sel], mca[sel]
    out_F += [np.stack([x, m1, m3], 1), np.stack([m1, y, m2], 1), np.stack([m3, m2, z], 1),
              np.stack([m1, m2, m3], 1)]
    out_M += [M[sel]] * 4
    return V2, np.concatenate(out_F), np.concatenate(out_M)


def refine(V, F, M, field, project, rounds=5, min_len=0.0, tol=None):
    """Split edges until the zone field's sign at every probed point agrees with paint()'s reading of it.
    field(points) -> values (negative inside the zone); project(points) -> points on the surface; edges shorter than
    min_len are left alone. tol: also split an edge that the zone edge crosses where paint() would put the crossing
    (linear between the ends) but the field there is further than tol from zero: a field with a kink, like the
    distance to the nearer edge of a band, is far from linear along an edge that spans it. Returns new V, F, M."""
    start = len(F)
    for _ in range(rounds):
        f = field(V)
        neg = f < 0
        E = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
        E = np.unique(E, axis=0)
        long = np.linalg.norm(V[E[:, 0]] - V[E[:, 1]], axis=1) > min_len
        E = E[long]
        same = neg[E[:, 0]] == neg[E[:, 1]]
        Es = E[same]
        mneg = field(project((V[Es[:, 0]] + V[Es[:, 1]]) / 2)) < 0
        bad = [Es[mneg != neg[Es[:, 0]]]]
        if tol is not None:
            Ec = E[~same]
            fa, fb = f[Ec[:, 0]], f[Ec[:, 1]]
            t = (fa / (fa - fb))[:, None]
            off = np.abs(field(project(V[Ec[:, 0]] + (V[Ec[:, 1]] - V[Ec[:, 0]]) * t)))
            bad.append(Ec[off > tol])
        # triangles whose corners agree but whose centre doesn't: split their longest edge
        tri_same = (neg[F[:, 0]] == neg[F[:, 1]]) & (neg[F[:, 1]] == neg[F[:, 2]])
        T = F[tri_same]
        cneg = field(project(V[T].mean(1))) < 0
        T = T[cneg != neg[T[:, 0]]]
        if len(T):
            L = np.stack([np.linalg.norm(V[T[:, i]] - V[T[:, (i + 1) % 3]], axis=1) for i in range(3)], 1)
            k = L.argmax(1)
            ea, eb = T[np.arange(len(T)), k], T[np.arange(len(T)), (k + 1) % 3]
            ok = np.linalg.norm(V[ea] - V[eb], axis=1) > min_len
            bad.append(np.sort(np.stack([ea[ok], eb[ok]], 1), axis=1))
        bad = np.unique(np.concatenate(bad), axis=0) if any(len(b) for b in bad) else np.zeros((0, 2), int)
        if not len(bad):
            break
        V, F, M = split(V, F, M, bad, project)
    if len(F) > start:
        log(f"refined for a zone: {start} -> {len(F)} triangles")
    return V, F, M

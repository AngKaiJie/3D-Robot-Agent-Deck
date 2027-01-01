"""Painted lines narrower than the mesh's triangles: exact cuts along a field, then colour by triangle centres.

patterns.paint() reads a zone only at the vertices, so a line thinner than the triangles comes out broken or blobby.
These painters cut the mesh exactly along both edges of the line first (the field must be close to linear along each
edge it crosses: a plane, a distance to a smooth curve), then colour the triangles whose centres lie on the line.
Each line costs about two triangles per triangle it crosses, per edge, whatever its width.

Written for the sprawler (2026-12-31, where these first lived inside plans/sprawler.py) and moved here, unchanged in
behaviour, with the limbless generator; voronoi_lines() gained `pairs`, so a ring of outer seeds can close the outline
of a group of plates without drawing walls between the outer seeds themselves.

A painter is a callable (V, F, M, project) -> (V, F, M), so a generator's zone list can hold one beside plain zones.
"""
import numpy as np

from .util import log


def split_at(V, F, M, edges, points):
    """Split the given edges ((a, b) vertex pairs, a < b) at the given points, keeping the mesh conforming (as
    refine.split does at midpoints). M: material per triangle, carried to the pieces."""
    n = len(V)
    key = edges[:, 0] * (n + 1) + edges[:, 1]
    order = np.argsort(key)
    key, points = key[order], points[order]
    V2 = np.concatenate([V, points])

    def mid(a, b):
        k = np.minimum(a, b) * (n + 1) + np.maximum(a, b)
        i = np.minimum(np.searchsorted(key, k), len(key) - 1)
        return np.where(key[i] == k, n + i, -1)

    a, b, c = F[:, 0], F[:, 1], F[:, 2]
    mab, mbc, mca = mid(a, b), mid(b, c), mid(c, a)
    flags = (mab >= 0).astype(int) + (mbc >= 0) + (mca >= 0)
    out_F, out_M = [F[flags == 0]], [M[flags == 0]]
    for sel, (x, y, z, mm) in (((flags == 1) & (mab >= 0), (a, b, c, mab)),
                              ((flags == 1) & (mbc >= 0), (b, c, a, mbc)),
                              ((flags == 1) & (mca >= 0), (c, a, b, mca))):
        x, y, z, mm = x[sel], y[sel], z[sel], mm[sel]
        out_F += [np.stack([x, mm, z], 1), np.stack([mm, y, z], 1)]
        out_M += [M[sel]] * 2
    for sel, (x, y, z, m1, m2) in (((flags == 2) & (mca < 0), (a, b, c, mab, mbc)),
                                  ((flags == 2) & (mab < 0), (b, c, a, mbc, mca)),
                                  ((flags == 2) & (mbc < 0), (c, a, b, mca, mab))):
        x, y, z, m1, m2 = x[sel], y[sel], z[sel], m1[sel], m2[sel]
        # cut along m1-m2 (the line), then split the quad on its shorter diagonal
        d1 = np.linalg.norm(V2[x] - V2[m2], axis=1) <= np.linalg.norm(V2[m1] - V2[z], axis=1)
        out_F += [np.stack([m1, y, m2], 1),
                  np.where(d1[:, None], np.stack([x, m1, m2], 1), np.stack([x, m1, z], 1)),
                  np.where(d1[:, None], np.stack([x, m2, z], 1), np.stack([m1, m2, z], 1))]
        out_M += [M[sel]] * 3
    sel = flags == 3
    x, y, z, m1, m2, m3 = a[sel], b[sel], c[sel], mab[sel], mbc[sel], mca[sel]
    out_F += [np.stack([x, m1, m3], 1), np.stack([m1, y, m2], 1), np.stack([m3, m2, z], 1),
              np.stack([m1, m2, m3], 1)]
    out_M += [M[sel]] * 4
    return V2, np.concatenate(out_F), np.concatenate(out_M)


def edges_of(F):
    return np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1), axis=0)


def cut(V, F, M, f, project, keep=None):
    """Cut the mesh exactly along the zero line of a field linear along each edge (f: values at V), where the
    crossing point passes keep(points) (all of them if None). The materials are kept: colour afterwards."""
    E = edges_of(F)
    fa, fb = f[E[:, 0]], f[E[:, 1]]
    sel = (np.sign(fa) != np.sign(fb)) & (np.abs(fa - fb) > 1e-12)
    E, fa, fb = E[sel], fa[sel], fb[sel]
    t = np.clip(fa / (fa - fb), 0.02, 0.98)[:, None]
    pts = V[E[:, 0]] + (V[E[:, 1]] - V[E[:, 0]]) * t
    if keep is not None and len(E):
        ok = keep(pts)
        E, pts = E[ok], pts[ok]
    if not len(E):
        return V, F, M
    return split_at(V, F, M, E, project(pts))


def voronoi(q, seeds):
    """Index of the nearest seed of each point and the distance to the wall between its two nearest seeds."""
    d = np.linalg.norm(q[:, None, :] - seeds[None, :, :], axis=2)
    o = np.argsort(d, axis=1)
    i, j = o[:, 0], o[:, 1]
    si, sj = seeds[i], seeds[j]
    gap = np.linalg.norm(si - sj, axis=1)
    wall = (np.sum((q - si) ** 2, 1) - np.sum((q - sj) ** 2, 1)) / (2 * np.maximum(gap, 1e-12))
    return i, np.abs(wall)


def gabriel(seeds):
    """Neighbouring cells: seed pairs whose midpoint is nearer to them than to any other seed."""
    pairs = []
    for i in range(len(seeds)):
        for j in range(i + 1, len(seeds)):
            mid = (seeds[i] + seeds[j]) / 2
            d = np.linalg.norm(seeds - mid, axis=1)
            if d.min() >= d[i] - 1e-9:
                pairs.append((i, j))
    return pairs


def voronoi_lines(coords, seeds, region, width, mat, pairs=None):
    """A zone painter: lines `width` wide along the walls between the Voronoi cells of `seeds` (points in the space
    coords(points) maps the surface into, linearly), where region(points) holds. Each wall's two edges are cut
    exactly (a wall between two seeds is a plane, so the cut is linear along every edge), then the triangles whose
    centres lie within the line are painted. pairs: which walls to draw, as a function (i, j) -> bool (default
    all), e.g. only walls that touch an inner seed."""
    seeds = np.asarray(seeds, float)

    def paint_lines(V, F, M, project):
        start = len(F)
        walls = [(i, j) for i, j in gabriel(seeds) if pairs is None or pairs(i, j)]

        def on_wall(i, j):
            """Points on the stretch of the i-j wall's band that is really there, in the region: in cell i or j, or
            just past a corner where a third cell meets them (so the band's edges are cut right into the corner,
            and no uncut triangle there gets painted whole)."""
            def ok(pts):
                q = coords(pts)
                dist = np.linalg.norm(q[:, None, :] - seeds[None, :, :], axis=2)
                o = np.argsort(dist, axis=1)
                two = np.isin(o[:, 0], [i, j]) & np.isin(o[:, 1], [i, j])
                three = (o[:, :3] == i).any(1) & (o[:, :3] == j).any(1)
                corner = three & (np.maximum(dist[:, i], dist[:, j]) - dist[np.arange(len(q)), o[:, 0]] < 1.5 * width)
                return (two | corner) & region(pts)
            return ok

        for i, j in walls:
            si, sj = seeds[i], seeds[j]
            gap = np.linalg.norm(si - sj)
            for side in (1, -1):
                q = coords(V)
                g = (np.sum((q - sj) ** 2, 1) - np.sum((q - si) ** 2, 1)) / (2 * gap)    # + on i's side
                V, F, M = cut(V, F, M, g - side * width / 2, project, keep=on_wall(i, j))
        cen = V[F].mean(1)
        q = coords(cen)
        d = np.linalg.norm(q[:, None, :] - seeds[None, :, :], axis=2)
        o = np.argsort(d, axis=1)
        i, j = o[:, 0], o[:, 1]
        drawn = np.zeros((len(seeds), len(seeds)), bool)
        for a, b in walls:
            drawn[a, b] = drawn[b, a] = True
        _, wall = voronoi(q, seeds)
        # a triangle is painted only if its corners are all inside the line and the region too: one the cuts did not
        # reach (at the region's edge) is left unpainted instead of painted whole, as a blot
        _, wv = voronoi(coords(V), seeds)
        inside = (wv < width / 2 * 1.15) & region(V)
        M = M.copy()
        M[(wall < width / 2) & drawn[i, j] & region(cen) & inside[F].all(1)] = mat
        log(f"lines along {len(walls)} cell walls: {start} -> {len(F)} triangles")
        return V, F, M
    return paint_lines


def band(field, region, width, mat):
    """A zone painter: a line `width` wide along the zero line of a smooth field (a distance), where region(points)
    holds, both edges cut exactly, then the triangles whose centres lie within it painted."""
    def paint_band(V, F, M, project):
        start = len(F)
        for side in (1, -1):
            V, F, M = cut(V, F, M, field(V) - side * width / 2, project, keep=region)
        cen = V[F].mean(1)
        inside = (np.abs(field(V)) < width / 2 * 1.15) & region(V)     # corners too: no blots at the region's edge
        M = M.copy()
        M[(np.abs(field(cen)) < width / 2) & region(cen) & inside[F].all(1)] = mat
        log(f"band: {start} -> {len(F)} triangles")
        return V, F, M
    return paint_band

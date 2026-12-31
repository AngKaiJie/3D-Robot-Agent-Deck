"""Swimmer parts: a body lofted through cross-sections, and fins as thick plates with rounded rims.

Fish and marine mammals are easier to read off a model sheet as a profile than as a pile of ellipsoids: the side view
gives the back and belly line, the top view the width. loft() takes those numbers as stations along the body and
makes one smooth Part from them (monotone cubic between stations, so nothing overshoots). fin() makes a fin from its
outline in its own plane: a plate that is thickest in the middle and has a round rim, like a moulded vinyl fin. Both
return ordinary shapes.Part objects, so they join the kit's smooth unions, meshing, projection and skinning.
All coordinates are animal space (x left, y up, z forward), metres.
"""
import numpy as np

from .shapes import Part


def pchip(xk, yk, x):
    """Monotone cubic interpolation (Fritsch-Carlson) of samples (xk, yk) at x: no overshoot between samples."""
    xk, yk, x = np.asarray(xk, float), np.asarray(yk, float), np.asarray(x, float)
    h = np.diff(xk)
    d = np.diff(yk) / h
    m = np.zeros_like(yk)
    for i in range(1, len(xk) - 1):
        if d[i - 1] * d[i] > 0:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    m[0], m[-1] = d[0], d[-1]
    i = np.clip(np.searchsorted(xk, x) - 1, 0, len(h) - 1)
    t = (x - xk[i]) / h[i]
    t2, t3 = t * t, t * t * t
    return ((2 * t3 - 3 * t2 + 1) * yk[i] + (t3 - 2 * t2 + t) * h[i] * m[i] + (-2 * t3 + 3 * t2) * yk[i + 1] +
            (t3 - t2) * h[i] * m[i + 1])


def loft(name, stations, egg=0.0, samples=400, **kw):
    """A body along the z axis through elliptical cross-sections. stations: (z, top, bottom, half width) in any
    order; each section is an ellipse from `bottom` to `top` and +-half width across. egg > 0 widens the lower half
    of every section and narrows the upper half (a fish seen from the front is often egg-shaped). The ends are cut
    flat at the first and last station, so start and end on small sections."""
    S = np.array(sorted(stations, key=lambda s: s[0]), float)
    z = np.linspace(S[0, 0], S[-1, 0], samples)
    top, bot, hw = (pchip(S[:, 0], S[:, i], z) for i in (1, 2, 3))
    yc = (top + bot) / 2
    a = np.maximum((top - bot) / 2, 1e-7)
    w = np.maximum(hw, 1e-7)
    z0, z1 = z[0], z[-1]

    def section(p, pz):
        A, W, C = np.interp(pz, z, a), np.interp(pz, z, w), np.interp(pz, z, yc)
        qy = (p[:, 1] - C) / A
        W = W * (1 - egg * np.clip(qy, -1, 1))
        qx = p[:, 0] / W
        k0 = np.sqrt(qx * qx + qy * qy)
        k1 = np.sqrt((qx / W) ** 2 + (qy / A) ** 2)
        return np.where(k1 > 1e-12, k0 * (k0 - 1) / np.maximum(k1, 1e-12), -np.minimum(A, W))

    def fn(p):
        pz = np.clip(p[:, 2], z0, z1)
        f = section(p, pz)
        # the ellipse distance is measured in the section's plane: divide by the slope along z so it stays a
        # distance where the body narrows quickly (the snout, the tail)
        e = (z1 - z0) * 1e-3
        za, zb = np.maximum(pz - e, z0), np.minimum(pz + e, z1)
        fz = (section(p, zb) - section(p, za)) / (zb - za)
        f = f / np.sqrt(1 + fz * fz)
        return np.maximum(f, np.maximum(z0 - p[:, 2], p[:, 2] - z1))

    r = w.max() * (1 + abs(egg))
    return Part(name, fn, ((-r, bot.min(), z0), (r, top.max(), z1)), **kw)


def closed_spline(points, n=64):
    """n points around a closed uniform Catmull-Rom curve through `points` (K, 2)."""
    P = np.asarray(points, float)
    K = len(P)
    t = np.arange(n) * K / n
    i = t.astype(int)
    u = (t - i)[:, None]
    p0, p1, p2, p3 = P[(i - 1) % K], P[i % K], P[(i + 1) % K], P[(i + 2) % K]
    return 0.5 * (2 * p1 + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u ** 2 +
                  (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3)


def polygon_sdf(q, poly):
    """Signed distance from 2D points q (N, 2) to the closed polygon poly (M, 2), negative inside."""
    d = np.full(len(q), np.inf)
    sign = np.ones(len(q))
    M = len(poly)
    for i in range(M):
        a, b = poly[i], poly[i - 1]
        e = b - a
        w = q - a
        t = np.clip((w @ e) / (e @ e), 0, 1)
        r = w - t[:, None] * e
        d = np.minimum(d, np.einsum("ij,ij->i", r, r))
        c1 = q[:, 1] >= a[1]
        c2 = q[:, 1] < b[1]
        c3 = e[0] * w[:, 1] > e[1] * w[:, 0]
        flip = (c1 & c2 & c3) | (~c1 & ~c2 & ~c3)
        sign[flip] *= -1
    return sign * np.sqrt(d)


class Fin:
    """A fin plate. part: the shapes.Part; plane(p) -> (in-plane outline distance, out-of-plane distance, u)."""

    def __init__(self, name, part, origin, u, v, poly):
        self.name, self.part = name, part
        self.origin, self.u, self.v, self.poly = origin, u, v, poly
        self.n = np.cross(u, v)

    def plane(self, p):
        r = p - self.origin
        q = np.stack([r @ self.u, r @ self.v], 1)
        return polygon_sdf(q, self.poly), np.abs(r @ self.n), q[:, 0]


def fin(name, origin, u, v, outline, core, edge, depth, smooth=64, **kw):
    """A fin whose outline (points (u, v) in its plane, through `origin` along unit axes u and v) is smoothed into a
    closed curve. It is `edge` thick each side at the rim, which is fully round, thickening to `core` each side
    `depth` in from the rim. Put the root of the outline inside the body so the smooth union hides it. Returns a Fin;
    its .part goes in the parts list."""
    o = np.asarray(origin, float)
    u = np.asarray(u, float) / np.linalg.norm(u)
    v = np.asarray(v, float)
    v = v - u * (v @ u)
    v /= np.linalg.norm(v)
    poly = closed_spline(outline, smooth) if smooth else np.asarray(outline, float)
    n = np.cross(u, v)

    def fn(p):
        r = p - o
        q = np.stack([r @ u, r @ v], 1)
        dd = polygon_sdf(q, poly)
        t = np.abs(r @ n)
        x = np.clip(-dd / depth, 0, 1)
        h = edge + (core - edge) * x * x * (3 - 2 * x)
        wx, wy = dd + edge, t - (h - edge)
        out = np.sqrt(np.maximum(wx, 0) ** 2 + np.maximum(wy, 0) ** 2) + np.minimum(np.maximum(wx, wy), 0)
        return out - edge

    corners = o + poly[:, :1] * u + poly[:, 1:] * v
    lo, hi = corners.min(0) - core, corners.max(0) + core
    return Fin(name, Part(name, fn, (lo, hi), **kw), o, u, v, poly)

"""Painted colour zones with crisp edges.

A zone is a scalar field over animal space that is negative inside the zone (a white chest, black socks, a tail tip,
stripes, spots). paint() cuts the mesh exactly along the field's zero line, so the edge between two colours is a clean
line on the surface rather than a staircase of triangles, then gives the triangles inside the zone that zone's
material. Zones are painted in order; later ones paint over earlier ones.

Helpers build common fields: zigzag edges, spots, stripes. Zones too fine for the mesh can be baked to a small WebP
instead (not needed so far).
"""
import numpy as np


def paint(V, F, M, values, material, project=None):
    """Cut triangles along values == 0 and paint the negative side with `material`.
    V (n, 3), F (m, 3), M (m,) material per triangle; values (n,) field at V. project: optional function moving new
    vertices back onto the surface. Returns new V, F, M."""
    f = np.asarray(values, float).copy()
    eps = 1e-7
    f[np.abs(f) < eps] = eps
    neg = f < 0
    s = neg[F]
    cnt = s.sum(1)
    inside = cnt == 3
    mixed = (cnt == 1) | (cnt == 2)
    M = M.copy()
    M[inside] = material
    if not mixed.any():
        return V, F, M
    T = F[mixed]
    Ms = M[mixed]
    sm = s[mixed]
    lone_is_neg = sm.sum(1) == 1
    lone = np.where(lone_is_neg, np.argmax(sm, 1), np.argmin(sm, 1))
    a = T[np.arange(len(T)), lone]
    b = T[np.arange(len(T)), (lone + 1) % 3]
    c = T[np.arange(len(T)), (lone + 2) % 3]
    # crossing points on edges a-b and a-c, shared between neighbouring triangles
    n = len(V)
    e = np.concatenate([np.stack([a, b], 1), np.stack([a, c], 1)])
    key = np.minimum(e[:, 0], e[:, 1]) * (n + 1) + np.maximum(e[:, 0], e[:, 1])
    uk, inv = np.unique(key, return_inverse=True)
    i0, i1 = uk // (n + 1), uk % (n + 1)
    t = f[i0] / (f[i0] - f[i1])
    P = V[i0] + (V[i1] - V[i0]) * t[:, None]
    if project is not None:
        P = project(P)
    new = n + np.arange(len(uk))
    ab, ac = new[inv[:len(T)]], new[inv[len(T):]]
    V2 = np.concatenate([V, P])
    lone_mat = np.where(lone_is_neg, material, Ms)
    rest_mat = np.where(lone_is_neg, Ms, material)
    T1 = np.stack([a, ab, ac], 1)
    T2 = np.stack([ab, b, c], 1)
    T3 = np.stack([ab, c, ac], 1)
    keep = ~mixed
    F2 = np.concatenate([F[keep], T1, T2, T3])
    M2 = np.concatenate([M[keep], lone_mat, rest_mat, rest_mat])
    return V2, F2, M2


# ---------------------------------------------------------------- field helpers (all return arrays over points p)

def zigzag(u, teeth, depth):
    """Triangle wave of `teeth` points per unit of u, amplitude depth: use it to give an edge torn points."""
    x = (u * teeth) % 1.0
    return depth * (np.abs(x - 0.5) * 2 - 0.5)


def union(*fields):
    return np.minimum.reduce(fields)


def intersect(*fields):
    return np.maximum.reduce(fields)


def soft_intersect(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.maximum(a, b) + h * h * k * 0.25

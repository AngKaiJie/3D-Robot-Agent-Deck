"""The optional toon outline: a slightly larger copy of the body with its faces flipped, as its own skinned node.

Engines cull back faces, so the flipped shell's near side disappears and only its far side shows, as a dark rim
just outside the silhouette. Hide or delete the node to turn it off. It rides on the same bones with the same
weights as the body under it, so it follows every clip.
"""
from .shapes import decimate


def shell(V, F, normal_fn, thickness, target_tris=None):
    """Offset copy of a closed mesh along its normals, faces flipped, optionally decimated first.
    normal_fn(points) -> unit normals. Returns (shell V, shell F, the surface points to skin it at)."""
    if target_tris and len(F) > target_tris:
        V, F = decimate(V, F, target_tris)
    N = normal_fn(V)
    return V + N * thickness, F[:, ::-1].copy(), V

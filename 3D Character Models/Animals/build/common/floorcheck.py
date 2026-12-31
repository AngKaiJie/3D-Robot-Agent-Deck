"""Floor checks on the exported file: nothing goes through the floor in any frame of any clip, and planted feet stay on
it. Every frame of every clip is skinned from the .glb itself (pieces.skinned_positions), as an engine would draw it.

Added with the bird generator (2026-12-31), as its own module while glbcheck.py stays frozen; meant to join the Step 5
checks for every generator after wave 1 merges. Generators call it from their extra_checks(path, model, report).
"""
import numpy as np

from .glbcheck import FPS, GLB
from .pieces import skinned_positions

BELOW = -0.003        # no vertex lower than this (m)
PLANTED = 0.003       # a planted foot's lowest point stays this close to the floor (m)


def run(path, report, planted):
    """planted: {clip: {foot: (bones, frames)}} for the clips where feet stand on the floor: each foot's bones (the
    vertices whose strongest weight is on them make the foot) and the frames it is planted in (None: every frame).
    Adds one row per clip, and one per planted foot, to report (a glbcheck.Report); returns the rows added."""
    g = GLB(path)
    names = [g.nodes[k]["name"] for k in g.json["skins"][0]["joints"]]
    meshes = [m for m in g.skinned_meshes() if m[3] is not None]
    J = np.concatenate([m[3] for m in meshes])
    W = np.concatenate([m[4] for m in meshes])
    dom = np.array(names)[J[np.arange(len(J)), W.argmax(1)]]
    start = len(report.rows)
    for name, clip in g.clips().items():
        n = int(round(clip["duration"] * FPS))
        low = (np.inf, 0, None)
        feet = {foot: [] for foot in planted.get(name, {})}
        for f in range(n + 1):
            P = skinned_positions(g, g.pose_at(clip, f / FPS))
            i = int(P[:, 1].argmin())
            if P[i, 1] < low[0]:
                low = (float(P[i, 1]), f, P[i])
            for foot, (bones, frames) in planted.get(name, {}).items():
                if frames is None or f in frames:
                    feet[foot].append(float(P[np.isin(dom, bones), 1].min()))
        y, f, p = low
        report.check(f"{name} stays above the floor", y >= BELOW,
                     f"lowest point {y * 1000:+.1f} mm at {f / FPS:.2f} s (x {p[0]:+.3f}, z {p[2]:+.3f}) over {n + 1} frames")
        for foot, ys in feet.items():
            if not ys:
                continue
            ys = np.array(ys)
            report.check(f"{name} {foot} planted on the floor", ys.min() >= -PLANTED and ys.max() <= PLANTED,
                         f"lowest point {ys.min() * 1000:+.1f} to {ys.max() * 1000:+.1f} mm over {len(ys)} planted frames")
    return report.rows[start:]

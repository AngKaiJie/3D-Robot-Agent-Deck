"""Checks on the skinned mesh itself, frame by frame: what a viewer actually draws.

glbcheck tests the bones and the rest pose. These skin the .glb's own vertices with its joints, inverse bind matrices
and weights at every frame of every clip, as three.js does, and measure the result: nothing sinks through the floor,
and a planted foot sits on the floor rather than above or below it. Pure numpy over common.glbcheck.GLB, so it runs
inside Blender or on its own. Added with the arthropod generator (2026-12-31).
"""
import numpy as np

from .glbcheck import FPS


class Skin:
    """The skinned meshes of a .glb, ready to pose: positions, joints, weights, and each vertex's main bone."""

    def __init__(self, g):
        self.g = g
        skin = g.json["skins"][0]
        self.joints = skin["joints"]
        ibm = g.accessor(skin["inverseBindMatrices"]).reshape(-1, 4, 4)
        self.ibm = ibm.transpose(0, 2, 1)                    # glTF matrices are column-major
        names = [g.nodes[k].get("name", str(k)) for k in self.joints]
        self.meshes = []
        for _, name, P, J, W, _, _ in g.skinned_meshes():
            if J is None:
                continue
            main = np.array(names)[J[np.arange(len(J)), W.argmax(1)]]
            self.meshes.append((name, np.c_[P, np.ones(len(P))], J, W, main))

    def positions(self, trs=None):
        """World positions of every skinned vertex (all meshes stacked) for node TRS overrides (None: rest), and
        the main bone of each."""
        world = self.g.world(trs)
        M = np.stack([world[n] @ self.ibm[k] for k, n in enumerate(self.joints)])
        out, bones = [], []
        for _, Ph, J, W, main in self.meshes:
            acc = np.zeros((len(Ph), 3))
            for c in range(J.shape[1]):
                acc += W[:, c:c + 1] * np.einsum("nij,nj->ni", M[J[:, c]], Ph)[:, :3]
            out.append(acc)
            bones.append(main)
        return np.concatenate(out), np.concatenate(bones)

    def frames(self, clip):
        """[(frame, positions)] for every frame of a clip (glbcheck clip dict)."""
        n = int(round(clip["duration"] * FPS))
        return [(f, self.positions(self.g.pose_at(clip, f / FPS))[0]) for f in range(n + 1)]


def floor(report, g, clips, limit, feet=(), skin=None):
    """Adds checks to a glbcheck Report. Every clip: no vertex below y = -limit in any frame. feet: [(bone, clip)]:
    in that clip, while the bone's head is at its lowest (planted), the lowest vertex riding on the bone stays within
    `limit` of the floor. Returns the Skin, so callers can reuse it."""
    skin = skin or Skin(g)
    _, main = skin.positions()
    all_clips = g.clips()
    size = None
    for name in clips:
        c = all_clips.get(name)
        if not c:
            continue
        frames = skin.frames(c)
        lows = [(P[:, 1].min(), f, main[P[:, 1].argmin()]) for f, P in frames]
        low, f, bone = min(lows)
        report.check(f"{name} stays above the floor", low >= -limit,
                     f"lowest point {low * 1000:.2f} mm (frame {f}, {bone}); limit -{limit * 1000:.2f} mm")
        mine = [(b, clip) for b, clip in feet if clip == name]
        if not mine:
            continue
        if size is None:
            P0 = skin.positions()[0]
            size = float((P0.max(0) - P0.min(0)).max())
        for bone, _ in mine:
            k = g.node_index(bone)
            heads = np.array([g.world(g.pose_at(c, fr / FPS))[k][1, 3] for fr, _ in frames])
            planted = heads < heads.min() + 0.002 * size
            sel = main == bone
            gaps = [P[sel, 1].min() for (fr, P), p in zip(frames, planted) if p]
            worst = max(abs(x) for x in gaps)
            report.check(f"{name} {bone} sits on the floor while planted", worst <= limit,
                         f"{len(gaps)} planted frames, lowest point within {worst * 1000:.3f} mm of the floor; "
                         f"limit {limit * 1000:.2f} mm")
    return skin

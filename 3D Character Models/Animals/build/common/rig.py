"""Armatures from bone lists, and skin weights.

Bones are given in animal space (see util.py). Smooth skins take a dense (vertices x bones) weight array that the
generator builds from its shape parts; rig.limit() keeps the 4 strongest influences, the glTF limit every engine
supports. Flexi segments use bind_rigid(): every vertex of a segment fully on one bone.
"""
import bpy
import numpy as np
from mathutils import Vector

from .util import bl

MAX_INFLUENCES = 4


def make_armature(name, bones, collection):
    """bones: list of dicts with name, head, tail (animal space), parent (name or None), up (animal-space vector the
    bone's Z axis turns toward; default up, or forward for bones that point up or down) and connect (bool)."""
    arm = bpy.data.armatures.new(name)
    arm.display_type = "STICK"
    obj = bpy.data.objects.new(name, arm)
    collection.objects.link(obj)
    bpy.context.view_layer.update()
    for o in bpy.context.scene.objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    for b in bones:
        eb = arm.edit_bones.new(b["name"])
        eb.head = bl(b["head"])
        eb.tail = bl(b["tail"])
        axis = (Vector(eb.tail) - Vector(eb.head)).normalized()
        up = b.get("up")
        if up is None:
            up = (0, 0, 1) if abs(axis.z) < 0.7 else (0, -1, 0)   # Blender up, or Blender forward (-Y)
        else:
            up = bl(up)
        eb.align_roll(Vector(up))
    for b in bones:
        if b.get("parent"):
            eb = arm.edit_bones[b["name"]]
            eb.parent = arm.edit_bones[b["parent"]]
            eb.use_connect = bool(b.get("connect")) and (Vector(eb.head) - Vector(eb.parent.tail)).length < 1e-6
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return obj


class Chain:
    """Skin along a bone chain: a point rides on the bone it is beside, blending into the next one over `blend`
    metres either side of each joint. joints: the K + 1 joint positions (animal space) of K bones."""

    def __init__(self, joints, bones, blend):
        self.joints = np.asarray(joints, float)
        self.bones, self.blend = list(bones), blend
        seg = np.diff(self.joints, axis=0)
        self.seg_len = np.linalg.norm(seg, axis=1)
        self.cum = np.concatenate([[0.0], np.cumsum(self.seg_len)])

    def arc(self, p):
        """Arc-length position of each point's nearest spot on the chain."""
        best = np.full(len(p), np.inf)
        s = np.zeros(len(p))
        for i in range(len(self.bones)):
            a, b = self.joints[i], self.joints[i + 1]
            ab = b - a
            t = np.clip(((p - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
            d = np.linalg.norm(p - (a + t[:, None] * ab), axis=1)
            better = d < best
            best[better] = d[better]
            s[better] = self.cum[i] + t[better] * self.seg_len[i]
        return s

    def weights(self, p, index):
        s = self.arc(p)
        W = np.zeros((len(p), len(index)))
        K = len(self.bones)
        b = max(self.blend, 1e-6)
        for i, name in enumerate(self.bones):
            lo = (s - self.cum[i]) if i > 0 else np.full(len(p), np.inf)
            hi = (self.cum[i + 1] - s) if i < K - 1 else np.full(len(p), np.inf)
            w = np.clip((np.minimum(lo, hi) + b) / (2 * b), 0, 1)
            W[:, index[name]] += w
        return W


def skin(parts, P, bone_names, sigma):
    """Smooth weights from shape parts: each part's influence falls off with how much farther the point is from it
    than from the nearest part (sigma metres), times that part's own binding."""
    index = {n: i for i, n in enumerate(bone_names)}
    bound = [p for p in parts if p.bind is not None]
    D = np.stack([p.fn(P) for p in bound], 1)
    U = np.exp(-np.maximum(D - D.min(1, keepdims=True), 0.0) / sigma)
    W = np.zeros((len(P), len(bone_names)))
    for i, part in enumerate(bound):
        if isinstance(part.bind, Chain):
            Bw = part.bind.weights(P, index)
        else:
            Bw = np.zeros((len(P), len(bone_names)))
            for name, w in part.bind.items():
                Bw[:, index[name]] += w
        W += U[:, i:i + 1] * Bw
    return W


def limit(W, k=MAX_INFLUENCES, floor=0.02):
    """Keep the k strongest weights per vertex, drop tiny ones, renormalise."""
    W = np.array(W, dtype=np.float64)
    if W.shape[1] > k:
        drop = np.argsort(-W, axis=1)[:, k:]
        np.put_along_axis(W, drop, 0.0, axis=1)
    s = W.sum(1, keepdims=True)
    W = W / np.maximum(s, 1e-12)
    W[W < floor] = 0.0
    s = W.sum(1, keepdims=True)
    bad = s[:, 0] <= 0
    if bad.any():
        raise ValueError(f"{int(bad.sum())} vertices have no bone weight")
    return W / s


def bind(mesh_obj, arm_obj, W, bone_names):
    """Skin mesh_obj to arm_obj with the dense weight array W (len(vertices) x len(bone_names))."""
    W = limit(W)
    for j, name in enumerate(bone_names):
        col = W[:, j]
        idx = np.nonzero(col > 0)[0]
        if len(idx) == 0:
            continue
        vg = mesh_obj.vertex_groups.get(name) or mesh_obj.vertex_groups.new(name=name)
        # group equal weights so vg.add is called once per distinct value (most are exactly 1.0)
        vals = np.round(col[idx], 4)
        for v in np.unique(vals):
            vg.add(idx[vals == v].tolist(), float(v), "REPLACE")
    mod = mesh_obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    mesh_obj.parent = arm_obj
    return W


def bind_rigid(mesh_obj, arm_obj, vertex_bones, bone_names):
    """Each vertex fully on one bone: vertex_bones is an int array of indices into bone_names."""
    W = np.zeros((len(vertex_bones), len(bone_names)))
    W[np.arange(len(vertex_bones)), vertex_bones] = 1.0
    return bind(mesh_obj, arm_obj, W, bone_names)

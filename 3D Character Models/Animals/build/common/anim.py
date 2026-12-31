"""Clips: forward kinematics over the rest pose, analytic leg IK, gaits from footfall order, waves along chains.

Clips are posed frame by frame in Python: the generator says where the body bones turn and where each foot is, the
leg IK works out the leg bones, and every frame is keyed. Feet are planted by construction: while a foot is on the
ground its target moves back at exactly the clip's ground speed, so nothing slides and no constraints need baking.
Each clip becomes one action (and one NLA track), which the exporter writes as one glTF animation.
"""
import math

import bpy
from mathutils import Matrix, Quaternion, Vector

from .util import FPS, bl, ease

I4 = Matrix.Identity(4)


class Skeleton:
    """The armature's rest pose, and FK over it. All matrices are armature space (Blender axes)."""

    def __init__(self, arm_obj):
        self.obj = arm_obj
        bones = arm_obj.data.bones
        self.parent = {b.name: (b.parent.name if b.parent else None) for b in bones}
        self.rest = {b.name: b.matrix_local.copy() for b in bones}
        self.length = {b.name: b.length for b in bones}
        self.rel = {}
        for b in bones:
            p = self.parent[b.name]
            self.rel[b.name] = self.rest[p].inverted() @ self.rest[b.name] if p else self.rest[b.name]
        order, seen = [], set()

        def visit(n):
            if n in seen:
                return
            if self.parent[n]:
                visit(self.parent[n])
            seen.add(n)
            order.append(n)

        for b in bones:
            visit(b.name)
        self.order = order

    # frames
    def frame(self, P, name):
        """The bone's frame with an identity basis, given its parent's posed matrix in P."""
        p = self.parent[name]
        return P[p] @ self.rel[name] if p else self.rel[name]

    def fk(self, basis, P=None, only=None):
        P = {} if P is None else P
        for n in self.order:
            if only is not None and n not in only:
                continue
            P[n] = self.frame(P, n) @ basis.get(n, I4)
        return P

    def head(self, P, n):
        return P[n].translation.copy()

    def tail(self, P, n):
        return P[n] @ Vector((0.0, self.length[n], 0.0))

    def rest_head(self, n):
        return self.rest[n].translation.copy()

    def rest_tail(self, n):
        return self.rest[n] @ Vector((0.0, self.length[n], 0.0))

    # rotations
    def rot(self, name, axis_animal, angle):
        """Basis rotating bone `name` by `angle` about an animal-space axis, as seen in its rest orientation."""
        if abs(angle) < 1e-9:
            return I4.copy()
        axis = self.rest[name].to_3x3().inverted() @ Vector(bl(axis_animal))
        return Quaternion(axis.normalized(), angle).to_matrix().to_4x4()

    def pyr(self, name, pitch=0.0, yaw=0.0, roll=0.0):
        """Pitch (nose down is +) about animal X, yaw (to the animal's left is +) about Y, roll about Z."""
        return self.rot(name, (0, 1, 0), yaw) @ self.rot(name, (1, 0, 0), pitch) @ self.rot(name, (0, 0, 1), roll)

    def aim(self, P, name, direction):
        """Basis that swings bone `name` (minimal twist) so it points along `direction` (Blender vector)."""
        F = self.frame(P, name)
        R = F.to_3x3()
        cur = (R @ Vector((0.0, 1.0, 0.0))).normalized()
        q = cur.rotation_difference(direction.normalized())
        B = (R.inverted() @ q.to_matrix() @ R).to_4x4()
        P[name] = F @ B
        return B


def two_bone(A, C, l1, l2, pole):
    """Knee position B for a two-bone chain A->B->C that bends toward `pole`. Returns (B, reached C)."""
    d_vec = C - A
    d = d_vec.length
    lo, hi = abs(l1 - l2) + 1e-5, (l1 + l2) * 0.9995
    reach_err = max(0.0, d - hi)
    d = min(max(d, lo), hi)
    c = d_vec.normalized()
    n = pole - c * pole.dot(c)
    if n.length < 1e-8:
        n = c.orthogonal()
    n.normalize()
    cos_a = (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d)
    sin_a = math.sqrt(max(0.0, 1 - cos_a * cos_a))
    B = A + (c * cos_a + n * sin_a) * l1
    return B, A + c * d, reach_err


def solve_leg(skel, P, basis, bones, paw, foot_dir, toe_dir, pole):
    """IK for a 4-bone leg (upper, lower, foot, toe). paw: where the foot bone ends and the toe bone starts;
    foot_dir: from the paw up to the ankle/wrist; toe_dir: along the toe; pole: which way the middle joint bends.
    All Blender vectors in armature space. Fills basis and P for the 4 bones; returns how far the paw missed."""
    up, lo, ft, toe = bones
    l1, l2, l3 = skel.length[up], skel.length[lo], skel.length[ft]
    A = skel.frame(P, up).translation
    u = foot_dir.normalized()
    C = paw + u * l3
    reach = (l1 + l2) * 0.999
    if (C - A).length > reach:
        # out of reach: lift the heel (turn the foot bone about the planted paw toward the hip) just enough,
        # so the paw itself never moves
        to_hip = (A - paw).normalized()
        axis = u.cross(to_hip)
        full = u.angle(to_hip) if axis.length > 1e-9 else 0.0
        if full > 0:
            axis.normalize()
            lo_a, hi_a = 0.0, full
            for _ in range(24):
                mid = (lo_a + hi_a) / 2
                if (paw + (Matrix.Rotation(mid, 3, axis) @ u) * l3 - A).length > reach:
                    lo_a = mid
                else:
                    hi_a = mid
            u = Matrix.Rotation(hi_a, 3, axis) @ u
            C = paw + u * l3
    B, C_reached, err = two_bone(A, C, l1, l2, pole)
    basis[up] = skel.aim(P, up, B - A)
    basis[lo] = skel.aim(P, lo, C_reached - skel.frame(P, lo).translation)
    basis[ft] = skel.aim(P, ft, paw - skel.frame(P, ft).translation)
    basis[toe] = skel.aim(P, toe, toe_dir)
    return err


class Gait:
    """Footfall timing. phases: leg -> offset (0..1) of its touch-down; duty: fraction of the cycle on the ground."""

    def __init__(self, period, speed, duty, phases, lift):
        self.period, self.speed, self.duty, self.phases, self.lift = period, speed, duty, phases, lift
        self.stride = speed * period

    def frames(self):
        return int(round(self.period * FPS))

    def foot(self, leg, t):
        """(dz, dy, contact, swing) of a foot relative to its rest spot at time t (s). dz is along +Z (forward)."""
        p = (t / self.period + self.phases[leg]) % 1.0
        half = self.stride * self.duty / 2
        if p < self.duty:
            s = p / self.duty
            return half - 2 * half * s, 0.0, True, 0.0
        s = (p - self.duty) / (1 - self.duty)
        dz = -half + 2 * half * ease(s)
        dy = self.lift * math.sin(math.pi * s) ** 0.8
        return dz, dy, False, s


def wave(t, period, amp, phase=0.0):
    return amp * math.sin(2 * math.pi * (t / period - phase))


def write_clip(arm_obj, name, frames, loop):
    """Key one clip. frames: list of {bone: basis Matrix}, one per frame from 0 to the end frame inclusive."""
    ad = arm_obj.animation_data or arm_obj.animation_data_create()
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    ad.action = act
    prev = {}
    names = [pb.name for pb in arm_obj.pose.bones]
    for f, basis in enumerate(frames):
        for n in names:
            pb = arm_obj.pose.bones[n]
            loc, rot, sca = basis.get(n, I4).decompose()
            q = prev.get(n)
            if q is not None and q.dot(rot) < 0:
                rot = -rot
            prev[n] = rot
            pb.location = loc
            pb.rotation_quaternion = rot
            pb.scale = sca
            pb.keyframe_insert("location", frame=f, group=n)
            pb.keyframe_insert("rotation_quaternion", frame=f, group=n)
            pb.keyframe_insert("scale", frame=f, group=n)
    act.use_frame_range = True
    act.frame_start = 0
    act.frame_end = len(frames) - 1
    act.use_cyclic = loop
    act["loop"] = bool(loop)
    for pb in arm_obj.pose.bones:
        pb.location = (0, 0, 0)
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.scale = (1, 1, 1)
    track = ad.nla_tracks.new()
    track.name = name
    strip = track.strips.new(name, 0, act)
    strip.name = name
    track.mute = True
    ad.action = None
    return act

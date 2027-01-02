"""Bird: perching birds, birds of prey, waterbirds and flightless birds. Pilot: the pigeon (rock dove).

The body, neck and head are one moulded surface. Everything that has to fold, fan or open without stretching is a
separate rigid piece riding on its own bone, like the parts of an articulated vinyl toy: on each wing a covert paddle
(the inner wing, on the forearm) and five primary sectors (the outer wing, on the hand, which close up like a fan
when the wing folds), all cut from one wing outline so the spread wing is one shape, three tail feather groups, the upper and lower bill, and the legs. The wing is drawn spread out at the plan's real wingspan, then folded into the
rest pose by turning its bones the way a real wing folds (upper arm back, forearm forward, hand back), so the Glide pose
shows the real span and the rest pose shows the folded wing of the model sheet. A species preset (SHAPES) holds the
shape numbers read off its model sheet, in metres for the preset's own length; the plan's real sizes scale it.

Bones: root, hips, chest, neck.1-N (3-8), head, beak.upper, beak.lower, tail.1, tail.2, tail.L/R, and per side
upperarm, forearm, hand, secondaries, primaries.1-5 (wing) and thigh, shin, foot, toe (leg), .L and .R.
Clips: Idle, Walk, Peck, Fly, Glide (Hop for hopping birds and Swim for waterbirds, later).
Options planned but not written yet: membrane-wings (bats, pterosaurs: a skin membrane between the arm bones and the
body instead of the paddles) and theropod (small arms instead of wings, a long tail chain instead of the fan).
"""
import math
import os
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

from common import anim, materials, patterns, pieces, render, rig, shapes, util
from common.pieces import MIRROR, mirrored, moved, rx, ry, rz
from common.refine import refine, split
from common.rig import Chain
from common.shapes import ellipsoid, round_cone
from common.util import FPS, bl, log

OUTLINE_DEFAULT = False          # decided at Gate 1 (2026-12-31): no toon outline on any model
CLIPS = {"Idle": 4.0, "Walk": 0.6, "Peck": 2.4, "Fly": 0.3, "Glide": 2.0}
CLOSED = {"Walk", "Hop", "Fly", "Glide"}    # loops that close on themselves instead of starting and ending at rest
GROUND = {"Walk", "Hop"}             # gaits with planted feet
LOOPS = {"Idle", "Walk", "Hop", "Fly", "Glide"}
# the model sheet's views, left to right: name, turntable angle (degrees; the animal faces the camera at 0); None is
# the top view with the wings spread (the Glide pose seen from above)
VIEWS = [("front", 0.0), ("side", -90.0), ("back", 180.0), ("three-quarter", -38.0), ("top", None)]
SIDES = (("L", 1.0), ("R", -1.0))
LEG = ("thigh", "shin", "foot", "toe")
C_BL = np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]])      # animal-space vector -> Blender
X, Y, Z = np.eye(3)

# ---------------------------------------------------------------- species shape presets
# Metres, read off the model sheet for a bird of total length `length` (bill tip to tail tip) and wingspan `span`;
# x is the bird's left side. Wing points are in the spread wing (laid flat at shoulder height, pointing +x).

SHAPES = {
    "pigeon": dict(
        length=0.33, span=0.65,
        palette=dict(body=0, dark=1, band=2, black=3, cere=4, legs=5),     # index into the plan's colours
        sigma=0.008, body_grid=0.0022, body_tris=3600,
        # one moulded surface: name, centre, semi-axes, pitch (+ raises the front), blend radius
        body=[("body", (0, 0.135, 0.0), (0.079, 0.088, 0.112), 0.25, 0.0),
              ("shoulders", (0, 0.17, 0.005), (0.073, 0.055, 0.085), 0.0, 0.03),
              ("breast", (0, 0.155, 0.055), (0.072, 0.068, 0.06), 0.0, 0.035),
              ("belly", (0, 0.08, 0.012), (0.068, 0.042, 0.07), 0.0, 0.03),
              ("neck", (0, 0.235, 0.03), (0.057, 0.07, 0.064), 0.0, 0.04),
              ("head", (0, 0.302, 0.03), (0.058, 0.064, 0.064), 0.0, 0.035)],
        rump=((0, 0.118, -0.06), (0, 0.10, -0.098), 0.05, 0.032),
        hips=((0, 0.125, -0.055), (0, 0.15, 0.01)),
        neck=[(0, 0.15, 0.01), (0, 0.19, 0.045), (0, 0.215, 0.046), (0, 0.24, 0.042), (0, 0.265, 0.034)],
        head=(0, 0.30, 0.085),
        beak=dict(upper=((0, 0.2975, 0.074), (0, 0.2855, 0.127), 0.0138, 0.003),
                  lower=((0, 0.2855, 0.077), (0, 0.2815, 0.118), 0.0102, 0.0024),
                  cere=((0, 0.3035, 0.093), (0.0125, 0.0072, 0.0125)), grid=0.0008, tris=(380, 160)),
        # highlight: direction (out to the eye's own side, up, forward) of the painted catch-light
        eye=dict(at=(0.046, 0.312, 0.06), r=0.02, sink=0.42, highlight=(0.6, 0.5, 0.6), cap=0.24),
        # dark hood: y above b0 + b1 z + b2 x^2; neck band: centre c0 + c1 z, half height h
        hood=(0.205, -0.3, 3.0), band=(0.24, -0.08, 0.017),
        tail=dict(base=((0, 0.112, -0.055), (0, 0.104, -0.075)),
                  centre=((0, 0.104, -0.07), (0, 0.064, -0.183), 0.025, 0.024),
                  side=((0.014, 0.099, -0.07), (0.024, 0.06, -0.172), 0.021, 0.02),
                  squash=(1.25, 0.32), band=-0.168, grid=0.0016, tris=(260, 400)),
        leg=dict(hip=(0.038, 0.115, 0.005), knee=(0.044, 0.09, 0.035), ankle=(0.045, 0.072, -0.01),
                 foot=(0.045, 0.012, -0.008), r=(0.012, 0.0115),
                 toes=[((0.047, 0.009, 0.046), 0.009), ((0.022, 0.009, 0.038), 0.0085),
                       ((0.07, 0.009, 0.037), 0.0085), ((0.045, 0.009, -0.045), 0.0085)],
                 grid=0.0014, tris=800),
        wing=dict(
            shoulder=(0.064, 0.19, 0.013), bones=(0.04, 0.055, 0.03),       # upper arm, forearm, hand
            # rest (folded) frame of each bone: its axis, and the normal the spread wing's top turns to
            fold=dict(upperarm=((0.35, -0.45, -0.82), (1, 0, 0)),
                      forearm=((0.05, 0.3, 1.0), (1, 0.28, 0)),
                      hand=((-0.04, -0.7, -1.0), (1, 0.28, 0))),
            # the spread wing seen from above, as one shape (x out from the body, z forward): the leading edge from
            # the root out to the rounded tip, then the trailing edge back. The root, hidden in the body when spread,
            # reaches further in on the trailing side: folded, that is the point at the back of the wing
            outline=[(0.05, 0.062), (0.09, 0.068), (0.13, 0.07), (0.165, 0.068), (0.215, 0.058), (0.26, 0.045),
                     (0.297, 0.028), (0.319, 0.01), (0.327, -0.008), (0.32, -0.026), (0.298, -0.04), (0.258, -0.053),
                     (0.21, -0.062), (0.165, -0.066), (0.12, -0.068), (0.07, -0.068), (0.035, -0.062),
                     (0.02, -0.048), (0.022, -0.025), (0.032, 0.025)],
            thickness=(0.0085, 0.004, 0.0035),        # half thickness at the leading edge, trailing edge and tip
            # the inner wing (on the forearm) ends in a rounded cut just past the wrist: how far past, the cut's
            # radius, and the height across the chord (z) where it reaches furthest out
            inner_cut=(0.016, 0.12, -0.01),
            # the primaries: a fan of rigid sectors about one pivot just behind the leading edge at the wrist, each
            # its own bone, so the fan closes flat when the wing folds. Boundary angles back from +x (radians); each
            # sector reaches `overlap` radians under the one before it, `drop` below the inner wing and `layer` below
            # the sector before it
            fan=dict(pivot_back=0.008, angles=(-0.15, 0.46, 0.75, 1.04, 1.33, 1.62), overlap=0.03, drop=0.004,
                     layer=0.0018),
            # scallops along the trailing edge: notches where the sectors meet the edge, and at these x along the
            # inner wing's trailing edge (radius)
            notches=(0.1, 0.135), notch_r=0.011,
            # black wing bars, painted in the rest pose: segments in the side view (z, y) and half width
            bars=[((0.042, 0.1035), (-0.067, 0.169)), ((0.004, 0.0965), (-0.082, 0.148))], bar_w=0.0052,
            grid=0.0016, tris=(520, 180)),
        silhouette="rock dove",
    ),
}


# ---------------------------------------------------------------- perching songbirds
# One preset shape, in the pigeon's preset metres (a bird 0.33 long), shared by the small perching birds: a round body,
# a big head with no visible neck, a short bill, thin legs, a short broad wing. Colour zones and wing marks are data:
#   zone: dict(c=palette name, side=polygon (z, y), front=polygon (|x|, y), top=polygon (|x|, z),
#              lines=(view, [polyline, ...], half width), grow=dilation, smooth=False for straight edges)
#         painted where every view given says inside; later zones paint over earlier ones
#   wing mark: a thin ribbon laid on the top of the spread wing: dict(c=..., w=half width, lines=[polyline (x, z from
#         the shoulder), ...], scallop=wavelength of a wavy back edge), or, for the flight feathers,
#         rays=([angle, ...], from, to) along the primary fan, or ticks=([angle, ...], [at, ...], half) across it (angles
#         back from +x as the fan's, distances as fractions of the way to the wing's edge)
#   tail: zones as on the body, tip=(c, z) colouring everything behind z, and bars=(c, [(z, half width, half length),
#         ...]) laid on top like the wing marks
#   back_marks=(c, half width, [((x, y), (x, y)), ...]): short strokes laid on the back, seen from behind

def songbird(shoulder, body, head, bill, eye, tail, palette, zones, marks=(), crest=None, **kw):
    sx, sy, sz = shoulder
    # the inner wing ends just inside the shoulder; folded, the first outer feather makes the wing's back tip
    outline = [(0.07, 0.048), (0.095, 0.060), (0.125, 0.064), (0.155, 0.062), (0.185, 0.056), (0.215, 0.043),
               (0.24, 0.027), (0.254, 0.008), (0.255, -0.012), (0.245, -0.033), (0.225, -0.048), (0.195, -0.059),
               (0.16, -0.065), (0.125, -0.066), (0.10, -0.061), (0.078, -0.047), (0.063, -0.027), (0.056, -0.004),
               (0.059, 0.022)]
    bx, by, bz = body
    hx, hy, hz = head
    lz = kw.pop("body_length", 1.0)         # < 1 for the long-tailed birds: a shorter body leaves the tail showing
    pitch = kw.pop("body_pitch", 0.55)      # how upright the body stands (radians, + raises the front)
    toes, fs = kw.pop("toes", "3+1"), kw.pop("foot", 1.0)      # toe layout (three forward, one back, or two and two) and foot size
    chord, back = kw.pop("chord", 1.0), kw.pop("wing_back", 0.042)  # a broader wing, and how far back its folded tip reaches
    slide = kw.pop("slide_in", False)       # long wings: let hidden feathers slide inward when no turn hides them
    d = dict(
        length=0.33, span=0.5, tip=0.256, palette=palette, zones=zones, marks=list(marks), crest=crest,
        ground="Hop", hop_speed=0.26, tuck=(0.034, 0.06, -0.045),
        peck=(1.25, 0.25),              # lean from the hips more and bend the neck less than the pigeon
        upstroke=(-0.35, 0.65, -0.12),   # elbow, wrist, fan: a short wing flexes less and closes its fan a little
        fly_pitch=0.36,                 # the upright body leans forward to fly, the wings staying level
        sigma=0.007, body_grid=0.0022, body_tris=2600,
        body=[("body", (0, by, bz), (0.080 * bx, 0.088 * bx, 0.100 * lz), pitch, 0.0),
              ("breast", (0, by + 0.006, bz + 0.036), (0.074 * bx, 0.072 * bx, 0.066), 0.0, 0.035),
              ("belly", (0, by - 0.038, bz + 0.002), (0.068 * bx, 0.052 * bx, 0.072), 0.0, 0.03),
              ("neck", (0, (by + hy) / 2 + 0.008, (bz + hz) / 2), (0.068 * hx, 0.060, 0.064), 0.0, 0.04),
              ("head", (0, hy, hz), (0.071 * hx, 0.067 * hx, 0.067 * hx), 0.0, 0.035)],
        rump=((0, by - 0.028, bz - 0.055 * lz), (0, by - 0.05, bz - 0.095 * lz * lz), 0.048 * lz, 0.025 * lz),
        hips=((0, by - 0.025, bz - 0.035), (0, by, bz + 0.008)),
        neck=[(0, by, bz + 0.008), (0, by + (hy - by) * 0.35, bz + (hz - bz) * 0.45),
              (0, by + (hy - by) * 0.57, bz + (hz - bz) * 0.65), (0, by + (hy - by) * 0.76, bz + (hz - bz) * 0.8),
              (0, by + (hy - by) * 0.92, hz - 0.002)],
        head=(0, hy + 0.002, hz + 0.046),
        beak=bill, eye=eye, tail=tail,
        leg=dict(hip=(0.036, 0.105, bz), knee=(0.04, 0.084, bz + 0.028), ankle=(0.04, 0.062, bz - 0.014),
                 foot=(0.041, 0.0125, bz - 0.002), r=(0.0092, 0.0088),
                 toes=[((0.043, 0.0092, bz + 0.044), 0.0082), ((0.018, 0.0092, bz + 0.035), 0.0078),
                       ((0.066, 0.0092, bz + 0.035), 0.0078), ((0.041, 0.0092, bz - 0.044), 0.0078)],
                 grid=0.0014, tris=620),
        wing=dict(
            shoulder=(sx, sy, sz), bones=(0.032, 0.045, 0.028),
            fold=dict(upperarm=((0.35, -0.45, -0.82), (1, 0, 0)),
                      forearm=((0.05, 0.3, 1.0), (1, 0.05, 0)),
                      hand=((0.0, 0.0, -1.0), (0.25, -1.0, 0.0))),
            # folded, the inner wing lies on the flank (conform) and the outer wing goes inside the body
            conform=dict(embed=0.0045, k=0.92, back=back),
            inner_chord=chord, slide_in=slide, tip_trim=kw.pop("tip_trim", 0.016),
            outline=[(x, sz + 0.93 * z) for x, z in outline],
            thickness=(0.009, 0.006, 0.0045), inner_cut=(0.014, 0.1, -0.01),
            fan=dict(pivot_back=0.008, angles=(-0.15, 0.46, 0.75, 1.04, 1.33, 1.62), overlap=0.03, drop=0.0018,
                     layer=0.0011),
            notches=(0.075, 0.11), notch_r=0.01, bars=[], grid=0.0017, tris=(700, 165)),
    )
    lg = d["leg"]
    if toes == "2+2":                       # parrots, woodpeckers: two toes forward, two back
        lg["toes"] = [((0.027, 0.0092, bz + 0.043), 0.0082), ((0.057, 0.0092, bz + 0.042), 0.0082),
                      ((0.024, 0.0092, bz - 0.041), 0.0078), ((0.062, 0.0092, bz - 0.036), 0.0078)]
    if fs != 1.0:                           # a bigger or smaller foot, still standing on the floor
        x, y, z = lg["foot"]
        lg["foot"] = (x, y * fs, z)
        lg["toes"] = [((x + (tx - x) * fs, ty * fs, z + (tz - z) * fs), r * fs) for (tx, ty, tz), r in lg["toes"]]
        lg["r"] = (lg["r"][0] * fs, lg["r"][1] * fs)
    d.update(kw)
    return d


SHAPES["robin"] = songbird(
    shoulder=(0.070, 0.146, 0.004), body=(1.04, 0.135, 0.0), head=(1.04, 0.230, 0.046),
    palette=dict(body=0, orange=1, band=2, belly=3, black=4, legs=5),
    bill=dict(upper=((0, 0.228, 0.102), (0, 0.219, 0.1475), 0.0125, 0.0024),
              lower=((0, 0.2185, 0.102), (0, 0.2175, 0.136), 0.0088, 0.002), grid=0.0008, tris=(300, 140)),
    eye=dict(at=(0.05, 0.240, 0.094), r=0.0215, sink=0.7, highlight=(0.6, 0.5, 0.6), cap=0.22, crisp=True),
    tail=dict(base=((0, 0.104, -0.068), (0, 0.092, -0.087)),
              centre=((0, 0.094, -0.082), (0, 0.044, -0.162), 0.022, 0.023),
              side=((0.014, 0.092, -0.082), (0.021, 0.044, -0.159), 0.019, 0.02),
              squash=(1.3, 0.45), grid=0.0016, tris=(240, 360)),
    tail_mat="body",
    zones=[
        # off-white belly and vent, below the bib and the folded wing
        dict(c="belly", side=[(0.18, 0.090), (0.082, 0.072), (0.038, 0.092), (-0.015, 0.083), (-0.068, 0.064),
                              (-0.10, 0.046), (-0.12, -0.02), (0.18, -0.02)]),
        # the blue-grey band behind and below the orange face and breast, then the orange itself
        dict(c="band",
             side=[(0.20, 0.232), (0.110, 0.250), (0.088, 0.268), (0.066, 0.273), (0.046, 0.269), (0.030, 0.250),
                   (0.018, 0.214), (0.009, 0.174), (0.011, 0.144), (0.027, 0.106), (0.052, 0.081), (0.082, 0.069),
                   (0.11, 0.068), (0.20, 0.09)],
             front=[(-0.03, 0.276), (0.02, 0.273), (0.048, 0.264), (0.070, 0.242), (0.084, 0.21), (0.102, 0.166),
                    (0.112, 0.11), (0.09, 0.05), (-0.03, 0.035)]),
        dict(c="orange",
             side=[(0.20, 0.232), (0.110, 0.250), (0.088, 0.268), (0.066, 0.273), (0.049, 0.264), (0.037, 0.243),
                   (0.032, 0.212), (0.022, 0.174), (0.024, 0.146), (0.038, 0.114), (0.060, 0.093), (0.084, 0.082),
                   (0.11, 0.080), (0.20, 0.10)],
             front=[(-0.03, 0.276), (0.02, 0.273), (0.046, 0.262), (0.063, 0.238), (0.073, 0.21), (0.09, 0.166),
                    (0.10, 0.11), (0.078, 0.06), (-0.03, 0.05)]),
    ])

SHAPES["sparrow"] = songbird(
    shoulder=(0.071, 0.148, 0.004), body=(1.04, 0.130, 0.0), head=(1.0, 0.236, 0.047),
    palette=dict(body=0, grey=1, white=2, pale=3, black=4, legs=5), body_tris=2400,
    bill=dict(upper=((0, 0.238, 0.100), (0, 0.233, 0.1465), 0.020, 0.0038),
              lower=((0, 0.224, 0.100), (0, 0.228, 0.134), 0.0135, 0.0028), grid=0.0009, tris=(320, 160),
              squash=(1.08, 0.92)),
    eye=dict(at=(0.048, 0.252, 0.094), r=0.0195, sink=0.7, highlight=(0.6, 0.5, 0.6), cap=0.22, crisp=True),
    # one short fan with a small V notch: the side feathers reach a little further than the centre ones
    length=0.348,
    tail=dict(base=((0, 0.104, -0.068), (0, 0.099, -0.088)),
              centre=((0, 0.100, -0.082), (0, 0.075, -0.159), 0.017, 0.019),
              side=((0.014, 0.099, -0.082), (0.029, 0.066, -0.188), 0.016, 0.0165),
              squash=(1.3, 0.45), grid=0.0016, tris=(240, 380), web=0.009),
    tail_mat="body",
    zones=[
        dict(c="pale", side=[(0.18, 0.222), (0.072, 0.206), (0.022, 0.178), (-0.018, 0.152), (-0.048, 0.102),
                             (-0.085, 0.03), (-0.06, -0.02), (0.18, -0.02)]),
        dict(c="grey", side=[(-0.040, 0.098), (-0.13, 0.135), (-0.13, 0.045), (-0.052, 0.062)], smooth=False),
        dict(c="grey", side=[(0.18, 0.245), (0.11, 0.252), (0.092, 0.274), (0.052, 0.276), (0.012, 0.272), (-0.018, 0.26),
                             (-0.045, 0.238), (-0.08, 0.36), (0.18, 0.36)],
             front=[(-0.03, 0.36), (0.03, 0.36), (0.046, 0.305), (0.05, 0.27), (0.048, 0.20), (-0.03, 0.20)]),
        # the cheek: a rounded patch below and behind the eye, the chestnut curving round it to the nape
        dict(c="white", side=[(0.105, 0.226), (0.088, 0.238), (0.066, 0.241), (0.043, 0.237), (0.028, 0.226),
                              (0.024, 0.212), (0.032, 0.199), (0.048, 0.191), (0.068, 0.189), (0.092, 0.196),
                              (0.106, 0.210)],
             front=[(0.018, 0.31), (0.12, 0.31), (0.12, 0.17), (0.018, 0.17)]),
        # the black mask round the bill and the scalloped bib
        dict(c="black", side=[(0.20, 0.258), (0.105, 0.268), (0.082, 0.262), (0.078, 0.240), (0.084, 0.215),
                              (0.070, 0.19), (0.058, 0.165), (0.06, 0.132), (0.20, 0.12)],
             front=[(-0.03, 0.262), (0.028, 0.270), (0.055, 0.264), (0.058, 0.246), (0.032, 0.232), (0.023, 0.21),
                    (0.034, 0.19), (0.049, 0.176), (0.047, 0.157), (0.032, 0.142), (0.015, 0.135), (0.0, 0.134),
                    (-0.03, 0.134)]),
    ],
    # black streaks down the back
    back_marks=("black", 0.0062, [((0.0, 0.188), (0.0, 0.162)), ((0.022, 0.198), (0.028, 0.174)),
                                  ((0.046, 0.188), (0.053, 0.166)), ((0.012, 0.152), (0.015, 0.130)),
                                  ((0.036, 0.153), (0.043, 0.131)), ((0.0, 0.122), (0.0, 0.104))]),
    # thin dark streaks on the flight feathers and a white scalloped bar along the coverts
    marks=[
        dict(c="black", w=0.0034, lines=[[(x, -0.006), (x - 0.017, -0.042)] for x in (0.074, 0.096, 0.118, 0.14)]),
        dict(c="white", w=0.0052, scallop=0.022, lines=[[(0.052, 0.008), (0.082, 0.017), (0.115, 0.016),
                                                         (0.146, 0.007)]]),
    ])

SHAPES["blue-jay"] = songbird(
    shoulder=(0.066, 0.139, 0.030), body=(0.94, 0.124, 0.022), head=(0.93, 0.226, 0.074),
    palette=dict(body=0, white=1, pale=2, black=3), leg_mat="black", body_length=0.84, body_tris=2300,
    bill=dict(upper=((0, 0.220, 0.120), (0, 0.209, 0.1695), 0.017, 0.003),
              lower=((0, 0.206, 0.120), (0, 0.2065, 0.157), 0.0112, 0.0024), grid=0.0008, tris=(300, 140)),
    eye=dict(at=(0.04, 0.234, 0.118), r=0.0183, sink=0.7, highlight=(0.6, 0.5, 0.6), cap=0.22, crisp=True),
    # a long rounded tail
    tail=dict(base=((0, 0.100, -0.030), (0, 0.095, -0.052)),
              centre=((0, 0.096, -0.040), (0, 0.066, -0.132), 0.024, 0.028),
              side=((0.012, 0.094, -0.040), (0.022, 0.064, -0.119), 0.019, 0.022),
              squash=(1.25, 0.45), grid=0.0016, tris=(320, 420),
              # black bars across the top and white tips
              bars=("black", [(-0.079, 0.0045), (-0.099, 0.0045), (-0.119, 0.0045)]),
              tip=("white", -0.134)),
    tail_mat="body",
    crest=([(0, 0.262, 0.086), (0, 0.298, 0.056), (0, 0.325, 0.016)], [0.036, 0.022, 0.004], 0.022),
    zones=[
        dict(c="pale", side=[(0.18, 0.178), (0.10, 0.172), (0.06, 0.160), (0.02, 0.130), (-0.03, 0.085),
                             (-0.07, 0.02), (-0.02, -0.02), (0.18, -0.02)]),
        dict(c="white", side=[(0.20, 0.228), (0.160, 0.256), (0.118, 0.272), (0.085, 0.262), (0.064, 0.236),
                              (0.064, 0.20), (0.080, 0.170), (0.115, 0.155), (0.20, 0.145)],
             front=[(-0.03, 0.230), (0.008, 0.240), (0.021, 0.266), (0.042, 0.268), (0.064, 0.246), (0.068, 0.20),
                    (0.052, 0.166), (0.026, 0.152), (-0.03, 0.148)]),
        # the black necklace round the face and across the nape
        dict(c="black", lines=("side", [[(0.064, 0.264), (0.057, 0.228), (0.062, 0.196), (0.080, 0.170),
                                          (0.108, 0.153), (0.14, 0.148), (0.2, 0.148)],
                                         [(0.064, 0.254), (0.02, 0.252), (-0.04, 0.246)]], 0.0078)),
    ],
    # neat black bars with white tips under a white scalloped edge along the coverts
    marks=[
        dict(c="black", w=0.0046, lines=[[(x, -0.007), (x - 0.005, -0.035)] for x in (0.062, 0.083, 0.104, 0.125, 0.145)]),
        dict(c="white", w=0.0046, lines=[[(x - 0.009, -0.047), (x - 0.003, -0.047)]
                                         for x in (0.062, 0.083, 0.104, 0.125, 0.145)]),
        dict(c="white", w=0.0056, scallop=0.022, lines=[[(0.052, 0.008), (0.082, 0.017), (0.115, 0.016),
                                                         (0.146, 0.007)]]),
    ])

SHAPES["cardinal"] = songbird(
    shoulder=(0.068, 0.139, 0.020), body=(0.98, 0.126, 0.012), head=(0.95, 0.217, 0.064),
    palette=dict(body=0, deep=1, black=2, coral=3, legs=4), bill_colour="coral", body_length=0.86, body_grid=0.00217,
    bill=dict(upper=((0, 0.214, 0.108), (0, 0.199, 0.1575), 0.0245, 0.0042),
              lower=((0, 0.190, 0.108), (0, 0.192, 0.143), 0.016, 0.0032), grid=0.001, tris=(340, 180),
              squash=(0.85, 1.0)),
    eye=dict(at=(0.042, 0.228, 0.106), r=0.0185, sink=0.7, highlight=(0.6, 0.5, 0.6), cap=0.22, crisp=True),
    # a long tail
    tail=dict(base=((0, 0.100, -0.038), (0, 0.093, -0.060)),
              centre=((0, 0.095, -0.048), (0, 0.062, -0.150), 0.021, 0.022),
              side=((0.012, 0.093, -0.048), (0.022, 0.063, -0.142), 0.018, 0.019),
              squash=(1.25, 0.45), grid=0.0016, tris=(300, 420)),
    tail_mat="body", wing_mat="deep",
    crest=([(0, 0.250, 0.076), (0, 0.300, 0.050), (0, 0.340, 0.018)], [0.044, 0.026, 0.004], 0.022),
    zones=[
        dict(c="deep", side=[(0.0, 0.196), (-0.035, 0.205), (-0.16, 0.15), (-0.13, 0.062), (-0.055, 0.10),
                             (-0.005, 0.15)],
             front=[(-0.03, 0.30), (0.05, 0.30), (0.058, 0.18), (0.05, 0.05), (-0.03, 0.05)]),
        dict(c="black", side=[(0.20, 0.235), (0.13, 0.244), (0.108, 0.252), (0.084, 0.238), (0.084, 0.21),
                              (0.094, 0.18), (0.108, 0.16), (0.20, 0.148)],
             front=[(-0.03, 0.230), (0.008, 0.232), (0.022, 0.251), (0.047, 0.250), (0.062, 0.232), (0.057, 0.206),
                    (0.042, 0.182), (0.024, 0.164), (0.006, 0.152), (-0.03, 0.150)]),
    ])


# ---------------------------------------------------------------- four more perching birds

SHAPES["crow"] = songbird(
    shoulder=(0.062, 0.138, 0.012), body=(0.96, 0.124, 0.004), head=(1.0, 0.232, 0.048),
    palette=dict(body=0, wing=1, black=2), leg_mat="black", wing_mat="wing", body_pitch=0.35, body_length=0.92,
    ground="Walk", foot=1.15, flat_toes=True, body_tris=3000, length=0.373, fly_lift=0.016, chord=1.22, wing_back=0.046, slide_in=True,
    # a stout bill about as long as the head, the culmen curving down to the tip
    bill=dict(upper=([(0, 0.234, 0.096), (0, 0.240, 0.142), (0, 0.222, 0.184)], [0.033, 0.024, 0.005]),
              lower=([(0, 0.212, 0.096), (0, 0.212, 0.136), (0, 0.216, 0.172)], [0.020, 0.0145, 0.0042]),
              grid=0.0009, tris=(360, 180), squash=(0.82, 1.0)),
    eye=dict(at=(0.050, 0.256, 0.090), r=0.022, sink=0.7, highlight=(0.6, 0.5, 0.6), cap=0.22, crisp=True),
    # a square-ended tail: one fan with a straight end
    tail=dict(base=((0, 0.100, -0.058), (0, 0.094, -0.080)),
              centre=((0, 0.096, -0.074), (0, 0.058, -0.160), 0.024, 0.021),
              side=((0.017, 0.095, -0.074), (0.029, 0.058, -0.160), 0.019, 0.019),
              squash=(1.3, 0.45), grid=0.0016, tris=(240, 380), web=0.012),
    tail_mat="wing", zones=[])

SHAPES["kingfisher"] = songbird(
    shoulder=(0.063, 0.122, 0.006), body=(0.92, 0.112, 0.0), head=(1.06, 0.205, 0.026),
    palette=dict(body=0, blue=1, orange=2, white=3, black=4, legs=5), body_pitch=0.75, body_length=0.82, foot=0.85,
    length=0.306, flat_toes=True, slide_in=True, wing_back=0.012, tip_trim=0.026, body_tris=2700, fly_lift=0.028, flick=0.3,
    # a long straight dagger
    bill=dict(upper=((0, 0.1955, 0.084), (0, 0.193, 0.200), 0.0165, 0.0016),
              lower=((0, 0.186, 0.084), (0, 0.1905, 0.184), 0.0115, 0.0013), grid=0.0009, tris=(340, 180),
              squash=(0.82, 1.0)),
    eye=dict(at=(0.052, 0.218, 0.074), r=0.018, sink=0.7, highlight=(0.6, 0.5, 0.6), cap=0.22, crisp=True),
    # a stub pointing down behind
    tail=dict(base=((0, 0.072, -0.046), (0, 0.062, -0.060)),
              centre=((0, 0.064, -0.054), (0, 0.018, -0.102), 0.025, 0.016),
              side=((0.012, 0.064, -0.054), (0.017, 0.020, -0.100), 0.021, 0.014),
              squash=(1.3, 0.45), grid=0.0016, tris=(220, 320), web=0.012),
    tail_mat="blue",
    zones=[
        # orange breast, belly and vent
        dict(c="orange", side=[(0.22, 0.162), (0.06, 0.156), (0.01, 0.142), (-0.018, 0.112), (-0.045, 0.076),
                               (-0.07, 0.052), (-0.11, 0.03), (-0.10, -0.03), (0.22, -0.03)]),
        # the orange cheek patch, through the eye
        dict(c="orange", side=[(0.13, 0.208), (0.10, 0.222), (0.072, 0.228), (0.048, 0.224), (0.024, 0.220),
                               (0.012, 0.208), (0.024, 0.195), (0.055, 0.190), (0.095, 0.189), (0.13, 0.192)],
             front=[(0.026, 0.210), (0.034, 0.224), (0.052, 0.234), (0.12, 0.245), (0.12, 0.17), (0.030, 0.17),
                    (0.025, 0.194)]),
        # white throat, and the white patch on the side of the neck
        dict(c="white", side=[(0.14, 0.182), (0.08, 0.183), (0.052, 0.176), (0.040, 0.162), (0.05, 0.145),
                              (0.09, 0.136), (0.14, 0.135)],
             front=[(-0.03, 0.188), (0.022, 0.186), (0.046, 0.176), (0.050, 0.160), (0.038, 0.143), (0.018, 0.133),
                    (-0.03, 0.130)]),
        dict(c="white", side=[(0.024, 0.194), (0.002, 0.202), (-0.022, 0.194), (-0.03, 0.174), (-0.016, 0.160),
                              (0.008, 0.164), (0.022, 0.178)],
             front=[(0.028, 0.23), (0.12, 0.23), (0.12, 0.13), (0.032, 0.13)]),
        # the electric stripe down the back to the tail
        dict(c="blue", side=[(-0.006, 0.196), (-0.028, 0.140), (-0.052, 0.092), (-0.072, 0.062), (-0.10, 0.03),
                             (-0.22, 0.03), (-0.22, 0.24), (-0.03, 0.24)],
             top=[(-0.03, 0.022), (0.009, 0.012), (0.017, -0.018), (0.031, -0.055), (0.024, -0.095), (0.018, -0.125),
                  (-0.03, -0.132)]),
    ])

SHAPES["woodpecker"] = songbird(
    shoulder=(0.065, 0.133, 0.004), body=(0.94, 0.121, -0.002), head=(0.97, 0.231, 0.022),
    palette=dict(body=0, white=1, buff=2, red=3, slate=4, legs=5), bill_colour="slate", body_pitch=0.72,
    body_length=0.86, toes="2+2", flat_toes=True, slide_in=True, wing_back=0.022, length=0.329, prop=True, flick=0.3, body_tris=1600, paint=(0.0054, 0.0018), body_grid=0.00212,
    # a straight bill with a blunt chisel tip
    bill=dict(upper=((0, 0.228, 0.076), (0, 0.2245, 0.150), 0.0165, 0.0045),
              lower=((0, 0.217, 0.076), (0, 0.2195, 0.140), 0.0115, 0.0036), grid=0.0009, tris=(340, 180),
              squash=(0.85, 1.0)),
    eye=dict(at=(0.048, 0.250, 0.070), r=0.019, sink=0.7, highlight=(0.6, 0.5, 0.6), cap=0.22, crisp=True),
    # a stiff pointed tail, its tip on the floor as a prop
    tail=dict(base=((0, 0.082, -0.050), (0, 0.070, -0.068)),
              centre=((0, 0.072, -0.060), (0, 0.020, -0.148), 0.023, 0.012),
              side=((0.012, 0.070, -0.060), (0.021, 0.0100, -0.166), 0.019, 0.0092),
              squash=(1.35, 0.5), grid=0.0015, tris=(240, 380), web=0.008),
    tail_mat="body",
    zones=[
        dict(c="buff", side=[(0.22, 0.232), (0.094, 0.226), (0.072, 0.202), (0.048, 0.176), (0.030, 0.150),
                             (0.012, 0.132), (-0.004, 0.11),
                             (-0.026, 0.075), (-0.05, 0.05), (-0.04, -0.03), (0.22, -0.03)]),
        # buff forehead over the bill
        dict(c="buff", side=[(0.20, 0.272), (0.072, 0.275), (0.058, 0.23), (0.20, 0.22)],
             front=[(-0.03, 0.270), (0.010, 0.268), (0.022, 0.250), (0.022, 0.20), (-0.03, 0.20)]),
        # the white cheek round the eye, and the white spot on the neck behind it
        dict(c="white", side=[(0.090, 0.252), (0.072, 0.272), (0.046, 0.278), (0.016, 0.268), (-0.006, 0.250),
                              (-0.010, 0.228), (0.004, 0.210), (0.034, 0.202), (0.066, 0.207), (0.090, 0.228)],
             front=[(0.020, 0.250), (0.030, 0.276), (0.055, 0.30), (0.12, 0.30), (0.12, 0.19), (0.040, 0.196),
                    (0.024, 0.224)]),
        dict(c="white", side=[(-0.012, 0.210), (-0.030, 0.216), (-0.050, 0.203), (-0.042, 0.187), (-0.018, 0.190)],
             front=[(0.028, 0.25), (0.12, 0.25), (0.12, 0.15), (0.032, 0.15)]),
        # the black stripe under the cheek up to the nape, and down the side of the breast
        dict(c="body", paint=(0.0031, 0.0008),
             # down from the corner of the bill to the side of the breast, and a branch back to the nape
             lines=("side", [[(0.10, 0.229), (0.086, 0.217), (0.072, 0.202), (0.058, 0.187), (0.044, 0.171),
                               (0.032, 0.153)],
                              [(0.066, 0.196), (0.046, 0.190), (0.024, 0.192), (0.002, 0.202), (-0.022, 0.221),
                               (-0.05, 0.248)]], 0.0068),
             front=[(0.012, 0.32), (0.2, 0.32), (0.2, 0.0), (0.012, 0.0)], smooth=False),
        # red nape patch and red under the tail
        dict(c="red", side=[(-0.014, 0.292), (-0.09, 0.31), (-0.09, 0.246), (-0.040, 0.250), (-0.022, 0.270)],
             front=[(-0.03, 0.33), (0.030, 0.33), (0.034, 0.235), (-0.03, 0.235)]),
        dict(c="red", side=[(-0.020, 0.0), (-0.026, 0.064), (-0.052, 0.080), (-0.095, 0.078), (-0.14, 0.0)]),
    ],
    marks=[
        # the white shoulder patch, and white bars across the flight feathers
        dict(c="white", w=0.026, cap=13, lines=[[(0.092, 0.014), (0.118, 0.014)]]),
        dict(c="white", w=0.0050, all=True, lines=[[(0.070, -0.020), (0.15, -0.024), (0.20, -0.018),
                                                    (0.238, -0.006)]]),
        dict(c="white", w=0.0050, all=True, lines=[[(0.074, -0.042), (0.14, -0.046), (0.19, -0.040),
                                                    (0.224, -0.028)]]),
    ])

SHAPES["parrot"] = songbird(
    shoulder=(0.070, 0.137, 0.0), body=(1.04, 0.122, -0.004), head=(1.12, 0.236, 0.028),
    palette=dict(body=0, flight=1, white=2, red=3, black=4, legs=5), body_pitch=0.75, body_length=0.9,
    toes="2+2", foot=1.18, flat_toes=True, ground="Walk", chord=1.3, wing_back=0.046, length=0.318, body_tris=2900, fly_lift=0.022, flick=0.3,
    # a big hooked bill: the upper half curves down over the small lower one
    bill=dict(upper=([(0, 0.240, 0.088), (0, 0.244, 0.121), (0, 0.228, 0.139), (0, 0.199, 0.134)],
                     [0.031, 0.025, 0.016, 0.0045]),
              lower=([(0, 0.219, 0.088), (0, 0.211, 0.106), (0, 0.210, 0.117)], [0.018, 0.0115, 0.0045]),
              grid=0.0011, tris=(460, 200), squash=(0.74, 1.0), lower_squash=(0.78, 0.9)),
    eye=dict(at=(0.056, 0.258, 0.080), r=0.019, sink=0.7, highlight=(0.6, 0.5, 0.6), cap=0.22, crisp=True),
    # a short square red tail, angled down
    tail=dict(base=((0, 0.086, -0.058), (0, 0.076, -0.078)),
              centre=((0, 0.079, -0.072), (0, 0.034, -0.140), 0.025, 0.023),
              side=((0.019, 0.078, -0.072), (0.031, 0.034, -0.140), 0.022, 0.021),
              squash=(1.35, 0.55), grid=0.0016, tris=(240, 380), web=0.012),
    tail_mat="red",
    zones=[
        # the bare white patch round each eye
        dict(c="white", side=[(0.15, 0.290), (0.095, 0.302), (0.060, 0.300), (0.038, 0.282), (0.034, 0.255),
                              (0.046, 0.230), (0.070, 0.213), (0.100, 0.207), (0.15, 0.215)],
             front=[(0.007, 0.286), (0.030, 0.303), (0.068, 0.298), (0.092, 0.265), (0.086, 0.228),
                    (0.058, 0.204), (0.034, 0.208), (0.026, 0.236), (0.008, 0.262)]),
    ],
    # darker flight feathers behind a straight edge of coverts
    flight=("flight", ((0.06, -0.014), (0.24, -0.018))),
    marks=[])

SHAPES["macaw"] = songbird(
    shoulder=(0.070, 0.137, 0.0), body=(1.0, 0.122, -0.004), head=(1.1, 0.236, 0.028),
    palette=dict(body=0, yellow=1, blue=2, white=3, cream=4, legs=5), body_pitch=0.75, body_length=0.9,
    toes="2+2", foot=1.18, flat_toes=True, ground="Walk", chord=1.3, slide_in=True, hide_tip=True, length=0.418,
    body_tris=2900, fly_lift=0.022, flick=0.3, bill_colour="cream",
    # a big hooked bill: cream above, charcoal below
    bill=dict(upper=([(0, 0.246, 0.086), (0, 0.253, 0.122), (0, 0.233, 0.146), (0, 0.196, 0.138)],
                     [0.035, 0.029, 0.019, 0.0045]),
              lower=([(0, 0.231, 0.086), (0, 0.221, 0.115), (0, 0.214, 0.138)], [0.029, 0.023, 0.009]),
              lower_colour="legs", grid=0.0011, tris=(960, 260), smooth=True, squash=(0.86, 1.0), lower_squash=(0.82, 0.9)),
    eye=dict(at=(0.056, 0.258, 0.080), r=0.019, sink=0.7, highlight=(0.6, 0.5, 0.6), cap=0.22, crisp=True),
    # a very long pointed tail with a blue tip
    tail=dict(base=((0, 0.090, -0.058), (0, 0.080, -0.084)),
              centre=((0, 0.084, -0.076), (0, 0.040, -0.240), 0.027, 0.012),
              side=((0.017, 0.084, -0.074), (0.024, 0.046, -0.188), 0.021, 0.011),
              squash=(1.25, 0.55), grid=0.0016, tris=(360, 380), web=0.012, tip=("blue", -0.185)),
    tail_mat="body",
    zones=[
        # the bare white face patch round each eye
        dict(c="white", side=[(0.15, 0.292), (0.095, 0.300), (0.062, 0.298), (0.040, 0.280), (0.034, 0.254),
                              (0.044, 0.226), (0.070, 0.207), (0.100, 0.205), (0.15, 0.215)],
             front=[(0.007, 0.286), (0.030, 0.302), (0.068, 0.298), (0.092, 0.265), (0.092, 0.170),
                    (0.028, 0.170), (0.022, 0.234), (0.008, 0.262)]),
        # blue rump above the tail
        dict(c="blue", front=[(-0.012, 0.156), (0.012, 0.150), (0.032, 0.126), (0.046, 0.096), (0.040, 0.050),
                              (-0.012, 0.050)],
             side=[(-0.030, 0.22), (-0.19, 0.22), (-0.19, 0.040), (-0.045, 0.060)]),
    ],
    # red coverts, a yellow band, blue flight feathers
    flight=[("yellow", ((0.06, 0.012), (0.24, 0.004))), ("blue", ((0.06, -0.022), (0.24, -0.022)))],
    marks=[])


SHAPES["cockatoo"] = songbird(
    shoulder=(0.070, 0.139, 0.0), body=(1.0, 0.124, -0.002), head=(1.14, 0.236, 0.028),
    palette=dict(body=0, yellow=1, pale=2, black=3, ring=4, legs=5), body_pitch=0.72, body_length=0.9,
    toes="2+2", foot=1.18, flat_toes=True, ground="Walk", chord=1.25, slide_in=True, hide_tip=True, length=0.322,
    body_tris=2800, fly_lift=0.022, flick=0.3, under="pale",
    bill=dict(upper=([(0, 0.236, 0.090), (0, 0.241, 0.119), (0, 0.222, 0.136), (0, 0.194, 0.129)],
                     [0.030, 0.024, 0.015, 0.0045]),
              lower=([(0, 0.218, 0.090), (0, 0.211, 0.111), (0, 0.208, 0.125)], [0.021, 0.0145, 0.006]),
              grid=0.0011, tris=(460, 200), squash=(0.76, 1.0), lower_squash=(0.78, 0.9)),
    eye=dict(at=(0.058, 0.254, 0.074), r=0.027, sink=0.74, highlight=(0.6, 0.5, 0.6), cap=0.22, crisp=True),
    # a short rounded tail
    tail=dict(base=((0, 0.086, -0.058), (0, 0.076, -0.078)),
              centre=((0, 0.079, -0.072), (0, 0.032, -0.150), 0.026, 0.022),
              side=((0.019, 0.078, -0.072), (0.030, 0.035, -0.142), 0.022, 0.020),
              squash=(1.35, 0.55), grid=0.0016, tris=(240, 380), web=0.012),
    tail_mat="body",
    # three narrow feathers lying back over the head, their tips curving up
    plumes=("yellow",
            [([(0, 0.296, 0.056), (0, 0.322, 0.030), (0, 0.334, -0.006), (0, 0.340, -0.040), (0, 0.356, -0.064),
               (0, 0.378, -0.074)], [0.016, 0.022, 0.021, 0.017, 0.012, 0.0055]),
             ([(0, 0.294, 0.038), (0, 0.309, 0.006), (0, 0.314, -0.032), (0, 0.317, -0.066), (0, 0.328, -0.090),
               (0, 0.346, -0.104)], [0.016, 0.022, 0.020, 0.016, 0.011, 0.0052]),
             ([(0, 0.288, 0.014), (0, 0.292, -0.022), (0, 0.290, -0.056), (0, 0.292, -0.084), (0, 0.302, -0.104),
               (0, 0.315, -0.116)], [0.014, 0.018, 0.016, 0.013, 0.009, 0.0048])],
            (1.35, 0.9)),
    zones=[dict(c="ring", eye=1.28, paint=(0.0024, 0.0006))],
    flight=("pale", ((0.06, -0.028), (0.24, -0.026))), flight_trailing=True,
    marks=[])


SHAPES["toucan"] = songbird(
    shoulder=(0.070, 0.137, -0.006), body=(1.02, 0.122, -0.012), head=(1.05, 0.235, 0.014),
    palette=dict(body=0, white=1, orange=2, blue=3, red=4), body_pitch=0.75, body_length=0.9,
    toes="2+2", foot=1.25, flat_toes=True, chord=1.2, length=0.391, body_tris=2900, fly_lift=0.022, flick=0.3,
    bill_colour="orange", leg_mat="blue",
    # a huge deep, narrow bill: black at the base, an oval black spot on the tip
    bill=dict(upper=([(0, 0.250, 0.052), (0, 0.261, 0.112), (0, 0.256, 0.160), (0, 0.237, 0.193),
                      (0, 0.210, 0.203)], [0.040, 0.038, 0.031, 0.021, 0.0065]),
              lower=([(0, 0.232, 0.054), (0, 0.231, 0.108), (0, 0.229, 0.152), (0, 0.217, 0.184)],
                     [0.030, 0.027, 0.020, 0.0075]),
              grid=0.0011, tris=(1100, 440), squash=(0.74, 1.0), lower_squash=(0.70, 0.95), smooth=True,
              zones=[dict(c="body", smooth=False, side=[(0.0, 0.15), (0.093, 0.15), (0.093, 0.33), (0.0, 0.33)],
                          paint=(0.003, 0.0008)),
                     dict(c="body", side=[(0.164, 0.254), (0.182, 0.264), (0.206, 0.254), (0.240, 0.240),
                                          (0.240, 0.170), (0.182, 0.190), (0.166, 0.228)], paint=(0.0026, 0.0007))]),
    eye=dict(at=(0.052, 0.258, 0.046), r=0.018, sink=0.7, highlight=(0.6, 0.5, 0.6), cap=0.22, crisp=True),
    # a short square black tail
    tail=dict(base=((0, 0.086, -0.066), (0, 0.076, -0.086)),
              centre=((0, 0.079, -0.080), (0, 0.040, -0.150), 0.024, 0.024),
              side=((0.018, 0.078, -0.080), (0.028, 0.040, -0.148), 0.022, 0.022),
              squash=(1.3, 0.45), grid=0.0016, tris=(240, 380), web=0.012),
    tail_mat="body",
    zones=[
        # bare orange skin round the eye with a blue ring inside it
        dict(c="orange", eye=2.15, paint=(0.003, 0.0008)),
        dict(c="blue", eye=1.32, paint=(0.0022, 0.0006)),
        # white throat and bib
        dict(c="white", front=[(-0.012, 0.222), (0.030, 0.228), (0.062, 0.212), (0.070, 0.180), (0.052, 0.142),
                               (0.028, 0.122), (-0.012, 0.116)],
             side=[(0.16, 0.250), (0.060, 0.236), (0.030, 0.205), (0.022, 0.150), (0.030, 0.095), (0.16, 0.095)]),
        # white above the tail, red below it
        dict(c="white", front=[(-0.012, 0.140), (0.018, 0.138), (0.038, 0.124), (0.046, 0.102), (0.040, 0.078),
                               (-0.012, 0.072)],
             side=[(-0.030, 0.22), (-0.19, 0.22), (-0.19, 0.040), (-0.045, 0.060)]),
        dict(c="red", side=[(-0.040, 0.076), (-0.085, 0.086), (-0.18, 0.076), (-0.18, 0.0), (-0.030, 0.035)]),
    ],
    marks=[])


# the owl stands almost upright: a heart-shaped face with a moulded rim, small eyes on the front, feathered legs
OWL_FACE = [(0.0, 0.296), (0.014, 0.314), (0.036, 0.320), (0.055, 0.308), (0.065, 0.283), (0.062, 0.252),
            (0.047, 0.224), (0.026, 0.204), (0.0, 0.192)]
SHAPES["owl"] = songbird(
    shoulder=(0.072, 0.168, -0.004), body=(1.0, 0.146, -0.004), head=(1.15, 0.264, 0.014),
    palette=dict(body=0, grey=1, white=2, rim=3, horn=4, legs=5), body_pitch=1.25, foot=1.15, flat_toes=True,
    ground="Walk", chord=1.35, body_grid=0.00217, wing_droop=0.55, hide_tip=True, slide_in=True, length=0.2854, flick=0.3, straight_length=True, body_tris=2900,
    fly_pitch=1.0, fly_lift=0.012, peck=(1.0, 0.45), peck_crouch=(0.03, 0.012), peck_time=(0.7, 0.26), bill_colour="horn", trousers=("white", 0.017, 0.0125, 0.82),
    bill=dict(upper=([(0, 0.256, 0.080), (0, 0.250, 0.100), (0, 0.231, 0.103)], [0.0115, 0.0095, 0.0032]),
              lower=([(0, 0.243, 0.082), (0, 0.239, 0.097)], [0.0075, 0.0032]),
              grid=0.0009, tris=(260, 100), squash=(0.75, 1.0)),
    eye=dict(at=(0.029, 0.271, 0.086), r=0.0172, sink=0.78, highlight=(0.6, 0.5, 0.6), cap=0.22, crisp=True),
    tail=dict(base=((0, 0.095, -0.048), (0, 0.080, -0.062)),
              centre=((0, 0.083, -0.057), (0, 0.026, -0.100), 0.022, 0.018),
              side=((0.016, 0.083, -0.056), (0.024, 0.030, -0.096), 0.019, 0.015),
              squash=(1.3, 0.5), grid=0.0016, tris=(240, 320), web=0.012, tip=("grey", -0.086)),
    tail_mat="body",
    rim=("rim", OWL_FACE, 0.0040),
    zones=[
        # white underparts and face
        dict(c="white", side=[(0.17, 0.214), (0.075, 0.214), (0.048, 0.204), (0.034, 0.176), (0.014, 0.125),
                              (-0.010, 0.078), (-0.030, 0.035), (-0.030, 0.0), (0.17, 0.0)], paint=(0.0028, 0.0007)),
        dict(c="white", front=[(-0.014, OWL_FACE[0][1])] + OWL_FACE[1:-1] + [(-0.014, OWL_FACE[-1][1])],
             side=[(0.030, 0.150), (0.20, 0.150), (0.20, 0.37), (0.030, 0.37)]),
        # a soft grey patch down the back
        dict(c="grey", front=[(-0.012, 0.118), (0.012, 0.126), (0.046, 0.186), (0.030, 0.198), (-0.012, 0.200)],
             side=[(-0.20, 0.08), (-0.040, 0.08), (-0.028, 0.22), (-0.20, 0.22)]),
    ],
    back_marks=("white", 0.0036, [((0.0, 0.162), (0.001, 0.162)), ((0.018, 0.179), (0.019, 0.179))]),
    flight=("grey", ((0.06, -0.040), (0.24, -0.034))), flight_trailing=True,
    marks=[dict(c="grey", w=0.022, cap=13, lines=[[(0.096, 0.012), (0.126, 0.011)]]),
           dict(c="white", w=0.0036, cap=9, lines=[[(0.097, 0.020), (0.0978, 0.020)], [(0.114, 0.004), (0.1148, 0.004)],
                                                   [(0.124, 0.018), (0.1248, 0.018)]])])


class Design:
    pass


def crisp(V, F, M, field, project, max_len, rounds=1):
    """Split the edges the zone's edge crosses that are longer than max_len, so the painted edge, straight from one
    crossing to the next, reads as a curve. One round by default: more cascade along the new diagonals."""
    for _ in range(rounds):
        neg = field(V) < 0
        E = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1), axis=0)
        E = E[(neg[E[:, 0]] != neg[E[:, 1]]) & (np.linalg.norm(V[E[:, 0]] - V[E[:, 1]], axis=1) > max_len)]
        if not len(E):
            break
        V, F, M = split(V, F, M, E, project)
    return V, F, M


def stroke(line, w, scallop=0.0, cap=5):
    """A mark of half width w along a 2D polyline (x, z), as convex pieces: a quad per span and a round cap at each end.
    With scallop, rounded lobes of that length hang from its back edge (toward -z)."""
    seg = np.linalg.norm(np.diff(line, axis=0), axis=1)
    at = np.r_[0.0, np.cumsum(seg)]
    d = np.gradient(line, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    n = np.c_[-d[:, 1], d[:, 0]]
    n *= np.where(n[:, 1] >= 0, 1.0, -1.0)[:, None]                 # toward +z, the leading side
    front, back = line + n * w, line - n * w
    parts = [np.array([back[i], back[i + 1], front[i + 1], front[i]]) for i in range(len(line) - 1)]
    for i, out in ((0, -d[0]), (len(line) - 1, d[-1])):             # round ends
        parts.append(np.array([line[i] + w * (math.cos(a) * n[i] + math.sin(a) * out)
                               for a in np.linspace(0, math.pi, cap)]))
    if scallop:
        waves = max(1, round(at[-1] / scallop))
        half = at[-1] / waves / 2
        for u in (np.arange(waves) + 0.5) * 2 * half:              # a lobe hanging under each wave of the band
            c = np.array([np.interp(u, at, back[:, 0]), np.interp(u, at, back[:, 1])])
            t = np.array([np.interp(u, at, d[:, 0]), np.interp(u, at, d[:, 1])])
            m = np.array([-t[1], t[0]])
            m = -m if m[1] > 0 else m                               # toward -z
            parts.append(np.array([c + half * math.cos(a) * t + 1.3 * w * math.sin(a) * m
                                   for a in np.linspace(0, math.pi, 7)]))
    return parts


def clip_polygon(poly, tri):
    """The part of a 2D polygon (list of points) inside the triangle tri (3, 2)."""
    (ax, az), (bx, bz), (cx, cz) = tri
    turn = 1.0 if (bx - ax) * (cz - az) - (bz - az) * (cx - ax) > 0 else -1.0
    for i in range(3):
        (px, pz), (qx, qz) = tri[i], tri[(i + 1) % 3]
        side = [turn * ((qx - px) * (z - pz) - (qz - pz) * (x - px)) for x, z in poly]
        out = []
        for k in range(len(poly)):
            j = (k + 1) % len(poly)
            if side[k] >= 0:
                out.append(poly[k])
            if (side[k] >= 0) != (side[j] >= 0):
                f = side[k] / (side[k] - side[j])
                out.append((poly[k][0] + f * (poly[j][0] - poly[k][0]), poly[k][1] + f * (poly[j][1] - poly[k][1])))
        poly = out
        if len(poly) < 3:
            return []
    return poly


def lay_decals(V, F, M, R, t, marks, lift, sides=(1.0, -1.0)):
    """Add marks to a mesh as decals on the top face of the spread wing (R, t: its spread -> rest transform): every
    mark piece is clipped by every top triangle and laid `lift` above its plane, so the edges are the mark's own and
    nothing sinks into the surface. marks: [(material, pieces, layer)]. Both sides (one side, and the whole mesh, for
    a mesh on the middle line)."""
    base_V, base_F = V, F
    for side in sides:
        flip = np.array([side, 1.0, 1.0])
        Q = (base_V * flip - t) @ R                                 # this side's mesh, drawn spread out
        T = Q[base_F[base_V[base_F][:, :, 0].mean(1) * side > 0] if len(sides) > 1 else base_F]
        nrm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]) * side
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
        top = nrm[:, 1] > 0.25
        T, nrm = T[top], nrm[top]
        flatT = T[:, :, [0, 2]]
        lo, hi = flatT.min(1), flatT.max(1)
        for mat, parts, layer in marks:
            points, tris = [], []
            for part in parts:
                plo, phi = part.min(0), part.max(0)
                for k in np.nonzero(np.all((hi > plo) & (lo < phi), axis=1))[0]:
                    poly = clip_polygon([tuple(p) for p in part], flatT[k])
                    if not poly:
                        continue
                    P = np.array(poly)
                    area = np.dot(P[:, 0], np.roll(P[:, 1], -1)) - np.dot(P[:, 1], np.roll(P[:, 0], -1))
                    if abs(area) < 1e-9:
                        continue
                    y = T[k, 0, 1] - (nrm[k, 0] * (P[:, 0] - T[k, 0, 0]) + nrm[k, 2] * (P[:, 1] - T[k, 0, 2])) / nrm[k, 1]
                    n0 = len(points)
                    points += list(np.c_[P[:, 0], y + lift * (1 + 0.35 * layer), P[:, 1]])
                    tris += [(n0, n0 + i, n0 + i + 1) for i in range(1, len(P) - 1)]
            if not tris:
                continue
            new, index = np.unique(np.round(np.array(points), 5), axis=0, return_inverse=True)
            tris = index.reshape(-1)[np.array(tris)]
            tris = tris[(tris[:, 0] != tris[:, 1]) & (tris[:, 1] != tris[:, 2]) & (tris[:, 0] != tris[:, 2])]
            new = (new @ R.T + t) * flip
            face = np.cross(new[tris[:, 1]] - new[tris[:, 0]], new[tris[:, 2]] - new[tris[:, 0]]) @ (R[:, 1] * flip)
            tris[face < 0] = tris[face < 0][:, ::-1]
            F = np.concatenate([F, tris + len(V)])
            M = np.concatenate([M, np.full(len(tris), mat)])
            V = np.concatenate([V, new])
    return V, F, M


def line_distance(q, lines):
    """Distance from 2D points q (N, 2) to the nearest of some polylines."""
    d = np.full(len(q), np.inf)
    for line in lines:
        for a, b in zip(line[:-1], line[1:]):
            e, w = b - a, q - a
            t = np.clip((w @ e) / (e @ e), 0.0, 1.0)
            d = np.minimum(d, np.linalg.norm(w - t[:, None] * e, axis=1))
    return d


def zone_field(spec, s):
    """The field (negative inside) of a colour zone given as views of the rest pose (see the songbird presets)."""
    def flat(p, view):
        if view == "side":
            return p[:, [2, 1]]
        return np.c_[np.abs(p[:, 0]), p[:, 1] if view == "front" else p[:, 2]]
    polys = []
    for view in ("side", "front", "top"):
        if view in spec:
            pts = np.asarray(spec[view], float)
            if spec.get("smooth", True):
                pts = pieces.smooth_loop(pts, 6)
            polys.append((view, pts * s))
    lines = spec.get("lines")
    if lines:
        view, pts, w = lines
        lines = (view, [np.asarray(line, float) * s for line in pts], w * s)
    grow = spec.get("grow", 0.0) * s
    ball = spec.get("ball")

    def fn(p):
        f = np.full(len(p), -np.inf)
        for view, pts in polys:
            f = np.maximum(f, pieces.polygon_distance(flat(p, view), pts) - grow)
        if lines:
            f = np.maximum(f, line_distance(flat(p, lines[0]), lines[1]) - lines[2])
        if ball:                                            # a round patch, the same on both sides
            q = np.c_[np.abs(p[:, 0]), p[:, 1], p[:, 2]] - np.asarray(ball[0], float) * s
            f = np.maximum(f, np.linalg.norm(q, axis=1) - ball[1] * s)
        return f
    return fn


def flow(a, n=4):
    """A smooth curve through the points (Catmull-Rom)."""
    a = np.asarray(a, float)
    e = np.vstack([2 * a[0] - a[1], a, 2 * a[-1] - a[-2]])
    out = [0.5 * (2 * q1 + (q2 - q0) * t + (2 * q0 - 5 * q1 + 4 * q2 - q3) * t * t
                  + (3 * q1 - q0 - 3 * q2 + q3) * t ** 3)
           for q0, q1, q2, q3 in zip(e, e[1:], e[2:], e[3:]) for t in np.arange(n) / n]
    return np.array(out + [a[-1]])


def design(plan):
    for opt in ("membrane-wings", "theropod"):
        if opt in plan["options"]:
            raise NotImplementedError(f"{plan['id']}: the bird generator's {opt} option is planned but not written")
    if plan["id"] not in SHAPES:
        raise KeyError(f"{plan['id']}: no shape preset in plans/bird.py yet")
    S = SHAPES[plan["id"]]
    s = plan["size"]["length_m"] / S["length"]
    lg = S["leg"]                                  # a big bird's soles must not float: lower its toes to the floor
    gap = min(tip[1] - r * 0.92 for tip, r in lg["toes"]) * s
    if gap > 0.003:
        drop = np.array((0, (gap - 0.001) / s, 0))
        S = dict(S, leg=dict(lg, foot=tuple(lg["foot"] - drop), toes=[(tuple(tip - drop), r) for tip, r in lg["toes"]]))
    span = plan["size"].get("span_m") or S["span"] * s
    ws = span / (S["span"] * s)                    # extra span-wise stretch of the wings for this species
    if "tip" in S:                                 # exact: only the wing beyond the shoulder stretches
        sx = S["wing"]["shoulder"][0]
        ws = (span / (2 * s) - sx) / (S["tip"] - sx)
    P = lambda p: np.asarray(p, float) * s         # noqa: E731  scale a preset point
    d = Design()
    d.S, d.s, d.ws = S, s, ws
    pal = S["palette"]
    d.mat = dict(pal, bill=len(pal), eye=len(pal) + 1, highlight=len(pal) + 2)
    # the clips: a preset with ground="Hop" hops where the others walk
    ground = S.get("ground", "Walk")
    d.clips = {(ground if n == "Walk" else n): (0.4 if n == "Walk" and ground == "Hop" else sec)
               for n, sec in CLIPS.items()}

    # skeleton ---------------------------------------------------------------
    F = (0, 0, 1)
    hips = [P(p) for p in S["hips"]]
    nk = [P(p) for p in S["neck"]]                 # chest head, chest tail = neck.1 head, ..., head bone head
    d.n_neck = len(nk) - 2
    bones = [dict(name="root", head=(0, 0, 0), tail=(0, 0, 0.1 * s), up=(0, 1, 0)),
             dict(name="hips", head=hips[0], tail=hips[1], parent="root"),
             dict(name="chest", head=nk[0], tail=nk[1], parent="hips", connect=True)]
    for i in range(d.n_neck):
        bones.append(dict(name=f"neck.{i + 1}", head=nk[i + 1], tail=nk[i + 2],
                          parent="chest" if i == 0 else f"neck.{i}", connect=True, up=F))
    bk = S["beak"]

    def ends(spec):                                 # a bill half's base point, tip point and tip radius
        return (spec[0][0], spec[0][-1], spec[1][-1]) if len(spec) == 2 else (spec[0], spec[1], spec[3])

    def bill_part(name, spec, **kw):
        if len(spec) == 2:                          # (points, radii): a curved or hooked bill
            points, radii = spec
            if bk.get("smooth"):                    # a long or deep bill: no lumps at the joints of its path
                points, radii = flow(points), flow(np.c_[radii])[:, 0]
            return shapes.tube(name, [P(p) for p in points], [r * s for r in radii], k_inner=0.004 * s, **kw)
        a, b, r1, r2 = spec                         # (base, tip, base radius, tip radius): a straight one
        return round_cone(name, P(a), P(b), r1 * s, r2 * s, **kw)
    bones += [dict(name="head", head=nk[-1], tail=P(S["head"]), parent=f"neck.{d.n_neck}", connect=True),
              dict(name="beak.upper", head=P(ends(bk["upper"])[0]), tail=P(ends(bk["upper"])[1]), parent="head"),
              dict(name="beak.lower", head=P(ends(bk["lower"])[0]), tail=P(ends(bk["lower"])[1]), parent="head")]
    tl = S["tail"]
    tb = [P(p) for p in tl["base"]]
    bones += [dict(name="tail.1", head=tb[0], tail=tb[1], parent="hips"),
              dict(name="tail.2", head=tb[1], tail=P(tl["centre"][1]), parent="tail.1", connect=True)]
    for side, sg in SIDES:
        m = np.array([sg, 1, 1])
        bones.append(dict(name=f"tail.{side}", head=P(tl["side"][0]) * m, tail=P(tl["side"][1]) * m,
                          parent="tail.1"))

    # wings: spread geometry, and the rotation of each bone that folds it (spread -> rest)
    wg = S["wing"]
    sh = P(wg["shoulder"])

    def spread(p):
        p = P(p)
        return np.array([sh[0] + (p[0] - sh[0]) * ws, p[1], p[2]])
    Lu, Lf, Lh = np.array(wg["bones"]) * s * ws
    Js = dict(upperarm=sh, forearm=sh + X * Lu, hand=sh + X * (Lu + Lf), end=sh + X * (Lu + Lf + Lh))
    fold = {b: pieces.turn_between(X, Y, *wg["fold"][b]) for b in ("upperarm", "forearm", "hand")}
    if "wing_droop" in S:       # on an upright body the folded wing slopes down with it
        fold = {b: rx(-S["wing_droop"]) @ R for b, R in fold.items()}
    Jr = dict(upperarm=sh)
    Jr["forearm"] = sh + fold["upperarm"] @ X * Lu
    Jr["hand"] = Jr["forearm"] + fold["forearm"] @ X * Lf
    Jr["end"] = Jr["hand"] + fold["hand"] @ X * Lh
    # the spread wing's outline, and the pivot of the primary fan just behind the leading edge at the wrist. Folded,
    # each primary sector first turns forward about the pivot until its leading side lies along the wing's leading
    # edge, under the first (widest) sector, so the closed fan shows only the first; then it folds with the hand
    outline = pieces.smooth_loop([spread((x, 0.0, z))[[0, 2]] for x, z in wg["outline"]], 6)
    fan = wg["fan"]
    near = np.abs(outline[:, 0] - Js["hand"][0]) < 0.02 * s
    pivot = np.array([Js["hand"][0], outline[near, 1].max() - fan["pivot_back"] * s])
    pivot3 = np.array([pivot[0], sh[1], pivot[1]])
    fan_a = list(fan["angles"])
    lead_edge = outline[(outline[:, 0] > pivot[0] + 0.03 * s) & (outline[:, 1] > 0)]
    a_lead = float(np.min(np.arctan2(pivot[1] - lead_edge[:, 1], lead_edge[:, 0] - pivot[0])))
    mids = [(max(fan_a[0], a_lead) + fan_a[1]) / 2] + [(fan_a[i] + fan_a[i + 1]) / 2 for i in range(1, len(fan_a) - 1)]
    feathers = []
    for i, mid in enumerate(mids):
        R = fold["hand"] @ ry(-((fan_a[i] - fan["overlap"] - a_lead) if i else 0.0))
        feathers.append(dict(R=R, mid=mid, lo=fan_a[i] - (fan["overlap"] if i else 0.0), hi=fan_a[i + 1],
                             height=sh[1] - (fan["drop"] + i * fan["layer"]) * s,
                             head=Jr["hand"] + fold["hand"] @ (pivot3 - Js["hand"])))
    d.feathers = feathers
    d.wing = ["upperarm", "forearm", "hand", "secondaries"] + [f"primaries.{i + 1}" for i in range(len(feathers))]
    d.unfold = dict(upperarm=fold["upperarm"].T, forearm=fold["forearm"].T, hand=fold["hand"].T,
                    secondaries=fold["forearm"].T)
    sec_head = (Jr["forearm"] + Jr["hand"]) / 2
    wing_bones = dict(
        upperarm=(Jr["upperarm"], Jr["forearm"], "chest"), forearm=(Jr["forearm"], Jr["hand"], "upperarm"),
        hand=(Jr["hand"], Jr["end"], "forearm"),
        secondaries=(sec_head, sec_head + fold["forearm"] @ -Z * 0.06 * s, "forearm"))
    for i, fe in enumerate(feathers):
        d.unfold[f"primaries.{i + 1}"] = fe["R"].T
        u = np.array([math.cos(fe["mid"]), 0, -math.sin(fe["mid"])])
        wing_bones[f"primaries.{i + 1}"] = (fe["head"], fe["head"] + fe["R"] @ u * 0.1 * s, "hand")
    d.wing_rest = {b: (h, t) for b, (h, t, _) in wing_bones.items()}
    for side, sg in SIDES:
        m = np.array([sg, 1, 1])
        for b in d.wing:
            h, t, parent = wing_bones[b]
            bones.append(dict(name=f"{b}.{side}", head=h * m, tail=t * m,
                              parent=parent if parent == "chest" else f"{parent}.{side}",
                              connect=b in ("forearm", "hand")))
    lg = S["leg"]
    joints = [P(lg[k]) for k in ("hip", "knee", "ankle", "foot")] + [P(lg["toes"][0][0])]
    for side, sg in SIDES:
        m = np.array([sg, 1, 1])
        for i, b in enumerate(LEG):
            bones.append(dict(name=f"{b}.{side}", head=joints[i] * m, tail=joints[i + 1] * m,
                              parent="hips" if i == 0 else f"{LEG[i - 1]}.{side}", connect=i > 0,
                              up=F if i < 3 else None))
    d.bones = bones
    d.bone_names = [b["name"] for b in bones]

    # the moulded body ---------------------------------------------------------
    spine = Chain([hips[0], hips[1], nk[1]], ["hips", "chest"], 0.03 * s)
    neck_chain = Chain(nk, ["chest"] + [f"neck.{i + 1}" for i in range(d.n_neck)], 0.015 * s)
    body = []
    for name, c, r, pitch, k in S["body"]:
        axes = np.array([X, [0, math.cos(pitch), -math.sin(pitch)], [0, math.sin(pitch), math.cos(pitch)]])
        bind = {"head": 1} if name == "head" else neck_chain if name == "neck" else \
            {"hips": 1} if name == "belly" else spine
        body.append(ellipsoid(name, P(c), np.asarray(r) * s, axes=axes, k=k * s, bind=bind))
    ra, rb, r1, r2 = S["rump"]
    body.append(round_cone("rump", P(ra), P(rb), r1 * s, r2 * s, k=0.03 * s, bind={"hips": 0.6, "tail.1": 0.4}))
    if S.get("crest"):
        points, radii, k = S["crest"]
        body.append(shapes.tube("crest", [P(p) for p in points], [r * s for r in radii], squash=(0.72, 1.0),
                                k_inner=0.01 * s, k=k * s, bind={"head": 1}))
    d.head_part = body[[p.name for p in body].index("head")]

    def hood(p):
        x, y, z = p[:, 0] / s, p[:, 1] / s, p[:, 2] / s
        b0, b1, b2 = S["hood"]
        return (b0 + b1 * z + b2 * x * x - y) * s

    def band(p):
        y, z = p[:, 1] / s, p[:, 2] / s
        c0, c1, h = S["band"]
        return (np.abs(y - (c0 + c1 * z)) - h) * s

    def painted(specs):
        size, tol = S.get("paint", (0.004, 0.0012))         # how finely the zones' curved edges are cut
        def around_eye(z):                                  # eye=k: a ball k eye-radii round the eye
            if "eye" not in z:
                return z
            at = shapes.project([d.head_part], np.asarray(S["eye"]["at"], float)[None, :] * s, 8)[0] / s
            return dict(z, ball=(at, z["eye"] * S["eye"]["r"]))
        return [(pal[z["c"]], zone_field(around_eye(z), s), *(np.array(z.get("paint", (size, tol))) * s))
                for z in specs]
    back = None
    if "back_marks" in S:
        colour, w, strokes = S["back_marks"]
        lines = [np.array(line) * s for line in strokes]
        lines += [line * (-1, 1) for line in lines if abs(line[:, 0]).max() > 0]          # both sides
        back = (rx(-math.pi / 2), np.zeros(3), [(pal[colour], stroke(line, w * s), 0) for line in lines],
                0.0008 * s, (1.0,))
    groups = [dict(name="body", parts=body, grid=S["body_grid"] * s, tris=S["body_tris"], mat=pal["body"],
                   zones=painted(S["zones"]) if "zones" in S else [(pal["dark"], hood), (pal["band"], band)],
                   sigma=S["sigma"] * s, decals=back)]

    # wing pieces: drawn spread, moved into the rest pose by their bone's fold ---------------------------------
    def both_sides(parts, R, t, bone):
        L = [moved(p, R, t, name=p.name + ".L", bind={bone + ".L": 1}) for p in parts]
        return L + [mirrored(p, p.name[:-2] + ".R", {bone + ".R": 1}) for p in L]
    # every piece is the same flat blade (thick along the leading edge, thin at the trailing edge and the tip) cut
    # to its own part of the outline, with scallops notched into the trailing edge
    zl, zt = outline[:, 1].max(), outline[:, 1].min()
    x_tip = outline[:, 0].max()
    t_lead, t_trail, t_tip = np.array(wg["thickness"]) * s

    def half_t(x, z):
        f = np.sqrt(np.clip((z - zt) / (zl - zt), 0, 1))
        taper = np.clip((x - pivot[0]) / (x_tip - pivot[0]), 0, 1)
        return (t_trail + (t_lead - t_trail) * f) * (1 - taper) + t_tip * taper

    def edge(start, direction):
        """Where a ray from inside the outline leaves it."""
        for r in np.arange(0, 0.5 * s, 0.0005 * s):
            q = np.asarray(start) + r * np.asarray(direction)
            if pieces.polygon_distance(q[None, :], outline)[0] > 0:
                return q
        return q
    nr = wg["notch_r"] * s
    notches = []
    for ang in fan_a[1:-1]:
        u = np.array([math.cos(ang), -math.sin(ang)])
        notches.append(edge(pivot, u) + u * 0.5 * nr)
    for x in wg["notches"]:
        notches.append(edge((spread((x, 0, 0))[0], 0.0), (0, -1.0)) + np.array([0, -0.5 * nr]))

    def cut(region, notches=notches):
        def f(x, z):
            dd = region(x, z)
            for nx, nz in notches:
                dd = np.maximum(dd, nr - np.hypot(x - nx, z - nz))
            return dd
        return f
    off, rad, zc = wg["inner_cut"]
    cut_c = np.array([Js["hand"][0] + (off - rad) * s, zc * s])
    conform = wg.get("conform")
    # the inner wing may reach further back than the outer one (inner_chord), easing off toward the wrist: the outer
    # feathers, which must hide inside the body when folded, stay as they are
    inner_outline = outline
    if wg.get("inner_chord", 1.0) != 1.0:
        k = 1.0 + (wg["inner_chord"] - 1.0) * np.clip((Js["hand"][0] + 0.02 * s - outline[:, 0]) / (0.04 * s), 0, 1)
        inner_outline = np.c_[outline[:, 0], sh[2] + (outline[:, 1] - sh[2]) * np.where(outline[:, 1] < sh[2], k, 1.0)]
    if conform:
        # how far to lift each point of the spread wing off its plane so that the folded inner wing lies on the flank
        both = np.concatenate([outline, inner_outline])
        lo2, hi2 = both.min(0) - 0.02 * s, both.max(0) + 0.02 * s
        gx, gz = np.linspace(lo2[0], hi2[0], 90), np.linspace(lo2[1], hi2[1], 90)
        GX, GZ = np.meshgrid(gx, gz, indexing="ij")
        flat = np.c_[GX.ravel(), np.full(GX.size, sh[1]), GZ.ravel()]
        q = (flat - Js["forearm"]) @ fold["forearm"].T + Jr["forearm"]
        a, b = np.zeros(len(q)), np.full(len(q), 0.2 * s)          # bisect for the body's side surface beside q
        for _ in range(24):
            m_ = (a + b) / 2
            inside = shapes.field(body, np.c_[m_, q[:, 1], q[:, 2]]) < 0
            a, b = np.where(inside, m_, a), np.where(inside, b, m_)
        out = q[:, 0] - (a + half_t(flat[:, 0], flat[:, 2]) - conform["embed"] * s)
        H = (-np.clip(out, -0.012 * s, 0.075 * s) * conform["k"] / (fold["forearm"] @ Y)[0]).reshape(GX.shape)
        for _ in range(6):
            E = np.pad(H, 1, mode="edge")
            H = (E[:-2, 1:-1] + E[2:, 1:-1] + E[1:-1, :-2] + E[1:-1, 2:] + 4 * H) / 8
        wrist_x = Js["hand"][0]
        # toward the wrist the wing bends less: the outer wing starts from this shape, and its two hidden halves must
        # not cross the middle of the body (their skin would blend)
        near = np.clip((GX - sh[0]) / (wrist_x - sh[0]), 0, 1)
        H = np.maximum(H, -(0.018 + 0.06 * (1 - near)) * s)
        log(f"conform: lift at the wrist {H[np.argmin(abs(gx - wrist_x))].min() / s:.3f}..{H.max() / s:.3f}")

        def lift_at(x, z):
            u = np.clip((np.minimum(x, wrist_x) - gx[0]) / (gx[1] - gx[0]), 0, len(gx) - 1.001)
            v = np.clip((z - gz[0]) / (gz[1] - gz[0]), 0, len(gz) - 1.001)
            i, j = u.astype(int), v.astype(int)
            u, v = u - i, v - j
            return (H[i, j] * (1 - u) * (1 - v) + H[i + 1, j] * u * (1 - v) + H[i, j + 1] * (1 - u) * v
                    + H[i + 1, j + 1] * u * v)

    def cambered(part):
        """The wing arched across its chord (k per preset metre, about the height z = mid): folded, it wraps the body.
        With conform, shaped to the body instead."""
        if conform:
            lo, hi = part.bbox
            flat_fn = part.fn

            def fn(p):
                p = p.copy()
                p[:, 1] -= lift_at(p[:, 0], p[:, 2])
                return flat_fn(p)
            part.fn = fn
            part.bbox = (lo + (0, min(H.min(), 0), 0), hi + (0, max(H.max(), 0), 0))
            return part
        if "camber" not in wg:
            return part
        k, mid = wg["camber"][0] / s, wg["camber"][1] * s
        lo, hi = part.bbox
        drop = k * max((lo[2] - mid) ** 2, (hi[2] - mid) ** 2)
        fn0 = part.fn
        part.fn = lambda p: fn0(p + np.c_[np.zeros(len(p)), k * (p[:, 2] - mid) ** 2, np.zeros(len(p))])
        part.bbox = (np.array([lo[0], lo[1] - drop, lo[2]]), np.array(hi))
        return part
    inner = cambered(pieces.blade("wing.inner", inner_outline, sh[1], half_t, cut_round=0.009 * s,
                                  region=cut(lambda x, z: np.hypot(x - cut_c[0], z - cut_c[1]) - rad * s,
                                             [] if conform else notches)))
    t_inner = Jr["forearm"] - fold["forearm"] @ Js["forearm"]
    wing_groups = [("wing.inner", both_sides([inner], fold["forearm"], t_inner, "secondaries"), wg["tris"][0],
                    fold["forearm"], t_inner)]

    def wedge(lo, hi):
        clo, slo, chi, shi = math.cos(lo), math.sin(lo), math.cos(hi), math.sin(hi)
        return lambda x, z: np.maximum(clo * (z - pivot[1]) + slo * (x - pivot[0]),
                                       -(chi * (z - pivot[1]) + shi * (x - pivot[0])))
    hidden, top = [], 1e9
    for i, fe in enumerate(feathers):
        if conform:
            # folded, the sector lies inside the body: turn it (down from straight back) to where least shows
            pts = []
            for ang in np.linspace(fe["lo"], fe["hi"], 5):
                to = edge(pivot, (math.cos(ang), -math.sin(ang)))
                pts += [pivot + (to - pivot) * f for f in np.linspace(0, 1, 9)]
            pts = np.array(pts)
            local = np.c_[pts[:, 0], sh[1] + lift_at(pts[:, 0], pts[:, 1]), pts[:, 1]] - pivot3
            u = (math.cos(fe["mid"]), 0, -math.sin(fe["mid"]))
        if conform and i == 0 and not S.get("hide_tip"):
            # the first sector is the folded wing's back tip: on the flank, reaching past the inner wing toward the
            # tail. Its bone head may move (delta): the rest pose is then q = R (p - pivot) + head, with the spread
            # point `pivot` that the hand's fold carries to that head, so the spread wing does not change
            back_z = ((np.c_[outline[:, 0], np.full(len(outline), sh[1]), outline[:, 1]] - Js["forearm"])
                      @ fold["forearm"].T + Jr["forearm"])[outline[:, 0] < Js["hand"][0], 2].min()
            ty, tz = (S["body"][0][1][1] - 0.012) * s, back_z - conform.get("back", 0.042) * s
            lo_, hi_ = 0.0, 0.2 * s
            for _ in range(24):
                m_ = (lo_ + hi_) / 2
                lo_, hi_ = (m_, hi_) if shapes.field(body, np.array([[m_, ty, tz]]))[0] < 0 else (lo_, m_)
            target = np.array([max(lo_, 0.016 * s) + 0.002 * s, ty, tz])
            radius = np.linalg.norm(pts - pivot, axis=1)
            far, tip = radius > 0.55 * radius.max(), int(np.argmax(radius))
            want = half_t(pts[:, 0], pts[:, 1]) - conform["embed"] * s
            best = None
            top = 1e9                   # with long wings the tip must also stay under the folded inner wing's top
            if wg.get("slide_in"):
                rim = np.c_[inner_outline[:, 0], np.full(len(inner_outline), sh[1]), inner_outline[:, 1]]
                rim = rim[rim[:, 0] < Js["hand"][0]]
                top = ((rim - Js["forearm"]) @ fold["forearm"].T + Jr["forearm"])[:, 1].max() - 0.01 * s
            for yaw in np.linspace(-0.1, 0.9, 11):
                for pitch in np.linspace(-0.3, 0.7, 11):
                    dr = (-math.sin(yaw) * math.cos(pitch), -math.sin(pitch), -math.cos(yaw) * math.cos(pitch))
                    for flip in (1.0, -1.0):
                        R = pieces.turn_between(u, Y, dr, (flip * math.cos(yaw), 0, -flip * math.sin(yaw)))
                        delta = np.linalg.pinv(np.eye(3) - R @ fold["hand"].T, rcond=1e-2) @ (target - fe["head"]
                                                                                              - R @ local[tip])
                        q = (local - fold["hand"].T @ delta) @ R.T + fe["head"] + delta
                        off = shapes.field(body, q) - want
                        score = (np.abs(off[far]).mean() + np.maximum(off, 0).max() + np.maximum(off, 0).mean()
                                 + 0.5 * np.linalg.norm(q[tip] - target) + max(q[:, 1].max() - top, 0.0))
                        if best is None or score < best[0]:
                            best = (score, R, delta)
            score, R, delta = best
            q = (local - fold["hand"].T @ delta) @ R.T + fe["head"] + delta
            log(f"folded tip: stands {np.maximum(shapes.field(body, q) - want, 0).max() / s * 1000:.0f} preset mm off the "
                f"flank, point {np.linalg.norm(q[tip] - target) / s * 1000:.0f} mm from its target")
            fe["R"], fe["pivot"] = R, pivot3 + fold["hand"].T @ delta
            fe["head"] = fe["head"] + delta
            d.unfold["primaries.1"] = R.T
            for side, sg in SIDES:
                m_ = np.array([sg, 1, 1])
                bone = next(x for x in bones if x["name"] == f"primaries.1.{side}")
                bone["head"], bone["tail"] = fe["head"] * m_, (fe["head"] + R @ np.array(u) * 0.1 * s) * m_
            d.wing_rest["primaries.1"] = (fe["head"], fe["head"] + R @ np.array(u) * 0.1 * s)
        elif conform:
            turns = [pieces.turn_between(u, Y, (lean, -math.sin(a), -math.cos(a)), (math.cos(roll), math.sin(roll), 0))
                     for a in np.linspace(-0.8, 2.4, 33) for lean in (-0.5, -0.25, 0.0)
                     for roll in (0.0, 0.7, 1.4, -0.7)]
            out = [shapes.field(body, local @ R.T + fe["head"]).max() for R in turns]
            fe["R"] = turns[int(np.argmin(out))]
            d.unfold[f"primaries.{i + 1}"] = fe["R"].T
            hidden.append(min(out) / s * 1000)
            if wg.get("slide_in") and min(out) > -0.008 * s:
                # a long wing: a feather that no turn hides may also slide toward the middle of the body (its bone head
                # moves, and the spread point it turns about with it, so the spread wing does not change)
                back_hand, middle = fold["hand"].T, np.array(S["body"][0][1]) * s
                best = None
                more = [pieces.turn_between(u, Y, (lean, -math.sin(a), -math.cos(a)), (math.cos(roll), math.sin(roll), 0))
                        for a in np.linspace(-0.8, 2.4, 17) for lean in (0.25, 0.5) for roll in (0.0, 0.7, -0.7, 2.1, -2.1)]
                aims = [middle + np.array([0, dy, dz]) * s for dy in (0.0, 0.02, -0.015) for dz in (0.0, 0.025, -0.02)]
                for R, aim in ((R, aim) for R in turns + more for aim in aims):
                    delta = np.linalg.pinv(np.eye(3) - R @ back_hand, rcond=1e-2) @ (aim - R @ local.mean(0)
                                                                                     - fe["head"])
                    q = (local - back_hand @ delta) @ R.T + fe["head"] + delta
                    worst = shapes.field(body, q).max()
                    score = max(worst + 0.008 * s, 0.0) + 0.05 * np.linalg.norm(delta) + max(q[:, 1].max() - top, 0.0)
                    if best is None or score < best[0]:
                        best = (score, worst, R, delta)
                _, worst, R, delta = best
                if worst < min(out):
                    fe["R"], fe["pivot"], fe["head"] = R, pivot3 + back_hand @ delta, fe["head"] + delta
                    d.unfold[f"primaries.{i + 1}"] = R.T
                    for side, sg in SIDES:
                        bone = next(x for x in bones if x["name"] == f"primaries.{i + 1}.{side}")
                        m_ = np.array([sg, 1, 1])
                        bone["head"] = fe["head"] * m_
                        bone["tail"] = (fe["head"] + R @ np.array(u) * 0.1 * s) * m_
                    d.wing_rest[f"primaries.{i + 1}"] = (fe["head"], fe["head"] + R @ np.array(u) * 0.1 * s)
                    log(f"feather {i + 1} slid {np.linalg.norm(delta) / s * 1000:.0f} preset mm in, now "
                        f"{worst / s * 1000:.0f} mm outside")
        region = wedge(fe["lo"], fe["hi"])
        if i == 0 and wg.get("slide_in") and not S.get("hide_tip"):
            # the inner wing covers the pivot; trim the folded tip's root there, which would poke through the paddle
            region = lambda x, z, w=region: np.maximum(w(x, z), wg["tip_trim"] * s * ws - np.hypot(x - pivot[0], z - pivot[1]))
        part = cambered(pieces.blade(f"wing.primary.{i + 1}", outline, fe["height"], half_t, cut_round=0.004 * s,
                                     region=cut(region)))
        t_fe = fe["head"] - fe["R"] @ fe.get("pivot", pivot3)
        wing_groups.append((f"wing.primary.{i + 1}", both_sides([part], fe["R"], t_fe, f"primaries.{i + 1}"),
                            wg["tris"][1], fe["R"], t_fe))

    if hidden:
        log("hidden feathers, furthest point outside the body (preset mm): " + ", ".join(f"{v:.0f}" for v in hidden))

    on_bar, cuts = None, []
    if wg["bars"]:
        # the bars go on the outer face of the folded inner wing only
        c_rest = Jr["forearm"] + fold["forearm"] @ (np.array([(outline[:, 0].min() + Js["hand"][0]) / 2, sh[1],
                                                              (zl + zt) / 2]) - Js["forearm"])
        n_rest = fold["forearm"] @ Y

        # each bar is a straight band across the folded wing, seen from the side. Its two edges and the face are planes,
        # so the mesh is cut exactly along them (linear fields cut exactly) and the triangles between are painted
        def outer(p):
            return (p * np.c_[np.sign(p[:, 0]), np.ones((len(p), 2))] - c_rest) @ n_rest

        def across(a, b):
            a, b = np.array(a) * s, np.array(b) * s
            n = np.array([a[1] - b[1], b[0] - a[0]]) / np.linalg.norm(b - a)     # normal of the bar's line in (z, y)
            return lambda p: (p[:, [2, 1]] - a) @ n
        lines = [across(a, b) for a, b in wg["bars"]]
        w = wg["bar_w"] * s
        cuts = [lambda p: -outer(p)] + [fn for f in lines for fn in (lambda p, f=f: f(p) - w, lambda p, f=f: -f(p) - w)]

        def on_bar(c):
            return (outer(c) > 0) & np.any([np.abs(f(c)) < w for f in lines], axis=0)

    # wing marks, drawn on the spread wing and carried into the rest pose by each piece's own transform, so they hold
    # together both folded and spread. Marks are given in preset metres: x before the span stretch, z from the shoulder
    shx, shz = wg["shoulder"][0], wg["shoulder"][2]

    marks = []
    for k, mk in enumerate(S.get("marks", [])):
        parts = []
        for line in mk["lines"]:
            line = np.asarray(line, float)
            line = np.c_[shx + (line[:, 0] - shx) * ws, shz + line[:, 1]] * s
            parts += stroke(line, mk["w"] * s, mk.get("scallop", 0.0) * s, mk.get("cap", 5))
        marks.append((pal[mk["c"]], parts, k))
    for name, parts, tris, R, t in wing_groups:
        zones = [(pal["black"], on_bar, cuts)] if name == "wing.inner" and wg["bars"] else []
        mat = pal[S.get("wing_mat", "body")]
        if "flight" in S:               # the primaries, and the inner wing behind a line, in the flight feathers' colour
            # a list of (colour, line) gives bands: each paints behind its own line, over the ones before
            bands = S["flight"] if isinstance(S["flight"], list) else [S["flight"]]
            # flight_trailing: the primaries are cut along the lines too, rather than coloured whole
            cut_here = name == "wing.inner" or S.get("flight_trailing")
            if not cut_here:
                mat = pal[bands[-1][0]]
            for colour, line in bands if cut_here else []:
                a, b = (np.array([shx + (x - shx) * ws, shz + z]) * s for x, z in line)
                n = np.array([a[1] - b[1], b[0] - a[0]]) / np.linalg.norm(b - a)
                n = n if n[1] >= 0 else -n                                   # toward the leading side

                def ahead(p, R=R, t=t, a=a, n=n):   # linear in the rest pose, so the mesh is cut exactly along it
                    return (((p - t) @ R)[:, [0, 2]] - a) @ n
                zones.append((pal[colour], lambda p, ahead=ahead: ahead(p) < 0, [ahead]))
        groups.append(dict(name=name, parts=parts, grid=wg["grid"] * s, tris=tris, mat=mat,
                           zones=zones, sigma=S["sigma"] * s, decals=None,
                           under=(pal[S["under"]], R) if "under" in S else None))
        if conform:
            # the folded halves overlap inside the body, so mesh and skin the left one and mirror it
            groups[-1].update(parts=parts[:1], tris=tris // 2, mirror=True)
            here = [mk for mk, spec in zip(marks, S.get("marks", [])) if name == "wing.inner" or spec.get("all")]
            if here:
                groups[-1]["decals"] = (R, t, here, 0.0006 * s, (1.0,))

    # tail feather groups ----------------------------------------------------------------------------------
    a, b, r1, r2 = tl["centre"]
    centre = [round_cone("tail.centre", P(a), P(b), r1 * s, r2 * s, squash=tl["squash"], bind={"tail.2": 1})]
    a, b, r1, r2 = tl["side"]
    sides = []
    for side, sg in SIDES:
        m = np.array([sg, 1, 1])
        sides.append(round_cone(f"tail.side.{side}", P(a) * m, P(b) * m, r1 * s, r2 * s, squash=tl["squash"],
                                bind={f"tail.{side}": 1}))

    def tail_band(p):
        return p[:, 2] - tl["band"] * s
    tail_zones = ([(pal["black"], tail_band)] if tl.get("band") is not None else []) + painted(tl.get("zones", []))
    if "tip" in tl:
        colour, zt_ = tl["tip"]
        tail_zones.append((pal[colour], lambda p: p[:, 2] < zt_ * s, [lambda p: p[:, 2] - zt_ * s]))
    tail_decals = None
    if "bars" in tl:
        colour, bars = tl["bars"]
        tail_decals = (np.eye(3), np.zeros(3), [(pal[colour], stroke(np.array([(-0.06, z), (0.06, z)]) * s, w * s), 0)
                                                for z, w in bars], 0.0007 * s, (1.0,))
    tail_groups = (("tail.centre", centre, tl["tris"][0]), ("tail.sides", sides, tl["tris"][1]))
    if "web" in tl:                     # one fan: the three blended into one surface, so only the notch shows
        for part in sides:
            part.k = tl["web"] * s
        tail_groups = (("tail", centre + sides, sum(tl["tris"])),)
    for name, parts, tris in tail_groups:
        groups.append(dict(name=name, parts=parts, grid=tl["grid"] * s, tris=tris, mat=pal[S.get("tail_mat", "dark")],
                           zones=tail_zones, sigma=S["sigma"] * s, decals=tail_decals,
                           under=(pal[S["under"]], np.eye(3)) if "under" in S else None))

    # legs: the tarsus and the four toes (three forward, one back) -----------------------------------------------
    legs = []
    for side, sg in SIDES:
        m = np.array([sg, 1, 1])
        legs.append(round_cone(f"tarsus.{side}", P(lg["ankle"]) * m, P(lg["foot"]) * m, lg["r"][0] * s,
                               lg["r"][1] * s, bind={f"foot.{side}": 1}))
        for i, (tip, r) in enumerate(lg["toes"]):
            legs.append(round_cone(f"toe.{i + 1}.{side}", P(lg["foot"]) * m, P(tip) * m, r * s, r * 0.92 * s,
                                   k=0.006 * s, bind={f"toe.{side}": 1}))
    if "trousers" in S:                 # (colour, radius at the ankle, radius below, how far down the tarsus)
        colour, r1, r2, h = S["trousers"]
        cuffs = []
        for side, sg in SIDES:
            m = np.array([sg, 1, 1])
            a, f = P(lg["ankle"]) * m, P(lg["foot"]) * m
            cuffs.append(round_cone(f"trouser.{side}", a, a + (f - a) * h, r1 * s, r2 * s, bind={f"foot.{side}": 1}))
        groups.append(dict(name="trousers", parts=cuffs, grid=lg["grid"] * s, tris=300, mat=pal[colour], zones=[],
                           sigma=0.004 * s))
    leg_mat = pal[S.get("leg_mat", "legs")]
    groups.append(dict(name="legs", parts=legs, grid=lg["grid"] * s, tris=lg["tris"], mat=leg_mat, zones=[],
                       sigma=0.004 * s))

    # bill: upper with the cere, lower ----------------------------------------------------------------------------
    upper = [bill_part("bill.upper", bk["upper"], squash=bk.get("squash", (0.9, 1.0)), bind={"beak.upper": 1})]
    upper_zones = []
    if "cere" in bk:
        cere = ellipsoid("cere", P(bk["cere"][0]), np.asarray(bk["cere"][1]) * s, k=0.004 * s, bind={"beak.upper": 1})
        upper.append(cere)
        upper_zones.append((pal["cere"], lambda p: cere.fn(p) - 0.0015 * s))
    lower = [bill_part("bill.lower", bk["lower"], squash=bk.get("lower_squash", (0.85, 0.75)),
                       bind={"beak.lower": 1})]
    marked = painted(bk["zones"]) if "zones" in bk else []
    lower_mat = pal[bk["lower_colour"]] if "lower_colour" in bk else d.mat["bill"]
    groups.append(dict(name="bill.upper", parts=upper, grid=bk["grid"] * s, tris=bk["tris"][0], mat=d.mat["bill"],
                       zones=upper_zones + marked, sigma=0.003 * s))
    groups.append(dict(name="bill.lower", parts=lower, grid=bk["grid"] * s, tris=bk["tris"][1], mat=lower_mat,
                       zones=marked, sigma=0.003 * s))
    if "plumes" in S:                   # (colour, [(points, radii), ...], squash): separate feathers on the head
        colour, quills, squash = S["plumes"]
        parts = [shapes.tube(f"plume.{i + 1}", [P(p) for p in flow(points)],
                             [r * s for r in flow(np.c_[radii])[:, 0]], squash=squash,
                             k_inner=0.006 * s, k=0.0015 * s, bind={"head": 1}) for i, (points, radii) in enumerate(quills)]
        groups.append(dict(name="plumes", parts=parts, grid=0.0011 * s, tris=1500, mat=pal[colour], zones=[],
                           sigma=0.003 * s))
    if "rim" in S:                      # (colour, [(x, y) down one side of the face], radius): a moulded ridge
        colour, half, r = S["rim"]
        loop = np.array(half + [(-x, y) for x, y in half[-2:0:-1]], float)
        loop = pieces.smooth_loop(loop, 5) * s
        lo = np.full(len(loop), S["head"][2] * s - 0.046 * s)
        hi = lo + 0.2 * s
        for _ in range(30):             # the foremost point of the body behind each point of the outline
            mid = (lo + hi) / 2
            inside = shapes.field(body, np.c_[loop, mid]) < 0
            lo, hi = np.where(inside, mid, lo), np.where(inside, hi, mid)
        pts = list(np.c_[loop, lo])
        ridge = shapes.tube("rim", pts + pts[:1], [r * s] * (len(pts) + 1), bind={"head": 1})
        groups.append(dict(name="rim", parts=[ridge], grid=0.0012 * s, tris=1100, mat=pal[colour], zones=[],
                           sigma=0.003 * s))
    d.groups = groups
    d.paw_y = P(lg["foot"])[1]
    d.toe_tips = [(P(tip) - P(lg["foot"]), r * 0.92 * s) for tip, r in lg["toes"]]
    d.bill_tip = P(ends(bk["upper"])[1]) + np.array([0, 0, ends(bk["upper"])[2] * s])
    d.bill_probe = [(P(p), r * s) for p, r in zip(*bk["upper"])] if len(bk["upper"]) == 2 else [(d.bill_tip, 0.0)]
    d.head_centre = P(S["body"][-1][1])
    return d


# ---------------------------------------------------------------- build

class Model:
    pass


def build(plan, with_outline=False):
    t0 = time.time()
    if with_outline:
        log("the bird generator makes no toon outline (Gate 1): ignoring --outline on")
    d = design(plan)
    S, s = d.S, d.s
    sid = plan["id"]
    coll = bpy.data.collections.new(sid)
    bpy.context.scene.collection.children.link(coll)
    names = d.bone_names
    Vs, Fs, Ms, Ns, Ws = [], [], [], [], []
    nv = 0
    for g in d.groups:
        V, F = shapes.body_mesh(g["parts"], g["grid"], g["tris"])
        M = np.full(len(F), g["mat"], dtype=np.int64)
        parts = g["parts"]
        proj = lambda q, parts=parts: shapes.project(parts, q, 2)           # noqa: E731
        # zones bounded by planes (stripes thinner than the mesh): cut along each plane first, which is exact for a linear
        # field (cutting paints one side in the base colour, so it comes before any colouring)
        for zone in g["zones"]:
            if len(zone) == 3:
                for cut in zone[2]:
                    V, F, M = patterns.paint(V, F, M, cut(V), g["mat"], project=proj)
        for zone in g["zones"]:
            mat, fn = zone[:2]
            if len(zone) == 3:
                M[fn(V[F].mean(1))] = mat
            else:
                if len(zone) > 3:
                    # curved edges: split the triangles the zone's edge passes through before cutting them
                    V, F, M = refine(V, F, M, fn, proj, min_len=zone[2], tol=zone[3])
                    V, F, M = crisp(V, F, M, fn, proj, 1.6 * zone[2])
                V, F, M = patterns.paint(V, F, M, fn(V), mat, project=proj)
        if g.get("under"):              # faces looking down in the spread wing
            mat, R = g["under"]
            fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
            M[(fn @ R)[:, 1] < -0.35 * np.linalg.norm(fn, axis=1)] = mat
        if g.get("decals"):
            V, F, M = lay_decals(V, F, M, *g["decals"])
        N = shapes.normals(parts, V)
        W = rig.skin(parts, V, names, g["sigma"])
        if g.get("mirror"):
            m_ = np.array([-1.0, 1.0, 1.0])
            other = {".L": ".R", ".R": ".L"}
            swap = [names.index(n[:-2] + other[n[-2:]]) if n[-2:] in other else i for i, n in enumerate(names)]
            F = np.concatenate([F, F[:, ::-1] + len(V)])
            V, N = np.concatenate([V, V * m_]), np.concatenate([N, N * m_])
            M, W = np.concatenate([M, M]), np.concatenate([W, W[:, swap]])
        log(f"{g['name']}: {len(F)} triangles")
        Vs.append(V)
        Fs.append(F + nv)
        Ms.append(M)
        Ns.append(N)
        Ws.append(W)
        nv += len(V)

    # eyes: inserted glossy domes with a painted highlight
    e = S["eye"]
    head = [d.head_part]
    for side in (1, -1):
        at = np.array(e["at"]) * np.array([side, 1, 1]) * s
        surf = shapes.project(head, at[None, :], 8)[0]
        n = shapes.normals(head, surf[None, :])[0]
        c = surf - n * e["r"] * s * e["sink"]
        hl = np.array(e["highlight"], float) * np.array([side, 1, 1])
        hl /= np.linalg.norm(hl)
        rings, segments = (9, 20) if e.get("crisp") else (11, 24)
        Ve, Fe, Ne = shapes.dome(c, e["r"] * s, n, rings=rings, segments=segments, extent=2.0)
        Me = np.full(len(Fe), d.mat["eye"])
        Ve, Fe, Me = patterns.paint(Ve, Fe, Me, math.cos(e["cap"]) - ((Ve - c) / (e["r"] * s)) @ hl,
                                    d.mat["highlight"])
        if e.get("crisp"):
            cap = lambda p, c=c, hl=hl: math.cos(e["cap"]) - ((p - c) / (e["r"] * s)) @ hl       # noqa: E731
            ball = lambda p, c=c: c + (p - c) * e["r"] * s / np.linalg.norm(p - c, axis=1, keepdims=True)  # noqa: E731
            Ve, Fe, Me = crisp(Ve, Fe, np.where(cap(Ve[Fe].mean(1)) < 0, d.mat["highlight"], d.mat["eye"]), cap, ball,
                               0.15 * e["r"] * s)
            Ve, Fe, Me = patterns.paint(Ve, Fe, Me, cap(Ve), d.mat["highlight"], project=ball)
        Ne = np.concatenate([Ne, (Ve[len(Ne):] - c) / (e["r"] * s)])
        We = np.zeros((len(Ve), len(names)))
        We[:, names.index("head")] = 1
        Vs.append(Ve)
        Fs.append(Fe + nv)
        Ms.append(Me)
        Ns.append(Ne / np.linalg.norm(Ne, axis=1, keepdims=True))
        Ws.append(We)
        nv += len(Ve)
    V_all, F_all, M_all, N_all = (np.concatenate(a) for a in (Vs, Fs, Ms, Ns))
    hexes = [c["hex"] for c in plan["colours"]]
    keys = sorted(S["palette"], key=S["palette"].get)
    mats = [materials.vinyl(f"{sid}.{k}", hexes[S["palette"][k]]) for k in keys]
    mats += [materials.satin(f"{sid}.bill", hexes[S["palette"][S.get("bill_colour", "black")]]),
             materials.eye(f"{sid}.eye"),
             materials.vinyl(f"{sid}.eye.highlight", "#ffffff")]
    body = shapes.mesh_object(f"{sid}.body", V_all, F_all, M_all, N_all, mats, coll)
    arm = rig.make_armature(sid, d.bones, coll)
    W_bound = rig.bind(body, arm, np.concatenate(Ws), names)
    log(f"mesh and rig built in {time.time() - t0:.1f} s: {len(F_all)} triangles")

    m = Model()
    m.design, m.armature, m.body, m.outline, m.meshes = d, arm, body, None, [body]
    m.rest_V = V_all
    m.weights = W_bound
    m.planted = {"Idle": None}        # clip -> {side: frames a foot is planted}; None: both feet, every frame
    m.speeds = {}
    m.actions = {}
    make_clips(m)
    log(f"{sid} built in {time.time() - t0:.1f} s")
    return m


# ---------------------------------------------------------------- posing

def wing_rotations(d, w):
    """Rotation (animal space, relative to rest) of each left-wing bone. w: dict(kind="folded", lift) turns the folded
    wing out from the body about the shoulder; otherwise the wing is spread, then flap (up +) and sweep (back +) at the
    shoulder, elbow and wrist (back +), twist (leading edge down +), fan_s (secondaries back +) and fan_p (the primary
    fan opened further, + spreads it, - closes it)."""
    if w.get("kind") == "folded":
        R = rz(w.get("lift", 0.0))
        return {b: R for b in d.wing}
    G = d.unfold
    Qs = rz(w.get("flap", 0.0)) @ ry(w.get("sweep", 0.0))
    Qe = Qs @ ry(w.get("elbow", 0.0))
    Qw = Qe @ ry(w.get("wrist", 0.0)) @ rx(w.get("twist", 0.0))
    out = dict(upperarm=Qs @ G["upperarm"], forearm=Qe @ G["forearm"], hand=Qw @ G["hand"],
               secondaries=Qe @ ry(w.get("fan_s", 0.0)) @ G["forearm"])
    n = len(d.feathers)
    for i in range(n):
        out[f"primaries.{i + 1}"] = Qw @ ry(w.get("fan_p", 0.0) * i / max(1, n - 1)) @ G[f"primaries.{i + 1}"]
    return out


class Poser:
    def __init__(self, m):
        self.m, self.d = m, m.design
        sk = self.skel = anim.Skeleton(m.armature)
        self.rest = {}
        for side, _ in SIDES:
            up, lo, ft, toe = (f"{b}.{side}" for b in LEG)
            A, B, C = sk.rest_head(up), sk.rest_head(lo), sk.rest_head(ft)
            D, E = sk.rest_head(toe), sk.rest_tail(toe)
            ac = (C - A).normalized()
            pole = (B - A) - ac * (B - A).dot(ac)
            self.rest[side] = dict(D=D, foot=(C - D).normalized(), toe=(E - D).normalized(), pole=pole.normalized())
        self.miss = {}
        self.clip = ""
        # for keeping the body above the floor: the rest mesh, its skin weights, and which vertices are not feet
        names = m.design.bone_names
        self.Vh = np.c_[util.bl_np(m.rest_V), np.ones(len(m.rest_V))]
        self.W = m.weights
        self.used = [(j, n) for j, n in enumerate(names) if self.W[:, j].any()]
        feet = [names.index(f"{b}.{side}") for b in ("foot", "toe") for side, _ in SIDES]
        self.not_feet = ~np.isin(self.W.argmax(1), feet)

    def body(self, hips=(0, 0, 0), hips_rot=(0, 0, 0), chest=(0, 0, 0), neck=None, head=(0, 0, 0), beak=0.0,
             tail=(0, 0, 0), fan=0.0):
        sk = self.skel
        b = {}
        rest_rot = sk.rest["hips"].to_3x3()
        b["hips"] = Matrix.Translation(rest_rot.inverted() @ Vector(bl(hips))) @ sk.pyr("hips", *hips_rot)
        b["chest"] = sk.pyr("chest", *chest)
        for i, a in enumerate(neck or []):
            b[f"neck.{i + 1}"] = sk.pyr(f"neck.{i + 1}", *a)
        b["head"] = sk.pyr("head", *head)
        b["beak.lower"] = sk.pyr("beak.lower", beak)
        b["tail.1"] = sk.pyr("tail.1", *tail)
        # the side feather groups point back, so turning them out to their own side is a yaw of the other sign
        b["tail.L"] = sk.pyr("tail.L", 0, -fan, 0)
        b["tail.R"] = sk.pyr("tail.R", 0, fan, 0)
        return b

    def neck(self, k):
        """Neck pitches that move the head forward (k > 0) or back while the head keeps its angle."""
        n = self.d.n_neck
        w = np.linspace(1.0, -0.3, n)
        return [(float(k * wi), 0.0, 0.0) for wi in w], (-float(k * w.sum()), 0.0, 0.0)

    def point(self, P, bone, rest_point):
        sk = self.skel
        return P[bone] @ (sk.rest[bone].inverted() @ Vector(bl(rest_point)))

    def lowest(self, P):
        """Height (m) of the lowest point of the skinned mesh in pose P, feet left out."""
        sk = self.skel
        z = np.zeros(len(self.Vh))
        for j, name in self.used:
            M = np.array(P[name] @ sk.rest[name].inverted())
            z += self.W[:, j] * (self.Vh @ M[2])
        return float(z[self.not_feet].min())

    def solve_clear(self, body, feet=None, wings=None, floor=0.0005):
        """solve(), then lift the body (hips) just enough that no point of the mesh but the feet is below `floor`;
        planted feet stay where they are."""
        basis, P = self.solve(body, feet, wings)
        low = self.lowest(P)
        if low < floor:
            body = dict(body)
            rest_rot = self.skel.rest["hips"].to_3x3()
            body["hips"] = Matrix.Translation(rest_rot.inverted() @ Vector((0, 0, floor - low))) @ body["hips"]
            basis, P = self.solve(body, feet, wings)
        return basis, P

    def solve(self, body, feet=None, wings=None):
        sk = self.skel
        feet = feet or {}
        basis = dict(body)
        P = sk.fk(basis)
        targets = {}
        drop = 0.0
        for side, _ in SIDES:
            bones = tuple(f"{b}.{side}" for b in LEG)
            r = self.rest[side]
            f = feet.get(side, {})
            if "tuck" in f:
                targets[side] = self.point(P, "hips", f["tuck"] * np.array([1 if side == "L" else -1, 1, 1]))
                continue
            D = Vector(bl(f["at"])) if "at" in f else r["D"] + Vector(bl(f.get("d", (0, 0, 0))))
            targets[side] = D
            A = sk.frame(P, bones[0]).translation
            far = (sk.length[bones[0]] + sk.length[bones[1]]) * 0.998 + sk.length[bones[2]]
            h = A - D
            flat = h.x * h.x + h.y * h.y
            if h.length > far and far * far > flat:
                drop = max(drop, h.z - math.sqrt(far * far - flat))
        if drop > 0:
            rest_rot = sk.rest["hips"].to_3x3()
            basis["hips"] = Matrix.Translation(rest_rot.inverted() @ Vector((0, 0, -drop))) @ basis["hips"]
            P = sk.fk(basis)
        if wings:
            self.pose_wings(P, basis, wings)
        for side, _ in SIDES:
            bones = tuple(f"{b}.{side}" for b in LEG)
            r = self.rest[side]
            f = feet.get(side, {})
            flex = f.get("flex", 0.0)
            foot = Matrix.Rotation(flex, 3, Vector((1, 0, 0))) @ r["foot"]
            toe = Matrix.Rotation(flex + f.get("curl", 0.0), 3, Vector((1, 0, 0))) @ r["toe"]
            Q = P["hips"].to_3x3() @ sk.rest["hips"].to_3x3().inverted()
            if "tuck" in f:                     # tucked feet turn with the body
                foot, toe = Q @ foot, Q @ toe
            err = anim.solve_leg(sk, P, basis, bones, targets[side], foot, toe, Q @ r["pole"])
            if self.d.S.get("flat_toes") and "tuck" not in f:
                # the leg solve leaves the toes the leg's twist, which rolls a wide foot into the floor: set them
                # from their rest orientation instead, pitched only
                F = sk.frame(P, bones[3])
                want = Matrix.Rotation(flex + f.get("curl", 0.0), 3, Vector((1, 0, 0))) @ sk.rest[bones[3]].to_3x3()
                basis[bones[3]] = (F.to_3x3().inverted() @ want).to_4x4()
                P[bones[3]] = F @ basis[bones[3]]
            key = f"{self.clip} {side}"
            self.miss[key] = max(self.miss.get(key, 0.0), err)
        return basis, P

    def pose_wings(self, P, basis, spec):
        sk, d = self.skel, self.d
        Dc = P["chest"].to_3x3() @ sk.rest["chest"].to_3x3().inverted()
        for side, sg in SIDES:
            w = spec.get(side, spec)
            rots = wing_rotations(d, w)
            if w.get("level"):                  # keep the spread wing's chord level while the body leans forward
                rots = {b: rx(-w["level"]) @ R for b, R in rots.items()}
            for b in d.wing:
                R = rots[b] if sg > 0 else MIRROR @ rots[b] @ MIRROR
                name = f"{b}.{side}"
                F = sk.frame(P, name)
                target = Dc @ Matrix((C_BL @ R @ C_BL.T).tolist()) @ sk.rest[name].to_3x3()
                B = (F.to_3x3().inverted() @ target).to_4x4()
                basis[name] = B
                P[name] = F @ B


def smooth_pulse(t, a, b, ramp):
    """0 before a, eases to 1 over `ramp`, holds, eases back to 0 ending at b."""
    if t <= a or t >= b:
        return 0.0
    return min(util.ease((t - a) / ramp), util.ease((b - t) / ramp))


def bump(t, a, length):
    """A sine bump from a to a + length, peak 1."""
    return math.sin(math.pi * (t - a) / length) if a < t < a + length else 0.0


TUCK = (0.04, 0.07, -0.045)                      # where the foot joint tucks to in flight (preset metres)


def make_clips(m):
    po = Poser(m)
    clips = {}
    for name, fn in (("Idle", idle_frames), ("Walk", walk_frames), ("Hop", hop_frames), ("Peck", peck_frames),
                     ("Fly", fly_frames), ("Glide", glide_frames)):
        if name not in m.design.clips:
            continue
        po.clip = name
        clips[name] = fn(po, m)
    log("leg reach misses over 0.5 mm: " + (", ".join(f"{k} {v * 1000:.1f}" for k, v in po.miss.items() if v > 5e-4)
                                             or "none"))
    m.reach_error = max(po.miss.values())
    for name, frames in clips.items():
        m.actions[name] = anim.write_clip(m.armature, name, frames, loop=name in LOOPS)


def idle_frames(po, m):
    """Breathing, quick looks to each side with the head tilted, a tail flick and a wing shuffle."""
    s = m.design.s
    T = CLIPS["Idle"]
    out = []
    for f in range(int(T * FPS) + 1):
        t = f / FPS
        br = math.sin(2 * math.pi * t / 2.0)
        left = smooth_pulse(t, 0.5, 1.5, 0.12)
        right = smooth_pulse(t, 1.75, 2.6, 0.12)
        yaw = 0.55 * left - 0.45 * right
        roll = 0.22 * left - 0.18 * right
        flick = bump(t, 2.85, 0.3)
        shuffle = bump(t, 3.15, 0.5)
        neck, head = po.neck(0.04 * smooth_pulse(t, 0.0, T, 0.5) * math.sin(2 * math.pi * t / 4.0))
        neck = [(a[0], yaw * 0.25, 0) for a in neck]
        body = po.body(hips=(0, 0.0015 * s * br, 0), chest=(-0.02 * br, 0, 0), neck=neck,
                       head=(head[0] + 0.05 * (left + right), yaw * 0.6, roll), tail=(m.design.S.get("flick", -0.3) * flick, 0, 0),
                       fan=0.15 * flick)
        solve = po.solve_clear if m.design.S.get("prop") else po.solve
        out.append(solve(body, {}, dict(kind="folded", lift=0.1 * shuffle))[0])
    return out


def walk_frames(po, m):
    """A pigeon walk: the body rolls onto each planted foot and the head bobs (held still in the world while the body
    walks under it, then thrust forward), once per step."""
    s = m.design.s
    T = CLIPS["Walk"]
    gait = anim.Gait(T, 0.25 * s, 0.62, {"L": 0.0, "R": 0.5}, 0.024 * s)
    m.speeds["Walk"] = gait.speed
    hold = 0.62                                  # fraction of each step the head holds still
    amp = gait.speed * T / 2 * hold / 2          # head travel either side of its rest spot
    out = []
    m.planted["Walk"] = {side: [] for side, _ in SIDES}
    d = m.design
    for f in range(gait.frames() + 1):
        t = f / FPS
        w = 2 * math.pi * t / T
        # head offset along z: held still in the world (moving back at walk speed), then thrust forward
        ph = (t / (T / 2) + 0.15) % 1.0
        dz = amp - 2 * amp * ph / hold if ph < hold else -amp + 2 * amp * util.ease((ph - hold) / (1 - hold))
        body_kw = dict(hips=(0, 0.004 * s * (math.cos(2 * w) - 1) / 2, 0),
                       hips_rot=(0.02 * math.sin(2 * w), 0.04 * math.sin(w), 0.05 * math.sin(w)),
                       tail=(0.08 * math.sin(2 * w + 0.5), 0, 0))
        k = solve_neck(po, body_kw, dz, s)
        neck, head = po.neck(k)
        body = po.body(neck=neck, head=(head[0], -0.04 * math.sin(w), -0.05 * math.sin(w)), **body_kw)
        feet = {}
        for side, _ in SIDES:
            dzf, dy, contact, sw = gait.foot(side, t)
            bmp = 0.0 if contact else math.sin(math.pi * sw)
            flex, curl = 0.5 * bmp, 0.35 * bmp
            if contact:
                m.planted["Walk"][side].append(f)
            else:
                # the curled toes swing down: lift the foot enough that the lowest toe clears the floor
                a = flex + curl
                low = d.paw_y + dy + min(tp[1] * math.cos(a) - tp[2] * math.sin(a) - r for tp, r in d.toe_tips)
                dy += max(0.0, 0.005 * s - low)
            feet[side] = dict(d=(0, dy, dzf), flex=flex, curl=curl)
        out.append(po.solve(body, feet)[0])
    return out


def hop_frames(po, m):
    """A two-footed hop: both feet stand while the body dips (landing, then gathering to push off), then both swing
    forward while the body flies over them in a short arc, wings flicked open a little and tail swung."""
    d = m.design
    s = d.s
    T = d.clips["Hop"]
    duty, rise = 0.5, 0.032 * s
    gait = anim.Gait(T, d.S["hop_speed"] * s, duty, {"L": 0.0, "R": 0.0}, rise + 0.018 * s)
    m.speeds["Hop"] = gait.speed
    m.planted["Hop"] = {side: [] for side, _ in SIDES}
    out = []
    for f in range(gait.frames() + 1):
        t = f / FPS
        p = (t / T) % 1.0
        air = 0.0 if p < duty else math.sin(math.pi * (p - duty) / (1 - duty))
        dip = math.sin(math.pi * p / duty) if p < duty else 0.0
        neck, head = po.neck(0.08 * dip - 0.05 * air)
        body = po.body(hips=(0, rise * air - 0.009 * s * dip, 0), hips_rot=(0.07 * math.sin(2 * math.pi * p), 0, 0),
                       neck=neck, head=head, tail=(-0.2 * air + 0.06 * dip, 0, 0))
        feet = {}
        for side, _ in SIDES:
            dzf, dy, contact, sw = gait.foot(side, t)
            bmp = 0.0 if contact else math.sin(math.pi * sw)
            flex, curl = 0.45 * bmp, 0.3 * bmp
            if contact:
                m.planted["Hop"][side].append(f)
            else:
                # the curled toes swing down: lift the foot enough that the lowest toe clears the floor
                a = flex + curl
                low = d.paw_y + dy + min(tp[1] * math.cos(a) - tp[2] * math.sin(a) - r for tp, r in d.toe_tips)
                dy += max(0.0, 0.005 * s - low)
            feet[side] = dict(d=(0, dy, dzf), flex=flex, curl=curl)
        out.append(po.solve_clear(body, feet, dict(kind="folded", lift=0.22 * air))[0])
    return out


def solve_neck(po, body_kw, dz, s):
    """The neck setting k that puts the head dz (m) ahead of where it is with a straight neck in this body pose."""
    sk = po.skel

    def head_z(k):
        neck, head = po.neck(k)
        P = sk.fk(po.body(neck=neck, head=head, **body_kw))
        return -po.point(P, "head", po.d.head_centre).y      # Blender -y is animal +z
    z0 = head_z(0.0)
    lo, hi = -1.2, 1.2
    for _ in range(22):
        mid = (lo + hi) / 2
        if head_z(mid) - z0 < dz:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def peck_frames(po, m):
    """Leans forward over the planted feet, pecks the ground three times, stands up again. The body tilts under 40
    degrees and the neck reaches forward and down in front of the breast for the rest. The bow is scaled until the bill tip is 2.5 cm above the ground,
    each peck until only the bill tip touches it, and the body is lifted wherever anything else would go through."""
    d = m.design
    s = d.s
    T = CLIPS["Peck"]

    # the body leans `lean` k radians (hips and chest), the neck bends forward and down most at its base, and the
    # head turns back up a little so the bill points down and forward; a jab goes a little further along the same path
    lean, bend = d.S.get("peck", (0.55, 1.0))
    nb = np.linspace(0.65, 0.35, d.n_neck) * bend

    down, forth = d.S.get("peck_crouch", (0.0, 0.0))      # an upright bird also sinks on its legs, or it can't reach

    def pose(k, beak=0.0):
        return po.body(hips=(0, -down * k * s, forth * k * s),
                       hips_rot=(0.75 * lean * k, 0, 0), chest=(0.25 * lean * k, 0, 0),
                       neck=[(float(w * k), 0, 0) for w in nb], head=(-0.5 * k, 0, 0), beak=beak,
                       tail=(-0.3 * k, 0, 0), fan=0.1 * k)

    def tip_y(body):
        _, P = po.solve_clear(body, {})
        return min(po.point(P, "beak.upper", p).z - r for p, r in d.bill_probe)

    def bisect(fn, target, lo, hi):
        for _ in range(26):
            mid = (lo + hi) / 2
            if fn(mid) > target:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2
    k_hold = bisect(lambda k: tip_y(pose(k)), 0.025 * s, 0.0, 1.35)       # the reach falls steadily over these
    k_peck = bisect(lambda k: tip_y(pose(k)), 0.002 * s, k_hold, 1.35)
    log(f"Peck: body leans {math.degrees(lean * k_hold):.0f} degrees ({math.degrees(lean * k_peck):.0f} at each peck), "
        f"bill tip {tip_y(pose(k_peck)) * 1000:.1f} mm above the floor at each peck")
    out = []
    m.planted["Peck"] = None
    for f in range(int(T * FPS) + 1):
        t = f / FPS
        rise, width = d.S.get("peck_time", (0.5, 0.2))       # a deep bow takes longer, or the feet slip under the floor
        k = k_hold * smooth_pulse(t, 0.0, T, rise)
        jab = sum(bump(t, c, width) for c in (0.62, 0.92, 1.22))
        out.append(po.solve_clear(pose(k + (k_peck - k_hold) * jab, 0.25 * jab), {})[0])
    return out


def flight_body(po, t, bob=0.0, roll=0.0, fan=0.25):
    """Level body, neck reaching forward, tail fanned a little."""
    s = po.d.s
    lean = po.d.S.get("fly_pitch", 0.0)
    neck, head = po.neck(0.35 - 0.8 * lean)          # a big head with no neck would crease at the nape
    lift = po.d.S.get("fly_lift", 0.0)              # a low, short-legged body flies higher than it stands
    return po.body(hips=(0, (bob + lift) * s, 0), hips_rot=(0.2 + lean, 0, roll), neck=neck,
                   head=(head[0] - 0.15 - 0.5 * lean, 0, -roll * 0.8), tail=(-0.15 - 0.6 * lean, 0, 0), fan=fan)


def fly_frames(po, m):
    """Flapping flight: full downstroke, then an upstroke with the wrist flexed and the hand swept back."""
    s = m.design.s
    T = CLIPS["Fly"]
    feet = {side: dict(tuck=np.array(m.design.S.get("tuck", TUCK)) * s, flex=1.5, curl=1.3) for side, _ in SIDES}
    out = []
    for f in range(int(round(T * FPS)) + 1):
        t = f / FPS
        w = 2 * math.pi * t / T
        up = max(0.0, -math.sin(w))               # 0 in the downstroke, peaks mid-upstroke
        elbow, wrist, spread = m.design.S.get("upstroke", (-0.45, 0.9, 0.1))
        wings = dict(level=m.design.S.get("fly_pitch", 0.0), flap=0.3 + 0.65 * math.cos(w), sweep=0.3 * up, elbow=elbow * up, wrist=wrist * up,
                     twist=0.15 * math.sin(w) - 0.1 * up, fan_p=spread * up)
        out.append(po.solve(flight_body(po, t, bob=-0.006 * math.cos(w), fan=0.15), feet, wings)[0])
    return out


def glide_frames(po, m):
    """Gliding on spread wings with the tail fanned, banking gently one way and the other."""
    s = m.design.s
    T = CLIPS["Glide"]
    feet = {side: dict(tuck=np.array(m.design.S.get("tuck", TUCK)) * s, flex=1.5, curl=1.3) for side, _ in SIDES}
    out = []
    for f in range(int(round(T * FPS)) + 1):
        t = f / FPS
        w = 2 * math.pi * t / T
        roll = 0.1 * math.sin(w)
        level = m.design.S.get("fly_pitch", 0.0)
        lw = dict(level=level, flap=0.1 + 0.03 * math.sin(w), sweep=0.04, wrist=0.06 + 0.03 * math.sin(w), twist=0.02)
        rw = dict(level=level, flap=0.1 - 0.03 * math.sin(w), sweep=0.04, wrist=0.06 - 0.03 * math.sin(w), twist=0.02)
        out.append(po.solve(flight_body(po, t, roll=roll, fan=0.35), feet, {"L": lw, "R": rw})[0])
    return out


# ---------------------------------------------------------------- checks

def check_spec(plan, m):
    sz = plan["size"]

    def measure(g, world, allp):
        ends = allp[:, 2].argmax(), allp[:, 2].argmin()
        length = np.linalg.norm(allp[ends[0]] - allp[ends[1]]) if m.design.S.get("straight_length") \
            else allp[:, 2].max() - allp[:, 2].min()
        out = {"length_m": (float(length), sz["length_m"])}
        if sz.get("height_m"):
            out["height_m"] = (float(allp[:, 1].max()), sz["height_m"])
        if sz.get("span_m"):
            c = g.clips().get("Glide")
            if c:
                Pg = pieces.skinned_positions(g, g.pose_at(c, 0.0))
                out["span_m"] = (float(Pg[:, 0].max() - Pg[:, 0].min()), sz["span_m"])
        return out

    feet = [(f"toe.{side}", clip, m.speeds[clip]) for clip in GROUND if clip in m.design.clips for side, _ in SIDES]
    return dict(clips=m.design.clips, gaits=CLOSED, measure=measure, feet=feet, facing=("head", "hips"))


def extra_checks(path, m, report):
    """The floor check (common/floorcheck.py): no vertex below the floor in any frame of any clip, and the feet on
    it while they stand: in Idle and Peck all the time, in Walk on their planted frames."""
    from common import floorcheck
    planted = {}
    for clip, frames in m.planted.items():
        planted[clip] = {f"foot.{side}": ([f"foot.{side}", f"toe.{side}"], None if frames is None else frames[side])
                         for side, _ in SIDES}
    rows = floorcheck.run(path, report, planted)
    for name, ok, detail in rows:
        print(f"  {'PASS' if ok else 'FAIL'}  {name}: {detail}", flush=True)
    print("  ALL PASS" if report.ok else "  SOME CHECKS FAILED", flush=True)


# ---------------------------------------------------------------- pictures

def real_outline(plan):
    """Side view of a real rock dove standing (facing +z), from typical proportions of its total length L (bill tip
    to tail tip). Points (z, y) in metres, z = 0 at the tail tip."""
    L = plan["size"]["length_m"]
    top = [(1.00, 0.600), (0.96, 0.625), (0.93, 0.650), (0.90, 0.685), (0.86, 0.712), (0.82, 0.715), (0.78, 0.690),
           (0.74, 0.640), (0.68, 0.580), (0.60, 0.540), (0.50, 0.500), (0.40, 0.450), (0.28, 0.380), (0.12, 0.310),
           (0.00, 0.265)]
    under = [(0.03, 0.240), (0.20, 0.270), (0.33, 0.290), (0.42, 0.250), (0.50, 0.205), (0.53, 0.150),
             (0.535, 0.060), (0.50, 0.000), (0.68, 0.000), (0.585, 0.030), (0.58, 0.150), (0.62, 0.200),
             (0.72, 0.270), (0.80, 0.360), (0.86, 0.460), (0.90, 0.540), (0.94, 0.575), (1.00, 0.600)]
    return [(z * L, y * L) for z, y in top + under]


def real_planform(plan):
    """Top view of a real rock dove gliding, from its length L and wingspan: left half (x >= 0), points (x, z) in
    metres, z = 0 at the tail tip. The caller mirrors it."""
    L, h = plan["size"]["length_m"], plan["size"]["span_m"] / 2
    wing = [(0.07, 0.640), (0.30, 0.690), (0.55, 0.665), (0.78, 0.600), (0.93, 0.530), (1.00, 0.490),
            (0.96, 0.450), (0.80, 0.420), (0.60, 0.395), (0.40, 0.370), (0.20, 0.350), (0.07, 0.380)]
    body = [(0.0, 1.0), (0.025, 0.985), (0.045, 0.95), (0.05, 0.90), (0.075, 0.82), (0.095, 0.70), (0.09, 0.50),
            (0.065, 0.38), (0.06, 0.30), (0.10, 0.02), (0.0, 0.0)]
    return [(x * h, z * L) for x, z in wing], [(x * L, z * L) for x, z in body]


def posed_vertices(m):
    """Animal-space vertices of the body as the armature is posed now."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = m.body.evaluated_get(dg)
    me = ev.to_mesh()
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    ev.to_mesh_clear()
    return util.from_bl_np(co.reshape(-1, 3))


def turned_centre(V, degrees):
    """Centre (Blender x, y) of a mesh's bounding box once the turntable has turned it by `degrees`."""
    a = math.radians(degrees)
    xb, yb = V[:, 0], -V[:, 2]
    x = xb * math.cos(a) - yb * math.sin(a)
    y = xb * math.sin(a) + yb * math.cos(a)
    return (x.min() + x.max()) / 2, (y.min() + y.max()) / 2


def render_all(plan, m, report, args):
    t0 = time.time()
    sid = plan["id"]
    out = util.ensure_dir(os.path.join(util.RENDERS, sid))
    only = set(args.only.split(",")) if args.only else {"review", "gallery"}
    V = m.rest_V
    H = float(V[:, 1].max())
    R = float(np.linalg.norm(V - V.mean(0), axis=1).max())
    q = 0.4 if args.quick else 1.0
    studio = render.Studio(m.armature, m.meshes, R, H, samples=int(48 * q))
    glide = m.actions["Glide"]

    if "review" in only:
        sheet = render.load(os.path.join(util.REFERENCE, sid, "model-sheet.jpg"))
        sh, sw = sheet.shape[:2]
        boxes = render.figures(sheet)
        if len(boxes) != len(VIEWS):
            log(f"found {len(boxes)} figures on the sheet, expected {len(VIEWS)}: spacing them evenly")
            boxes = [(int(sw * i / len(VIEWS)), 190, int(sw * (i + 1) / len(VIEWS)), 558) for i in range(len(VIEWS))]
        ppm = float(np.median([(b[3] - b[1]) for b in boxes[:4]])) / H
        elev = 5.0
        # the top view at the same scale shows the real wingspan, wider than the sheet's: it may need more room
        render.set_clip(m.armature, glide, 0)
        Vg = posed_vertices(m)
        render.set_clip(m.armature, None, 0)
        gu, gv = -Vg[:, 0], Vg[:, 2]
        prev_right = boxes[3][2] + 20
        top_cx = max((boxes[4][0] + boxes[4][2]) / 2, prev_right + (gu.max() - gu.min()) / 2 * ppm + 10)
        cw = int(max(sw, top_cx + (gu.max() - gu.min()) / 2 * ppm + 30))

        canvas = render.blank(cw, sh, (1, 1, 1))
        for (name, ang), b in zip(VIEWS, boxes):
            if ang is None:
                render.set_clip(m.armature, glide, 0)
                studio.turn(180)
                studio.floor.hide_render = True             # seen from above, the floor is all shadow
                cy = (b[1] + b[3]) / 2
                ox = top_cx - (gu.min() + gu.max()) / 2 * ppm
                oy = cy + (gv.min() + gv.max()) / 2 * ppm
                studio.ortho((cw, sh), ppm, 89.9, (ox, oy))
                x0, x1 = int(ox + gu.min() * ppm) - 30, int(ox + gu.max() * ppm) + 30
                y0, y1 = int(oy - gv.max() * ppm) - 30, int(oy - gv.min() * ppm) + 30
                box = (max(0, x0), max(0, y0), min(cw, x1), min(sh, y1))
                render.over(canvas, studio.shoot(box), box[0], box[1])
                render.set_clip(m.armature, None, 0)
                studio.floor.hide_render = False
                continue
            a = math.radians(ang)
            xb = V[:, 0] * math.cos(a) - (-V[:, 2]) * math.sin(a)
            cx = (xb.min() + xb.max()) / 2
            ox = (b[0] + b[2]) / 2 - cx * ppm
            oy = b[3]
            studio.turn(ang)
            studio.ortho((cw, sh), ppm, elev, (ox, oy))
            x0 = int(ox + xb.min() * ppm) - 30
            x1 = int(ox + xb.max() * ppm) + 30
            img = studio.shoot((max(0, x0), 40, min(cw, x1), sh - 10))
            render.over(canvas, img, max(0, x0), 40)
        studio.turn(0)
        sheet_row = render.blank(cw, sh, (1, 1, 1))
        render.over(sheet_row, sheet, 0, 0)
        rows = [("MODEL SHEET (REFERENCE)", sheet_row),
                ("BUILD, SAME VIEWS AND SCALE (TOP VIEW: GLIDE POSE, REAL WINGSPAN)", canvas)]

        # clip frames: name -> (seconds, turntable angle, elevation, fill)
        clips = m.design.clips
        picks = {"Idle": (1.0, -38, 8, 0.95), "Walk": (0.1, -90, 6, 0.95), "Hop": (0.3, -90, 6, 0.85),
                 "Peck": (1.0, -60, 8, 0.72),
                 "Fly": (0.0, -150, 22, 0.62), "Glide": (0.5, -30, 28, 0.62)}
        tw = cw // len(clips)
        tiles = []
        for name in clips:
            sec, ang, el, fill = picks[name]
            render.set_clip(m.armature, m.actions[name], int(round(sec * FPS)))
            studio.turn(ang)
            Vp = posed_vertices(m)                  # frame the pose, not the rest pose (Peck leans far forward)
            cx, cy = turned_centre(Vp, ang)
            studio.persp((tw, tw), 0, el, lens=60, fill=fill,
                         target=Vector((cx, cy, (Vp[:, 1].min() + Vp[:, 1].max()) / 2)))
            tiles.append((name, render.flatten(studio.shoot())))
        render.set_clip(m.armature, None, 0)
        studio.turn(0)
        clip_row = render.blank(cw, tw + 34)
        for i, (name, img) in enumerate(tiles):
            render.over(clip_row, img, i * tw, 34)
            render.text(clip_row, f"{name} {clips[name]:.1f} S", i * tw + 10, 4, 2)
            if name in m.speeds:
                render.text(clip_row, f"{m.speeds[name]:.2f} M/S", i * tw + 10, 20, 2)

        sil = None
        if m.design.S.get("silhouette"):
            # silhouettes over a real rock dove: side (rest pose) and top (Glide pose)
            sil_h = 440
            sil = render.blank(cw, sil_h)
            L = plan["size"]["length_m"]
            half = cw // 2
            ppm2 = min((sil_h - 90) / max(H, 0.75 * L), (half - 60) / (1.25 * L))
            studio.turn(-90)
            zmin, zmax = float(V[:, 2].min()), float(V[:, 2].max())
            ox = half * 0.5 + (zmin + zmax) / 2 * ppm2              # facing left: +z is screen-left
            studio.ortho((half, sil_h), ppm2, 0.0, (ox, sil_h - 20))
            img = studio.shoot()
            studio.turn(0)
            fill = np.array([0.62, 0.72, 0.93])
            a = img[..., 3:4]
            sil[:, :half, :3] = sil[:, :half, :3] * (1 - a) + (fill * 0.55 + img[..., :3] * 0.45) * a
            pts = [(ox - (zmin + z) * ppm2, sil_h - 20 - y * ppm2) for z, y in real_outline(plan)]
            render.line(sil, pts, (0.1, 0.25, 0.6), 3)
            render.line(sil, [(20, sil_h - 20), (half - 20, sil_h - 20)], (0.6, 0.6, 0.6), 1)
            render.text(sil, "SIDE (FILLED) OVER A REAL ROCK DOVE (BLUE),", 16, 10, 2)
            render.text(sil, "FROM ITS LENGTH AND TYPICAL PROPORTIONS", 16, 28, 2)
            # top: Glide pose seen from above, head up
            sz = plan["size"]
            ppm3 = min((cw - half - 60) / (sz["span_m"] * 1.08), (sil_h - 90) / (L * 1.1))
            render.set_clip(m.armature, glide, 0)
            studio.turn(180)
            studio.floor.hide_render = True
            ctr = (half / 2, sil_h / 2 + 20)
            oxt = ctr[0] - (gu.min() + gu.max()) / 2 * ppm3
            oyt = ctr[1] + (gv.min() + gv.max()) / 2 * ppm3
            studio.ortho((cw - half, sil_h), ppm3, 89.9, (oxt, oyt))
            img = studio.shoot()
            render.set_clip(m.armature, None, 0)
            studio.floor.hide_render = False
            studio.turn(0)
            a = img[..., 3:4]
            sil[:, half:, :3] = sil[:, half:, :3] * (1 - a) + (fill * 0.55 + img[..., :3] * 0.45) * a
            wing, bodyline = real_planform(plan)
            z_tail = float(gv.min())                                   # the build's tail tip, to line the outlines up

            def tp(x, z):
                return (half + oxt - x * ppm3, oyt - (z_tail + z) * ppm3)
            for sgn in (1, -1):
                render.line(sil, [tp(sgn * x, z) for x, z in wing], (0.1, 0.25, 0.6), 3)
                render.line(sil, [tp(sgn * x, z) for x, z in bodyline], (0.1, 0.25, 0.6), 3)
            render.text(sil, "GLIDE FROM ABOVE OVER A REAL ROCK DOVE (BLUE),", half + 16, 10, 2)
            render.text(sil, "FROM ITS LENGTH AND WINGSPAN", half + 16, 28, 2)
            facts = report.facts
            render.text(sil, f"PLAN: LENGTH {sz['length_m']:.2f} M, SPAN {sz['span_m']:.2f} M.  BUILD: LENGTH "
                             f"{facts.get('length_m', 0):.3f} M, SPAN {facts.get('span_m', 0):.3f} M, STANDS "
                             f"{H:.3f} M TALL", 16, sil_h - 16, 2)

        facts = report.facts
        title_h = 56
        heights = [title_h] + [r[1].shape[0] + 30 for r in rows] + [clip_row.shape[0] + 30]
        heights += [sil.shape[0] + 10] if sil is not None else []
        sheet_img = render.blank(cw, sum(heights))
        render.text(sheet_img, f"{plan['name'].upper()} ({plan['scientific_name'].upper()}) - REVIEW", 16, 12, 3)
        tris = facts.get("triangles", 0)
        render.text(sheet_img, f"{tris:,} TRIANGLES, {facts.get('bytes', 0) / 1000:.0f} KB, "
                               f"{'ALL CHECKS PASS' if report.ok else 'SOME CHECKS FAIL'}", 16, 38, 2)
        y = title_h
        for label, img in rows:
            render.text(sheet_img, label, 16, y + 8, 2)
            render.over(sheet_img, img, 0, y + 30)
            y += img.shape[0] + 30
        render.text(sheet_img, "ONE FRAME FROM EACH CLIP", 16, y + 8, 2)
        render.over(sheet_img, clip_row, 0, y + 30)
        y += clip_row.shape[0] + 30
        if sil is not None:
            render.over(sheet_img, sil, 0, y)
        render.save(sheet_img, os.path.join(out, "review.jpg"), 88)
        render.save(canvas, os.path.join(out, "plain.jpg"), 90)
        log(f"review sheet {os.path.join(out, 'review.jpg')}")

    if "frames" in only:
        # contact strips for checking the motion: 8 frames of every clip, side and three-quarter from above
        studio.scene.cycles.samples = 8
        tw = 240
        clips = m.design.clips
        strip = render.blank(tw * 8, (tw + 20) * len(clips) * 2)
        y = 0
        for name in clips:
            n = int(round(clips[name] * FPS))
            fill = 0.5 if name in ("Fly", "Glide") else 0.8
            for ang, el in ((-90, 4), (-38, 20)):
                studio.turn(ang)
                studio.persp((tw, tw), 0, el, lens=60, fill=fill, target_z=H * 0.45)
                for i in range(8):
                    f = int(round(i * n / 8))
                    render.set_clip(m.armature, m.actions[name], f)
                    render.over(strip, render.flatten(studio.shoot()), i * tw, y + 20)
                    render.text(strip, f"{name} {f}", i * tw + 6, y + 4, 2)
                y += tw + 20
        render.set_clip(m.armature, None, 0)
        studio.turn(0)
        render.save(strip, os.path.join(out, "frames.jpg"), 85)
        log(f"contact strips {os.path.join(out, 'frames.jpg')}")

    if "gallery" in only:
        studio.scene.cycles.samples = int(96 * q)
        studio.turn(-38)
        cx, cy = turned_centre(V, -38)
        studio.persp((1200, 1500), 0, 9, lens=80, fill=1.2, target=Vector((cx, cy, H * 0.45)))
        img = render.flatten(studio.shoot())
        studio.turn(0)
        path = os.path.join(util.ROOT, plan["folder"], "screenshots", sid + ".jpg")
        render.save(img, path, 92)
        log(f"gallery picture {path}")
    log(f"pictures in {time.time() - t0:.1f} s")

"""Fish: bony fish, sharks, rays, eels, seahorses. Pilot: the ocellaris clownfish.

The body is one moulded surface: a loft through cross-sections read off the model sheet (the side view gives the back
and belly, the top and front views the width), fins as thick plates with round rims, a mouth line and a chin on the
jaw. A species preset (SHAPES) holds those numbers in model-sheet pixels, measured on the side view with x to the
right and y down, the way a picture is read; the plan's total length then scales them, so the plan's size wins.

What a preset can say, so later species plug in without new code: how many spine bones (6-12), its body stations,
any list of fins (midline fins in the side view's plane, paired fins as a base point, a direction and an outline in
their own plane), its colour bands, and its swimming numbers. Sharks, eels and seahorses are presets plus at most a
new clip style; rays will need pectoral chains (`pectoral.L.1` ...) added to the fin list.

Bones: root, spine.1-N (the body, front to back; spine.1 is the only bone that moves as well as turns), head (forward
from the front of spine.1), jaw, tailfin, and the fins the species has: pectoral.L/R, pelvic.L/R, dorsal.1, dorsal.2,
anal. Clips: Swim (a side-to-side body wave, loop), Idle (hover, loop), Dart (a C-start burst).
"""
import math
import os
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

from common import anim, materials, patterns, render, rig, shapes, util
from common import outline as outline_kit
from common.loft import closed_spline, fin, loft, polygon_sdf
from common.refine import refine, split
from common.rig import Chain
from common.sheets import find_views
from common.shapes import ellipsoid, round_cone, tube
from common.util import FPS, bl, log

OUTLINE_DEFAULT = False          # decided at Gate 1 (2026-12-31): no toon outline on any model
CLIPS = {"Swim": 0.5, "Idle": 4.0, "Dart": 1.2}
GAITS = {"Swim"}                 # a swim cycle can't start in the rest pose: it closes on itself instead
LOOPS = {"Swim", "Idle"}
STROUHAL = 0.3                   # swimming fish cruise at tail-beat frequency x tail amplitude / speed of about 0.3
# the model sheet's views, left to right: name, turntable angle (the animal faces the camera at 0), camera elevation
VIEWS = [("side", -90.0, 0.0), ("front", 0.0, 0.0), ("top", -90.0, 89.9), ("three-quarter", -38.0, 6.0)]

# ---------------------------------------------------------------- species shape presets
# Model-sheet pixels on the side view (x right = toward the tail, y down), for a fish of total length `length`.
# `centre` is the middle of the side view's box, which becomes the origin. Widths and paired-fin bases are pixels
# out from the midline; paired-fin outlines are (along the fin, across it) in the fin's own plane.

SHAPES = {
    "clownfish": dict(
        length=393.0, centre=(227.5, 422.0),
        grid=1.8, body_tris=4600, outline_tris=2500, outline_t=1.2, sigma=2.5, blend=14.0,
        # x, back, belly, half width
        body=[(31, 443, 451, 4), (36, 428, 462, 22), (42, 414, 470, 33), (50, 400, 480, 43), (60, 386, 489, 51),
              (75, 371, 497, 58), (90, 361, 503, 62), (110, 349, 510, 65), (130, 338, 516, 67), (150, 330, 521, 68),
              (175, 325, 524, 68), (200, 323, 524, 66), (225, 324, 521, 62), (250, 328, 514, 56),
              (275, 337, 503, 48), (300, 352, 490, 38), (320, 372, 478, 29), (335, 388, 470, 24),
              (352, 396, 464, 16)],
        egg=0.06,
        spine=((145, 426), (340, 426)), spine_bones=6, snout=(31, 447), head_tip=(35, 440),
        tail_tip=(424, 430),
        jaw=((52, 458), (33, 459)), chin=dict(at=(44, 462), r=(17, 6, 8)),
        mouth=dict(y=455, half=19, r=2.2, depth=0.6),
        # sink: how deep the eye's centre sits under the surface (in radii); it looks along the surface normal plus
        # tilt, and is pushed that way by `push` radii, so it can face forward from the side of the head
        eye=dict(at=(80, 420), r=26, sink=0.5, tilt=(0, 0.15, 0.75), push=0.35, highlight=(0.35, 0.6, 0.7), cap=0.2),
        fins=[
            # midline fins: outline in side-view pixels; `follow`: the fin's root rides the spine chain
            dict(name="dorsal.1", parent="spine.2", bone=((185, 335), (185, 298)), follow=True, height=40,
                 outline=[(135, 352), (138, 332), (146, 313), (160, 300), (183, 294), (208, 296), (226, 304),
                          (236, 318), (240, 336), (238, 352), (185, 356)],
                 core=6.0, edge=3.5, depth=12, rim=9.0),
            dict(name="dorsal.2", parent="spine.5", bone=((282, 346), (288, 331)), follow=True, height=30,
                 outline=[(244, 350), (246, 336), (256, 330), (275, 329), (298, 333), (314, 344), (324, 362),
                          (330, 384), (326, 400), (300, 384), (262, 362)],
                 core=6.0, edge=3.5, depth=12, rim=9.0),
            dict(name="anal", parent="spine.5", bone=((292, 500), (296, 519)), follow=True, height=28,
                 outline=[(254, 492), (256, 506), (266, 516), (284, 521), (302, 519), (316, 511), (324, 497),
                          (328, 480), (322, 462), (300, 474), (270, 486)],
                 core=6.0, edge=3.5, depth=12, rim=9.0),
            dict(name="tailfin", parent=None, bone=None,
                 outline=[(326, 400), (342, 388), (360, 380), (384, 376), (404, 381), (417, 394), (424, 413),
                          (425, 432), (421, 452), (410, 470), (392, 482), (370, 485), (350, 478), (336, 468),
                          (326, 458), (320, 430)],
                 core=9.0, edge=4.0, depth=30, rim=8.5, rim_beyond=380),
            # paired fins: base (x, y) and how far out from the midline; direction (out, up, forward); `face`:
            # roughly which way the fin's flat side faces (out, up, forward)
            dict(name="pectoral", parent="spine.1", base=(166, 446), out=58, dir=(30, -38, -45), face=(0.85, 0, 0.55),
                 outline=[(-12, -10), (10, -21), (38, -29), (60, -27), (76, -14), (81, 0), (76, 14), (60, 27),
                          (38, 29), (10, 21), (-12, 10)],
                 core=5.5, edge=3.2, depth=10, rim=7.0, rim_beyond=40),
            dict(name="pelvic", parent="spine.1", base=(168, 512), out=24, dir=(12, -40, -22), face=(0.75, 0, 0.66),
                 outline=[(-12, -9), (10, -15), (28, -17), (40, -12), (46, 0), (41, 12), (28, 16), (10, 14),
                          (-12, 9)],
                 core=5.0, edge=3.2, depth=8, rim=6.5, rim_beyond=26),
        ],
        # white bands: front and rear edge, (x, y) from top to bottom; colours by order (zone i = colours[i])
        bands=[
            dict(front=[(92, 330), (100, 380), (107, 427), (104, 470), (98, 520)],
                 rear=[(118, 330), (135, 380), (142, 437), (136, 480), (122, 520)]),
            dict(front=[(240, 318), (228, 350), (210, 380), (196, 405), (192, 420), (196, 440), (210, 470),
                        (222, 500), (232, 528)],
                 rear=[(262, 325), (256, 380), (252, 430), (252, 470), (258, 520)]),
            dict(front=[(312, 380), (314, 430), (312, 480)], rear=[(338, 385), (340, 430), (338, 476)]),
        ],
        line=2.3,                  # half width of the black line round each band
        # swimming: joint yaw amplitudes front and back of the spine, tail fin, head recoil, phase lag per joint
        # pectoral: (yaw, roll) amplitudes; fin limits (pitch, yaw, roll ranges, radians) keep every fin outside the
        # body in every clip: measured by sweeping each fin against the rest body
        swim=dict(amp=(0.04, 0.30), tail=0.46, head=0.04, lag=0.13, pectoral=(0.25, 0.1)),
        fin_limits={"pectoral": dict(yaw=(-0.4, 0.15), roll=(-0.05, 0.25)), "pelvic": dict(pitch=(-0.3, 0.4)),
                    "dorsal": dict(pitch=(-0.25, 0.2)), "anal": dict(pitch=(-0.2, 0.18))},
    ),
}

# Shared by the later presets: eyes like the clownfish's, a little lighter; a paddle-shaped paired fin; the clownfish's
# swimming numbers and fin limits, which later species re-measure as needed
EYE = dict(sink=0.5, tilt=(0, 0.15, 0.75), push=0.35, highlight=(0.35, 0.6, 0.7), cap=0.2, rings=10, segments=24)
PADDLE = [(-10, -9), (10, -17), (30, -20), (46, -15), (54, -5), (54, 5), (47, 15), (30, 19), (10, 16), (-10, 9)]
SMALL_PADDLE = [(-10, -8), (8, -14), (25, -16), (38, -11), (44, -2), (41, 8), (28, 13), (10, 12), (-10, 8)]
CARP_SWIM = dict(amp=(0.04, 0.30), tail=0.46, head=0.04, lag=0.13, pectoral=(0.25, 0.1))
SALMONID_SWIM = dict(amp=(0.03, 0.25), tail=0.26, head=0.03, lag=0.10, pectoral=(0.25, 0.1))
FIN_LIMITS = {"pectoral": dict(yaw=(-0.4, 0.15), roll=(-0.05, 0.25)), "pelvic": dict(pitch=(-0.3, 0.4)),
              "dorsal": dict(pitch=(-0.25, 0.2)), "anal": dict(pitch=(-0.2, 0.18))}
LOW_PELVIC = dict(FIN_LIMITS, pelvic=dict(pitch=(-0.3, 0.2)))   # pelvic fins set close under the belly
FIN = dict(core=7.0, edge=4.3, depth=12)         # a little thicker than the clownfish's: thin fins fold when decimated
PAIRED = dict(core=6.0, edge=3.9, depth=9)
TAIL = dict(core=9.0, edge=4.5, depth=22)

SHAPES["goldfish"] = dict(
    length=374.0, centre=(231.0, 397.5),
    grid=1.8, body_tris=6000, sigma=2.5, blend=14.0,
    body=[(45, 410, 424, 5), (50, 388, 440, 30), (58, 372, 450, 48), (68, 358, 458, 62), (80, 345, 466, 72),
          (95, 335, 474, 80), (115, 325, 483, 87), (140, 318, 490, 91), (165, 315, 494, 92), (190, 315, 495, 90),
          (215, 318, 493, 86), (240, 324, 486, 78), (265, 334, 474, 66), (288, 346, 456, 52), (305, 354, 436, 40),
          (318, 358, 418, 30), (328, 362, 410, 24), (340, 366, 404, 16)],
    egg=0.02,
    spine=((135, 404), (322, 385)), spine_bones=6, snout=(45, 416), head_tip=(50, 414), tail_tip=(415, 392),
    jaw=((62, 426), (46, 424)), chin=dict(at=(54, 430), r=(10, 5, 7)),
    mouth=dict(y=421, half=9, r=2.2, depth=0.6),
    eye=dict(EYE, at=(90, 385), r=22),
    fins=[
        dict(name="dorsal.1", parent="spine.3", bone=((222, 318), (222, 266)), follow=True, height=55,
             outline=[(150, 332), (153, 318), (160, 298), (172, 281), (190, 267), (213, 261), (240, 263), (265, 270),
                      (285, 281), (297, 297), (300, 318), (298, 342), (292, 360), (250, 345), (200, 335)],
             rim=5.0, **FIN),
        dict(name="anal", parent="spine.5", bone=((292, 455), (310, 482)), follow=True, height=30,
             outline=[(262, 445), (272, 462), (288, 478), (304, 487), (316, 483), (320, 468), (316, 448), (308, 432),
                      (290, 440)], rim=5.0, **FIN),
        dict(name="tailfin", outline=[(315, 360), (330, 345), (348, 330), (370, 320), (392, 313), (412, 311),
                                      (417, 322), (405, 342), (385, 367), (365, 393), (385, 420), (405, 448),
                                      (414, 468), (408, 477), (388, 473), (368, 460), (348, 445), (332, 428),
                                      (315, 412), (308, 386)], rim=5.0, **TAIL),
        dict(name="pectoral", parent="spine.1", base=(148, 448), out=75, dir=(30, -32, -37), face=(0.8, 0.1, 0.55),
             outline=[(-10, -8), (8, -15), (28, -19), (44, -15), (52, -5), (53, 4), (46, 14), (28, 18), (8, 14),
                      (-10, 8)], rim=5.0, **PAIRED),
        dict(name="pelvic", parent="spine.3", base=(195, 482), out=30, dir=(8, -45, -40), face=(0.8, 0, 0.6),
             outline=[(-10, -10), (12, -18), (35, -20), (52, -14), (60, -2), (57, 10), (42, 18), (20, 17),
                      (-10, 10)], rim=5.0, **PAIRED),
    ],
    # colours by order: throat and belly, then the pale outer edges of the fins
    zones=[dict(kind="below", name="belly", curve=[(40, 420), (60, 430), (90, 444), (140, 462), (190, 470),
                                                   (240, 468), (280, 455), (310, 436), (335, 418)]),
           dict(kind="rim", name="finedge")],
    swim=CARP_SWIM, fin_limits=LOW_PELVIC,
)

SHAPES["koi"] = dict(
    length=415.0, centre=(235.5, 401.5),
    grid=1.8, body_tris=7600, sigma=2.5, blend=14.0,
    body=[(30, 452, 470, 5), (36, 430, 482, 30), (45, 410, 492, 48), (58, 390, 500, 64), (75, 370, 506, 76),
          (95, 355, 510, 86), (120, 342, 513, 92), (150, 331, 515, 95), (180, 324, 515, 95), (210, 322, 513, 93),
          (240, 324, 508, 88), (270, 330, 500, 80), (300, 340, 488, 68), (325, 352, 474, 55), (345, 366, 462, 42),
          (360, 378, 452, 32), (372, 385, 446, 24), (385, 390, 442, 16)],
    egg=0.04,
    spine=((140, 418), (365, 415)), spine_bones=6, snout=(30, 461), head_tip=(36, 455), tail_tip=(440, 400),
    jaw=((62, 480), (36, 472)), chin=dict(at=(48, 478), r=(12, 5, 8)),
    mouth=dict(y=470, half=12, r=2.2, depth=0.6),
    eye=dict(EYE, at=(100, 425), r=29),
    # two pairs of short barbels: at the corners of the mouth, and smaller ones on the upper lip
    barbels=[dict(base=(58, 470), out=40, tip=(70, 490), tip_out=60, r=(3.6, 2.2), bone="head"),
             dict(base=(36, 462), out=14, tip=(26, 466), tip_out=26, r=(2.6, 1.8), bone="head")],
    fins=[
        dict(name="dorsal.1", parent="spine.3", bone=((230, 330), (230, 282)), follow=True, height=50,
             outline=[(160, 340), (168, 318), (182, 298), (200, 284), (218, 279), (238, 284), (262, 296), (290, 310),
                      (315, 322), (335, 334), (342, 350), (300, 346), (220, 338)], **FIN),
        dict(name="anal", parent="spine.6", bone=((338, 468), (352, 485)), follow=True, height=22,
             outline=[(322, 462), (328, 476), (340, 486), (352, 488), (360, 480), (360, 465), (350, 455), (335, 458)],
             **FIN),
        dict(name="tailfin", outline=[(360, 392), (372, 378), (390, 360), (410, 340), (428, 322), (440, 318),
                                      (442, 330), (432, 352), (418, 378), (406, 400), (418, 425), (430, 450),
                                      (436, 472), (428, 480), (412, 470), (392, 450), (375, 435), (362, 425),
                                      (352, 405)], **TAIL),
        dict(name="pectoral", parent="spine.1", base=(185, 490), out=55, dir=(55, -12, -40), face=(0.15, 1, 0.1),
             outline=[(-12, -10), (10, -20), (35, -25), (55, -20), (66, -8), (68, 4), (60, 16), (40, 23), (15, 20),
                      (-12, 10)], **PAIRED),
        dict(name="pelvic", parent="spine.5", base=(300, 478), out=30, dir=(30, -20, -40), face=(0.3, 1, 0.2),
             outline=SMALL_PADDLE, **PAIRED),
    ],
    # red patches along the top: a cap on the crown, then two big ones either side of the dorsal fin
    zones=[dict(kind="patches", name="patches", patches=[
        dict(points=[(72, 360), (80, 340), (100, 330), (130, 326), (150, 334), (154, 350), (140, 362), (108, 364)],
             top=[(76, 0), (84, 30), (104, 46), (130, 47), (150, 34), (158, 0), (150, -34), (130, -47), (104, -46),
                  (84, -30)]),
        dict(points=[(170, 332), (215, 322), (262, 330), (272, 350), (262, 372), (240, 380), (232, 400), (215, 412),
                     (200, 400), (195, 375), (175, 360)], gap=12),
        dict(points=[(288, 352), (318, 348), (348, 362), (352, 380), (338, 395), (318, 402), (300, 395), (290, 375)],
             gap=12)])],
    views=[(28, 275, 443, 528), (445, 273, 706, 520), (712, 262, 1068, 500), (1075, 275, 1350, 528)],
    swim=CARP_SWIM, fin_limits=FIN_LIMITS,
)

SHAPES["salmon"] = dict(
    length=440.0, centre=(248.0, 403.5),
    grid=1.8, body_tris=3500, sigma=2.5, blend=12.0,
    body=[(30, 420, 432, 4), (36, 405, 445, 20), (45, 392, 455, 31), (60, 378, 466, 41), (80, 366, 476, 50),
          (105, 355, 485, 56), (135, 346, 492, 61), (170, 339, 497, 64), (205, 336, 499, 64), (240, 338, 498, 62),
          (275, 344, 492, 57), (310, 353, 481, 48), (340, 364, 468, 38), (365, 375, 456, 30), (385, 385, 446, 22),
          (400, 391, 441, 17), (412, 394, 438, 12)],
    egg=0.05,
    spine=((150, 418), (398, 416)), spine_bones=8, snout=(30, 426), head_tip=(36, 425), tail_tip=(466, 402),
    jaw=((62, 442), (34, 436)), chin=dict(at=(45, 442), r=(10, 4, 7)),
    mouth=dict(y=437, half=11, r=2.2, depth=0.6),
    eye=dict(EYE, at=(97, 418), r=22),
    fins=[
        dict(name="dorsal.1", parent="spine.4", bone=((245, 342), (252, 292)), follow=True, height=45,
             outline=[(200, 345), (205, 325), (222, 306), (245, 292), (262, 289), (274, 300), (284, 318), (290, 338),
                      (282, 350), (240, 348)], **FIN),
        dict(name="adipose", ride="chain",
             outline=[(336, 370), (341, 360), (351, 355), (362, 357), (368, 365), (366, 374), (350, 375)],
             core=4.5, edge=3.0, depth=6),
        dict(name="anal", parent="spine.7", bone=((348, 466), (362, 484)), follow=True, height=25,
             outline=[(328, 460), (334, 473), (346, 484), (360, 487), (370, 480), (368, 463), (355, 452), (340, 454)],
             **FIN),
        dict(name="tailfin", outline=[(398, 392), (410, 378), (425, 360), (445, 342), (462, 334), (466, 345),
                                      (458, 372), (450, 400), (458, 430), (466, 458), (462, 470), (444, 462),
                                      (425, 445), (410, 430), (398, 420), (392, 405)], **TAIL),
        dict(name="pectoral", parent="spine.1", base=(170, 478), out=36, dir=(35, -30, -40), face=(0.6, 0.6, 0.3),
             outline=PADDLE, **PAIRED),
        dict(name="pelvic", parent="spine.4", base=(265, 478), out=24, dir=(20, -25, -40), face=(0.6, 0.6, 0.3),
             outline=SMALL_PADDLE, **PAIRED),
    ],
    # colours by order: dark back and crown, white belly and throat, X-shaped spots above the lateral line, grey fins
    zones=[dict(kind="above", name="back", curve=[(28, 412), (60, 386), (120, 372), (200, 368), (280, 372),
                                                  (350, 388), (420, 404)]),
           dict(kind="below", name="belly", curve=[(28, 440), (80, 462), (150, 470), (250, 471), (330, 460),
                                                   (410, 440)]),
           # ten round spots in two staggered rows along the upper flank, and two on the gill cover
           dict(kind="spots", name="spots", fine=(1.1, 0.35), regions=[
               dict(at=[(190, 384), (240, 386), (290, 389), (336, 398), (215, 401), (265, 403), (312, 408),
                        (358, 412), (138, 398), (157, 413)], r=5)]),
           dict(kind="fins", name="fins")],
    views=[(28, 287, 468, 520), (466, 287, 668, 515), (668, 318, 1072, 500), (1072, 287, 1346, 520)],
    swim=SALMONID_SWIM, fin_limits=LOW_PELVIC,
)

SHAPES["trout"] = dict(
    length=417.0, centre=(251.5, 401.0),
    grid=1.8, body_tris=3600, sigma=2.5, blend=12.0,
    body=[(43, 400, 412, 5), (48, 385, 428, 24), (56, 375, 440, 34), (67, 365, 448, 42), (85, 352, 456, 52),
          (110, 342, 463, 58), (140, 334, 469, 62), (170, 329, 473, 65), (200, 326, 475, 66), (230, 327, 475, 66),
          (260, 331, 472, 65), (290, 338, 466, 60), (315, 346, 456, 52), (337, 356, 444, 44), (357, 366, 434, 36),
          (377, 374, 426, 29), (390, 378, 423, 23), (402, 380, 421, 16)],
    egg=0.03,
    spine=((140, 402), (392, 400)), spine_bones=8, snout=(43, 406), head_tip=(48, 406), tail_tip=(457, 398),
    jaw=((68, 422), (46, 418)), chin=dict(at=(54, 422), r=(10, 4, 7)),
    mouth=dict(y=418, half=11, r=2.2, depth=0.6),
    eye=dict(EYE, at=(87, 398), r=20),
    fins=[
        dict(name="dorsal.1", parent="spine.4", bone=((245, 334), (250, 290)), follow=True, height=45,
             outline=[(198, 332), (206, 312), (220, 296), (240, 287), (255, 286), (270, 294), (284, 306), (290, 322),
                      (286, 340), (250, 338), (215, 336)], **FIN),
        dict(name="adipose", ride="chain",
             outline=[(323, 356), (328, 347), (339, 343), (352, 345), (360, 353), (358, 362), (340, 362)],
             core=4.5, edge=3.0, depth=6),
        dict(name="anal", parent="spine.7", bone=((330, 455), (350, 478)), follow=True, height=28,
             outline=[(305, 445), (312, 460), (326, 474), (342, 482), (358, 480), (364, 468), (358, 452), (345, 440),
                      (325, 440)], **FIN),
        dict(name="tailfin", outline=[(388, 382), (400, 368), (418, 352), (438, 340), (452, 334), (457, 345),
                                      (452, 372), (440, 398), (452, 425), (458, 452), (452, 460), (436, 455),
                                      (418, 442), (400, 430), (388, 420), (382, 400)], **TAIL),
        dict(name="pectoral", parent="spine.1", base=(150, 448), out=36, dir=(30, -35, -40), face=(0.7, 0.4, 0.5),
             outline=PADDLE, **PAIRED),
        dict(name="pelvic", parent="spine.4", base=(238, 462), out=22, dir=(15, -35, -40), face=(0.7, 0.4, 0.5),
             outline=SMALL_PADDLE, **PAIRED),
    ],
    # colours by order: the pink side band (with the cheek), white belly, black spots, olive-grey fins; the fins are
    # painted before the spots so the spots on the dorsal and tail fins show
    zones=[dict(kind="band", name="band", x=(100, 392),
                top=[(95, 370), (150, 374), (250, 377), (350, 384), (395, 388)],
                bottom=[(95, 425), (150, 419), (250, 416), (350, 411), (395, 408)],
                patches=[dict(points=[(102, 362), (140, 356), (158, 376), (156, 425), (142, 450), (112, 452),
                                      (100, 422)])]),
           dict(kind="below", name="belly", curve=[(43, 418), (70, 428), (95, 427), (150, 421), (250, 418),
                                                   (350, 413), (400, 410)]),
           dict(kind="spots", name="spots", seed=5, fine=(1.1, 0.35), regions=[
               dict(points=[(135, 342), (260, 332), (385, 365), (385, 371), (135, 368)], n=13, r=4.2),
               dict(points=[(160, 424), (370, 416), (370, 428), (160, 440)], n=7, r=4.2),
               dict(on="dorsal.1", points=[(214, 304), (278, 300), (284, 326), (210, 328)], n=5, r=4.2),
               dict(on="tailfin", points=[(404, 356), (448, 344), (450, 452), (404, 426)], n=8, r=4.2)]),
           dict(kind="fins", name="fins")],
    paint_order=[0, 1, 3, 2],
    swim=SALMONID_SWIM, fin_limits=LOW_PELVIC,
)

SHAPES["catfish"] = dict(
    length=446.0, centre=(259.0, 414.0),
    grid=1.8, body_tris=3700, sigma=2.5, blend=12.0,
    # a broad, flat-bottomed head tapering to a narrow tail base
    body=[(36, 405, 425, 8), (40, 396, 434, 28), (46, 390, 442, 40), (55, 386, 450, 52), (67, 382, 458, 60),
          (85, 372, 467, 67), (100, 364, 473, 72), (115, 357, 477, 76), (140, 351, 481, 79), (165, 346, 484, 78),
          (200, 344, 486, 73), (230, 343, 485, 67), (255, 347, 482, 61), (275, 350, 478, 55), (295, 355, 472, 48),
          (320, 360, 461, 39), (345, 366, 448, 30), (365, 372, 437, 24), (385, 375, 428, 19), (400, 377, 424, 15),
          (410, 378, 422, 12)],
    egg=0.08,
    spine=((150, 416), (400, 400)), spine_bones=8, snout=(36, 415), head_tip=(42, 414), tail_tip=(482, 398),
    jaw=((70, 440), (40, 432)), chin=dict(at=(50, 440), r=(16, 5, 8)),
    mouth=dict(y=429, half=30, r=2.4, depth=0.6),
    eye=dict(EYE, at=(92, 408), r=15),
    # eight barbels on the head: a long pair from the corners of the mouth curving out, down and back, four short
    # ones under the chin and a short pair by the nostrils
    barbels=[dict(base=(44, 430), out=36, via=[(60, 440, 58), (86, 456, 78)], tip=(120, 474), tip_out=88,
                  r=(3.8, 2.4), bone="head"),
             # the chin strands trail back a few px under the belly, parallel to it; the nasal pair are short nubs
             dict(base=(52, 446), out=10, via=[(68, 462, 13)], tip=(94, 476), tip_out=18, r=(3.4, 2.4), bone="head"),
             dict(base=(56, 448), out=26, via=[(72, 463, 32)], tip=(98, 476), tip_out=42, r=(3.4, 2.4), bone="head"),
             dict(base=(50, 394), out=24, tip=(56, 390), tip_out=26, r=(3.2, 2.8), bone="head")],
    fins=[
        dict(name="dorsal.1", parent="spine.3", bone=((215, 350), (232, 290)), follow=True, height=55,
             outline=[(175, 354), (182, 335), (192, 318), (205, 304), (218, 293), (230, 286), (242, 282), (250, 284),
                      (254, 294), (255, 312), (254, 332), (252, 354), (215, 358)], **FIN),
        dict(name="adipose", ride="chain",
             outline=[(328, 368), (333, 357), (343, 352), (355, 351), (363, 356), (365, 366), (345, 370)],
             core=4.5, edge=3.0, depth=6),
        # the long anal fin rides the spine like the adipose fin: a bone of its own would swing its front into the
        # belly when the body curls
        dict(name="anal", ride="chain",
             outline=[(290, 462), (294, 474), (306, 482), (328, 479), (350, 470), (370, 458), (385, 446), (392, 432),
                      (380, 425), (350, 436), (318, 450)], **FIN),
        dict(name="tailfin", outline=[(390, 380), (406, 364), (425, 350), (450, 337), (474, 330), (482, 336),
                                      (472, 356), (452, 380), (432, 400), (452, 424), (466, 444), (472, 460),
                                      (462, 464), (440, 454), (416, 440), (400, 430), (388, 400)], **TAIL),
        dict(name="pectoral", parent="spine.1", base=(168, 455), out=55, dir=(30, -38, -40), face=(0.7, 0.4, 0.5),
             outline=PADDLE, **PAIRED),
        dict(name="pelvic", parent="spine.4", base=(252, 470), out=24, dir=(18, -32, -40), face=(0.7, 0.4, 0.5),
             outline=PADDLE, **PAIRED),
    ],
    # colours by order: silver-grey lower sides, white belly and chin, black spots, dark grey barbels
    zones=[dict(kind="below", name="sides", curve=[(34, 404), (80, 394), (140, 387), (200, 384), (260, 385),
                                                   (320, 390), (380, 396), (420, 400)]),
           dict(kind="below", name="belly", curve=[(34, 432), (60, 444), (100, 454), (160, 460), (230, 464),
                                                   (280, 468), (310, 474), (340, 480)]),
           dict(kind="spots", name="spots", fine=(0.8, 0.25), dense=(7, 1), regions=[
               dict(at=[(160, 400), (198, 397), (240, 398), (282, 400), (322, 404), (358, 408), (178, 420),
                        (220, 418), (262, 421), (304, 423), (345, 424), (218, 442), (252, 444), (290, 442)],
                    r=5.0)]),
           dict(kind="barbels", name="barbels")],
    views=[(35, 280, 490, 510), (485, 270, 735, 505), (720, 170, 970, 645), (970, 280, 1355, 545)],
    view_turns={"top": 180},
    swim=SALMONID_SWIM, fin_limits=LOW_PELVIC,
)

SHAPES["piranha"] = dict(
    length=377.0, centre=(225.5, 394.0),
    grid=1.8, body_tris=4400, sigma=2.5, blend=14.0,
    # a deep, round body with a blunt head; the heavy lower jaw (the chin) juts out in front of the snout
    body=[(44, 398, 420, 12), (47, 385, 436, 25), (55, 368, 446, 36), (67, 347, 458, 45), (80, 333, 468, 51),
          (97, 316, 477, 56), (117, 303, 486, 60), (137, 295, 492, 62), (160, 290, 497, 62), (185, 287, 501, 61),
          (215, 289, 501, 58), (245, 296, 494, 53), (270, 310, 480, 46), (290, 326, 462, 38), (310, 343, 437, 28),
          (325, 354, 415, 20), (338, 360, 402, 14), (348, 362, 398, 11)],
    egg=0.05,
    spine=((150, 394), (338, 381)), spine_bones=6, snout=(44, 409), head_tip=(50, 408), tail_tip=(412, 388),
    jaw=((78, 432), (40, 424)), chin=dict(at=(55, 428), r=(34, 12, 18)),
    mouth=dict(y=419, half=26, r=2.2, depth=0.6),
    eye=dict(EYE, at=(90, 390), r=22),
    # one small, round-tipped tooth a side standing on the lower lip in front of the snout, as the sheet has it:
    # a longer row read as a zip
    teeth=[dict(base=(43, 421), out=18, tip=(43, 415.5), tip_out=18, r=(3.8, 3.0), bone="jaw", k=1.5)],
    fins=[
        dict(name="dorsal.1", parent="spine.3", bone=((235, 298), (242, 256)), follow=True, height=45,
             outline=[(187, 296), (195, 272), (205, 258), (225, 252), (245, 254), (262, 268), (278, 290), (285, 312),
                      (283, 326), (250, 306), (215, 298)], **FIN),
        dict(name="adipose", ride="chain",
             outline=[(293, 344), (298, 334), (308, 328), (318, 330), (324, 338), (322, 350), (305, 350)],
             core=4.5, edge=3.0, depth=6),
        dict(name="anal", parent="spine.5", bone=((290, 466), (296, 500)), follow=True, height=30,
             outline=[(255, 484), (262, 498), (278, 507), (295, 504), (308, 492), (316, 474), (320, 452), (318, 432),
                      (300, 445), (278, 465)], rim=8.0, rim_beyond=290, **FIN),
        dict(name="tailfin", outline=[(335, 362), (350, 348), (368, 334), (388, 322), (408, 315), (414, 322),
                                      (410, 345), (400, 365), (388, 385), (400, 410), (410, 440), (412, 462),
                                      (402, 464), (385, 452), (365, 435), (348, 418), (335, 405), (330, 385)],
             rim=9.0, rim_beyond=365, **TAIL),
        dict(name="pectoral", parent="spine.1", base=(150, 462), out=38, dir=(30, -22, -45), face=(0.7, 0.3, 0.6),
             outline=PADDLE, **PAIRED),
        dict(name="pelvic", parent="spine.2", base=(205, 496), out=12, dir=(15, -30, -40), face=(0.6, 0.6, 0.3),
             outline=SMALL_PADDLE, **PAIRED),
    ],
    # colours by order: red throat, belly and lower fins; black edges on the anal and tail fins (where the sheet
    # puts them); pale glitter flecks and teeth; dark grey dorsal, adipose and tail fins (painted first)
    zones=[dict(kind="union", name="red", of=[
               dict(kind="below", curve=[(36, 428), (80, 432), (130, 436), (190, 442), (240, 446), (280, 448),
                                         (320, 445)]),
               dict(kind="fins", only=["pectoral", "pelvic", "anal"], where="fins")]),
           dict(kind="rim", name="edges"),
           dict(kind="union", name="flecks", fine=(0.6, 0.2), dense=(5, 1), of=[
               dict(kind="spots", seed=3, regions=[
                   dict(points=[(150, 330), (200, 312), (255, 312), (300, 345), (322, 385), (300, 420), (220, 432),
                                (150, 415)], n=18, r=3.0)]),
               dict(kind="teeth")]),
           dict(kind="fins", name="fins", only=["dorsal", "adipose", "tailfin"])],
    paint_order=[3, 0, 1, 2],
    views=[(35, 245, 420, 535), (435, 245, 625, 530), (645, 270, 1025, 525), (1035, 245, 1350, 535)],
    swim=CARP_SWIM, fin_limits=LOW_PELVIC,
)

# tunas swim with a stiff body: the wave is almost all in the narrow tail base and the rigid crescent tail
TUNA_SWIM = dict(amp=(0.01, 0.16), tail=0.5, head=0.015, lag=0.08, pectoral=(0.06, 0.03))

SHAPES["tuna"] = dict(
    length=394.0, centre=(229.5, 412.0),
    grid=1.8, body_tris=4200, sigma=2.5, blend=12.0,
    # a torpedo, round in section, with a pointed head and a very narrow tail base
    body=[(33, 413, 427, 8), (38, 403, 440, 24), (48, 392, 460, 40), (60, 377, 472, 54), (78, 359, 485, 67),
          (98, 345, 493, 77), (118, 335, 500, 84), (140, 328, 504, 89), (165, 325, 507, 91), (195, 325, 509, 91),
          (225, 328, 506, 88), (250, 334, 499, 82), (270, 341, 490, 74), (295, 351, 476, 62), (320, 364, 458, 46),
          (340, 375, 440, 32), (355, 384, 425, 21), (366, 390, 416, 14), (375, 393, 411, 10), (382, 394, 410, 9)],
    egg=0.0,
    spine=((150, 416), (375, 402)), spine_bones=8, snout=(33, 420), head_tip=(40, 419), tail_tip=(427, 410),
    jaw=((62, 442), (36, 432)), chin=dict(at=(58, 448), r=(8, 2, 5)),      # inside: a plain mouth line, no pout
    mouth=dict(y=431, half=11, r=2.0, depth=0.5),
    eye=dict(EYE, at=(98, 412), r=22),
    fins=[
        # the first dorsal fin folded down into its groove: a low ridge riding the spine; the second tall, pointed
        dict(name="dorsal.1", ride="chain",
             outline=[(160, 331), (175, 323), (195, 319), (218, 319), (238, 323), (252, 332), (248, 338),
                      (200, 335)], **FIN),
        dict(name="dorsal.2", parent="spine.5", bone=((280, 346), (298, 316)), follow=True, height=30,
             outline=[(258, 344), (266, 332), (278, 322), (292, 314), (304, 310), (302, 320), (298, 334), (300, 354),
                      (280, 350)], **FIN),
        dict(name="anal", parent="spine.6", bone=((304, 470), (312, 500)), follow=True, height=28,
             outline=[(292, 472), (298, 488), (306, 500), (314, 508), (318, 496), (315, 478), (310, 464)], **FIN),
        dict(name="tailfin", outline=[(366, 396), (380, 384), (394, 370), (408, 354), (420, 340), (427, 334),
                                      (428, 342), (420, 362), (410, 382), (404, 398), (404, 414), (410, 432),
                                      (420, 454), (426, 478), (426, 488), (418, 484), (405, 466), (392, 448),
                                      (380, 428), (366, 412)], **TAIL),
        dict(name="pectoral", parent="spine.1", base=(188, 428), out=84, dir=(20, -12, -45), face=(0.9, 0.2, 0.3),
             outline=[(-8, -7), (8, -10), (24, -9), (36, -4), (40, 0), (34, 5), (20, 8), (6, 9), (-8, 7)],
             **PAIRED),
        dict(name="pelvic", parent="spine.2", base=(178, 498), out=28, dir=(10, -40, -30), face=(0.8, 0.2, 0.5),
             outline=SMALL_PADDLE, **PAIRED),
        # a keel on each side of the tail base: a low plate lying flat
        dict(name="keel", parent="spine.8", base=(358, 403), out=14, dir=(0.08, 0, -1), face=(0, 1, 0),
             outline=[(-10, -3), (0, -4.5), (14, -4), (20, 0), (14, 4), (0, 4.5), (-10, 3)],
             core=4.5, edge=3.2, depth=6),
    ],
    finlets=dict(top=[305, 318, 331, 343, 354, 364], bottom=[312, 324, 336, 347, 357, 366], size=11.0,
                 core=4.5, edge=3.2, depth=5),
    # colours by order: silver-white lower sides and belly (and the pale anal fin), yellow finlets, a reddish
    # brown second dorsal fin, dark blue-grey first dorsal, pectoral, pelvic and tail fins and keels
    zones=[dict(kind="union", name="belly", of=[
               dict(kind="below", curve=[(30, 410), (60, 395), (100, 387), (150, 384), (200, 383), (260, 384),
                                         (320, 388), (370, 392), (400, 395)]),
               dict(kind="fins", only=["anal"])]),
           dict(kind="fins", name="finlets", only=["finlet"]),
           dict(kind="fins", name="dorsal2", only=["dorsal.2"]),
           dict(kind="fins", name="fins", only=["dorsal.1", "pectoral", "pelvic", "tailfin", "keel"])],
    views=[(28, 280, 430, 540), (430, 280, 668, 535), (678, 280, 1068, 530), (1072, 280, 1352, 540)],
    swim=TUNA_SWIM, fin_limits=LOW_PELVIC,
)

SHAPES["barracuda"] = dict(
    length=414.0, centre=(253.0, 403.0),
    grid=1.8, body_tris=3600, sigma=2.5, blend=12.0,
    # a long cigar with a pointed head; the long lower jaw (the chin) juts a little past the snout
    body=[(46, 405, 425, 8), (58, 390, 436, 21), (70, 384, 443, 28), (85, 376, 449, 35), (100, 368, 455, 42),
          (120, 356, 461, 51), (140, 347, 466, 57), (165, 339, 471, 61), (190, 334, 474, 62), (220, 333, 474, 62),
          (250, 334, 472, 60), (275, 337, 467, 56), (295, 341, 461, 50), (318, 348, 452, 42), (340, 356, 442, 34),
          (360, 363, 432, 26), (375, 367, 427, 19), (388, 368, 425, 14)],
    egg=0.0,
    spine=((150, 404), (385, 397)), spine_bones=8, snout=(46, 415), head_tip=(52, 414), tail_tip=(460, 394),
    jaw=((100, 435), (44, 428)), chin=dict(at=(62, 430), r=(16, 7, 21)),
    # a closed mouth: the groove runs from the tip of the snout back along the jaw to below the eye
    mouth=dict(y=423, half=8, r=2.2, depth=0.6, to=(104, 431)),
    eye=dict(EYE, at=(123, 392), r=19),
    fins=[
        dict(name="dorsal.1", parent="spine.3", bone=((232, 336), (236, 290)), follow=True, height=45,
             outline=[(192, 338), (198, 318), (208, 300), (220, 289), (235, 285), (250, 290), (262, 300), (270, 316),
                      (273, 338), (230, 341)], **FIN),
        dict(name="dorsal.2", parent="spine.6", bone=((322, 352), (340, 322)), follow=True, height=35,
             outline=[(298, 350), (303, 335), (312, 323), (326, 316), (342, 314), (352, 316), (350, 326), (345, 340),
                      (350, 358), (325, 356)], **FIN),
        dict(name="anal", parent="spine.6", bone=((330, 448), (345, 480)), follow=True, height=30,
             outline=[(304, 448), (310, 462), (320, 474), (334, 482), (348, 486), (356, 484), (352, 470), (350, 455),
                      (345, 442), (325, 446)], **FIN),
        dict(name="tailfin", outline=[(380, 372), (392, 358), (406, 343), (422, 330), (440, 320), (458, 314),
                                      (462, 322), (450, 345), (435, 372), (425, 397), (436, 422), (450, 448),
                                      (460, 470), (450, 474), (432, 464), (414, 450), (398, 436), (385, 424),
                                      (378, 398)], **TAIL),
        dict(name="pectoral", parent="spine.1", base=(195, 425), out=52, dir=(40, -14, -38), face=(0.9, 0.2, 0.35),
             outline=SMALL_PADDLE, **PAIRED),
        dict(name="pelvic", parent="spine.2", base=(205, 468), out=16, dir=(10, -35, -35), face=(0.8, 0.2, 0.5),
             outline=SMALL_PADDLE, **PAIRED),
    ],
    # colours by order: blue-grey back (and the first dorsal and paired fins, as the sheet shows), white belly and
    # fin tips, dark grey bars, black blotches, dark violet second dorsal, anal and tail fins (painted first)
    zones=[dict(kind="union", name="back", of=[
               dict(kind="above", curve=[(44, 405), (70, 388), (100, 372), (130, 360), (170, 350), (220, 345),
                                         (270, 346), (320, 352), (370, 366), (420, 376)]),
               dict(kind="fins", only=["dorsal.1", "pectoral", "pelvic"])]),
           dict(kind="union", name="belly", of=[
               dict(kind="below", curve=[(44, 432), (80, 448), (130, 458), (200, 463), (260, 461), (310, 455),
                                         (350, 446), (380, 436), (400, 432)]),
               dict(kind="patches", where="fins", patches=[
                   dict(points=[(442, 321), (466, 332), (480, 300), (450, 292)]),
                   dict(points=[(442, 467), (466, 455), (478, 484), (450, 490)]),
                   dict(points=[(334, 300), (362, 300), (362, 330), (340, 322)]),
                   dict(points=[(338, 490), (340, 478), (362, 470), (364, 492)])])]),
           dict(kind="spots", name="bars", dense=(7, 1), regions=[
               dict(at=[(211, 371), (238, 371), (265, 372)], r=5.0, h=10.5, shape="bar"),
               dict(at=[(291, 374), (313, 377)], r=4.6, h=8.5, shape="bar"),
               dict(at=[(334, 381), (356, 384)], r=4.2, h=5, shape="bar")]),
           dict(kind="spots", name="blotches", fine=(1.1, 0.35), dense=(7, 1), regions=[
               dict(at=[(290, 420), (268, 439), (306, 434), (336, 415), (354, 425)], r=5.2)]),
           dict(kind="fins", name="fins", only=["dorsal.2", "anal", "tailfin"])],
    paint_order=[4, 0, 1, 2, 3],
    views=[(36, 280, 465, 510), (485, 280, 668, 510), (676, 290, 1048, 485), (1048, 280, 1340, 510)],
    # the low pectoral fins lie close along the flank: they may not swing in toward it
    swim=SALMONID_SWIM, fin_limits=dict(LOW_PELVIC, pectoral=dict(yaw=(-0.4, 0.0), roll=(-0.05, 0.25))),
)


def preset(plan):
    S = SHAPES[plan["id"]]
    return S, plan["size"]["length_m"] / S["length"]


# ---------------------------------------------------------------- the design: parts, bones, zones

class Design:
    pass


def design(plan):
    S, s = preset(plan)
    CX, CY = S["centre"]

    def P(x, y, out=0.0):
        """Side-view pixels (and pixels out from the midline) -> animal space, metres."""
        return np.array([out, CY - y, CX - x], float) * s

    d = Design()
    d.S, d.s, d.P = S, s, P
    n = S["spine_bones"]
    spine = [f"spine.{i + 1}" for i in range(n)]
    d.spine = spine
    (x0, y0), (x1, y1) = S["spine"]
    joints = [P(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n) for i in range(n + 1)]
    d.joints = joints

    # bones -----------------------------------------------------------------
    F = (0, 0, 1)
    bones = [dict(name="root", head=(0, 0, 0), tail=(0, 0, 10 * s), up=(0, 1, 0))]
    for i, name in enumerate(spine):
        bones.append(dict(name=name, head=joints[i], tail=joints[i + 1], parent=spine[i - 1] if i else "root",
                          connect=i > 0))
    bones += [dict(name="head", head=joints[0], tail=P(*S["head_tip"]), parent=spine[0]),
              dict(name="jaw", head=P(*S["jaw"][0]), tail=P(*S["jaw"][1]), parent="head"),
              dict(name="tailfin", head=joints[-1], tail=P(*S["tail_tip"]), parent=spine[-1], connect=True)]

    # shape parts -----------------------------------------------------------
    body = loft("body", [((CX - x) * s, (CY - t) * s, (CY - b) * s, w * s) for x, t, b, w in S["body"]],
                egg=S["egg"], bind=Chain([P(*S["snout"])] + joints, ["head"] + spine, S["blend"] * s))
    c = S["chin"]
    chin = ellipsoid("chin", P(*c["at"]), np.array(c["r"], float) * s, k=3 * s, bind={"jaw": 1})
    parts = [body, chin]
    d.body_parts = [body, chin]
    d.fins = []
    for f in S["fins"] + finlets(S):
        kw = dict(core=f["core"] * s, edge=f["edge"] * s, depth=f["depth"] * s, k=4 * s)
        if "base" not in f:
            # a midline fin: the side view's plane, u forward, v up
            outline = [((CX - x) * s, (CY - y) * s) for x, y in f["outline"]]
            bone = f["name"]
            if f.get("bone") is not None:
                bones.append(dict(name=bone, head=P(*f["bone"][0]), tail=P(*f["bone"][1]), parent=f["parent"],
                                  up=F))
            if f.get("ride") == "chain":            # a small fin with no bone of its own (adipose): rides the spine
                bone, bind = None, body.bind
            else:
                bind = {bone: 1}
            fn = fin(f["name"], (0, 0, 0), (0, 0, 1), (0, 1, 0), outline, bind=bind, **kw)
            cut = None
            if "rim_beyond" in f:
                lim = (CX - f["rim_beyond"]) * s
                cut = lambda u, lim=lim: u - lim                       # noqa: E731  rim only behind x = rim_beyond
            d.fins.append(dict(name=f["name"], fin=fn, bone=bone, rim=f["rim"] * s if f.get("rim") else None,
                               cut=cut, follow=f.get("follow", False), height=f.get("height", 0) * s,
                               thick=(f["core"] + 2) * s))
            parts.append(fn.part)
            continue
        # a pair of fins: the left one from the preset, the right one mirrored
        u = np.array(f["dir"], float)
        u /= np.linalg.norm(u)
        n0 = np.array(f.get("face", (1, 0, 0)), float)
        nrm = n0 - u * (n0 @ u)
        nrm /= np.linalg.norm(nrm)
        v = np.cross(nrm, u)
        outline = [(a * s, b * s) for a, b in f["outline"]]
        length = max(a for a, _ in f["outline"]) * 0.85 * s
        for side, m in (("L", 1.0), ("R", -1.0)):
            M = np.array([m, 1, 1])
            o = P(*f["base"], f["out"]) * M
            bone = f"{f['name']}.{side}"
            bones.append(dict(name=bone, head=o, tail=o + u * M * length, parent=f["parent"]))
            fn = fin(bone, o, u * M, v * M, outline, bind={bone: 1}, **kw)
            lim = f.get("rim_beyond", 0) * s
            d.fins.append(dict(name=bone, fin=fn, bone=bone, rim=f["rim"] * s if f.get("rim") else None,
                               cut=lambda q, lim=lim: lim - q, follow=False, height=0, thick=(f["core"] + 2) * s))
            parts.append(fn.part)
    # barbels: thin paired feelers at the mouth, on the head or the jaw; `via` [(x, y, out) ...] bends a long one
    # into a chain of tapering cones. Teeth: the same short cones, set along a lip (out 0 gives a single front one)
    for key in ("barbels", "teeth"):
        setattr(d, key, [])
        for b in S.get(key, []):
            pts = [(b["base"], b["out"])] + [((x, y), o) for x, y, o in b.get("via", [])] + [(b["tip"], b["tip_out"])]
            radii = np.linspace(b["r"][0], b["r"][1], len(pts))
            for m in ((1.0, -1.0) if b["out"] else (1.0,)):
                M = np.array([m, 1, 1])
                for (p0, o0), (p1, o1), r0, r1 in zip(pts, pts[1:], radii, radii[1:]):
                    parts.append(round_cone(key[:-1] if key == "barbels" else "tooth", P(*p0, o0) * M,
                                            P(*p1, o1) * M, r0 * s, r1 * s, k=b.get("k", 2) * s, bind={b["bone"]: 1}))
                    getattr(d, key).append(parts[-1])
    # mouth: a groove across the front of the snout, following its curve
    mo = S["mouth"]
    xs = np.linspace(-mo["half"], mo["half"], 7)
    pts = np.array([P(S["snout"][0] - 6, mo["y"], x) for x in xs])
    if "to" in mo:                              # a long mouth: the groove runs back along both sides to `to`
        bx, by = mo["to"]
        side = np.array([side_surface(d, P(x, y)) for x, y in zip(np.linspace(S["snout"][0] + 4, bx, 14),
                                                                   np.linspace(mo["y"], by, 14))])
        pts = np.concatenate([side[::-1] * np.array([-1, 1, 1]), pts, side])
    surf = shapes.project([body], pts, 10)
    nrm = shapes.normals([body], surf)
    groove = surf - nrm * mo["depth"] * mo["r"] * s
    parts.append(tube("mouth", list(groove), [mo["r"] * s] * len(groove), k=1.0 * s, op="subtract"))
    d.parts = parts
    d.bones = bones
    d.bone_names = [b["name"] for b in bones]
    d.chain = body.bind

    # colour zones (negative inside), in the plan's colour order -------------------
    bands = []
    for b in S.get("bands", []):
        edges = []
        for key in ("front", "rear"):
            pts = sorted(((CY - y) * s, (CX - x) * s) for x, y in b[key])
            edges.append((np.array([p[0] for p in pts]), np.array([p[1] for p in pts])))
        bands.append(edges)

    def band_field(p):
        out = np.full(len(p), np.inf)
        for (yf, zf), (yr, zr) in bands:
            out = np.minimum(out, np.maximum(p[:, 2] - np.interp(p[:, 1], yf, zf),
                                             np.interp(p[:, 1], yr, zr) - p[:, 2]))
        return out

    def on_body(p):
        """Negative where the surface belongs to the body rather than to a fin."""
        fins_d = np.min([f["fin"].part.fn(p) for f in d.fins], 0)
        return shapes.field(d.body_parts, p) - fins_d

    # Each band edge is a black line with white inside it. Painting the black first over the band widened by the
    # line, then the white over the band narrowed by it, cuts the mesh twice per edge instead of three times.
    def white(p):
        return np.maximum(band_field(p) + S["line"] * s, on_body(p))

    def black(p):
        out = np.maximum(band_field(p) - S["line"] * s, on_body(p))
        body_d = shapes.field(d.body_parts, p)
        for f in d.fins:
            dd, t, u = f["fin"].plane(p)
            # the rim: near the fin's outline, off the body, and on this fin's plate (not another part beside it)
            rim = np.maximum.reduce([-dd - f["rim"], dd - s, 2 * s - body_d, t - f["thick"]])
            if f["cut"] is not None:
                rim = np.maximum(rim, f["cut"](u))
            out = np.minimum(out, rim)
        return out

    d.zones = [("white", white), ("black", black)]      # by colour: zone i is colours[i]
    d.paint_order = ["black", "white"]
    if "zones" in S:
        general_zones(d, S, s, P, CX, CY, on_body)
    return d


def finlets(S):
    """A row of small finlets along the top and the bottom of the tail stock (tunas, mackerels): `finlets` gives
    their x positions on the side view (`top`, `bottom`), their `size` in pixels and their thickness. Each is a
    little flag leaning back, rooted a few pixels inside the body's outline, riding the spine like an adipose fin."""
    fl = S.get("finlets")
    if not fl:
        return []
    xs = [b[0] for b in S["body"]]
    out = []
    for side, col, sign in (("top", 1, -1), ("bottom", 2, 1)):
        for j, x in enumerate(fl.get(side, [])):
            y0, h = float(np.interp(x, xs, [b[col] for b in S["body"]])), fl["size"]
            shape = [(-0.5, -0.35), (-0.35, 0.45), (0.05, 0.95), (0.45, 1.0), (0.5, 0.6), (0.4, -0.35)]
            out.append(dict(name=f"finlet.{side}{j + 1}", ride="chain",
                            outline=[(x + a * h, y0 + sign * b * h) for a, b in shape],
                            core=fl["core"], edge=fl["edge"], depth=fl["depth"]))
    return out


def general_zones(d, S, s, P, CX, CY, on_body):
    """Colour zones from the preset's `zones` list, by ORDER: zone i is the plan's colours[i + 1]. Kinds, all in
    side-view pixels: `below` / `above` a curve [(x, y) ...]; `band` between curves `top` and `bottom` (optionally
    only between x = `x` range, plus `patches`); `patches`, closed outlines seen from the side (`gap`: leave a strip
    that wide along the top midline; `top`: its outline seen from above, (x, out) with out + on the left); `spots`, regions each sampled with n round (`dot`) or X-shaped (`x`) spots,
    on the body's flanks or on a midline fin (or placed by hand with `at`; `shape="bar"` with half height `h` gives
    upright bars); `fins`, every fin, or `only` the fins named; `rim`, each fin's `rim` along its outer edge;
    `barbels` / `teeth`, those parts; `union`, one colour over the zones listed in `of`.
    `where`: body, fins or all. paint_order (indices) can paint a later colour first, e.g. fins under fin spots.
    Per zone, `fine` (shortest edge, crossing tolerance) cuts small marks rounder and `dense` (longest edge, how
    near) first splits the triangles round marks narrower than them (see densify())."""
    def curve(pts):
        q = sorted(((CX - x) * s, (CY - y) * s) for x, y in pts)
        zs, ys = np.array([a for a, _ in q]), np.array([b for _, b in q])
        return lambda z: np.interp(z, zs, ys)

    def outline(pts):
        return closed_spline([((CX - x) * s, (CY - y) * s) for x, y in pts], 48)

    def patches(items):
        polys = [(outline(it["points"]), it.get("gap", 0) * s,
                  closed_spline([((CX - x) * s, w * s) for x, w in it["top"]], 48) if "top" in it else None)
                 for it in items]

        def fn(p):
            out = np.full(len(p), np.inf)
            for poly, gap, top in polys:
                f = polygon_sdf(p[:, [2, 1]], poly)
                if gap:
                    f = patterns.soft_intersect(f, gap - np.abs(p[:, 0]), 8 * s)
                if top is not None:                 # bounded from above too, so a crown patch stays a rounded cap
                    f = patterns.soft_intersect(f, polygon_sdf(p[:, [2, 0]], top), 10 * s)
                out = np.minimum(out, f)
            return out
        return fn

    def spots(z, seed):
        body, fin_spots = [], []
        rng = np.random.default_rng(seed)
        for reg in z["regions"]:
            r = reg["r"] * s
            if "at" in reg:                         # spots placed by hand: (x, y) on the side view
                pts = [np.array([(CX - x) * s, (CY - y) * s]) for x, y in reg["at"]]
                reg = dict(reg, n=0)
            else:
                poly = outline(reg["points"])
                pts = []
                lo, hi = poly.min(0), poly.max(0)
            for _ in range(4000 if reg["n"] else 0):
                if len(pts) >= reg["n"]:
                    break
                q = lo + rng.random(2) * (hi - lo)
                if polygon_sdf(q[None, :], poly)[0] > -r or any(np.hypot(*(q - o)) < 2.8 * r for o in pts):
                    continue
                pts.append(q)
            for zq, yq in pts:
                if reg.get("on", "body") == "body":
                    c = side_surface(d, np.array([0.0, yq, zq]))
                    for m in (1.0, -1.0):
                        body.append((c * np.array([m, 1, 1]), r, reg.get("shape", "dot"), m, reg.get("h", 0) * s))
                else:
                    fin_spots.append((np.array([zq, yq]), r))

        def fn(p):
            out = np.full(len(p), np.inf)
            for c, r, shape, m, h in body:
                if shape == "bar":                  # an upright bar with round ends, on this flank only
                    f = np.maximum(np.hypot(p[:, 2] - c[2], np.maximum(np.abs(p[:, 1] - c[1]) - h, 0)) - r,
                                   -p[:, 0] * m)
                elif shape == "x":                    # two crossed bars in the side view's plane, on this flank only
                    dz, dy = p[:, 2] - c[2], p[:, 1] - c[1]
                    a, b = (dz + dy) / np.sqrt(2), (dz - dy) / np.sqrt(2)
                    arm = np.minimum(np.hypot(np.maximum(np.abs(a) - r, 0), b),
                                     np.hypot(np.maximum(np.abs(b) - r, 0), a))
                    f = np.maximum(arm - 0.38 * r, -p[:, 0] * m)
                else:
                    f = np.linalg.norm(p - c, axis=1) - r
                out = np.minimum(out, np.maximum(f, on_body(p)))
            for c, r in fin_spots:
                f = np.hypot(p[:, 2] - c[0], p[:, 1] - c[1]) - r
                out = np.minimum(out, np.maximum(f, -on_body(p)))
            return out
        return fn

    def rims(p):
        out = np.full(len(p), np.inf)
        body_d = shapes.field(d.body_parts, p)
        for f in d.fins:
            if f["rim"] is None:
                continue
            dd, t, u = f["fin"].plane(p)
            rim = np.maximum.reduce([-dd - f["rim"], dd - s, 2 * s - body_d, t - f["thick"]])
            if f["cut"] is not None:
                rim = np.maximum(rim, f["cut"](u))
            out = np.minimum(out, rim)
        return out

    def named(only):
        """The fins named in `only` (a fin pair by its base name, e.g. pectoral), and the others."""
        pick = [f["name"] in only or f["name"].split(".")[0] in only for f in d.fins]
        return ([f["fin"].part for f, k in zip(d.fins, pick) if k], [f["fin"].part for f, k in zip(d.fins, pick) if not k])

    def make(z, i):
        kind = z["kind"]
        where = z.get("where", "fins" if kind in ("fins", "rim") else "body")
        if kind == "below":
            c = curve(z["curve"])
            fn = lambda p, c=c: p[:, 1] - c(p[:, 2])                     # noqa: E731
        elif kind == "above":
            c = curve(z["curve"])
            fn = lambda p, c=c: c(p[:, 2]) - p[:, 1]                     # noqa: E731
        elif kind == "band":
            top, bot = curve(z["top"]), curve(z["bottom"])
            xr = [(CX - x) * s for x in z.get("x", (-1e9, 1e9))]
            extra = patches(z["patches"]) if z.get("patches") else None

            def fn(p, top=top, bot=bot, xr=xr, extra=extra):
                f = np.maximum.reduce([p[:, 1] - top(p[:, 2]), bot(p[:, 2]) - p[:, 1], p[:, 2] - xr[0],
                                       xr[1] - p[:, 2]])
                return np.minimum(f, extra(p)) if extra else f
        elif kind == "patches":
            fn = patches(z["patches"])
        elif kind == "spots":
            fn, where = spots(z, z.get("seed", 1)), "all"
        elif kind == "fins" and "only" in z:        # only the fins named, cut where they meet the others
            mine, rest = named(z["only"])
            fn = ((lambda p, a=mine, b=rest: shapes.field(a, p) - shapes.field(b, p)) if rest
                  else (lambda p: np.zeros(len(p)) - s))                # noqa: E731
        elif kind == "fins":
            fn = lambda p: np.zeros(len(p)) - s                         # noqa: E731
        elif kind == "rim":
            fn = rims
        elif kind in ("barbels", "teeth"):          # the barbels or teeth, cut where they meet the head
            fn = lambda p, a=getattr(d, kind): shapes.field(a, p) - shapes.field(d.body_parts, p)   # noqa: E731
            where = "all"
        elif kind == "union":                       # one colour over several zones, each with its own `where`
            fs = [make(m, i) for m in z["of"]]
            fn, where = (lambda p, fs=fs: np.min([g(p) for g in fs], 0)), "all"
        else:
            raise NotImplementedError(f"fish colour zone kind {kind!r}")
        if where == "body":
            fn = (lambda p, g=fn: np.maximum(g(p), on_body(p)))
        elif where == "fins":
            fn = (lambda p, g=fn: np.maximum(g(p), -on_body(p)))
        return fn

    zones = []
    for i, z in enumerate(S["zones"]):
        fn = make(z, i)
        zones.append((z.get("name", f"{z['kind']}{i + 1}"), fn))
        if "fine" in z:                             # small spots need a finer cut to come out round
            d.fine = dict(getattr(d, "fine", {}), **{zones[-1][0]: z["fine"]})
        if "dense" in z:                            # (longest edge, how near), px: see densify()
            d.dense = dict(getattr(d, "dense", {}), **{zones[-1][0]: z["dense"]})
    d.zones = zones
    d.paint_order = [zones[i][0] for i in S.get("paint_order", range(len(zones)))]


# ---------------------------------------------------------------- build

class Model:
    pass


def build(plan, with_outline=False):
    t0 = time.time()
    d = design(plan)
    S, s = d.S, d.s
    sid = plan["id"]
    coll = bpy.data.collections.new(sid)
    bpy.context.scene.collection.children.link(coll)

    # body surface
    V, F = shapes.body_mesh(d.parts, S["grid"] * s, S["body_tris"])
    Vsurf, Fsurf = V.copy(), F.copy()
    Mi = np.zeros(len(F), dtype=np.int64)
    zone_mats = [z[0] for z in d.zones]
    onto = lambda q: shapes.project(d.parts, q, 2)                  # noqa: E731
    for name in d.paint_order:
        i = zone_mats.index(name)
        fn = d.zones[i][1]
        # fin rims are narrower than the fin's triangles, and a band's field has a ridge down its middle
        fine = getattr(d, "fine", {}).get(name, (1.5, 0.5))          # (shortest edge, crossing tolerance), px
        extra = {}
        if name in getattr(d, "dense", {}):                          # marks narrower than the triangles
            max_len, near = d.dense[name]
            V, F, Mi = densify(V, F, Mi, fn, onto, max_len * s, near * s)
            extra = dict(rounds=12)                                  # and more rounds to finish the cut
        V, F, Mi = refine(V, F, Mi, fn, onto, min_len=fine[0] * s, tol=fine[1] * s, **extra)
        V, F, Mi = patterns.paint(V, F, Mi, fn(V), i + 1, project=onto)
        log(f"painted {name}: {len(F)} triangles")
    N = shapes.normals(d.parts, V)

    # eyes: inserted glossy domes with a painted highlight, mirrored so each catches the light from above and ahead
    e = S["eye"]
    eyes_V, eyes_F, eyes_N, eyes_M = [], [], [], []
    base = len(zone_mats) + 1
    for side in (1, -1):
        surf = side_surface(d, d.P(*e["at"])) * np.array([side, 1, 1])
        ns = shapes.normals(d.parts, surf[None, :])[0]
        n = ns + np.array(e.get("tilt", (0, 0, 0)), float) * np.array([side, 1, 1])
        n /= np.linalg.norm(n)
        c = surf - ns * e["r"] * s * e["sink"] + (n - ns) * e["r"] * s * e.get("push", 0.0)
        hl = np.array(e["highlight"], float) * np.array([side, 1, 1])
        hl /= np.linalg.norm(hl)
        Ve, Fe, Ne = shapes.dome(c, e["r"] * s, n, rings=e.get("rings", 12), segments=e.get("segments", 30),
                                 extent=2.5)
        Me = np.full(len(Fe), base)
        Ve, Fe, Me = patterns.paint(Ve, Fe, Me, math.cos(e["cap"]) - ((Ve - c) / (e["r"] * s)) @ hl, base + 1)
        Ne = np.concatenate([Ne, (Ve[len(Ne):] - c) / (e["r"] * s)])
        eyes_F.append(Fe + len(V) + sum(len(v) for v in eyes_V))
        eyes_V.append(Ve)
        eyes_N.append(Ne / np.linalg.norm(Ne, axis=1, keepdims=True))
        eyes_M.append(Me)
    V_all = np.concatenate([V] + eyes_V)
    F_all = np.concatenate([F] + eyes_F)
    M_all = np.concatenate([Mi] + eyes_M)
    N_all = np.concatenate([N] + eyes_N)
    hexes = [c["hex"] for c in plan["colours"]]
    mats = [materials.vinyl(f"{sid}.{name}", h) for name, h in zip(["body"] + zone_mats, hexes)]
    mats += [materials.eye(f"{sid}.eye"), materials.vinyl(f"{sid}.eye.highlight", "#ffffff")]
    body = shapes.mesh_object(f"{sid}.body", V_all, F_all, M_all, N_all, mats, coll)

    # rig and skin
    arm = rig.make_armature(sid, d.bones, coll)
    W = skin(d, V)
    We = np.zeros((len(V_all) - len(V), len(d.bone_names)))
    We[:, d.bone_names.index("head")] = 1
    rig.bind(body, arm, np.concatenate([W, We]), d.bone_names)
    meshes = [body]
    shell_obj = None
    if with_outline:
        Vo, Fo, Vs = outline_kit.shell(Vsurf, Fsurf, lambda q: shapes.normals(d.parts, q), S["outline_t"] * s,
                                       S["outline_tris"])
        omat = materials.outline(f"{sid}.outline")
        shell_obj = shapes.mesh_object(f"{sid}.outline", Vo, Fo, np.zeros(len(Fo), int),
                                       -shapes.normals(d.parts, Vs), [omat], coll)
        rig.bind(shell_obj, arm, skin(d, Vs), d.bone_names)
        meshes.append(shell_obj)
    log(f"mesh and rig built in {time.time() - t0:.1f} s")

    m = Model()
    m.design, m.armature, m.body, m.outline, m.meshes = d, arm, body, shell_obj, meshes
    m.rest_V = V_all
    m.speeds = {}
    m.actions = {}
    make_clips(m)
    log(f"{sid} built in {time.time() - t0:.1f} s")
    return m


def densify(V, F, M, field, project, max_len, near, rounds=8):
    """Split every edge longer than max_len that may come within `near` of a colour zone, until none is left.
    refine() probes only edge midpoints and triangle centres, so a mark narrower than half a decimated triangle can
    fall between every probe and never be painted. A distance-like field can't drop along an edge of length L below
    (f_a + f_b - L) / 2, so that bound finds every edge that may pass over a mark."""
    for _ in range(rounds):
        E = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1), axis=0)
        L = np.linalg.norm(V[E[:, 0]] - V[E[:, 1]], axis=1)
        E, L = E[L > max_len], L[L > max_len]
        if len(E):
            E = E[(field(V[E[:, 0]]) + field(V[E[:, 1]]) - L) / 2 < near]
        if not len(E):
            break
        V, F, M = split(V, F, M, E, project)
    return V, F, M


def side_surface(d, p):
    """The body's surface straight out to the animal's left of point p (found by bisection along +x), so a part
    placed from the side view lands exactly where the side view shows it."""
    lo, hi = 0.0, 1.0
    while shapes.field(d.body_parts, np.array([[hi, p[1], p[2]]]))[0] < 0:
        hi *= 2
    for _ in range(40):
        mid = (lo + hi) / 2
        if shapes.field(d.body_parts, np.array([[mid, p[1], p[2]]]))[0] < 0:
            lo = mid
        else:
            hi = mid
    return np.array([(lo + hi) / 2, p[1], p[2]])


def skin(d, V):
    """Smooth weights from the parts; then the long midline fins (dorsal, anal) hand their root over to the spine
    chain, so the fin's base bends with the body and only its upper part follows the fin's own bone."""
    W = rig.skin(d.parts, V, d.bone_names, d.S["sigma"] * d.s)
    index = {n: i for i, n in enumerate(d.bone_names)}
    body_d = None
    for f in d.fins:
        if not f["follow"]:
            continue
        if body_d is None:
            body_d = shapes.field(d.body_parts, V)
            C = d.chain.weights(V, index)
            C /= np.maximum(C.sum(1, keepdims=True), 1e-12)
        j = index[f["bone"]]
        wf = W[:, j].copy()
        g = util.smoothstep(0.0, 0.6 * f["height"], body_d)
        W[:, j] = wf * g
        W += (wf * (1 - g))[:, None] * C
    return W


# ---------------------------------------------------------------- posing

class Poser:
    def __init__(self, arm, d):
        self.skel = anim.Skeleton(arm)
        self.d = d
        self.names = set(d.bone_names)

    def pose(self, rot, move=(0, 0, 0)):
        """rot: {bone: (pitch, yaw, roll)} in animal axes (pair() fills in a .L/.R fin pair); bones the species doesn't
        have are skipped. move: spine.1 offset (animal space, metres)."""
        sk = self.skel
        b = {}
        limits = self.d.S.get("fin_limits", {})
        for name, a in rot.items():
            if name not in self.names:
                continue
            lim = limits.get(name.split(".")[0])
            if lim:
                # limits are for the left fin: mirror a right fin's angles into left terms, clamp, mirror back
                m = -1.0 if name.endswith(".R") else 1.0
                a = [a[0], a[1] * m, a[2] * m]
                for k, axis in enumerate(("pitch", "yaw", "roll")):
                    if axis in lim:
                        a[k] = min(max(a[k], lim[axis][0]), lim[axis][1])
                a = (a[0], a[1] * m, a[2] * m)
            b[name] = sk.pyr(name, *a)
        if any(abs(x) > 0 for x in move):
            r = sk.rest["spine.1"].to_3x3()
            b["spine.1"] = Matrix.Translation(r.inverted() @ Vector(bl(move))) @ b.get("spine.1", Matrix.Identity(4))
        return b


def pair(rot, name, left, right=None):
    """Pose a pair of fins: `left` (pitch, yaw, roll) on name.L; right defaults to the mirror of left. Mirroring
    across the midline keeps pitch and negates yaw and roll."""
    right = left if right is None else right
    rot[f"{name}.L"] = left
    rot[f"{name}.R"] = (right[0], -right[1], -right[2])


def pulse(t, a, b, rise, fall=None):
    """0 before a, eases to 1 over `rise`, holds, eases back to 0 ending at b over `fall`."""
    fall = rise if fall is None else fall
    if t <= a or t >= b:
        return 0.0
    return min(util.ease((t - a) / rise), util.ease((b - t) / fall))


def wave_amps(sw, n):
    lo, hi = sw["amp"]
    return [lo + (hi - lo) * (i / max(n - 1, 1)) ** 1.5 for i in range(n)]


def make_clips(m):
    d = m.design
    s = d.s
    sw = d.S["swim"]
    po = Poser(m.armature, d)
    n = len(d.spine)
    amps = wave_amps(sw, n)
    clips = {}

    # Swim: a wave travelling down the body, side to side, growing toward the tail; the head recoils a little against
    # it, the pectoral fins row, the dorsal and anal fins trail the wave like flags
    T = CLIPS["Swim"]
    w = 2 * math.pi / T
    fr = []
    for f in range(int(round(T * FPS)) + 1):
        t = f / FPS
        rot = {}
        for i, name in enumerate(d.spine):
            rot[name] = (0, amps[i] * math.sin(w * t - 2 * math.pi * sw["lag"] * i), 0)
        rot["tailfin"] = (0, sw["tail"] * math.sin(w * t - 2 * math.pi * sw["lag"] * (n + 0.5)), 0)
        rot["head"] = (0, -sw["head"] * math.sin(w * t + 0.4), 0)
        pa, pr = sw["pectoral"]
        pair(rot, "pectoral", (0, -0.12 + pa * math.sin(w * t), pr * (0.9 + math.cos(w * t))))
        pair(rot, "pelvic", (0.06 * math.sin(w * t), 0.1 * math.sin(w * t), 0))
        rot["dorsal.1"] = (0, 0, -0.10 * math.sin(w * t - 2 * math.pi * sw["lag"] * 2 - 0.6))
        rot["dorsal.2"] = (0, 0, -0.16 * math.sin(w * t - 2 * math.pi * sw["lag"] * 4.5 - 0.6))
        rot["anal"] = (0, 0, 0.16 * math.sin(w * t - 2 * math.pi * sw["lag"] * 4.5 - 0.6))
        rot["jaw"] = (0.05 * (1 - math.cos(w * t)) / 2, 0, 0)
        fr.append(po.pose(rot))
    clips["Swim"] = fr
    # cruising speed from the tail beat (Strouhal number): frequency x the tail tip's side-to-side travel / 0.3
    tip = []
    for b in fr:
        P = po.skel.fk(b)
        tip.append(po.skel.tail(P, "tailfin").x)
    m.tail_amplitude = max(tip) - min(tip)
    m.speeds["Swim"] = (1 / T) * m.tail_amplitude / STROUHAL

    # Idle: hovering in place. The pectoral fins scull in figure eights, left and right in turn; the body sways and
    # bobs gently, the tail fin flutters, the mouth breathes. Every motion is a whole number of cycles in the clip and
    # zero at its start, so the clip starts and ends in the rest pose and still loops smoothly.
    T = CLIPS["Idle"]
    fr = []
    for f in range(int(round(T * FPS)) + 1):
        t = f / FPS
        sway = math.sin(2 * math.pi * t / T)
        rot = {name: (0.012 * sway * (i == 0), 0.01 * (i + 1) / n * sway, 0) for i, name in enumerate(d.spine)}
        rot["tailfin"] = (0, 0.12 * math.sin(2 * math.pi * t / 2.0), 0)
        rot["head"] = (0.02 * math.sin(2 * math.pi * t / 2.0), -0.025 * sway, 0)
        ws = 2 * math.pi * 1.5
        lift = 0.1 * (1 - math.cos(2 * ws * t)) / 2            # up at both ends of the stroke, a figure eight
        rot["pectoral.L"] = (0, 0.18 * math.sin(ws * t), lift)
        rot["pectoral.R"] = (0, 0.18 * math.sin(ws * t), -lift)  # the other stroke: yaw mirrored twice
        pair(rot, "pelvic", (0.12 * math.sin(2 * math.pi * t), 0.08 * math.sin(2 * math.pi * 0.5 * t), 0))
        rot["dorsal.1"] = (0, 0, 0.05 * math.sin(2 * math.pi * t / 2.0))
        rot["dorsal.2"] = (0, 0, 0.08 * math.sin(2 * math.pi * t / 2.0 - 0.0))
        rot["anal"] = (0, 0, -0.08 * math.sin(2 * math.pi * t / 2.0))
        rot["jaw"] = (0.10 * (1 - math.cos(2 * math.pi * t)) / 2, 0, 0)
        fr.append(po.pose(rot, move=(0, 1.0 * s * math.sin(2 * math.pi * t / T), 0)))
    clips["Idle"] = fr

    # Dart: a C-start. The body curls into a C (head and tail to the same side) with the fins folded, whips back the
    # other way, beats the tail fast a few times as it shoots off, then glides and spreads its fins again.
    T = CLIPS["Dart"]
    C_amp = [0.10, 0.14, 0.17, 0.19, 0.21, 0.22]
    C_amp = [C_amp[min(int(i * len(C_amp) / n), len(C_amp) - 1)] for i in range(n)]
    t0, t1, fb = 0.12, 0.95, 3.5

    def beat(t):
        if t <= t0 or t >= t1:
            return 0.0
        env = util.ease((t - t0) / 0.08) * ((1 - util.ease((t - 0.5) / (t1 - 0.5))) if t > 0.5 else 1.0)
        return -env * math.sin(2 * math.pi * fb * (t - t0))

    fr = []
    lag = 0.02
    for f in range(int(round(T * FPS)) + 1):
        t = f / FPS
        c = pulse(t, 0.0, 0.32, 0.12, 0.14)
        rot = {}
        for i, name in enumerate(d.spine):
            rot[name] = (0, C_amp[i] * c + 0.9 * amps[i] * beat(t - lag * i), 0)
        rot["tailfin"] = (0, 0.25 * c + 0.42 * beat(t - lag * (n + 0.5)), 0)
        rot["head"] = (0, -0.22 * c - 0.05 * beat(t + 0.03), 0)
        fold = pulse(t, 0.02, 0.9, 0.08, 0.3)
        pair(rot, "pectoral", (0, 0.12 * fold, 0.08 * fold))
        pair(rot, "pelvic", (0.35 * fold, 0, 0))
        tuck = pulse(t, 0.14, 1.05, 0.12, 0.3)
        rot["dorsal.1"] = (0.12 * pulse(t, 0.0, 0.26, 0.08, 0.1) - 0.2 * tuck, 0, 0.12 * beat(t - 0.06))
        rot["dorsal.2"] = (-0.18 * tuck, 0, 0.15 * beat(t - 0.1))
        rot["anal"] = (0.15 * tuck, 0, -0.15 * beat(t - 0.1))
        fr.append(po.pose(rot))
    clips["Dart"] = fr

    for name, frames in clips.items():
        m.actions[name] = anim.write_clip(m.armature, name, frames, loop=name in LOOPS)
    log(f"Swim tail travel {m.tail_amplitude * 1000:.1f} mm, cruising speed {m.speeds['Swim']:.3f} m/s")


# ---------------------------------------------------------------- checks

def check_spec(plan, m):
    sz = plan["size"]

    def measure(g, world, allp):
        body = next(x for x in g.skinned_meshes() if x[1].endswith(".body"))
        Mw = world[body[0]]
        Pw = body[2] @ Mw[:3, :3].T + Mw[:3, 3]
        return {"length_m": (Pw[:, 2].max() - Pw[:, 2].min(), sz["length_m"]),
                "height_m": (Pw[:, 1].max() - Pw[:, 1].min(), sz["height_m"])}

    return dict(clips=CLIPS, gaits=GAITS, measure=measure, feet=[], facing=("head", "tailfin"), swimmer=True)


# ---------------------------------------------------------------- pictures

def real_outline(plan):
    """Side-view outline of a real ocellaris clownfish (facing +z) from its measurements: total length from the plan,
    standard length TL / 1.326 and body depth SL / 2.25 (FishBase: depth 2.1-2.4 in SL; TL = 1.326 SL), with a
    rounded tail fin making up the rest. The shape between those numbers is a typical damselfish profile. Points
    (z, y) in metres, z = 0 at the snout, y = 0 on the body's axis."""
    TL = plan["size"]["length_m"]
    SL = TL / 1.326
    D = SL / 2.25
    top = [(0.0, 0.05), (0.03, 0.22), (0.08, 0.34), (0.15, 0.43), (0.25, 0.49), (0.35, 0.50), (0.50, 0.48),
           (0.65, 0.40), (0.78, 0.27), (0.88, 0.19), (1.0, 0.18)]
    tail = [(1.05, 0.33), (1.15, 0.42), (1.25, 0.40), (1.31, 0.25), (1.326, 0.0), (1.31, -0.25), (1.25, -0.40),
            (1.15, -0.42), (1.05, -0.33)]
    bottom = [(1.0, -0.18), (0.88, -0.19), (0.74, -0.30), (0.60, -0.42), (0.45, -0.49), (0.32, -0.50),
              (0.20, -0.44), (0.10, -0.32), (0.04, -0.18), (0.0, -0.03), (0.0, 0.05)]
    return [(-x * SL, y * D) for x, y in top + tail + bottom]


def project_view(Vb, ang, elev):
    """Screen (right, up) coordinates in metres of Blender points Vb once the turntable has turned by `ang` degrees
    and the camera looks down by `elev` degrees."""
    a, e = math.radians(ang), math.radians(elev)
    x = Vb[:, 0] * math.cos(a) - Vb[:, 1] * math.sin(a)
    y = Vb[:, 0] * math.sin(a) + Vb[:, 1] * math.cos(a)
    return x, y * math.sin(e) + Vb[:, 2] * math.cos(e)


def render_all(plan, m, report, args):
    t0 = time.time()
    sid = plan["id"]
    S = m.design.S
    out = util.ensure_dir(os.path.join(util.RENDERS, sid))
    only = set(args.only.split(",")) if args.only else {"review", "gallery"}
    V = m.rest_V
    lift = float(-V[:, 1].min())                       # the origin is mid-body: sit the fish on the studio floor
    m.armature.location = (0, 0, lift)
    Vb = util.bl_np(V) + np.array([0, 0, lift])
    H = float(V[:, 1].max() - V[:, 1].min())
    R = float(np.linalg.norm(V - V.mean(0), axis=1).max())
    q = 0.4 if args.quick else 1.0
    studio = render.Studio(m.armature, m.meshes, R, H, samples=int(48 * q))
    if m.outline is not None:
        m.outline.hide_render = True
    L = float(V[:, 2].max() - V[:, 2].min())

    if "review" in only:
        sheet = render.load(os.path.join(util.REFERENCE, sid, "model-sheet.jpg"))
        sh, sw = sheet.shape[:2]
        boxes = S.get("views") or find_views(sheet, len(VIEWS))      # pale fish can need their boxes given
        if boxes is None:
            log(f"could not split the sheet into {len(VIEWS)} views: spacing them evenly")
            boxes = [(int(sw * i / len(VIEWS)), int(sh * 0.3), int(sw * (i + 1) / len(VIEWS)), int(sh * 0.75))
                     for i in range(len(VIEWS))]
        side = boxes[0]
        ppm = (side[2] - side[0]) / L
        canvas = render.blank(sw, sh, (1, 1, 1))
        notes = []
        turns = S.get("view_turns", {})       # a sheet can draw a view turned, e.g. the top view head up
        for (name, ang, elev), b in zip(VIEWS, boxes):
            ang = turns.get(name, ang)
            u, v = project_view(Vb, ang, elev)
            k = ppm
            if name == "top":
                k = (b[2] - b[0]) / (u.max() - u.min()) if abs(ang) == 90 else (b[3] - b[1]) / (v.max() - v.min())
                notes.append(f"TOP VIEW AT {k / ppm * 100:.0f}% (THE SHEET DRAWS IT SMALLER)")
            ox = (b[0] + b[2]) / 2 - (u.min() + u.max()) / 2 * k
            oy = (b[1] + b[3]) / 2 + (v.min() + v.max()) / 2 * k if name == "top" else b[3] + v.min() * k
            studio.turn(ang)
            studio.ortho((sw, sh), k, elev, (ox, oy))
            x0, x1 = int(ox + u.min() * k) - 40, int(ox + u.max() * k) + 40
            y0, y1 = int(oy - v.max() * k) - 40, int(oy - v.min() * k) + 40
            box = (max(0, x0), max(0, y0), min(sw, x1), min(sh, y1))
            studio.floor.hide_render = elev > 45
            render.over(canvas, feather(studio.shoot(box), 30), box[0], box[1])
        studio.floor.hide_render = False
        studio.turn(0)

        # clip frames: a swimmer reads best from above (the body wave) and from three-quarter (the fins)
        picks = {"Swim": 0.1, "Idle": 0.35, "Dart": 0.13}
        tw = sw // (2 * len(CLIPS))
        tiles = []
        for name in CLIPS:
            for ang, elev in ((-90, 89.9), (-38, 14)):
                render.set_clip(m.armature, m.actions[name], int(round(picks[name] * FPS)))
                studio.turn(ang)
                studio.floor.hide_render = elev > 45
                studio.persp((tw, tw), 0, elev, lens=60, fill=1.25, target=Vector((0, 0, lift)))
                tiles.append((name, ang, render.flatten(studio.shoot())))
        render.set_clip(m.armature, None, 0)
        studio.floor.hide_render = False
        studio.turn(0)
        clip_row = render.blank(sw, tw + 34)
        for i, (name, ang, img) in enumerate(tiles):
            render.over(clip_row, img, i * tw, 34)
            render.text(clip_row, f"{name} {CLIPS[name]:.1f} S, {'TOP' if ang == -90 else '3/4'}", i * tw + 10, 4, 2)
            if name in m.speeds:
                render.text(clip_row, f"{m.speeds[name]:.2f} M/S", i * tw + 10, 20, 2)

        # side silhouette over a real clownfish outline
        sil_h = 420
        ppm2 = (sil_h - 90) / max(H, L * 0.62)
        studio.turn(-90)
        zmid = (float(V[:, 2].min()) + float(V[:, 2].max())) / 2
        ox = sw * 0.5 + zmid * ppm2                     # facing left: +z is screen-left
        studio.ortho((sw, sil_h), ppm2, 0.0, (ox, sil_h - 20))
        img = studio.shoot()
        studio.turn(0)
        sil = render.blank(sw, sil_h)
        a = img[..., 3:4]
        fill = np.array([0.93, 0.62, 0.48])
        sil[..., :3] = sil[..., :3] * (1 - a) + (fill * 0.55 + img[..., :3] * 0.45) * a
        snout = float(V[:, 2].max())
        axis = float(d_axis(m)) + lift
        if plan["id"] == "clownfish":
            pts = [(ox - (snout + z) * ppm2, sil_h - 20 - (y + axis) * ppm2) for z, y in real_outline(plan)]
            render.line(sil, pts, (0.1, 0.25, 0.6), 3)
        render.line(sil, [(20, sil_h - 20), (sw - 20, sil_h - 20)], (0.6, 0.6, 0.6), 1)
        render.text(sil, "SIDE SILHOUETTE (FILLED) OVER A REAL CLOWNFISH OUTLINE FROM ITS MEASUREMENTS (BLUE)", 16, 10, 2)
        sz = plan["size"]
        SL = sz["length_m"] / 1.326
        depth = body_depth(m)
        render.text(sil, f"PLAN: TOTAL LENGTH {sz['length_m']:.3f} M.  FISHBASE: STANDARD LENGTH {SL:.3f} M, BODY DEPTH "
                         f"{SL / 2.4:.3f}-{SL / 2.1:.3f} M", 16, 32, 2)
        render.text(sil, f"BUILD: {report.facts.get('length_m', 0):.3f} M LONG, BODY {depth:.3f} M DEEP (CHIBI, AS THE "
                         f"MODEL SHEET DRAWS IT)", 16, 52, 2)

        # assemble
        rows = [("MODEL SHEET (REFERENCE)", sheet), ("BUILD, SAME VIEWS" + (": " + ", ".join(notes) if notes else ""),
                                                     canvas)]
        title_h = 56
        heights = [title_h] + [r[1].shape[0] + 30 for r in rows] + [clip_row.shape[0] + 30, sil_h + 10]
        sheet_img = render.blank(sw, sum(heights))
        render.text(sheet_img, f"{plan['name'].upper()} ({plan['scientific_name'].upper()}) - REVIEW", 16, 12, 3)
        tris = report.facts.get("triangles", 0)
        render.text(sheet_img, f"{tris:,} TRIANGLES, {report.facts.get('bytes', 0) / 1000:.0f} KB, "
                               f"{'ALL CHECKS PASS' if report.ok else 'SOME CHECKS FAIL'}", 16, 38, 2)
        y = title_h
        for label, img in rows:
            render.text(sheet_img, label, 16, y + 8, 2)
            render.over(sheet_img, img, 0, y + 30)
            y += img.shape[0] + 30
        render.text(sheet_img, "ONE FRAME FROM EACH CLIP, FROM ABOVE AND FROM THREE-QUARTER", 16, y + 8, 2)
        render.over(sheet_img, clip_row, 0, y + 30)
        y += clip_row.shape[0] + 30
        render.over(sheet_img, sil, 0, y)
        render.save(sheet_img, os.path.join(out, "review.jpg"), 88)
        render.save(canvas, os.path.join(out, "plain.jpg"), 90)
        log(f"review sheet {os.path.join(out, 'review.jpg')}")

    if "frames" in only:
        # contact strips for checking the motion: 8 frames of every clip, from above and from three-quarter
        studio.scene.cycles.samples = 8
        tw = 240
        strip = render.blank(tw * 8, (tw + 20) * len(CLIPS) * 2)
        y = 0
        for name in CLIPS:
            nf = int(round(CLIPS[name] * FPS))
            for ang, elev in ((-90, 89.9), (-38, 14)):
                studio.turn(ang)
                studio.floor.hide_render = elev > 45
                studio.persp((tw, tw), 0, elev, lens=60, fill=1.1, target=Vector((0, 0, lift)))
                for i in range(8):
                    f = int(round(i * nf / 8))
                    render.set_clip(m.armature, m.actions[name], f)
                    render.over(strip, render.flatten(studio.shoot()), i * tw, y + 20)
                    render.text(strip, f"{name} {f}", i * tw + 6, y + 4, 2)
                y += tw + 20
        render.set_clip(m.armature, None, 0)
        studio.floor.hide_render = False
        studio.turn(0)
        render.save(strip, os.path.join(out, "frames.jpg"), 85)
        # close-ups of the face, front and three-quarter
        studio.scene.cycles.samples = 24
        face = render.blank(1000, 500)
        for i, ang in enumerate((0, -38)):
            studio.turn(ang)
            studio.persp((500, 500), 0, 4, lens=60, fill=1.8, target=Vector((0, -0.25 * L, lift)))
            render.over(face, render.flatten(studio.shoot()), i * 500, 0)
        studio.turn(0)
        render.save(face, os.path.join(out, "face.jpg"), 90)
        # from below and from above-behind: the throat, belly and fin roots
        under = render.blank(1000, 500)
        for i, (ang, elev) in enumerate(((-60, -35), (150, 30))):
            studio.turn(ang)
            studio.floor.hide_render = True
            studio.persp((500, 500), 0, elev, lens=60, fill=1.1, target=Vector((0, 0, lift)))
            render.over(under, render.flatten(studio.shoot()), i * 500, 0)
        studio.floor.hide_render = False
        studio.turn(0)
        render.save(under, os.path.join(out, "under.jpg"), 90)
        log(f"contact strips {os.path.join(out, 'frames.jpg')}")

    if "gallery" in only:
        studio.scene.cycles.samples = int(96 * q)
        studio.turn(-38)
        studio.persp((1200, 1500), 0, 9, lens=80, fill=1.15, target=Vector((0, 0, lift)))
        img = render.flatten(studio.shoot())
        studio.turn(0)
        path = os.path.join(util.ROOT, plan["folder"], "screenshots", sid + ".jpg")
        render.save(img, path, 92)
        log(f"gallery picture {path}")
    m.armature.location = (0, 0, 0)
    log(f"pictures in {time.time() - t0:.1f} s")


def feather(img, width):
    """Fade the alpha of a cropped shot to nothing over `width` pixels at its edges, so the soft floor shadow
    doesn't end in a hard box."""
    h, w = img.shape[:2]
    ry = np.minimum(np.arange(h), np.arange(h)[::-1]) / width
    rx = np.minimum(np.arange(w), np.arange(w)[::-1]) / width
    ramp = np.clip(np.minimum(ry[:, None], rx[None, :]), 0, 1)
    out = img.copy()
    out[..., 3] *= ramp * ramp * (3 - 2 * ramp)
    return out


def body_depth(m):
    """Deepest cross-section of the body without its fins, from the preset's stations (metres)."""
    d = m.design
    return max(b - t for _, t, b, _ in d.S["body"]) * d.s


def d_axis(m):
    """Height (animal y) of the body's axis: the spine."""
    return float(np.mean([j[1] for j in m.design.joints]))

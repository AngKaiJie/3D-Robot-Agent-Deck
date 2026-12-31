"""Review sheets and gallery pictures, rendered with Cycles on the CPU.

EEVEE and Workbench need a GPU that this VM's driver cannot give Blender, so every picture is Cycles: low samples
with denoising for review sheets, more for the gallery picture. The model is turned on a turntable in front of a fixed
camera and fixed lights, so every view is lit the same way, like the model sheets. Sheets are composed with numpy
(Blender's Python has no PIL), with a small bitmap font for labels.
"""
import math
import os
import tempfile

import bpy
import numpy as np
from mathutils import Euler, Vector

from .util import ensure_dir, hex_linear, log

BACKGROUND = (0.965, 0.962, 0.955)
INK = (0.18, 0.17, 0.17)
KEY_DIR = Vector((-0.42, -0.62, 0.66)).normalized()     # toward the key light, Blender axes, camera at -Y

# ---------------------------------------------------------------- bitmap font (5 x 7)

_FONT = """
A .###. #...# #...# ##### #...# #...# #...#
B ####. #...# #...# ####. #...# #...# ####.
C .###. #...# #.... #.... #.... #...# .###.
D ####. #...# #...# #...# #...# #...# ####.
E ##### #.... #.... ####. #.... #.... #####
F ##### #.... #.... ####. #.... #.... #....
G .###. #...# #.... #.### #...# #...# .####
H #...# #...# #...# ##### #...# #...# #...#
I .###. ..#.. ..#.. ..#.. ..#.. ..#.. .###.
J ..### ...#. ...#. ...#. ...#. #..#. .##..
K #...# #..#. #.#.. ##... #.#.. #..#. #...#
L #.... #.... #.... #.... #.... #.... #####
M #...# ##.## #.#.# #.#.# #...# #...# #...#
N #...# #...# ##..# #.#.# #..## #...# #...#
O .###. #...# #...# #...# #...# #...# .###.
P ####. #...# #...# ####. #.... #.... #....
Q .###. #...# #...# #...# #.#.# #..#. .##.#
R ####. #...# #...# ####. #.#.. #..#. #...#
S .#### #.... #.... .###. ....# ....# ####.
T ##### ..#.. ..#.. ..#.. ..#.. ..#.. ..#..
U #...# #...# #...# #...# #...# #...# .###.
V #...# #...# #...# #...# #...# .#.#. ..#..
W #...# #...# #...# #.#.# #.#.# #.#.# .#.#.
X #...# #...# .#.#. ..#.. .#.#. #...# #...#
Y #...# #...# .#.#. ..#.. ..#.. ..#.. ..#..
Z ##### ....# ...#. ..#.. .#... #.... #####
0 .###. #...# #..## #.#.# ##..# #...# .###.
1 ..#.. .##.. ..#.. ..#.. ..#.. ..#.. .###.
2 .###. #...# ....# ...#. ..#.. .#... #####
3 ####. ....# ....# .###. ....# ....# ####.
4 ...#. ..##. .#.#. #..#. ##### ...#. ...#.
5 ##### #.... ####. ....# ....# #...# .###.
6 .###. #.... #.... ####. #...# #...# .###.
7 ##### ....# ...#. ..#.. .#... .#... .#...
8 .###. #...# #...# .###. #...# #...# .###.
9 .###. #...# #...# .#### ....# ....# .###.
. ..... ..... ..... ..... ..... .##.. .##..
, ..... ..... ..... ..... .##.. ..#.. .#...
: ..... .##.. .##.. ..... .##.. .##.. .....
- ..... ..... ..... .###. ..... ..... .....
/ ....# ....# ...#. ..#.. .#... #.... #....
( ..#.. .#... #.... #.... #.... .#... ..#..
) ..#.. ...#. ....# ....# ....# ...#. ..#..
% ##..# ##..# ...#. ..#.. .#... #..## #..##
' ..#.. ..#.. ..... ..... ..... ..... .....
+ ..... ..#.. ..#.. ##### ..#.. ..#.. .....
= ..... ..... ##### ..... ##### ..... .....
x ..... #...# .#.#. ..#.. .#.#. #...# .....
_ ..... ..... ..... ..... ..... ..... #####
? .###. #...# ....# ...#. ..#.. ..... ..#..
! ..#.. ..#.. ..#.. ..#.. ..#.. ..... ..#..
* ..... ..#.. #.#.# .###. #.#.# ..#.. .....
# .#.#. ##### .#.#. .#.#. ##### .#.#. .....
"""
_GLYPHS = {" ": "." * 35}
for _row in _FONT.strip().splitlines():
    _ch, *_rows = _row.split(" ")
    assert len(_rows) == 7 and all(len(r) == 5 for r in _rows), _row
    _GLYPHS[_ch] = "".join(_rows)


def text_width(s, scale=2):
    return len(s) * 6 * scale


def text(canvas, s, x, y, scale=2, colour=INK):
    """Draw s with its top-left corner at (x, y), in place."""
    s = s.upper()
    h, w = canvas.shape[:2]
    for i, ch in enumerate(s):
        g = _GLYPHS.get(ch, _GLYPHS["?"])
        gx = x + i * 6 * scale
        for r in range(7):
            for c in range(5):
                if g[r * 5 + c] == "#":
                    y0, x0 = y + r * scale, gx + c * scale
                    if 0 <= y0 < h - scale and 0 <= x0 < w - scale:
                        canvas[y0:y0 + scale, x0:x0 + scale, :3] = colour


# ---------------------------------------------------------------- images as numpy (top row first, RGBA 0..1)

def load(path):
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(h, w, 4)[::-1].copy()


def save(arr, path, quality=90):
    ensure_dir(os.path.dirname(path))
    h, w = arr.shape[:2]
    img = bpy.data.images.new("save_tmp", w, h, alpha=True)
    img.colorspace_settings.name = "sRGB"
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., :arr.shape[2]] = arr[..., :4]
    img.pixels.foreach_set(np.ascontiguousarray(rgba[::-1]).ravel())
    ext = os.path.splitext(path)[1].lower()
    img.filepath_raw = path
    img.file_format = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP"}[ext]
    try:
        img.save(quality=quality)
    except TypeError:
        img.save()
    bpy.data.images.remove(img)
    return path


def blank(w, h, colour=BACKGROUND):
    c = np.ones((h, w, 4), dtype=np.float32)
    c[..., :3] = colour
    return c


def resize(img, w, h):
    """Area-average down, bilinear up."""
    H, W = img.shape[:2]
    if w <= 0 or h <= 0:
        return img[:0, :0]
    ys = (np.arange(h) + 0.5) * H / h - 0.5
    xs = (np.arange(w) + 0.5) * W / w - 0.5
    if w < W or h < H:
        # box filter first so downscales don't alias
        k = max(1, int(min(W / w, H / h)))
        if k > 1:
            Hc, Wc = H // k * k, W // k * k
            img = img[:Hc, :Wc].reshape(Hc // k, k, Wc // k, k, -1).mean((1, 3))
            H, W = img.shape[:2]
            ys = (np.arange(h) + 0.5) * H / h - 0.5
            xs = (np.arange(w) + 0.5) * W / w - 0.5
    y0 = np.clip(np.floor(ys).astype(int), 0, H - 1)
    x0 = np.clip(np.floor(xs).astype(int), 0, W - 1)
    y1, x1 = np.clip(y0 + 1, 0, H - 1), np.clip(x0 + 1, 0, W - 1)
    fy = np.clip(ys - y0, 0, 1)[:, None, None]
    fx = np.clip(xs - x0, 0, 1)[None, :, None]
    a = img[y0][:, x0] * (1 - fx) + img[y0][:, x1] * fx
    b = img[y1][:, x0] * (1 - fx) + img[y1][:, x1] * fx
    return (a * (1 - fy) + b * fy).astype(np.float32)


def over(canvas, img, x, y):
    """Alpha-composite img onto canvas with its top-left at (x, y), in place."""
    H, W = canvas.shape[:2]
    h, w = img.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x1 <= x0 or y1 <= y0:
        return
    src = img[y0 - y:y1 - y, x0 - x:x1 - x]
    a = src[..., 3:4] if src.shape[2] == 4 else 1.0
    canvas[y0:y1, x0:x1, :3] = src[..., :3] * a + canvas[y0:y1, x0:x1, :3] * (1 - a)


def line(canvas, pts, colour, width=2):
    """Polyline through pixel points [(x, y), ...]."""
    H, W = canvas.shape[:2]
    for (xa, ya), (xb, yb) in zip(pts[:-1], pts[1:]):
        n = int(max(abs(xb - xa), abs(yb - ya)) * 2) + 1
        for t in np.linspace(0, 1, n):
            px, py = int(round(xa + (xb - xa) * t)), int(round(ya + (yb - ya) * t))
            r = width // 2
            ya0, ya1, xa0, xa1 = max(py - r, 0), min(py + r + 1, H), max(px - r, 0), min(px + r + 1, W)
            if ya1 > ya0 and xa1 > xa0:
                canvas[ya0:ya1, xa0:xa1, :3] = colour


def _label(mask):
    """4-connected components of a boolean image: (labels, count). Plain BFS; masks here are small."""
    from collections import deque
    H, W = mask.shape
    lab = np.zeros((H, W), dtype=np.int32)
    n = 0
    ys, xs = np.nonzero(mask)
    for y0, x0 in zip(ys, xs):
        if lab[y0, x0]:
            continue
        n += 1
        lab[y0, x0] = n
        q = deque([(y0, x0)])
        while q:
            y, x = q.popleft()
            for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= yy < H and 0 <= xx < W and mask[yy, xx] and not lab[yy, xx]:
                    lab[yy, xx] = n
                    q.append((yy, xx))
    return lab, n


def figures(sheet, step=2):
    """Find the separate figures on a white model sheet: [(x0, y0, x1, y1)] left to right, in sheet pixels.
    Coloured or dark pixels find the figures; near-white parts that still differ from the paper (a white tail tip)
    join the figure they touch, but only above the floor, so cast shadows don't."""
    rgb = sheet[::step, ::step, :3]
    sat = rgb.max(2) - rgb.min(2)
    lum = rgb.mean(2)
    strong = (sat > 0.12) | (lum < 0.55)
    paper = np.median(lum, axis=1, keepdims=True)
    rows = np.nonzero(strong.sum(1) > 2)[0]
    floor = rows.max() - int(18 / step)               # just above the lowest feet: shadows lie below this
    weak = (lum < paper - 0.05)
    weak[floor:] = False
    lab, n = _label(strong | weak)
    boxes = []
    for i in range(1, n + 1):
        yy, xx = np.nonzero(lab == i)
        if len(yy) * step * step < 2000 or not strong[yy, xx].any():
            continue
        boxes.append([int(xx.min()) * step, int(yy.min()) * step, (int(xx.max()) + 1) * step,
                      (int(yy.max()) + 1) * step])
    # strong pixels below the floor line (the lowest paws) belong to the box above them
    boxes.sort(key=lambda b: b[0])
    sy, sx = np.nonzero(strong)
    for b in boxes:
        sel = (sx * step >= b[0]) & (sx * step < b[2])
        if sel.any():
            b[3] = max(b[3], (int(sy[sel].max()) + 1) * step)
    return [tuple(b) for b in boxes]


# ---------------------------------------------------------------- the studio

class Studio:
    """Camera, lights, shadow-catcher floor and Cycles settings, sized to the model."""

    def __init__(self, root_obj, meshes, radius, height, samples=40):
        self.root, self.meshes, self.R, self.height = root_obj, meshes, radius, height
        sc = bpy.context.scene
        self.scene = sc
        sc.render.engine = "CYCLES"
        sc.cycles.device = "CPU"
        sc.cycles.samples = samples
        sc.cycles.use_adaptive_sampling = True
        sc.cycles.use_denoising = True
        try:
            sc.cycles.denoiser = "OPENIMAGEDENOISE"
        except TypeError:
            pass
        sc.cycles.max_bounces = 6
        sc.cycles.transparent_max_bounces = 16
        sc.render.film_transparent = True
        sc.view_settings.view_transform = "Standard"
        sc.view_settings.look = "None"
        sc.view_settings.exposure = 0.0
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGBA"
        sc.render.resolution_percentage = 100
        world = bpy.data.worlds.new("studio")
        sc.world = world
        bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
        bg.inputs["Color"].default_value = (0.9, 0.9, 0.92, 1)
        bg.inputs["Strength"].default_value = 0.45
        self.coll = bpy.data.collections.new("studio")
        sc.collection.children.link(self.coll)
        R = radius
        # floor
        me = bpy.data.meshes.new("floor")
        s = R * 20
        me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
        self.floor = bpy.data.objects.new("floor", me)
        self.floor.is_shadow_catcher = True
        self.coll.objects.link(self.floor)
        # lights, fixed to the camera side (camera looks along +Y)
        self.key = self._area("key", KEY_DIR * R * 5, R * 4.0, 150 * R * R)
        self._area("fill", Vector((0.75, -0.55, 0.25)).normalized() * R * 5, R * 5.0, 70 * R * R)
        self._area("rim", Vector((0.2, 0.8, 0.55)).normalized() * R * 5, R * 3.0, 90 * R * R)
        self._area("top", Vector((0.0, -0.1, 1.0)).normalized() * R * 5, R * 5.0, 50 * R * R)
        cam = bpy.data.cameras.new("cam")
        self.cam = bpy.data.objects.new("cam", cam)
        self.coll.objects.link(self.cam)
        sc.camera = self.cam
        cam.clip_start = R * 0.01
        cam.clip_end = R * 100

    def _area(self, name, loc, size, energy):
        l = bpy.data.lights.new(name, "AREA")
        l.size = size
        l.energy = energy
        o = bpy.data.objects.new(name, l)
        o.location = loc + Vector((0, 0, self.height * 0.5))
        o.rotation_euler = (-o.location + Vector((0, 0, self.height * 0.4))).to_track_quat("-Z", "Y").to_euler()
        self.coll.objects.link(o)
        return o

    def turn(self, degrees):
        self.root.rotation_euler = Euler((0, 0, math.radians(degrees)))

    def ortho(self, res, ppm, elevation, origin_px):
        """Orthographic camera looking along +Y (tilted down by `elevation` degrees) at `ppm` pixels per metre,
        with the world origin landing on pixel origin_px = (x, y) of a res = (w, h) frame."""
        sc = self.scene
        sc.render.resolution_x, sc.render.resolution_y = res
        c = self.cam.data
        c.type = "ORTHO"
        c.ortho_scale = max(res) / ppm
        e = math.radians(elevation)
        fwd = Vector((0, math.cos(e), -math.sin(e)))
        right = Vector((1, 0, 0))
        up = right.cross(fwd).normalized()
        u = (origin_px[0] - res[0] / 2) / ppm
        v = (res[1] / 2 - origin_px[1]) / ppm
        target = -(right * u + up * v)
        self.cam.location = target - fwd * self.R * 10
        self.cam.rotation_euler = fwd.to_track_quat("-Z", "Y").to_euler()
        return right, up, fwd

    def persp(self, res, azimuth, elevation, lens=70, fill=0.8, target_z=None, target=None):
        sc = self.scene
        sc.render.resolution_x, sc.render.resolution_y = res
        c = self.cam.data
        c.type = "PERSP"
        c.lens = lens
        c.sensor_fit = "AUTO"
        e = math.radians(elevation)
        fwd = Vector((0, math.cos(e), -math.sin(e)))
        fov = 2 * math.atan(36 / 2 / lens)
        aspect = min(res) / max(res)
        dist = self.R / math.tan(fov * aspect / 2) / fill
        tz = self.height * 0.42 if target_z is None else target_z
        aim = Vector((0, 0, tz)) if target is None else Vector(target)
        self.cam.location = aim - fwd * dist
        self.cam.rotation_euler = fwd.to_track_quat("-Z", "Y").to_euler()

    def shoot(self, border=None):
        """Render the current frame; border = (x0, y0, x1, y1) pixels (top-left origin) renders only that box and
        returns it."""
        sc = self.scene
        W, H = sc.render.resolution_x, sc.render.resolution_y
        sc.render.use_border = border is not None
        sc.render.use_crop_to_border = border is not None
        if border:
            x0, y0, x1, y1 = border
            sc.render.border_min_x, sc.render.border_max_x = max(0, x0 / W), min(1, x1 / W)
            sc.render.border_min_y, sc.render.border_max_y = max(0, 1 - y1 / H), min(1, 1 - y0 / H)
        path = os.path.join(tempfile.gettempdir(), f"animals_shot_{os.getpid()}.png")
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        img = load(path)
        os.remove(path)
        return img


def flatten(img, colour=BACKGROUND):
    out = blank(img.shape[1], img.shape[0], colour)
    over(out, img, 0, 0)
    return out


# ---------------------------------------------------------------- toon shading (for the Gate 1 outline test)

def toon_swap(meshes, outline_obj):
    """Swap every material on `meshes` for a banded toon emission of its base colour and give the outline shell a
    back-face-culled black, as a toon engine would draw them. Returns a function that undoes the swap."""
    saved = []
    made = {}
    light = KEY_DIR

    def toon_of(mat):
        if mat.name in made:
            return made[mat.name]
        from .materials import base_colour
        t = bpy.data.materials.new(mat.name + ".toon")
        nt = t.node_tree
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        dot = nt.nodes.new("ShaderNodeVectorMath")
        dot.operation = "DOT_PRODUCT"
        dot.inputs[1].default_value = tuple(light)
        nt.links.new(geo.outputs["Normal"], dot.inputs[0])
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value = -1.0
        nt.links.new(dot.outputs["Value"], mr.inputs["Value"])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.interpolation = "CONSTANT"
        els = ramp.color_ramp.elements
        els[0].position, els[0].color = 0.0, (0.58, 0.56, 0.6, 1)
        els[1].position, els[1].color = 0.5, (0.84, 0.83, 0.85, 1)
        e = els.new(0.72)
        e.color = (1, 1, 1, 1)
        nt.links.new(mr.outputs["Result"], ramp.inputs["Fac"])
        mul = nt.nodes.new("ShaderNodeVectorMath")
        mul.operation = "MULTIPLY"
        mul.inputs[0].default_value = base_colour(mat)
        nt.links.new(ramp.outputs["Color"], mul.inputs[1])
        em = nt.nodes.new("ShaderNodeEmission")
        nt.links.new(mul.outputs["Vector"], em.inputs["Color"])
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
        made[mat.name] = t
        return t

    for o in meshes:
        for slot in o.material_slots:
            saved.append((slot, slot.material))
            slot.material = toon_of(slot.material)
    if outline_obj is not None:
        t = bpy.data.materials.new("outline.toon")
        nt = t.node_tree
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        mix = nt.nodes.new("ShaderNodeMixShader")
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (*hex_linear("#1b1414"), 1)
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        nt.links.new(geo.outputs["Backfacing"], mix.inputs["Fac"])
        nt.links.new(em.outputs["Emission"], mix.inputs[1])
        nt.links.new(tr.outputs["BSDF"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
        for slot in outline_obj.material_slots:
            saved.append((slot, slot.material))
            slot.material = t

    def undo():
        for slot, m in saved:
            slot.material = m
    return undo


def set_clip(arm_obj, action, frame):
    ad = arm_obj.animation_data
    ad.action = action
    if action is None:
        for pb in arm_obj.pose.bones:
            pb.location = (0, 0, 0)
            pb.rotation_quaternion = (1, 0, 0, 0)
            pb.scale = (1, 1, 1)
    if action is not None and len(action.slots):
        try:
            ad.action_slot = action.slots[0]
        except Exception:
            pass
    bpy.context.scene.frame_set(frame)


def log_time(label, t0):
    import time
    log(f"{label}: {time.time() - t0:.1f} s")

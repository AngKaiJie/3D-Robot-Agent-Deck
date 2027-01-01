"""Entry point: build, export, check and picture the animals.

    blender --background --factory-startup --python build/build.py -- --species red-fox
    blender --background --factory-startup --python build/build.py -- --plan quadruped
    blender --background --factory-startup --python build/build.py -- --all
    blender --background --factory-startup --python build/build.py -- --test-cube      (Gate 0)

Each species: its generator (build/plans/<generator>.py) builds the mesh, rig and clips from its plan; the .glb goes
to <folder>/<id>.glb and is checked; the .blend goes to build/.blend/; the review sheet goes to
build/.renders/<id>/review.jpg and the gallery picture to <folder>/screenshots/<id>.jpg.
"""
import importlib
import math
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402
import bmesh  # noqa: E402

from common import anim, export, materials, render, rig, util  # noqa: E402
from common.util import FPS, log  # noqa: E402

# generators written so far; the others join as each gate is passed
GENERATORS = {"quadruped", "bird", "fish", "arthropod", "sprawler", "marine-mammal", "soft-body", "limbless", "upright", "hopper"}


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = FPS
    sc.render.fps_base = 1.0
    sc.frame_start = 0
    return sc


def test_cube(args):
    """Gate 0: a cube with one vinyl material, a two-bone rig and one clip, through export, checks and picture."""
    t0 = time.time()
    sc = reset_scene()
    coll = bpy.data.collections.new("test-cube")
    sc.collection.children.link(coll)
    me = bpy.data.meshes.new("test-cube.body")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=0.3)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, 0.15))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.04, segments=4, affect="EDGES", profile=0.5)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    body = bpy.data.objects.new("test-cube.body", me)
    coll.objects.link(body)
    me.materials.append(materials.vinyl("test.vinyl", "#c8562a"))
    arm = rig.make_armature("test-cube", [
        dict(name="root", head=(0, 0, 0), tail=(0, 0, 0.1)),
        dict(name="body", head=(0, 0.02, 0), tail=(0, 0.3, 0), parent="root"),
    ], coll)
    import numpy as np
    W = np.zeros((len(me.vertices), 2))
    W[:, 1] = 1.0
    rig.bind(body, arm, W, ["root", "body"])
    skel = anim.Skeleton(arm)
    frames = []
    n = FPS
    for f in range(n + 1):
        t = f / n
        frames.append({"body": skel.rot("body", (0, 1, 0), math.sin(2 * math.pi * t) * 0.4)})
    anim.write_clip(arm, "Idle", frames, loop=True)
    out_dir = util.ensure_dir(os.path.join(util.RENDERS, "test-cube"))
    path = export.export_glb(os.path.join(out_dir, "test-cube.glb"), arm, [body])
    report = export.check(path, dict(clips={"Idle": 1.0}, triangles=(1, 12000), facing=("body", "root")))
    if not args.no_render:
        studio = render.Studio(arm, [body], radius=0.3, height=0.3, samples=24)
        studio.persp((600, 750), azimuth=-35, elevation=12, fill=0.6)
        studio.turn(-35)
        img = render.flatten(studio.shoot())
        render.text(img, "GATE 0 TEST CUBE", 16, 16, 3)
        render.text(img, f"{report.facts['triangles']} TRIANGLES, {report.facts['bytes'] / 1000:.0f} KB, "
                         f"{'ALL CHECKS PASS' if report.ok else 'CHECKS FAILED'}", 16, 46, 2)
        render.save(img, os.path.join(out_dir, "test-cube.jpg"))
        log("picture", os.path.join(out_dir, "test-cube.jpg"))
    log(f"test cube done in {time.time() - t0:.1f} s")
    return report.ok


def build_species(plan, args):
    t0 = time.time()
    reset_scene()
    gen = importlib.import_module("plans." + plan["generator"])
    outline = {"on": True, "off": False}.get(args.outline, gen.OUTLINE_DEFAULT)
    model = gen.build(plan, with_outline=outline)
    path = util.out_path(plan)
    export.export_glb(path, model.armature, model.meshes)
    report = export.check(path, gen.check_spec(plan, model))
    if hasattr(gen, "extra_checks"):        # a generator's own checks on the file, beyond glbcheck's
        gen.extra_checks(path, model, report)
    util.ensure_dir(os.path.join(util.RENDERS, plan["id"]))
    with open(os.path.join(util.RENDERS, plan["id"], "checks.txt"), "w", encoding="utf-8") as f:
        f.write(report.text() + "\n")
    export.save_blend(plan["id"])
    if not args.no_render:
        gen.render_all(plan, model, report, args)
    log(f"{plan['id']} done in {time.time() - t0:.1f} s")
    return report.ok


def main():
    args = util.parse_args()
    ok = True
    try:
        if args.test_cube:
            ok = test_cube(args)
        else:
            if args.species:
                plans = [util.load_plan(args.species)]
            elif args.plan:
                plans = [p for p in util.all_plans() if p["generator"] == args.plan]
            else:
                plans = [p for p in util.all_plans() if p["generator"] in GENERATORS]
            for plan in plans:
                if plan["generator"] not in GENERATORS:
                    log(f"skipping {plan['id']}: the {plan['generator']} generator is not written yet")
                    continue
                ok = build_species(plan, args) and ok
    except Exception:
        traceback.print_exc()
        ok = False
    sys.stdout.flush()
    log("OK" if ok else "FAILED")
    sys.exit(0 if ok else 1)


main()

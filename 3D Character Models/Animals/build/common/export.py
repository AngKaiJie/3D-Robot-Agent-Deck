"""glTF 2.0 binary export with the repo's settings, then the Step 5 checks on the written file.

+Y up and the animal facing +Z (the exporter turns Blender's Z-up, -Y-forward scene into that), the origin on the
floor under the body (in the middle of the body for swimmers), no cameras or lights, everything embedded, no Draco.
"""
import os

import bpy

from . import glbcheck, glbopt
from .util import BLENDS, ensure_dir, log

SETTINGS = dict(
    export_format="GLB",
    use_selection=True,
    export_yup=True,
    export_apply=False,
    export_animations=True,
    export_animation_mode="ACTIONS",
    export_force_sampling=True,
    export_frame_step=1,
    export_optimize_animation_size=True,
    export_optimize_animation_keep_anim_armature=True,
    export_anim_single_armature=True,
    export_reset_pose_bones=True,
    export_rest_position_armature=True,
    export_skins=True,
    export_influence_nb=4,
    export_all_influences=False,
    export_def_bones=False,
    export_leaf_bone=False,
    export_morph=False,
    export_cameras=False,
    export_lights=False,
    export_draco_mesh_compression_enable=False,
    export_meshopt_compression_enable=False,
    export_use_gltfpack=False,
    export_materials="EXPORT",
    export_image_format="WEBP",
    export_normals=True,
    export_tangents=False,
    export_vertex_color="NONE",
    export_attributes=False,
    export_extras=False,
    export_shared_accessors=True,
)


def export_glb(path, arm_obj, mesh_objs, has_uv=False):
    ensure_dir(os.path.dirname(path))
    bpy.context.view_layer.update()
    for o in bpy.context.scene.objects:
        o.select_set(False)
    for o in [arm_obj, *mesh_objs]:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    ad = arm_obj.animation_data
    if ad:
        ad.action = None
    bpy.context.scene.frame_set(0)
    known = {p.identifier for p in bpy.ops.export_scene.gltf.get_rna_type().properties}
    opts = {k: v for k, v in SETTINGS.items() if k in known}
    opts["export_texcoords"] = has_uv
    bpy.ops.export_scene.gltf(filepath=path, **opts)
    before, after, kept = glbopt.optimize(path)
    log(f"exported {path}: {before / 1000:.0f} KB, {after / 1000:.0f} KB after packing ({kept} animation channels)")
    return path


def save_blend(species_id):
    path = os.path.join(ensure_dir(BLENDS), species_id + ".blend")
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True, copy=True)
    for extra in (path + "1",):
        if os.path.exists(extra):
            os.remove(extra)
    log(f"saved {path}")
    return path


def check(path, spec):
    report = glbcheck.run(path, spec)
    print(report.text(), flush=True)
    return report

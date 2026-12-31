"""Glossy vinyl, satin and eye materials.

Every material is a single Principled BSDF, so the glTF exporter writes plain metallic-roughness plus
KHR_materials_clearcoat (from Coat Weight). An engine without the extension still shows the colour, only less glossy.
"""
import bpy

from .util import hex_linear

# Finish presets: (roughness, coat weight, coat roughness)
VINYL = (0.38, 0.5, 0.2)
SATIN = (0.5, 0.25, 0.3)
EYE = (0.06, 1.0, 0.03)


def _principled(mat):
    return next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def make(name, hex_colour, finish=VINYL, double_sided=False):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    bsdf = _principled(mat)
    rgb = hex_linear(hex_colour)
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = finish[0]
    bsdf.inputs["Coat Weight"].default_value = finish[1]
    bsdf.inputs["Coat Roughness"].default_value = finish[2]
    mat.diffuse_color = (*rgb, 1.0)
    mat.roughness = finish[0]
    # Closed meshes: one-sided like a solid toy. The exporter writes doubleSided = not use_backface_culling.
    mat.use_backface_culling = not double_sided
    mat["hex"] = hex_colour
    return mat


def vinyl(name, hex_colour):
    return make(name, hex_colour, VINYL)


def satin(name, hex_colour):
    return make(name, hex_colour, SATIN)


def eye(name, hex_colour="#0c0a0b"):
    return make(name, hex_colour, EYE)


def outline(name, hex_colour="#1b1414"):
    """The toon outline shell: dark, matte, one-sided. With its normals flipped, engines cull its near side and only
    the rim around the silhouette shows."""
    mat = make(name, hex_colour, (1.0, 0.0, 0.0))
    _principled(mat).inputs["Specular IOR Level"].default_value = 0.0
    return mat


def base_colour(mat):
    return tuple(_principled(mat).inputs["Base Color"].default_value)[:3]

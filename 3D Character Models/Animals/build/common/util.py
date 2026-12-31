"""Paths, species plans, the command line, colours and the animal-space axes.

Animal space is the glTF frame every generator models in: +X is the animal's own left, +Y is up and +Z is forward,
in metres. Blender is Z-up and the exporter turns +Y up back on, so a point (x, y, z) in animal space is (x, -z, y)
in Blender.
"""
import argparse
import json
import math
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BUILD = os.path.join(ROOT, "build")
SPECIES = os.path.join(BUILD, "species")
REFERENCE = os.path.join(BUILD, ".reference")
RENDERS = os.path.join(BUILD, ".renders")
BLENDS = os.path.join(BUILD, ".blend")
FPS = 30


def load_plan(species_id):
    with open(os.path.join(SPECIES, species_id + ".json"), encoding="utf-8") as f:
        return json.load(f)


def all_plans():
    ids = sorted(n[:-5] for n in os.listdir(SPECIES) if n.endswith(".json"))
    return [load_plan(i) for i in ids]


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(prog="build.py")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--species", help="build one species by id, e.g. red-fox")
    g.add_argument("--plan", help="build every species of one generator, e.g. quadruped")
    g.add_argument("--all", action="store_true", help="build every species that has a generator")
    g.add_argument("--test-cube", action="store_true", help="Gate 0: build, export, check and picture a test cube")
    p.add_argument("--outline", choices=["auto", "on", "off"], default="auto",
                   help="add the toon outline shell (auto: the generator's default, off since Gate 1)")
    p.add_argument("--no-render", action="store_true", help="skip the review sheet and gallery picture")
    p.add_argument("--quick", action="store_true", help="low-sample renders for fast iteration")
    p.add_argument("--only", default="", help="comma list of render parts: review,toon,clips,gallery")
    return p.parse_args(argv)


def out_path(plan, ext=".glb"):
    return os.path.join(ROOT, plan["folder"], plan["id"] + ext)


def ensure_dir(path):
    os.makedirs(path, exist_ok=True)
    return path


# ---------------------------------------------------------------- axes

def bl(p):
    """Animal-space point or vector -> Blender tuple."""
    return (p[0], -p[2], p[1])


def bl_np(a):
    """(N, 3) animal-space array -> Blender array."""
    a = np.asarray(a, dtype=np.float64)
    return np.stack([a[:, 0], -a[:, 2], a[:, 1]], axis=1)


def from_bl_np(a):
    a = np.asarray(a, dtype=np.float64)
    return np.stack([a[:, 0], a[:, 2], -a[:, 1]], axis=1)


def from_bl(p):
    return (p[0], p[2], -p[1])


# ---------------------------------------------------------------- colour

def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def hex_linear(h):
    return tuple(srgb_to_linear(c) for c in hex_rgb(h))


# ---------------------------------------------------------------- small maths

def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def ease(t):
    """Smooth 0..1 ease in and out (cosine)."""
    t = min(max(t, 0.0), 1.0)
    return 0.5 - 0.5 * math.cos(math.pi * t)


def lerp(a, b, t):
    return a + (b - a) * t


def log(*a):
    print("[build]", *a, flush=True)

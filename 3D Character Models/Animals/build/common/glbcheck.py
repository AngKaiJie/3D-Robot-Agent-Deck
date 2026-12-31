"""Reads a .glb and runs the Step 5 checks on the exported file itself.

Pure Python and numpy, so it runs inside Blender or on its own:  python glbcheck.py <file.glb>
"""
import json
import math
import struct
import sys

import numpy as np

COMPONENT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
ALLOWED_EXTENSIONS = {"KHR_materials_clearcoat", "KHR_materials_specular", "KHR_texture_transform",
                      "EXT_texture_webp"}
MAX_BYTES = 500 * 1000
TRIANGLES = (2000, 12000)
FPS = 30


class GLB:
    def __init__(self, path):
        data = open(path, "rb").read()
        self.path, self.size = path, len(data)
        magic, _version, length = struct.unpack_from("<III", data, 0)
        if magic != 0x46546C67:
            raise ValueError("not a glb")
        off, self.json, self.bin = 12, None, b""
        while off < length:
            clen, ctype = struct.unpack_from("<II", data, off)
            off += 8
            if ctype == 0x4E4F534A:
                self.json = json.loads(data[off:off + clen])
            elif ctype == 0x004E4942:
                self.bin = data[off:off + clen]
            off += clen
        self.nodes = self.json.get("nodes", [])
        self.parent = {}
        for i, n in enumerate(self.nodes):
            for c in n.get("children", []):
                self.parent[c] = i

    def accessor(self, i):
        a = self.json["accessors"][i]
        dt, w = np.dtype(COMPONENT[a["componentType"]]), WIDTH[a["type"]]
        count = a["count"]
        if "bufferView" not in a:
            return np.zeros((count, w))
        bv = self.json["bufferViews"][a["bufferView"]]
        start = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        stride = bv.get("byteStride", 0) or dt.itemsize * w
        raw = np.frombuffer(self.bin, dtype=np.uint8, count=stride * (count - 1) + dt.itemsize * w, offset=start)
        rows = np.lib.stride_tricks.as_strided(raw, shape=(count, dt.itemsize * w), strides=(stride, 1))
        arr = np.ascontiguousarray(rows).view(dt).reshape(count, w).astype(np.float64)
        if a.get("normalized"):
            arr = arr / float(np.iinfo(dt).max)
        return arr

    # ------------------------------------------------------------ transforms
    def rest_trs(self, i):
        n = self.nodes[i]
        return (np.array(n.get("translation", [0, 0, 0]), float), np.array(n.get("rotation", [0, 0, 0, 1]), float),
                np.array(n.get("scale", [1, 1, 1]), float))

    def world(self, trs=None):
        """World matrices of every node; trs overrides {node: (t, r, s)}."""
        trs = trs or {}
        out = {}

        def get(i):
            if i in out:
                return out[i]
            t, r, s = trs.get(i) or self.rest_trs(i)
            m = compose(t, r, s)
            if i in self.parent:
                m = get(self.parent[i]) @ m
            out[i] = m
            return m

        for i in range(len(self.nodes)):
            get(i)
        return out

    def node_index(self, name):
        for i, n in enumerate(self.nodes):
            if n.get("name") == name:
                return i
        return None

    # ------------------------------------------------------------ animation
    def clips(self):
        out = {}
        for a in self.json.get("animations", []):
            chans = []
            for ch in a["channels"]:
                s = a["samplers"][ch["sampler"]]
                chans.append((ch["target"]["node"], ch["target"]["path"], self.accessor(s["input"])[:, 0],
                              self.accessor(s["output"]), s.get("interpolation", "LINEAR")))
            dur = max(c[2][-1] for c in chans) if chans else 0.0
            out[a["name"]] = {"channels": chans, "duration": dur}
        return out

    def pose_at(self, clip, t):
        trs = {i: list(self.rest_trs(i)) for i in range(len(self.nodes))}
        for node, path, times, vals, interp in clip["channels"]:
            k = {"translation": 0, "rotation": 1, "scale": 2}.get(path)
            if k is None:
                continue
            trs[node][k] = sample(times, vals, t, path == "rotation")
        return {i: tuple(v) for i, v in trs.items()}

    # ------------------------------------------------------------ meshes
    def skinned_meshes(self):
        """[(node index, mesh name, positions in mesh space, joints, weights, triangle count)]"""
        out = []
        for i, n in enumerate(self.nodes):
            if "mesh" not in n:
                continue
            mesh = self.json["meshes"][n["mesh"]]
            P, J, W, tris = [], [], [], 0
            for prim in mesh["primitives"]:
                at = prim["attributes"]
                P.append(self.accessor(at["POSITION"]))
                if "JOINTS_0" in at:
                    J.append(self.accessor(at["JOINTS_0"]).astype(int))
                    W.append(self.accessor(at["WEIGHTS_0"]))
                if "indices" in prim:
                    tris += self.json["accessors"][prim["indices"]]["count"] // 3
                else:
                    tris += self.json["accessors"][at["POSITION"]]["count"] // 3
            out.append((i, mesh.get("name", n.get("name")), np.concatenate(P),
                        np.concatenate(J) if J else None, np.concatenate(W) if W else None, tris, n.get("skin")))
        return out


def quat_mat(q):
    x, y, z, w = q / (np.linalg.norm(q) or 1.0)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def compose(t, r, s):
    m = np.eye(4)
    m[:3, :3] = quat_mat(np.asarray(r, float)) * np.asarray(s, float)[None, :]
    m[:3, 3] = t
    return m


def sample(times, vals, t, is_rot):
    if t <= times[0]:
        return vals[0].copy()
    if t >= times[-1]:
        return vals[-1].copy()
    k = int(np.searchsorted(times, t) - 1)
    u = (t - times[k]) / (times[k + 1] - times[k])
    a, b = vals[k], vals[k + 1]
    if is_rot:
        if np.dot(a, b) < 0:
            b = -b
        v = a * (1 - u) + b * u
        return v / np.linalg.norm(v)
    return a * (1 - u) + b * u


def quat_angle(a, b):
    d = abs(float(np.dot(a / np.linalg.norm(a), b / np.linalg.norm(b))))
    return 2 * math.acos(min(1.0, d))


# ================================================================ the checks

class Report:
    def __init__(self, path):
        self.path, self.rows, self.facts = path, [], {}

    def check(self, name, ok, detail=""):
        self.rows.append((name, bool(ok), detail))
        return ok

    @property
    def ok(self):
        return all(r[1] for r in self.rows)

    def text(self):
        lines = [f"Checks for {self.path}"]
        for name, ok, detail in self.rows:
            lines.append(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f": {detail}" if detail else ""))
        lines.append("  ALL PASS" if self.ok else "  SOME CHECKS FAILED")
        return "\n".join(lines)


def run(path, spec):
    """spec: dict with clips {name: seconds}, swimmer (bool), measures {plan key: (measured, planned)} callback
    `measure(glb, world, mesh)` returning that dict, feet [(bone, clip, speed)] for slide checks, triangle budget."""
    g = GLB(path)
    r = Report(path)
    j = g.json
    r.facts["bytes"] = g.size

    # file and format
    r.check("file size", g.size <= MAX_BYTES, f"{g.size / 1000:.0f} KB (max {MAX_BYTES // 1000} KB)")
    used = set(j.get("extensionsUsed", []))
    r.check("extensions", used <= ALLOWED_EXTENSIONS and not j.get("extensionsRequired"),
            ", ".join(sorted(used)) or "none")
    r.check("no Draco", "KHR_draco_mesh_compression" not in used)
    ext_files = [b.get("uri") for b in j.get("buffers", []) if b.get("uri")] + \
                [im.get("uri") for im in j.get("images", []) if im.get("uri")]
    r.check("no external files", not ext_files, ", ".join(ext_files) if ext_files else "everything embedded")
    r.check("no cameras or lights", not j.get("cameras") and "KHR_lights_punctual" not in used)
    mats = j.get("materials", [])
    coat = [m["name"] for m in mats if "KHR_materials_clearcoat" in m.get("extensions", {})]
    r.check("clearcoat on the vinyl", bool(coat), f"{len(coat)} of {len(mats)} materials")

    # meshes and skin
    meshes = g.skinned_meshes()
    tris = sum(m[5] for m in meshes)
    lo, hi = spec.get("triangles", TRIANGLES)
    r.facts["triangles"] = tris
    r.facts["triangles_by_mesh"] = {m[1]: m[5] for m in meshes}
    r.check("triangles", lo <= tris <= hi, f"{tris:,} ({', '.join(f'{m[1]} {m[5]:,}' for m in meshes)}); "
                                           f"budget {lo:,}-{hi:,}")
    skins = j.get("skins", [])
    r.check("one armature", len(skins) == 1, f"{len(skins)} skin(s)")
    joint_names = [g.nodes[k]["name"] for k in skins[0]["joints"]] if skins else []
    r.facts["bones"] = joint_names
    root = g.node_index("root")
    joints = skins[0]["joints"] if skins else []
    tops = [g.nodes[k]["name"] for k in joints if g.parent.get(k) not in joints]
    r.check("root bone", root in joints and tops == ["root"], f"top of the hierarchy: {', '.join(tops)}")
    unpaired = [n for n in joint_names if n.endswith(".L") and n[:-2] + ".R" not in joint_names]
    r.check(".L/.R pairs", not unpaired, ", ".join(unpaired) if unpaired else f"{len(joint_names)} bones")
    infl_ok, sums_ok = True, True
    for m in meshes:
        node = g.nodes[m[0]]
        prims = j["meshes"][node["mesh"]]["primitives"]
        if any("JOINTS_1" in p["attributes"] for p in prims):
            infl_ok = False
        if m[4] is not None and np.abs(m[4].sum(1) - 1).max() > 0.01:
            sums_ok = False
    r.check("at most 4 bones per vertex", infl_ok)
    r.check("weights sum to 1", sums_ok)

    # rest pose geometry, in world space
    world = g.world()
    pts = []
    for m in meshes:
        P = m[2]
        M = world[m[0]]
        pts.append((P @ M[:3, :3].T) + M[:3, 3])
    allp = np.concatenate(pts)
    mn, mx = allp.min(0), allp.max(0)
    r.facts["bounds"] = (mn.tolist(), mx.tolist())
    size = mx - mn
    if spec.get("swimmer"):
        c = (mn + mx) / 2
        r.check("origin in the middle of the body", np.all(np.abs(c) <= 0.1 * size.max()),
                f"centre {np.round(c, 3).tolist()}")
    else:
        r.check("origin on the floor", abs(mn[1]) <= 0.01 * size.max() + 0.001, f"lowest point y = {mn[1]:.4f} m")
        r.check("origin under the body", abs((mn[0] + mx[0]) / 2) <= 0.02 * size.max() and mn[2] < 0 < mx[2],
                f"x centre {(mn[0] + mx[0]) / 2:.4f}, z {mn[2]:.3f}..{mx[2]:.3f}")
    head, rear = spec.get("facing", ("head", "hips"))
    hi_, ri_ = g.node_index(head), g.node_index(rear)
    if hi_ is not None and ri_ is not None:
        dz = world[hi_][2, 3] - world[ri_][2, 3]
        r.check("faces +Z", dz > 0, f"{head} is {dz:.3f} m ahead of {rear}")
    if "measure" in spec:
        for key, (got, want) in spec["measure"](g, world, allp).items():
            if want:
                err = (got - want) / want
                r.check(f"size {key}", abs(err) <= 0.05, f"{got:.3f} m vs plan {want:.3f} m ({err * 100:+.1f}%)")
                r.facts[key] = got

    # clips
    clips = g.clips()
    want = spec.get("clips", {})
    r.check("clip names", set(clips) == set(want),
            f"have {', '.join(clips)}" + (f"; want {', '.join(want)}" if set(clips) != set(want) else ""))
    for name, secs in want.items():
        c = clips.get(name)
        if not c:
            continue
        r.check(f"{name} length", abs(c["duration"] - secs) <= 0.5 / FPS, f"{c['duration']:.3f} s")
        worst = 0.0
        gait = name in spec.get("gaits", ())
        for node, path, times, vals, _ in c["channels"]:
            t0, r0, s0 = g.rest_trs(node)
            rest = {"translation": t0, "rotation": r0, "scale": s0}[path]
            # a gait loop can't have every foot on its rest spot at once: it must close on itself instead
            pairs = [(vals[0], vals[-1])] if gait else [(vals[0], rest), (vals[-1], rest)]
            for a, b in pairs:
                err = quat_angle(a, b) if path == "rotation" else float(np.abs(a - b).max())
                worst = max(worst, err)
        what = "loops seamlessly (first frame = last)" if gait else "starts and ends in the rest pose"
        r.check(f"{name} {what}", worst < 2e-3, f"worst {worst:.5f}")
    # planted feet
    for bone, clip, speed in spec.get("feet", []):
        c = clips.get(clip)
        k = g.node_index(bone)
        if not c or k is None:
            continue
        n = int(round(c["duration"] * FPS))
        pos = np.array([g.world(g.pose_at(c, f / FPS))[k][:3, 3] for f in range(n + 1)])
        ground = pos[:, 1].min()
        planted = pos[:, 1] < ground + 0.002 * size.max()
        v = []
        for f in range(n):
            if planted[f] and planted[f + 1]:
                v.append((pos[f + 1] - pos[f]) * FPS)
        if not v:
            r.check(f"{clip} {bone} planted", False, "never on the ground")
            continue
        v = np.array(v)
        vz_err = float(np.abs(v[:, 2] + speed).max())
        side = float(np.abs(v[:, [0, 1]]).max())
        r.check(f"{clip} {bone} planted at {speed:.2f} m/s", vz_err <= 0.05 * speed and side <= 0.05 * speed,
                f"stance frames {planted.sum()}/{n + 1}, speed error {vz_err:.3f} m/s, drift {side:.3f} m/s")
    return r


if __name__ == "__main__":
    g = GLB(sys.argv[1])
    print(json.dumps({k: v for k, v in g.json.items() if k in ("asset", "extensionsUsed")}, indent=1))
    for name, c in g.clips().items():
        print(name, round(c["duration"], 3), len(c["channels"]))
    print(sum(m[5] for m in g.skinned_meshes()), "triangles;", g.size, "bytes")

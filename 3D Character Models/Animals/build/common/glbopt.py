"""Shrinks an exported .glb without changing how it looks or moves, using only core glTF 2.0 (no extensions):

- drops animation channels that sit at the rest value in every frame of every clip (scale, and translation on
  every bone but the few that move), so clips still cross-fade cleanly: whatever no clip moves stays at rest;
- stores rotation keys as normalized 16-bit integers (about 0.003 degrees of precision);
- stores skin weights as normalized 8-bit integers that sum to exactly 1.

Then repacks the binary buffer.
"""
import json
import struct

import numpy as np

from .glbcheck import COMPONENT, GLB, WIDTH

FLOAT, USHORT, UBYTE, SHORT = 5126, 5123, 5121, 5122
ARRAY_BUFFER, ELEMENT_ARRAY_BUFFER = 34962, 34963


def _raw(g, i):
    """Accessor values in their stored component type (not converted to float)."""
    a = g.json["accessors"][i]
    dt, w = np.dtype(COMPONENT[a["componentType"]]), WIDTH[a["type"]]
    bv = g.json["bufferViews"][a["bufferView"]]
    start = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    stride = bv.get("byteStride", 0) or dt.itemsize * w
    raw = np.frombuffer(g.bin, dtype=np.uint8, count=stride * (a["count"] - 1) + dt.itemsize * w, offset=start)
    rows = np.lib.stride_tricks.as_strided(raw, shape=(a["count"], dt.itemsize * w), strides=(stride, 1))
    return np.ascontiguousarray(rows).view(dt).reshape(a["count"], w)


def optimize(path, rest_tol=(1e-5, 1e-5, 1e-5)):
    g = GLB(path)
    j = g.json
    before = g.size

    # 1. channels that never leave rest ------------------------------------------------
    moving = set()
    for an in j.get("animations", []):
        for ch in an["channels"]:
            node, p = ch["target"]["node"], ch["target"]["path"]
            if p not in ("translation", "rotation", "scale"):
                moving.add((node, p))
                continue
            vals = g.accessor(an["samplers"][ch["sampler"]]["output"])
            t, r, s = g.rest_trs(node)
            rest = {"translation": t, "rotation": r, "scale": s}[p]
            if p == "rotation":
                err = 1 - np.abs(vals @ (rest / np.linalg.norm(rest)))
                tol = rest_tol[1]
            else:
                err = np.abs(vals - rest).max(1)
                tol = rest_tol[0] if p == "translation" else rest_tol[2]
            if err.max() > tol:
                moving.add((node, p))
    for an in j.get("animations", []):
        keep_ch, keep_s, remap = [], [], {}
        for ch in an["channels"]:
            if (ch["target"]["node"], ch["target"]["path"]) not in moving:
                continue
            si = ch["sampler"]
            if si not in remap:
                remap[si] = len(keep_s)
                keep_s.append(an["samplers"][si])
            keep_ch.append(dict(ch, sampler=remap[si]))
        an["channels"], an["samplers"] = keep_ch, keep_s

    # 2. collect the accessors still in use, with their new data ------------------------
    data = {}       # old accessor index -> (np array in final dtype, accessor dict, target)

    def keep(i, target=None):
        if i in data:
            return
        a = dict(j["accessors"][i])
        arr = _raw(g, i)
        data[i] = (arr, a, target)

    for m in j.get("meshes", []):
        for prim in m["primitives"]:
            for k, i in prim["attributes"].items():
                if k.startswith("WEIGHTS_") and j["accessors"][i]["componentType"] == FLOAT:
                    a = dict(j["accessors"][i])
                    w = g.accessor(i)
                    q = np.floor(w * 255 + 0.5).astype(np.int32)
                    # make every row sum to exactly 255 by adjusting its largest weight
                    big = q.argmax(1)
                    q[np.arange(len(q)), big] += 255 - q.sum(1)
                    a.update(componentType=UBYTE, normalized=True)
                    a.pop("min", None), a.pop("max", None)
                    data[i] = (q.astype(np.uint8), a, ARRAY_BUFFER)
                else:
                    keep(i, ARRAY_BUFFER)
            if "indices" in prim:
                keep(prim["indices"], ELEMENT_ARRAY_BUFFER)
    for s in j.get("skins", []):
        if "inverseBindMatrices" in s:
            keep(s["inverseBindMatrices"])
    for an in j.get("animations", []):
        for ch in an["channels"]:
            smp = an["samplers"][ch["sampler"]]
            keep(smp["input"])
            o = smp["output"]
            if ch["target"]["path"] == "rotation" and j["accessors"][o]["componentType"] == FLOAT and o not in data:
                a = dict(j["accessors"][o])
                v = g.accessor(o)
                v = v / np.linalg.norm(v, axis=1, keepdims=True)
                a.update(componentType=SHORT, normalized=True)
                a.pop("min", None), a.pop("max", None)
                data[o] = (np.round(v * 32767).astype(np.int16), a, None)
            else:
                keep(o)
    # 3. repack ------------------------------------------------------------------------
    blob = bytearray()
    views, accessors, amap = [], [], {}

    def add_view(b, target=None):
        while len(blob) % 4:
            blob.append(0)
        v = {"buffer": 0, "byteOffset": len(blob), "byteLength": len(b)}
        if target:
            v["target"] = target
        blob.extend(b)
        views.append(v)
        return len(views) - 1

    for old in sorted(k for k in data if isinstance(k, int)):
        arr, a, target = data[old]
        a = {k: v for k, v in a.items() if k not in ("bufferView", "byteOffset", "sparse")}
        a["bufferView"] = add_view(np.ascontiguousarray(arr).tobytes(), target)
        amap[old] = len(accessors)
        accessors.append(a)
    for im in j.get("images", []):
        if "bufferView" in im:
            bv = j["bufferViews"][im["bufferView"]]
            b = g.bin[bv.get("byteOffset", 0):bv.get("byteOffset", 0) + bv["byteLength"]]
            im["bufferView"] = add_view(b)
    while len(blob) % 4:
        blob.append(0)

    for m in j.get("meshes", []):
        for prim in m["primitives"]:
            prim["attributes"] = {k: amap[i] for k, i in prim["attributes"].items()}
            if "indices" in prim:
                prim["indices"] = amap[prim["indices"]]
    for s in j.get("skins", []):
        if "inverseBindMatrices" in s:
            s["inverseBindMatrices"] = amap[s["inverseBindMatrices"]]
    for an in j.get("animations", []):
        for smp in an["samplers"]:
            smp["input"], smp["output"] = amap[smp["input"]], amap[smp["output"]]
    j["accessors"], j["bufferViews"] = accessors, views
    j["buffers"] = [{"byteLength": len(blob)}]

    js = json.dumps(j, separators=(",", ":")).encode("utf-8")
    js += b" " * ((4 - len(js) % 4) % 4)
    total = 12 + 8 + len(js) + 8 + len(blob)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total))
        f.write(struct.pack("<II", len(js), 0x4E4F534A))
        f.write(js)
        f.write(struct.pack("<II", len(blob), 0x004E4942))
        f.write(bytes(blob))
    kept = sum(len(an["channels"]) for an in j.get("animations", []))
    return before, total, kept

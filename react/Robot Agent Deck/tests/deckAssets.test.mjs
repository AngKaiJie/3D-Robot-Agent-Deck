import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { test } from "node:test"
import { fileURLToPath } from "node:url"
import { build } from "esbuild"

// The Blender models the 3D agent deck loads, held to what the app relies on (3D Agent Deck/assets/agent-deck-3d/README.md).
const result = await build({ entryPoints: [fileURLToPath(new URL("../src/deckHub.ts", import.meta.url))], bundle: true, platform: "node", format: "esm", write: false })
const { HUB_NODES } = await import(`data:text/javascript;base64,${Buffer.from(result.outputFiles[0].text).toString("base64")}`)

/** A GLB's JSON chunk and its size. */
function glb(path) {
  const buf = readFileSync(fileURLToPath(new URL(`../../../3D Agent Deck/assets/agent-deck-3d/${path}`, import.meta.url)))
  assert.equal(buf.toString("latin1", 0, 4), "glTF", `${path} is a GLB`)
  assert.equal(buf.readUInt32LE(8), buf.length, `${path} is complete`)
  const size = buf.readUInt32LE(12)
  return { json: JSON.parse(buf.toString("utf8", 20, 20 + size)), bytes: buf.length }
}
const triangles = json => json.meshes.reduce((t, m) => t + m.primitives.reduce((s, p) => s + json.accessors[p.indices ?? p.attributes.POSITION].count / 3, 0), 0)
// Everything inside the file, no Draco (its decoder would come from a CDN) and only extensions three.js's GLTFLoader reads.
const LOADABLE = new Set(["KHR_materials_emissive_strength", "KHR_materials_specular", "KHR_materials_clearcoat", "KHR_materials_ior", "EXT_texture_webp"])
function selfContained(path, json) {
  assert.deepEqual([...json.buffers, ...(json.images ?? [])].filter(x => x.uri), [], `${path} has external files`)
  for (const e of json.extensionsUsed ?? []) assert.ok(LOADABLE.has(e), `${path} uses ${e}`)
}
const ROLES = ["lead", "investigation", "correlation", "judge", "report"]

test("each robot is rigged with the six clips the deck plays, within budget", () => {
  for (const role of ROLES) {
    const path = `robots/${role}.glb`, { json, bytes } = glb(path)
    selfContained(path, json)
    assert.ok(bytes <= 2_000_000 && triangles(json) <= 20_000, `${path}: ${bytes} bytes, ${triangles(json)} triangles`)
    assert.equal(json.skins?.length, 1, `${path} has one skin`)
    assert.deepEqual(json.animations.map(a => a.name).sort(), ["Cheer", "Give", "Idle", "Receive", "Walk", "Work"], path)
  }
})

test("the station carries every node of the hub layout where the app puts it, and a glowing screen per role", () => {
  const { json, bytes } = glb("station.glb")
  selfContained("station.glb", json)
  assert.ok(bytes <= 8_000_000 && triangles(json) <= 150_000, `station.glb: ${bytes} bytes, ${triangles(json)} triangles`)
  assert.equal(json.cameras, undefined)
  const nodes = new Map(json.nodes.map(n => [n.name, n]))
  for (const n of HUB_NODES) {
    const g = nodes.get(n.name)
    assert.ok(g, `station.glb has no ${n.name}`)
    const [x, y, z] = g.translation ?? [0, 0, 0], [, qy, , qw] = g.rotation ?? [0, 0, 0, 1]
    assert.ok(Math.hypot(x - n.x, z - n.z) <= 0.05 && Math.abs(y) <= 0.05, `${n.name} is ${Math.hypot(x - n.x, z - n.z).toFixed(3)} m off`)
    const off = Math.abs(((2 * Math.atan2(qy, qw) - n.yaw) * 180 / Math.PI + 540) % 360 - 180)
    assert.ok(off <= 2, `${n.name} faces ${off.toFixed(1)}° off`)
  }
  for (const role of ROLES) assert.ok(json.meshes.some(m => m.name === `screen.${role}`), `station.glb has no screen.${role}`)
  assert.ok(json.materials.some(m => m.name === "st.pad"), "the docking-bay pad has its own material, to flash")
})

test("the ships and the Earth carry the names the deck places them by", () => {
  const ships = glb("ships.glb"), earth = glb("earth.glb")
  selfContained("ships.glb", ships.json); selfContained("earth.glb", earth.json)
  const roots = ships.json.scenes[0].nodes.map(i => ships.json.nodes[i])
  assert.ok(roots.length >= 4 && roots.every(n => /^ship\.\d+$/.test(n.name)), "ships.glb's roots are ship.<n>")
  for (const n of roots) assert.ok(n.children?.some(c => ships.json.nodes[c].name === `${n.name}.engine`), `${n.name} has its engine glow`)
  assert.ok(ships.bytes <= 1_500_000 && triangles(ships.json) <= 20_000)
  const [globe] = earth.json.scenes[0].nodes.map(i => earth.json.nodes[i])
  assert.equal(globe.name, "earth")
  assert.ok(globe.children?.some(c => earth.json.nodes[c].name === "earth.clouds"))
  assert.ok(earth.bytes <= 1_000_000 && triangles(earth.json) <= 10_000)
})

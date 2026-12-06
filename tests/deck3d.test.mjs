import assert from "node:assert/strict"
import { test } from "node:test"
import { fileURLToPath } from "node:url"
import { build } from "esbuild"

const load = async file => {
  const result = await build({ entryPoints: [fileURLToPath(new URL(`../src/${file}`, import.meta.url))], bundle: true, platform: "node", format: "esm", write: false })
  return import(`data:text/javascript;base64,${Buffer.from(result.outputFiles[0].text).toString("base64")}`)
}
const { eventsOf, newEvents, unitState, layoutOf, lengthOf, pointAlong } = await load("deck3d.ts")
const { HUB_NODES, HUB_BOXES, TABLE, STATION, hullHeight } = await load("deckHub.ts")

const at = m => `2026-10-16T08:${String(m).padStart(2, "0")}:00+00:00`
const call = (id, role, start, end, extra = {}) => ({ id, role, status: end == null ? "running" : "complete", startedAt: at(start),
  finishedAt: end == null ? undefined : at(end), brief: `${role} brief\nmore`, ...extra })
const run = (status, calls, extra = {}) => ({ id: "r1", status, calls, ...extra })

const DONE = run("complete", [
  call("i0", "investigation", 1, 10, { result: "3 findings" }),
  call("i1", "investigation", 1, 12),
  call("c0", "correlation", 13, 20),
  call("j0", "judge", 21, 30),
  call("r0", "report", 31, 40),
], { delivered: true })

test("a run's calls become dispatches and returns in time order, ending with the result delivered", () => {
  const events = eventsOf(DONE)
  assert.deepEqual(events.map(e => `${e.kind}:${e.agent}`), ["dispatch:investigation", "dispatch:investigation", "return:investigation", "return:investigation",
    "dispatch:correlation", "return:correlation", "dispatch:judge", "return:judge", "dispatch:report", "return:report", "deliver:report"])
  assert.equal(events[0].label, "investigation brief")  // the brief's first line
  assert.equal(events[2].label, "3 findings")
  assert.deepEqual([events.at(-1).from, events.at(-1).to], ["report", "analyst"])
  assert.equal(eventsOf({ ...DONE, delivered: false }).at(-1).kind, "return")  // nothing delivered until the run says so
})

test("calls without times keep their order; queued calls are not sent yet", () => {
  const events = eventsOf(run("running", [{ id: "a", role: "judge", status: "complete" }, { id: "b", role: "report", status: "running" }, { id: "c", role: "judge", status: "queued" }]))
  assert.deepEqual(events.map(e => e.key), ["a:dispatch", "a:return", "b:dispatch"])
})

test("live, only what changed since the last snapshot is animated", () => {
  const before = run("running", [call("i0", "investigation", 1)])
  const after = run("running", [call("i0", "investigation", 1, 10), call("j0", "judge", 11)])
  assert.deepEqual(newEvents(before, after).map(e => e.key), ["i0:return", "j0:dispatch"])
  assert.deepEqual(newEvents(undefined, after), [])  // the first snapshot replays nothing
  assert.deepEqual(newEvents({ ...before, id: "other" }, after), [])
})

test("name plates follow the run's status; a stale running call never looks active in a stopped run", () => {
  assert.deepEqual(unitState(undefined, "lead"), { label: "Standby", working: false })
  const live = run("running", [call("i0", "investigation", 1, 5), call("j0", "judge", 6)])
  assert.deepEqual(unitState(live, "lead"), { label: "Coordinating", working: true })
  assert.deepEqual(unitState(live, "judge"), { label: "Working", working: true })
  assert.deepEqual(unitState(live, "investigation"), { label: "Complete", working: false })
  assert.deepEqual(unitState(live, "report"), { label: "Standby", working: false })
  assert.deepEqual(unitState(run("running", []), "lead"), { label: "Planning", working: true })
  assert.deepEqual(unitState({ ...live, status: "paused" }, "judge"), { label: "Paused", working: false })
  assert.deepEqual(unitState({ ...live, status: "failed" }, "lead"), { label: "Failed", working: false })
  assert.deepEqual(unitState({ ...live, status: "complete" }, "judge"), { label: "Inactive", working: false })
  assert.deepEqual(unitState(run("running", [call("r0", "report", 1, 2, { status: "budget_exhausted" })]), "report"), { label: "Out of budget", working: false })
})
test("a room's named nodes become each role's zone, spots, terminal and lines, numbered points in order", () => {
  const a = (name, x, z, yaw = 0) => ({ name, x, z, yaw })
  const roles = ["lead", "investigation", "correlation", "judge", "report"]
  const nodes = [a("camera.deck", 9, 9), a("anchor.analyst", 4, 4), ...roles.flatMap((r, i) => [
    a(`zone.${r}.1`, i, 0), a(`zone.${r}.2`, i + 1, 0), a(`zone.${r}.3`, i + 1, 1),
    a(`anchor.${r}.desk`, i, -1, 0.5), a(`anchor.${r}.home`, i, 1), a(`anchor.${r}.wander.10`, i, 3), a(`anchor.${r}.wander.2`, i, 2),
    ...(r === "lead" ? [] : [a(`anchor.${r}.terminal`, i, 5, 0.25), a(`line.${r}.2`, 0, 0), a(`line.${r}.1`, i, 5)]),
  ]), a("anchor.report.throw", 4, 6, 0.3)]
  const { stations, lines, analyst } = layoutOf(nodes)
  assert.deepEqual(stations.judge.desk, { x: 3, z: -1, yaw: 0.5 })
  assert.deepEqual(stations.report.wander.map(w => w.z), [2, 3])  // wander.2 before wander.10
  assert.deepEqual(stations.correlation.zone, [{ x: 2, z: 0 }, { x: 3, z: 0 }, { x: 3, z: 1 }])
  assert.deepEqual(stations.investigation.terminal, { x: 1, z: 5, yaw: 0.25 })
  assert.equal(stations.lead.terminal, undefined)  // the lines end at the Lead's table
  assert.deepEqual(lines.judge, [{ x: 3, z: 5 }, { x: 0, z: 0 }])  // from the terminal end
  assert.deepEqual(stations.report.throw, { x: 4, z: 6, yaw: 0.3 })  // the Report robot throws the report from here
  assert.equal(stations.judge.throw, undefined)
  assert.deepEqual(analyst, { x: 4, z: 4, yaw: 0 })
  assert.throws(() => layoutOf(nodes.filter(x => x.name !== "anchor.lead.desk")), /anchor\.lead\.desk/)
  assert.throws(() => layoutOf(nodes.filter(x => x.name !== "anchor.judge.terminal")), /anchor\.judge\.terminal/)
  assert.throws(() => layoutOf(nodes.filter(x => x.name !== "anchor.report.throw")), /anchor\.report\.throw/)
  assert.throws(() => layoutOf(nodes.filter(x => x.name !== "line.report.2")), /line\.report/)
})

test("a packet's place along a line is measured by distance, clamped to the ends", () => {
  const line = [{ x: 0, z: 0 }, { x: 3, z: 0 }, { x: 3, z: 4 }]
  assert.equal(lengthOf(line), 7)
  assert.deepEqual(pointAlong(line, 0), { x: 0, z: 0 })
  assert.deepEqual(pointAlong(line, 3 / 7), { x: 3, z: 0 })
  assert.deepEqual(pointAlong(line, 5 / 7), { x: 3, z: 2 })
  assert.deepEqual(pointAlong(line, 2), { x: 3, z: 4 })
})

test("the grey-box hub keeps every robot in its own room, clear of furniture, with lines from terminal to table", () => {
  const { stations, lines, analyst } = layoutOf(HUB_NODES)
  const inside = (p, poly) => poly.reduce((hit, a, i) => { const b = poly[(i + 1) % poly.length]
    return (a.z > p.z) !== (b.z > p.z) && p.x < a.x + (p.z - a.z) * (b.x - a.x) / (b.z - a.z) ? !hit : hit }, false)
  // Distance from a point to a box, measured in the box's own (turned) frame.
  const gap = (p, b) => {
    const dx = p.x - b.x, dz = p.z - b.z, c = Math.cos(b.yaw ?? 0), s = Math.sin(b.yaw ?? 0)
    return Math.hypot(Math.max(0, Math.abs(dx * c - dz * s) - b.w / 2), Math.max(0, Math.abs(dx * s + dz * c) - b.d / 2))
  }
  for (const [role, s] of Object.entries(stations)) {
    const spots = [s.desk, s.home, ...s.wander, ...(s.terminal ? [s.terminal] : []), ...(s.throw ? [s.throw] : [])]
    for (const p of spots) {
      assert.ok(inside(p, s.zone), `${role} spot ${JSON.stringify(p)} is outside its room`)
      for (const [other, o] of Object.entries(stations)) if (other !== role) assert.ok(!inside(p, o.zone), `${role} spot is inside ${other}'s room`)
    }
    // Rest and wander spots leave room to stand (a robot is about 0.9 m across) and stay off the Lead's table.
    for (const p of [s.home, ...s.wander]) {
      for (const b of HUB_BOXES) assert.ok(gap(p, b) >= 0.4, `${role} spot ${JSON.stringify(p)} is ${gap(p, b).toFixed(2)} m from a ${b.kind}`)
      assert.ok(Math.hypot(p.x, p.z) >= TABLE + 0.6, `${role} spot ${JSON.stringify(p)} crowds the table`)
    }
  }
  for (const role of ["investigation", "correlation", "judge", "report"]) {
    const line = lines[role], t = stations[role].terminal
    assert.ok(Math.hypot(line[0].x - t.x, line[0].z - t.z) <= 0.6, `${role}'s line starts away from its terminal`)
    assert.ok(Math.abs(Math.hypot(line.at(-1).x, line.at(-1).z) - TABLE) <= 0.1, `${role}'s line does not end at the table`)
  }
  // The Report robot throws the report into the docking bay from its room's edge: within a throw, clear of furniture,
  // facing the bay.
  const t = stations.report.throw, bay = Math.hypot(analyst.x - t.x, analyst.z - t.z)
  assert.ok(bay > 2 && bay < 5, `the throw is ${bay.toFixed(1)} m`)
  for (const b of HUB_BOXES.filter(b => b.kind !== "outbox")) assert.ok(gap(t, b) >= 0.4, `the throw spot is ${gap(t, b).toFixed(2)} m from a ${b.kind}`)
  assert.ok(Math.abs(Math.atan2(analyst.x - t.x, analyst.z - t.z) - t.yaw) < 0.01)
  assert.equal(Object.keys(lines).length, 4)  // one per specialist; no line to the bay
  // Everything stands inside the hull: room floors up to its inner face, robots' spots and lines with room to pass it.
  for (const n of HUB_NODES) {
    const room = n.name.startsWith("zone.") ? 0.5 : 0.8
    assert.ok(Math.hypot(n.x, n.z) <= STATION.hull - room, `${n.name} is too close to the hull`)
  }
})

test("the hull stands full height on the far side, away from the camera, and drops to a rail on the near side", () => {
  assert.equal(hullHeight(225), STATION.rearHeight)  // straight across from the camera
  assert.equal(hullHeight(45), STATION.railHeight)  // nearest the camera
  assert.equal(hullHeight(225 + 70), STATION.rearHeight)
  assert.equal(hullHeight(225 - 110), STATION.railHeight)
  assert.ok(hullHeight(225 + 90) < STATION.rearHeight && hullHeight(225 + 90) > STATION.railHeight)  // the ramp between
})

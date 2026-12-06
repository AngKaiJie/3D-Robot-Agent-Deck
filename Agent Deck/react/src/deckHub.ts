// The agent deck's hub layout, as a grey box: a wheel-shaped space station. The Case Lead's control room is the open top
// of the central hub; four spokes run out to the ring, and the four rooms are open-topped sections of the ring at the
// spokes' ends, with neutral sections (storage, the docking bay) between them. Each room's terminal stands where its
// spoke meets the ring, and its lit line runs down the spoke to the Lead's table; the Report robot throws the finished
// report from its room's edge into the docking bay next door. Seen from the camera's side (the front, +x +z),
// Investigation is rear left, Correlation rear right, Judge front left and Report front right. The ring's outer wall is
// tall with windows on the far side and drops to a rail on the near side, so the camera sees into every room.
// The nodes use the names the Blender room must carry (see `layoutOf` in deck3d.ts).
import type { Specialist as AgentId, Spot, Unit, XZ } from "./deck3d.js"

/** Radius of the Lead's holo table, where the lines end. */
export const TABLE = 1.0
/** The station's rings, in metres from the centre: the hub's top, the ring's floor (rooms inside it), the outer wall. */
export const STATION = { hub: 3.2, spokeWidth: 1.6, ringInner: 7.0, roomInner: 7.3, roomOuter: 10.95, roomHalf: 30, hull: 11.5, hullThick: 0.25,
  rearHeight: 2.6, railHeight: 0.6, underside: 1.4 }
const DEG = Math.PI / 180, FACE = 45 * DEG  // facing the front, where the camera is
/** Kiosks stand just inside the ring at the spoke's end; a robot hands over from the kiosk's far side, facing the camera. */
const KIOSK = 7.9, STAND = 0.55, LINE_END = TABLE + 0.05

/** Box furniture for the grey box and the floor plan (centre x, z; size w along x, d along z, h tall; turned by yaw). */
export type Box = { kind: "desk" | "kiosk" | "divider" | "outbox"; x: number; z: number; w: number; d: number; h: number; yaw?: number; role?: Unit }

type Room = { role: AgentId; axis: number; desk: Spot; deskBox: [number, number, number, number]; kiosk: XZ; home: XZ; wander: XZ[] }
// Each desk sits on the room's camera side, so a robot at work faces the camera three-quarter on. Judge and Correlation
// mirror Report and Investigation across the camera's line of sight (x and z swapped).
const report: Room = { role: "report", axis: 0, desk: { x: 9.4, z: 2.4, yaw: 90 * DEG }, deskBox: [10.2, 2.4, 0.7, 1.8], kiosk: { x: KIOSK, z: 0 },
  home: { x: 9.2, z: -1.6 }, wander: [{ x: 8.3, z: 1.6 }, { x: 10.2, z: -0.4 }, { x: 8.6, z: -3.6 }, { x: 10.0, z: -3.4 }] }
const investigation: Room = { role: "investigation", axis: 180, desk: { x: -9.0, z: 2.4, yaw: 0 }, deskBox: [-9.0, 3.2, 1.8, 0.7], kiosk: { x: -KIOSK, z: 0 },
  home: { x: -9.4, z: -1.4 }, wander: [{ x: -10.2, z: 0.6 }, { x: -8.4, z: -2.8 }, { x: -10.0, z: -2.6 }, { x: -8.3, z: 1.4 }] }
const swap = ({ x, z }: XZ): XZ => ({ x: z, z: x })
const mirror = (r: Room, role: AgentId): Room => ({ role, axis: 90 - r.axis, desk: { ...swap(r.desk), yaw: Math.PI / 2 - r.desk.yaw },
  deskBox: [r.deskBox[1], r.deskBox[0], r.deskBox[3], r.deskBox[2]], kiosk: swap(r.kiosk), home: swap(r.home), wander: r.wander.map(swap) })
export const ROOMS: Room[] = [investigation, mirror(investigation, "correlation"), mirror(report, "judge"), report]

export const polar = (r: number, deg: number): XZ => ({ x: r * Math.cos(deg * DEG), z: r * Math.sin(deg * DEG) })
/** The docking bay in the ring's front section, where the report leaves for the analyst, and the spot at the Report
 *  room's edge the robot throws it from (facing the bay). */
const OUTBOX = polar(10.2, 45), THROW_FROM = polar(9.3, 22)
/** A room's floor: its section of the ring, inside the walls at its ends. */
const sector = (axis: number): XZ[] => {
  const half = STATION.roomHalf - 2
  const span = (n: number, r: number, from: number, to: number) => Array.from({ length: n + 1 }, (_, i) => polar(r, from + (to - from) * i / n))
  return [...span(8, STATION.roomOuter, axis - half, axis + half), ...span(6, STATION.roomInner, axis + half, axis - half)]
}
const node = (name: string, p: XZ, yaw = 0) => ({ name, x: +p.x.toFixed(3), z: +p.z.toFixed(3), yaw })
const series = (prefix: string, points: XZ[]) => points.map((p, i) => node(`${prefix}.${i + 1}`, p))

/** The grey box's named nodes: zones, anchors and lines, exactly as `layoutOf` reads them from a room. */
export const HUB_NODES = [
  ...series("zone.lead", Array.from({ length: 16 }, (_, i) => polar(STATION.hub, i * 22.5))),
  node("anchor.lead.desk", { x: -1.55, z: -1.55 }, FACE), node("anchor.lead.home", { x: -1.55, z: -1.55 }, FACE),
  // The Lead keeps to the back of its table, so it never hides it.
  ...series("anchor.lead.wander", [165, 200, 250, 285].map(a => polar(2.3, a))),
  ...ROOMS.flatMap(r => [
    ...series(`zone.${r.role}`, sector(r.axis)),
    node(`anchor.${r.role}.desk`, r.desk, r.desk.yaw), node(`anchor.${r.role}.home`, r.home, FACE),
    ...series(`anchor.${r.role}.wander`, r.wander),
    node(`anchor.${r.role}.terminal`, { x: r.kiosk.x - STAND * Math.SQRT1_2, z: r.kiosk.z - STAND * Math.SQRT1_2 }, FACE),
    // Down the middle of the spoke, from the kiosk to the rim of the Lead's table.
    ...series(`line.${r.role}`, [r.kiosk, { x: Math.sign(r.kiosk.x) * LINE_END, z: Math.sign(r.kiosk.z) * LINE_END }]),
  ]),
  node("anchor.report.throw", THROW_FROM, Math.atan2(OUTBOX.x - THROW_FROM.x, OUTBOX.z - THROW_FROM.z)),
  node("anchor.analyst", OUTBOX, FACE),
]

// A wall across the ring at an angle, from radius `from` to `to`.
const divider = (deg: number, from: number, to: number): Box => {
  const mid = polar((from + to) / 2, deg)
  return { kind: "divider", x: mid.x, z: mid.z, w: to - from, d: 0.12, h: STATION.railHeight, yaw: -deg * DEG }
}
/** The grey box's furniture: low walls at each room's ends, desks, kiosks and the docking-bay pad. The hub, spokes, ring,
 *  walls, outside and space are drawn from STATION. */
export const HUB_BOXES: Box[] = [
  ...ROOMS.flatMap(r => [-1, 1].map(side => divider(r.axis + side * STATION.roomHalf, STATION.ringInner, STATION.hull - 0.1))),
  ...ROOMS.flatMap(r => [
    { kind: "desk" as const, role: r.role, x: r.deskBox[0], z: r.deskBox[1], w: r.deskBox[2], d: r.deskBox[3], h: 0.75 },
    { kind: "kiosk" as const, role: r.role, x: r.kiosk.x, z: r.kiosk.z, w: 0.4, d: 0.4, h: 1.05 },
  ]),
  { kind: "outbox", role: "report", x: OUTBOX.x, z: OUTBOX.z, w: 1.2, d: 1.2, h: 0.08 },
]

/** How tall the ring's outer wall stands at an angle round the station (degrees, 0 = +x, 90 = +z): full height with
 *  windows on the far side (towards 225°), a low rail on the near side, and a ramp between. */
export function hullHeight(deg: number) {
  const off = Math.abs(((deg - 225) % 360 + 540) % 360 - 180)
  const t = Math.min(1, Math.max(0, (off - 75) / 30))
  return STATION.rearHeight * (1 - t) + STATION.railHeight * t
}

/** The opening view: from the front, 48° down, framing the whole wheel. */
export const HUB_CAMERA = { target: { x: 0.4, y: 0.4, z: 0.4 }, azimuth: FACE, elevation: 48 * DEG, fov: 24, distance: 42 }

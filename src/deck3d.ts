// What the 3D agent deck animates, live: case files handed from the lead to a specialist when its call starts, results
// carried back when it ends, and the finished result taken to the analyst. Only what changed since the last snapshot of
// the run is animated.

/** The five roles the robots are modelled for: a lead and four specialists. Rename them with the deck's `names`. */
export type Unit = "lead" | "investigation" | "correlation" | "judge" | "report"
export type Specialist = Exclude<Unit, "lead">
export type Place = Unit | "analyst"
export const UNITS: Unit[] = ["lead", "investigation", "correlation", "judge", "report"]
export const SPECIALISTS: Specialist[] = ["investigation", "correlation", "judge", "report"]

/** One call the lead makes to a specialist. */
export type DeckCall = {
  id: string
  role: Specialist
  /** "queued" (not sent yet), "running" while it works, anything else ("complete", "failed", ...) once it has ended. */
  status: string
  /** What the lead asked for: its first line labels the case sent down the line. */
  brief?: string
  /** What came back, in a few words ("3 findings"). */
  result?: string
  /** The tool it is using now, shown on its name plate. */
  tool?: string | null
  /** When it started and ended (ISO time or epoch milliseconds): orders the hand-overs a snapshot adds. */
  startedAt?: string | number
  finishedAt?: string | number
}

/** One snapshot of a run of your agent system. Pass a new object whenever it changes: the deck animates what changed. */
export type DeckRun = {
  id: string
  /** "queued", "running", "paused", "complete", "failed", "cancelled", or your own (shown as written). */
  status: string
  calls: DeckCall[]
  /** The lead's current tool, shown on its name plate. */
  leadTool?: string | null
  /** The finished result has gone to the analyst: the Report robot throws it into the docking bay. */
  delivered?: boolean
}

export type DeckEvent = { key: string; at: number; kind: "dispatch" | "return" | "deliver"; agent: Unit; from: Place; to: Place; label: string }

const LABELS: Record<string, string> = { queued: "Queued", running: "Working", paused: "Paused", complete: "Complete", failed: "Failed",
  cancelled: "Cancelled", budget_exhausted: "Out of budget" }
const runLabel = (status: string) => LABELS[status] ?? status.replaceAll("_", " ")

/** What a robot's name plate says, and whether it works now. A stale running call cannot make a stopped, queued or
 *  paused run look active. */
export function unitState(run: DeckRun | undefined, unit: Unit): { label: string; working: boolean } {
  if (!run) return { label: "Standby", working: false }
  if (unit === "lead") {
    if (run.status === "running") return { label: run.calls.some(c => c.status === "running") ? "Coordinating" : "Planning", working: true }
    return { label: runLabel(run.status), working: false }
  }
  const mine = run.calls.filter(c => c.role === unit)
  const latest = mine.filter(c => c.status === "running").at(-1) ?? mine.at(-1)
  if (!latest) return { label: "Standby", working: false }
  if (latest.status === "running") return run.status === "running" ? { label: "Working", working: true }
    : { label: run.status === "complete" ? "Inactive" : runLabel(run.status), working: false }
  return { label: runLabel(latest.status), working: false }
}

const time = (v?: string | number) => typeof v === "number" ? v : v ? Date.parse(v) : NaN
// Untimed hand-overs keep the order of the calls.
const order = (v?: string | number) => { const t = time(v); return Number.isFinite(t) ? t : -Infinity }

/** Every hand-over the run's record shows, in time order. */
export function eventsOf(run: DeckRun | undefined): DeckEvent[] {
  if (!run) return []
  const out: DeckEvent[] = []
  for (const c of run.calls) {
    if (c.status === "queued") continue
    out.push({ key: `${c.id}:dispatch`, at: order(c.startedAt), kind: "dispatch", agent: c.role, from: "lead", to: c.role, label: (c.brief ?? "").split("\n")[0].slice(0, 140) })
    if (c.status !== "running") out.push({ key: `${c.id}:return`, at: order(c.finishedAt ?? c.startedAt), kind: "return", agent: c.role, from: c.role, to: "lead", label: c.result ?? "" })
  }
  if (run.delivered) out.push({ key: "deliver", at: Infinity, kind: "deliver", agent: "report", from: "report", to: "analyst", label: "" })
  return out.sort((a, b) => a.at === b.at ? 0 : a.at - b.at)
}

/** How fast a case travels along a line (metres per second); a line takes at least PACKET_MIN seconds. A thrown result
 *  is in the air for THROW seconds. */
export const PACKET_SPEED = 3.0, PACKET_MIN = 1.0, THROW = 1.2

/** Live: the hand-overs between two snapshots of the same run (a call that started, or ended, since `before`). The first
 *  snapshot, and a new run, animate nothing. */
export function newEvents(before: DeckRun | undefined, after: DeckRun | undefined): DeckEvent[] {
  if (!after || !before || before.id !== after.id) return []
  const seen = new Set(eventsOf(before).map(e => e.key))
  return eventsOf(after).filter(e => !seen.has(e.key))
}

/** A point on the floor (glTF x, z). */
export type XZ = { x: number; z: number }
/** A spot on the floor and the way a robot standing there faces (yaw round +Y; 0 faces +Z). */
export type Spot = XZ & { yaw: number }
/** A role's room: its floor (`zone`), where it works, rests, wanders when idle and stands at its terminal to hand cases
 *  over (the lead has no terminal: the lines end at its table). The Report room also has the spot it throws the
 *  finished result from, into the docking bay. */
export type Station = { zone: XZ[]; desk: Spot; home: Spot; wander: Spot[]; terminal?: Spot; throw?: Spot }
/** The lit lines cases travel along, one per specialist, from its terminal to the lead's table (points run from the
 *  terminal end). */
export type LineId = Specialist
export type Layout = { stations: Record<Unit, Station>; lines: Record<LineId, XZ[]>; analyst: Spot }

/** Reads the layout from named nodes, as the room's glTF carries them:
 *  - `zone.<role>.<n>`: the corners of a role's room, in order;
 *  - `anchor.<role>.desk`, `.home`, `.wander.<n>`, `.terminal` (not the lead), `anchor.report.throw` and
 *    `anchor.analyst` (the docking bay the result is thrown into);
 *  - `line.<role>.<n>`: the points of each specialist's line, from the terminal end. */
export function layoutOf(nodes: (Spot & { name: string })[]): Layout {
  const at = new Map(nodes.map(a => [a.name, { x: a.x, z: a.z, yaw: a.yaw }]))
  const need = (name: string) => {
    const spot = at.get(name)
    if (!spot) throw new Error(`The deck's room has no ${name}`)
    return spot
  }
  // Numbered nodes (`<prefix>.<n>`) in numeric order.
  const series = (prefix: string) => nodes.flatMap(a => { const n = a.name.startsWith(`${prefix}.`) ? a.name.slice(prefix.length + 1) : ""
    return /^\d+$/.test(n) ? [{ n: Number(n), spot: at.get(a.name)! }] : [] }).sort((a, b) => a.n - b.n).map(s => s.spot)
  const flat = ({ x, z }: XZ): XZ => ({ x, z })
  const atLeast = (points: XZ[], n: number, name: string) => { if (points.length < n) throw new Error(`The deck's room needs ${n}+ ${name} points`); return points.map(flat) }
  const stations = Object.fromEntries(UNITS.map(u => [u, {
    zone: atLeast(series(`zone.${u}`), 3, `zone.${u}`), desk: need(`anchor.${u}.desk`), home: need(`anchor.${u}.home`), wander: series(`anchor.${u}.wander`),
    ...(u === "lead" ? {} : { terminal: need(`anchor.${u}.terminal`) }), ...(u === "report" ? { throw: need("anchor.report.throw") } : {}),
  }])) as Record<Unit, Station>
  const lines = Object.fromEntries(SPECIALISTS.map(l => [l, atLeast(series(`line.${l}`), 2, `line.${l}`)])) as Record<LineId, XZ[]>
  return { stations, lines, analyst: need("anchor.analyst") }
}

/** Length of a line, in metres. */
export const lengthOf = (points: XZ[]) => points.slice(1).reduce((t, p, i) => t + Math.hypot(p.x - points[i].x, p.z - points[i].z), 0)

/** The point a fraction `t` (0–1) of the way along a line. */
export function pointAlong(points: XZ[], t: number): XZ {
  let left = Math.min(1, Math.max(0, t)) * lengthOf(points)
  for (let i = 1; i < points.length; i++) {
    const a = points[i - 1], b = points[i], step = Math.hypot(b.x - a.x, b.z - a.z)
    if (left <= step || i === points.length - 1) { const f = step ? Math.min(1, left / step) : 0; return { x: a.x + (b.x - a.x) * f, z: a.z + (b.z - a.z) * f } }
    left -= step
  }
  return { ...points[0] }
}

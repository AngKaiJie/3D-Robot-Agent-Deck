// How Mecha-Triage feeds the deck: its agent runs are snapshots with a Case Lead stage and the stages of the calls the
// Lead made. Map your own system's state the same way: one DeckCall per call to a specialist.
import type { DeckRun, Specialist } from "3d-robot-agent-deck"

type Stage = { id?: string; agent: string; parent?: string | null; status: string; brief?: string; started_at?: string; finished_at?: string
  current_tool?: string | null; saved?: { kind: string; items?: number }[] }
type Run = { id: string; status: string; current_tool?: string | null; stages: Stage[] }

const ROLES = new Set<string>(["investigation", "correlation", "judge", "report"])
const total = (s: Stage, kind: string) => (s.saved ?? []).filter(x => x.kind === kind).reduce((t, x) => t + (x.items ?? 0), 0)
const plural = (n: number, one: string) => `${n} ${n === 1 ? one : `${one}s`}`

/** What one call left behind, in a few words. */
function resultOf(s: Stage): string {
  const parts = s.agent === "investigation" ? [total(s, "findings") && plural(total(s, "findings"), "finding"), total(s, "iocs") && plural(total(s, "iocs"), "IOC")]
    : s.agent === "correlation" ? [total(s, "timeline") && plural(total(s, "timeline"), "timeline event")]
    : s.agent === "judge" ? [total(s, "verdicts") && plural(total(s, "verdicts"), "verdict")]
    : [(s.saved ?? []).some(x => x.kind === "report") && "summary written"]
  const said = parts.filter(Boolean).join(" · ") || (s.status === "running" ? "working…" : "nothing saved")
  return s.status === "budget_exhausted" ? `${said} · ran out of budget` : said
}

export function deckRun(run: Run): DeckRun {
  // The Case Lead's calls; runs from before the Case Lead ran their stages one at a time.
  const stages = (run.stages.some(s => s.id === "lead") ? run.stages.filter(s => s.parent === "lead") : run.stages).filter(s => ROLES.has(s.agent))
  return {
    id: run.id, status: run.status, leadTool: run.current_tool,
    delivered: run.status === "complete" && stages.some(s => s.agent === "report" && s.status === "complete"),
    calls: stages.filter(s => s.started_at).map((s, i) => ({ id: s.id ?? `call-${i}`, role: s.agent as Specialist, status: s.status, brief: s.brief,
      result: resultOf(s), tool: s.current_tool, startedAt: s.started_at, finishedAt: s.finished_at })),
  }
}

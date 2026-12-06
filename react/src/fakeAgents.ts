// A made-up agent system for the gallery's Agent Deck: a lead that sends work to its four specialists, one live run after another.
// It stands in for your own system; the deck only ever sees the snapshots it emits.
import type { DeckCall, DeckRun, Specialist } from "3d-robot-agent-deck"

type Step = { role: Specialist; start: number; end: number; brief: string; result: string; tools: string[] }
// Seconds from the run's start. The two Investigation calls run in parallel.
const STEPS: Step[] = [
  { role: "investigation", start: 3, end: 12, brief: "Check the failed logons against the admin accounts", result: "3 findings", tools: ["search", "inspect_record", "save_findings"] },
  { role: "investigation", start: 3.5, end: 14, brief: "Trace the new service install on the domain controller", result: "2 findings · 4 IOCs", tools: ["search", "inspect_record", "save_iocs"] },
  { role: "correlation", start: 15, end: 24, brief: "Put the findings on one timeline", result: "18 timeline events", tools: ["read_findings", "build_timeline"] },
  { role: "judge", start: 25, end: 33, brief: "Check every claim against its cited records", result: "5 verdicts", tools: ["read_findings", "record_verdicts"] },
  { role: "report", start: 34, end: 42, brief: "Write the incident summary", result: "summary written", tools: ["read_verdicts", "write_report"] },
]
const DONE = 44, NEXT = 54  // the run completes, then the next one starts

/** The run `seconds` after it started: what your own system would report at that moment. */
export function fakeRun(id: string, seconds: number, startedAt: number): DeckRun {
  const at = (s: number) => startedAt + s * 1000
  const calls: DeckCall[] = STEPS.filter(s => seconds >= s.start).map((s, i) => {
    const running = seconds < s.end
    return { id: `${id}-${i}`, role: s.role, status: running ? "running" : "complete", brief: s.brief, startedAt: at(s.start),
      ...(running ? { tool: s.tools[Math.floor((seconds - s.start) / 3) % s.tools.length] } : { result: s.result, finishedAt: at(s.end) }) }
  })
  const complete = seconds >= DONE
  return { id, status: complete ? "complete" : "running", calls, delivered: complete,
    leadTool: complete ? null : calls.some(c => c.status === "running") ? "wait_for_agents" : seconds < 3 ? "read_alerts" : "plan_next" }
}

/** Starts the made-up system: `onSnapshot` gets a new snapshot every half second, and a new run follows each finished one. */
export function startFakeAgents(onSnapshot: (run: DeckRun) => void) {
  let n = 0, startedAt = Date.now()
  const tick = () => {
    let seconds = (Date.now() - startedAt) / 1000
    if (seconds >= NEXT) { n += 1; startedAt = Date.now(); seconds = 0 }
    onSnapshot(fakeRun(`run-${n}`, seconds, startedAt))
  }
  tick()
  const timer = setInterval(tick, 500)
  return () => clearInterval(timer)
}

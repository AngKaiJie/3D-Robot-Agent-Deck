# 3D Agent Deck

Part of the [3D designs collection](../README.md).

A live 3D view of a multi-agent run, as a React component. Five robots work on a space station: a lead in the middle and
four specialists in their rooms. When your lead agent starts a call, a case runs down a lit spoke to that specialist's
terminal and the robot carries it to its desk. When the call ends, the result runs back up to the lead. When the run is
done, the finished result is thrown into the docking bay.

![The agent deck during a run](docs/deck.gif)

| Calls running live | Click a robot to follow it | Run delivered |
|---|---|---|
| ![Two Investigation calls running, the lead coordinating](docs/screenshot-live.jpg) | ![The camera following the Judge at its desk](docs/screenshot-follow.jpg) | ![Every robot complete, the result delivered](docs/screenshot-delivered.jpg) |

- **Live only.** The deck animates what changed between two snapshots of your run. It never replays history: opening
  a run halfway through shows where it is now.
- **Each robot's name plate** shows its status and the tool it is using, updated with every snapshot.
- **Drag to turn, scroll to zoom, click a robot** (or its chip in the header) to follow it.
- **No WebGL?** A short message shows instead. With "reduce motion" on, the robots stay at their posts.
- **Everything is made for this project:** the robots, station, ships and Earth were modelled in Blender by script.
  There are no third-party models or textures. See [assets/agent-deck-3d/README.md](assets/agent-deck-3d/README.md).

## Use it in your app

### 1. Build the package

The React package is in [react/Robot Agent Deck/](../react/Robot%20Agent%20Deck/), one of the workspaces of the repo's
[React app](../react/). Clone this repo, then build it into a package file:

```sh
git clone https://github.com/AngKaiJie/3D-Robot-Agent-Deck.git
cd 3D-Robot-Agent-Deck/react
npm install
npm pack -w "Robot Agent Deck"
```

`npm pack` writes `3d-robot-agent-deck-0.1.0.tgz` in `react/`.

### 2. Install it in your app

It needs React 19, three.js, React Three Fiber 9 and drei 10. In your app:

```sh
npm install "<path to the clone>/react/3d-robot-agent-deck-0.1.0.tgz"
npm install react react-dom three @react-three/fiber @react-three/drei
```

Commit the `.tgz` into your app (for example under `vendor/`) if others build it too.

### 3. Copy the models into your public folder

The deck loads eight `.glb` files (7.4 MB in total) at run time from [assets/agent-deck-3d/](assets/agent-deck-3d/).
Copy that folder where your app serves static files, e.g. `public/` in Vite, Next.js or Create React App:

```sh
cp -r "<path to the clone>/3D Agent Deck/assets/agent-deck-3d" public/
```

On Windows (PowerShell):

```powershell
Copy-Item -Recurse "<path to the clone>/3D Agent Deck/assets/agent-deck-3d" public/
```

The deck looks for them at `/agent-deck-3d/` by default. Somewhere else (a CDN, a sub-path)? Pass `assetBase`.

### 4. Render it

```tsx
import { AgentDeck3D, type DeckRun } from "3d-robot-agent-deck"
import "3d-robot-agent-deck/style.css"

export function RunView({ run }: { run: DeckRun | undefined }) {
  return <AgentDeck3D run={run} />
}
```

It fills the width of its container, at a 3:2 aspect ratio plus a header and a status line.

### 5. Feed it your run

The deck takes one object: a **snapshot** of your run. Every time something changes, pass a **new** object; the deck
compares it with the last one and animates the difference.

```ts
type DeckRun = {
  id: string            // a new id starts a new scene (nothing from the old run animates)
  status: string        // "queued" | "running" | "paused" | "complete" | "failed" | "cancelled" (or your own)
  calls: DeckCall[]     // every call the lead has made in this run, in order
  leadTool?: string | null  // the lead's current tool, shown on its name plate
  delivered?: boolean   // true once the finished result has gone out: the Report robot throws it into the bay
}

type DeckCall = {
  id: string            // stable for the life of the call
  role: "investigation" | "correlation" | "judge" | "report"
  status: string        // "queued" (not sent yet), "running", then "complete", "failed", ...
  brief?: string        // what the lead asked for; its first line labels the case on its way
  result?: string       // what came back, in a few words ("3 findings")
  tool?: string | null  // the tool the call is using now
  startedAt?: string | number   // ISO time or epoch ms: orders hand-overs that arrive in one snapshot
  finishedAt?: string | number
}
```

What each change does:

| Your run does | The snapshot changes | The deck shows |
|---|---|---|
| The lead plans | `status: "running"`, no running calls | The lead works at its table ("Planning") |
| The lead starts a specialist | a call is added with `status: "running"` | A case runs down that spoke; the robot collects it and works at its desk |
| Two calls start at once | two calls added | Both cases travel at once (calls to the same role share one robot) |
| A call ends | the call's `status` is no longer `"running"` | The robot drops its result at its terminal and it runs back to the lead |
| The run finishes | `status: "complete"`, `delivered: true` | The Report robot throws the result into the docking bay and cheers |
| The run pauses or fails | `status: "paused"` / `"failed"` | Robots stop working; plates say why |

A minimal example of keeping the snapshot in React state as your agent system reports progress (over a WebSocket,
server-sent events, polling, or in-process callbacks):

```tsx
import { useState } from "react"
import { AgentDeck3D, type DeckRun, type DeckCall } from "3d-robot-agent-deck"

export function useDeckRun(id: string) {
  const [run, setRun] = useState<DeckRun>({ id, status: "running", calls: [] })
  const update = (call: string, change: Partial<DeckCall>) =>
    setRun(r => ({ ...r, calls: r.calls.map(c => (c.id === call ? { ...c, ...change } : c)) }))
  return {
    run,
    started: (call: string, role: DeckCall["role"], brief: string) =>
      setRun(r => ({ ...r, calls: [...r.calls, { id: call, role, status: "running", brief, startedAt: Date.now() }] })),
    tool: (call: string, tool: string) => update(call, { tool }),
    finished: (call: string, result: string) => update(call, { status: "complete", result, finishedAt: Date.now() }),
    done: () => setRun(r => ({ ...r, status: "complete", delivered: true })),
  }
}

// const deck = useDeckRun("run-42")
// socket.on("agent_started",  e => deck.started(e.callId, e.role, e.task))
// socket.on("agent_finished", e => deck.finished(e.callId, e.summary))
// socket.on("run_finished",   () => deck.done())
// <AgentDeck3D run={deck.run} />
```

If your backend already keeps the whole run's state, map it to a `DeckRun` instead and pass that every time it changes.
[examples/mecha-triage/adapter.ts](../react/Robot%20Agent%20Deck/examples/mecha-triage/adapter.ts) does this for Mecha-Triage, the DFIR triage app
the deck was first built for.

### 6. Map your agents onto the five roles

The robots, their rooms and the station are modelled for **one lead and four specialists**, so `role` is one of four
fixed names. Give them your own names with `names` (the robots keep their look and colours):

```tsx
<AgentDeck3D
  run={run}
  title="Research crew"
  names={{ lead: "Planner", investigation: "Researcher", correlation: "Analyst", judge: "Reviewer", report: "Writer", analyst: "You" }}
/>
```

Have fewer than four specialists? Use the roles you need; the others stay on standby. More than four kinds? Put
several of your agents on one role: each call still shows, as its own case on that role's spoke.

## Props

| Prop | Type | Default | What it does |
|---|---|---|---|
| `run` | `DeckRun \| undefined` | | The latest snapshot. `undefined` shows the robots on standby. |
| `assetBase` | `string` | `"/agent-deck-3d"` | URL of the folder holding the models. |
| `names` | `Partial<Record<Unit \| "analyst", string>>` | Case Lead, Investigation, Correlation, Judge, Report, Analyst | Names on the plates, chips and status line. |
| `title` | `string` | `"Agent deck"` | The header's title. |
| `className` | `string` | | Added to the outer element. |

The package also exports `eventsOf`, `newEvents` and `unitState`, the functions the deck uses to turn snapshots into
hand-overs and name plates, if you want the same logic elsewhere (a log, a 2D view).

## Styling

[`style.css`](../react/Robot%20Agent%20Deck/style.css) styles the frame around the 3D view: the header, name plates and status line. Change its colours, radius
and fonts by overriding its variables:

```css
.agent-deck {
  --agent-deck-surface: #ffffff;
  --agent-deck-line: rgba(0, 0, 0, 0.1);
  --agent-deck-ink: #111111;
  --agent-deck-ink2: #555555;
  --agent-deck-ink3: #777777;
  --agent-deck-radius: 8px;
  --agent-deck-font: Inter, sans-serif;
}
```

The 3D scene itself (space, station, robots) stays dark.

## Frameworks

- **Vite, Create React App and other client-rendered apps:** use it as above.
- **Next.js (App Router):** the deck needs the browser (WebGL), so load it on the client only:

  ```tsx
  "use client"
  import dynamic from "next/dynamic"
  const AgentDeck3D = dynamic(() => import("3d-robot-agent-deck").then(m => m.AgentDeck3D), { ssr: false })
  ```

- Import `3d-robot-agent-deck/style.css` once, anywhere in your app.

## See it running

The deck runs in the repo's React app, with a made-up agent system sending it one case after another:

```sh
cd react
npm install
npm run dev        # open http://127.0.0.1:5174/#agent-deck
npm test           # the layout, hand-over and model checks
npm run typecheck
```

The made-up agents ([react/src/fakeAgents.ts](../react/src/fakeAgents.ts)) are a lead that sends work to its
specialists, one run after another, as a stand-in for your own system. To build only the package (into
`react/Robot Agent Deck/dist/`), run `npm run build -w "Robot Agent Deck"`.

## Where everything is

| Path | What it is |
|---|---|
| `3D Agent Deck/assets/agent-deck-3d/` | The models, and how they were built |
| `3D Agent Deck/docs/` | The GIF and screenshots used here |
| `react/Robot Agent Deck/src/AgentDeck3D.tsx` | The component: scene, robots, packets, camera, name plates |
| `react/Robot Agent Deck/src/deck3d.ts` | Snapshot types, hand-overs between snapshots, name-plate states, the layout reader |
| `react/Robot Agent Deck/src/deckHub.ts` | The station's layout: every room, desk, terminal and line, by name |
| `react/Robot Agent Deck/style.css` | The frame's styles |
| `react/Robot Agent Deck/examples/mecha-triage/` | How Mecha-Triage maps its runs to the deck |
| `react/Robot Agent Deck/tests/` | Node tests: hand-overs, layout rules, and the models held to what the code expects |
| `react/src/fakeAgents.ts` | The made-up agents the React app runs the deck with |

The five robots are also in [3D Character Models/Robot](../3D%20Character%20Models/Robot/), on their own, with a picture
of each and how to use them in other apps and engines.

## License

MIT. See [LICENSE](../LICENSE).

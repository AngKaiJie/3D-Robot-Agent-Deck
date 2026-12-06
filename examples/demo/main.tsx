import { StrictMode, useEffect, useState } from "react"
import { createRoot } from "react-dom/client"
import { AgentDeck3D, type DeckRun } from "3d-robot-agent-deck"
import "3d-robot-agent-deck/style.css"
import { startFakeAgents } from "./fakeAgents"

function App() {
  const [run, setRun] = useState<DeckRun>()
  useEffect(() => startFakeAgents(setRun), [])
  return <main>
    <AgentDeck3D run={run} />
  </main>
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>)

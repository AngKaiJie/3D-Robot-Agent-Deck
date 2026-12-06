// Designs that are more than a model to look at: each is a React component, shown here running on made-up data.
import { useEffect, useState, type ComponentType } from "react"
import { AgentDeck3D, type DeckRun } from "3d-robot-agent-deck"
import "3d-robot-agent-deck/style.css"
import { startFakeAgents } from "./fakeAgents"
import { fileUrl } from "./models"

export type Showcase = { id: string; name: string; folder: string; about: string; View: ComponentType }

function AgentDeckDemo() {
  const [run, setRun] = useState<DeckRun>()
  useEffect(() => startFakeAgents(setRun), [])
  return <AgentDeck3D run={run} assetBase={fileUrl("3D Agent Deck/assets/agent-deck-3d")} />
}

/** To add a design, give it a component and a line here. */
export const SHOWCASES: Showcase[] = [
  { id: "agent-deck", name: "3D Agent Deck", folder: "3D Agent Deck", View: AgentDeckDemo,
    about: "A live 3D view of a multi-agent run: five robots on a space station hand cases to each other as your agents' calls start and end. Here a made-up agent system runs one case after another." },
]

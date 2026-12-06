// The gallery: `npm run dev` serves it, with every model in the repo at /models/... and the packages from their source.
import { fileURLToPath } from "node:url"
import react from "@vitejs/plugin-react"
import { defineConfig } from "vite"
import { models } from "./modelsPlugin"

const here = (path: string) => fileURLToPath(new URL(path, import.meta.url))

export default defineConfig({
  plugins: [react(), models(here(".."))],
  resolve: {
    alias: {
      "3d-robot-agent-deck/style.css": here("./Robot Agent Deck/style.css"),
      "3d-robot-agent-deck": here("./Robot Agent Deck/src/index.ts"),
    },
  },
  server: { host: "127.0.0.1", port: 5174 },
})

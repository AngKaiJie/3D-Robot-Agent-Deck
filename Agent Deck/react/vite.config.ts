// The example app: `npm run dev` serves examples/demo with the models from ../assets/, and the package from src/.
import { fileURLToPath } from "node:url"
import react from "@vitejs/plugin-react"
import { defineConfig } from "vite"

const here = (path: string) => fileURLToPath(new URL(path, import.meta.url))

export default defineConfig({
  root: here("./examples/demo"),
  publicDir: here("../assets"),
  plugins: [react()],
  resolve: { alias: { "3d-robot-agent-deck/style.css": here("./style.css"), "3d-robot-agent-deck": here("./src/index.ts") } },
  server: { host: "127.0.0.1", port: 5174 },
})

// Finds every model in the repository and serves it at /models/<its path in the repo>, so the gallery needs no list of
// its own: a new .glb or .gltf anywhere outside react/ shows up as soon as it is saved. The app imports the list as
// "virtual:models". Files beside a model (a .gltf's .bin and textures, its screenshots/ pictures) are served too.
import { createReadStream, readFileSync, readdirSync } from "node:fs"
import { extname, join, relative, sep } from "node:path"
import type { Plugin } from "vite"

const MODEL = /\.(glb|gltf)$/i
const SERVED = /\.(glb|gltf|bin|png|jpe?g|webp|ktx2)$/i
const TYPES: Record<string, string> = { ".glb": "model/gltf-binary", ".gltf": "model/gltf+json", ".bin": "application/octet-stream",
  ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".ktx2": "image/ktx2" }
const ID = "virtual:models", RESOLVED = "\0" + ID

/** Every servable file under `repo`, as repo paths with forward slashes. Skips react/, node_modules and dot folders. */
function filesIn(repo: string, dir = repo, out: string[] = []): string[] {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const path = join(dir, entry.name)
    if (entry.name.startsWith(".") || entry.name === "node_modules" || (dir === repo && entry.name === "react")) continue
    if (entry.isDirectory()) filesIn(repo, path, out)
    else if (SERVED.test(entry.name)) out.push(relative(repo, path).split(sep).join("/"))
  }
  return out
}

/** Each model, with its picture if there is one: `screenshots/<name>.jpg` (or .png, .webp) in the model's folder. */
function modelsIn(files: string[]) {
  return files.filter(f => MODEL.test(f)).sort().map(path => {
    const slash = path.lastIndexOf("/"), name = path.slice(slash + 1).replace(MODEL, "")
    const picture = files.find(f => f.startsWith(`${path.slice(0, slash + 1)}screenshots/${name}.`) && /\.(png|jpe?g|webp)$/i.test(f))
    return { path, picture }
  })
}

export function models(repo: string): Plugin {
  return {
    name: "repo-models",
    resolveId: id => id === ID ? RESOLVED : undefined,
    load: id => id === RESOLVED ? `export const models = ${JSON.stringify(modelsIn(filesIn(repo)))}` : undefined,
    configureServer(server) {
      server.middlewares.use("/models/", (req, res, next) => {
        const path = decodeURIComponent((req.url ?? "").split("?")[0]).replace(/^\/+/, "")
        if (!filesIn(repo).includes(path)) return next()
        res.setHeader("Content-Type", TYPES[extname(path).toLowerCase()])
        createReadStream(join(repo, path)).pipe(res)
      })
      // Vite only watches react/; watch the rest of the repo and reload when a model or picture is added or removed.
      server.watcher.add(repo)
      const changed = (file: string) => {
        if (!SERVED.test(file) || relative(repo, file).split(sep)[0] === "react") return
        const mod = server.moduleGraph.getModuleById(RESOLVED)
        if (mod) server.moduleGraph.invalidateModule(mod)
        server.ws.send({ type: "full-reload" })
      }
      server.watcher.on("add", changed).on("unlink", changed)
    },
    generateBundle() {
      for (const path of filesIn(repo)) this.emitFile({ type: "asset", fileName: `models/${path}`, source: readFileSync(join(repo, path)) })
    },
  }
}

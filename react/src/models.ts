// The repo's models, as the "repo-models" Vite plugin (../modelsPlugin.ts) found them, grouped by folder.
import { models } from "virtual:models"

export type Model = { path: string; picture?: string; name: string; folder: string }
export type Folder = { folder: string; label: string; models: Model[] }

/** Where the app serves a file of the repo, by its path in the repo ("3D Character Models/Robot/judge.glb"). */
export const fileUrl = (path: string) => `${import.meta.env.BASE_URL}models/${path.split("/").map(encodeURIComponent).join("/")}`

export const MODELS: Model[] = models.map(m => {
  const slash = m.path.lastIndexOf("/")
  return { ...m, name: m.path.slice(slash + 1), folder: m.path.slice(0, Math.max(slash, 0)) }
})

export const FOLDERS: Folder[] = [...new Set(MODELS.map(m => m.folder))].map(folder =>
  ({ folder, label: folder.split("/").join(" / ") || "(repo root)", models: MODELS.filter(m => m.folder === folder) }))

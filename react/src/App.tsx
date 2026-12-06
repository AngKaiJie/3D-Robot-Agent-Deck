// The gallery: the interactive designs and every model in the repo down the side, the chosen one beside them. The page's
// address (#agent-deck, #3D Character Models/Robot/judge.glb) says which, so a view can be linked to.
import { useEffect, useState } from "react"
import { ModelView } from "./ModelView"
import { FOLDERS, MODELS, fileUrl } from "./models"
import { SHOWCASES } from "./showcases"

const chosen = () => decodeURI(location.hash.slice(1))

export function App() {
  const [key, setKey] = useState(chosen)
  useEffect(() => {
    const changed = () => setKey(chosen())
    addEventListener("hashchange", changed)
    return () => removeEventListener("hashchange", changed)
  }, [])
  const show = SHOWCASES.find(s => s.id === key)
  const model = show ? undefined : MODELS.find(m => m.path === key)
  const current = show ?? model ?? SHOWCASES[0] ?? MODELS[0]
  const at = (k: string) => ({ href: `#${encodeURI(k)}`, "aria-current": (current && ("id" in current ? current.id : current.path)) === k ? "page" as const : undefined })

  return <div className="gallery">
    <nav className="nav">
      <header className="nav__head">
        <h1>3D designs</h1>
        <p>{MODELS.length} models in this repo</p>
      </header>
      {SHOWCASES.length > 0 && <section>
        <h2>Interactive</h2>
        <ul>{SHOWCASES.map(s => <li key={s.id}><a className="item" {...at(s.id)}><span className="item__thumb item__thumb--live" />{s.name}</a></li>)}</ul>
      </section>}
      {FOLDERS.map(f => <section key={f.folder}>
        <h2 title={f.folder}>{f.label}</h2>
        <ul>{f.models.map(m => <li key={m.path}><a className="item" {...at(m.path)}>
          {m.picture ? <img className="item__thumb" src={fileUrl(m.picture)} alt="" loading="lazy" /> : <span className="item__thumb" />}
          {m.name}
        </a></li>)}</ul>
      </section>)}
    </nav>
    <main className="stage">
      {!current ? <p className="stage__empty">No models yet. Save a .glb or .gltf anywhere in the repo outside react/.</p>
        : "id" in current ? <div className="showcase">
          <div className="showcase__head">
            <h1>{current.name}</h1>
            <p>{current.about}</p>
            <p className="showcase__guide">How to use it in your app: <code>{current.folder}/README.md</code></p>
          </div>
          <current.View />
        </div>
        : <ModelView key={current.path} model={current} />}
    </main>
  </div>
}

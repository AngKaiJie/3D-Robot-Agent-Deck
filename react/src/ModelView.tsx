// Any glTF model: framed to fit, turned with the mouse, its animations one click each.
import { Component, Suspense, useEffect, useState, type ReactNode } from "react"
import { Canvas, useThree } from "@react-three/fiber"
import { Bounds, ContactShadows, OrbitControls, useAnimations, useGLTF } from "@react-three/drei"
import * as THREE from "three"
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js"
import { fileUrl, type Model } from "./models"

type Info = { triangles: number; clips: string[]; floor: number; center: [number, number]; size: number }

export function ModelView({ model }: { model: Model }) {
  const url = fileUrl(model.path)
  const [info, setInfo] = useState<Info>()
  const [clip, setClip] = useState<string>()
  const loaded = (i: Info) => { setInfo(i); setClip(i.clips.includes("Idle") ? "Idle" : i.clips[0]) }

  return <div className="viewer">
    <Failsafe fallback={<p className="viewer__note">This model could not be loaded.</p>}>
      <Canvas shadows dpr={[1, 2]} camera={{ fov: 35, position: [3, 2, 5], near: 0.01, far: 5000 }}>
        <color attach="background" args={["#0c0c0b"]} />
        <Room />
        <hemisphereLight args={["#cfc6ee", "#1d1a24", 0.6]} />
        <directionalLight position={[3, 6, 5]} intensity={2} color="#ffe2c4" />
        <directionalLight position={[-4, 3, -4]} intensity={1.2} color="#a98cff" />
        <Suspense fallback={null}>
          <Bounds fit clip observe margin={1.7}>
            <Shown url={url} clip={clip} onLoad={loaded} />
          </Bounds>
          {info && <ContactShadows position={[info.center[0], info.floor, info.center[1]]} scale={info.size * 2.5} far={info.size}
            blur={2.5} opacity={0.55} />}
        </Suspense>
        <OrbitControls makeDefault />
      </Canvas>
      {!info && <p className="viewer__note">Loading…</p>}
    </Failsafe>

    <div className="viewer__head">
      <div>
        <h1>{model.name}</h1>
        <p>{model.folder}</p>
      </div>
      <a className="button" href={url} download={model.name}>Download</a>
    </div>
    {info && <div className="viewer__foot">
      <p>{Math.round(info.triangles).toLocaleString()} triangles · {info.clips.length ? `${info.clips.length} animations` : "no animations"}</p>
      {info.clips.length > 0 && <div className="chips" aria-label="Animations">
        {info.clips.map(c => <button key={c} type="button" className="chip" aria-pressed={c === clip} onClick={() => setClip(c)}>{c}</button>)}
      </div>}
    </div>}
  </div>
}

function Shown({ url, clip, onLoad }: { url: string; clip?: string; onLoad: (info: Info) => void }) {
  const { scene, animations } = useGLTF(url)
  const { actions } = useAnimations(animations, scene)
  useEffect(() => {
    let triangles = 0
    scene.traverse(o => {
      const mesh = o as THREE.Mesh
      if (mesh.isMesh) triangles += (mesh.geometry.index?.count ?? mesh.geometry.attributes.position.count) / 3
    })
    const box = new THREE.Box3().setFromObject(scene), size = box.getSize(new THREE.Vector3()), center = box.getCenter(new THREE.Vector3())
    onLoad({ triangles, clips: animations.map(a => a.name), floor: box.min.y, center: [center.x, center.z], size: Math.max(size.x, size.y, size.z) })
  }, [scene, animations])
  useEffect(() => {
    const action = clip ? actions[clip] : undefined
    action?.reset().fadeIn(0.2).play()
    return () => { action?.fadeOut(0.2) }
  }, [actions, clip])
  return <primitive object={scene} />
}

/** Soft studio reflections, made on the GPU (no environment map to download). */
function Room() {
  const { gl, scene } = useThree()
  useEffect(() => {
    const room = new RoomEnvironment(), pmrem = new THREE.PMREMGenerator(gl)
    const env = pmrem.fromScene(room, 0.04).texture
    scene.environment = env
    scene.environmentIntensity = 0.5
    return () => { scene.environment = null; env.dispose(); pmrem.dispose(); room.dispose() }
  }, [gl, scene])
  return null
}

/** Shows `fallback` instead of a model that fails to load, so the rest of the gallery keeps working. */
class Failsafe extends Component<{ fallback: ReactNode; children: ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() { return { failed: true } }
  render() { return this.state.failed ? this.props.fallback : this.props.children }
}

import { Suspense, useEffect, useMemo, useRef, useState, type MutableRefObject } from "react"
import { Canvas, useFrame } from "@react-three/fiber"
import { OrbitControls, useGLTF } from "@react-three/drei"
import * as THREE from "three"
import { clone as cloneSkinned } from "three/examples/jsm/utils/SkeletonUtils.js"
import type { OrbitControls as OrbitControlsImpl } from "three-stdlib"
import { PACKET_MIN, PACKET_SPEED, THROW, UNITS, layoutOf, lengthOf, newEvents, pointAlong, unitState, type DeckEvent, type DeckRun, type LineId, type Place, type Spot, type Station, type Unit, type XZ } from "./deck3d.js"
import { HUB_CAMERA, HUB_NODES } from "./deckHub.js"

// The five robots and the wheel station they work on, modelled in Blender (see 3D Agent Deck/assets/agent-deck-3d/README.md): the lead
// on the hub, four spokes out to the ring's rooms, a lit line down each spoke, floating in space with a few ships and the
// Earth. The station is modelled to the hub layout's nodes (deckHub.ts), which place the robots.
type Assets = { robot: (u: Unit) => string; station: string; ships: string; earth: string }
const assetsAt = (base: string): Assets => {
  const at = base.replace(/\/+$/, "")
  return { robot: u => `${at}/robots/${u}.glb`, station: `${at}/station.glb`, ships: `${at}/ships.glb`, earth: `${at}/earth.glb` }
}
const ROLE: Record<Unit, { code: string; color: string }> = {
  lead: { code: "CL", color: "#c3a8ff" }, investigation: { code: "A1", color: "#b698ff" }, correlation: { code: "A2", color: "#62d9f4" },
  judge: { code: "A3", color: "#ffc65a" }, report: { code: "A4", color: "#a6d77b" },
}
const NAMES: Record<Place, string> = { lead: "Case Lead", investigation: "Investigation", correlation: "Correlation", judge: "Judge", report: "Report", analyst: "Analyst" }
type Clip = "Idle" | "Walk" | "Work" | "Give" | "Receive" | "Cheer"
// Robots are drawn a quarter larger than life, so they read on a station this size; their walk speeds up to match the
// Walk clip (feet planted at 1.2 m/s at life size). A robot has arrived within ARRIVE metres; name plates float at HEAD;
// a hand-over a robot has not reached after WAIT seconds goes ahead without it.
const ROBOT_SCALE = 1.25, SPEED = 1.2 * ROBOT_SCALE, ARRIVE = 0.06, HEAD = 1.85 * ROBOT_SCALE, WAIT = 20
const LAYOUT = layoutOf(HUB_NODES)
const LINE_IDS = Object.keys(LAYOUT.lines) as LineId[]
const DURATION = Object.fromEntries(Object.entries(LAYOUT.lines).map(([id, points]) => [id, Math.max(PACKET_MIN, lengthOf(points) / PACKET_SPEED)])) as Record<LineId, number>
const VIEW = (() => {
  const c = HUB_CAMERA, target = new THREE.Vector3(c.target.x, c.target.y, c.target.z)
  const offset = new THREE.Vector3(Math.cos(c.elevation) * Math.sin(c.azimuth), Math.sin(c.elevation), Math.cos(c.elevation) * Math.cos(c.azimuth))
  return { target, position: target.clone().addScaledVector(offset, c.distance) }
})()
// One object for the life of the page: the canvas makes a new camera (and the controls start over) whenever these change.
const CAMERA = { position: VIEW.position.toArray(), fov: HUB_CAMERA.fov, near: 0.3, far: 1200 }

/** A case on its way: down a line from the table to a terminal (dispatch), up a line from a terminal to the table once
 *  its robot has dropped it off, or thrown by the Report robot from its throw spot (`from`) into the docking bay (`line`
 *  is "throw"). `start` is null until the robot lets go. A dispatched case waits on its kiosk until its robot takes it. */
type Packet = { event: DeckEvent; line: LineId | "throw"; fromTerminal: boolean; start: number | null; arrived: boolean; picked: boolean; from?: XZ }
type Errand = { kind: "pickup" | "dropoff" | "throw"; packet: Packet; since: number }
const flight = (p: Packet) => p.line === "throw" ? THROW : DURATION[p.line]
/** What every robot and packet reads each frame (kept outside React state: it changes every frame). `focus` is the agent
 *  the camera follows (`focusSince` is when it was chosen, −1 until the next frame). */
type World = { now: number; working: Set<Unit>; still: boolean; at: Partial<Record<Unit, THREE.Vector3>>; emotes: Map<Unit, Clip>; packets: Packet[]
  errands: Record<Unit, Errand[]>; focus: Unit | null; focusSince: number }
type Tags = MutableRefObject<Partial<Record<Place, HTMLDivElement | null>>>
type Controls = { current: OrbitControlsImpl | null }

export type AgentDeck3DProps = {
  /** The latest snapshot of the run to show; undefined shows the robots on standby. */
  run: DeckRun | undefined
  /** Where the models are served from: copy the repo's `3D Agent Deck/assets/agent-deck-3d` into your public folder. Default "/agent-deck-3d". */
  assetBase?: string
  /** Your names for the roles and for whoever receives the finished result ("analyst"). The robots keep their look. */
  names?: Partial<Record<Place, string>>
  /** The header's title. Default "Agent deck". */
  title?: string
  className?: string
}

/** The agent deck in 3D, live: as a call starts, a case runs down the spoke from the lead's table to the specialist's
 *  terminal and the robot collects it; as a call ends, the robot drops its result at the terminal and it runs back up
 *  the spoke; the finished result leaves round the ring to the docking bay. Robots at work stand at their desks; the
 *  others wander their own rooms. Click an agent (or its plate or chip) to follow it. */
export function AgentDeck3D({ run, assetBase = "/agent-deck-3d", names: renamed, title = "Agent deck", className }: AgentDeck3DProps) {
  const names = { ...NAMES, ...renamed }
  const assets = useMemo(() => {
    const a = assetsAt(assetBase)
    for (const url of [a.station, a.ships, a.earth, ...UNITS.map(a.robot)]) useGLTF.preload(url)
    return a
  }, [assetBase])
  const still = useMemo(() => window.matchMedia("(prefers-reduced-motion: reduce)").matches, [])
  const webgl = useMemo(() => { try { const c = document.createElement("canvas"); return !!(c.getContext("webgl2") ?? c.getContext("webgl")) } catch { return false } }, [])
  const live = run?.status === "running" || run?.status === "queued" || run?.status === "paused"
  const world = useRef<World>({ now: 0, working: new Set(), still, at: {}, emotes: new Map(), packets: [],
    errands: Object.fromEntries(UNITS.map(u => [u, []])) as unknown as Record<Unit, Errand[]>, focus: null, focusSince: -1 })
  // A snapshot's new hand-overs are handed to the scene; the first snapshot only sets it.
  const queue = useRef<DeckEvent[]>([])
  const previous = useRef<DeckRun | undefined>(run)
  const [latest, setLatest] = useState<DeckEvent>()
  useEffect(() => {
    const fresh = newEvents(previous.current, run)
    previous.current = run
    if (!fresh.length) return
    queue.current.push(...fresh)
    setLatest(fresh.at(-1))
  }, [run])
  const states = useMemo(() => Object.fromEntries(UNITS.map(u => [u, unitState(run, u)])) as Record<Unit, { label: string; working: boolean }>, [run])
  const tools = useMemo(() => Object.fromEntries(UNITS.map(u => [u, u === "lead" ? run?.leadTool : run?.calls.filter(c => c.role === u && c.status === "running").at(-1)?.tool])) as Record<Unit, string | null | undefined>, [run])
  const [visible, setVisible] = useState(true)
  const controls = useRef<OrbitControlsImpl>(null)
  const box = useRef<HTMLDivElement>(null)
  const tags = useRef<Partial<Record<Place, HTMLDivElement | null>>>({})
  const [ready, setReady] = useState(false)
  const [focus, setFocus] = useState<Unit | null>(null)
  const follow = (u: Unit | null) => { world.current.focus = u; world.current.focusSince = -1; setFocus(u) }
  useEffect(() => {
    const io = new IntersectionObserver(([e]) => setVisible(e.isIntersecting))
    if (box.current) io.observe(box.current)
    return () => io.disconnect()
  }, [])

  return <div ref={box} className={["agent-deck", className].filter(Boolean).join(" ")}>
    <div className="agent-deck__bar">
      <span className="agent-deck__title">{title}</span>
      <span className="agent-deck__badge">{live ? "Live" : run ? "Run finished" : "No run"}</span>
      <span className="agent-deck__hint">Drag to turn · scroll to zoom · click an agent to follow it</span>
      {webgl && <span className="agent-deck__chips" aria-label="Follow an agent">
        {UNITS.map(u => <button key={u} type="button" aria-pressed={focus === u} title={`Follow ${names[u]}`} onClick={() => follow(u)}
          style={focus === u ? { background: ROLE[u].color } : undefined} className="agent-deck__chip">{ROLE[u].code}</button>)}
      </span>}
      {webgl && <button type="button" className="agent-deck__button" onClick={() => { follow(null); controls.current?.reset() }}>Reset view</button>}
    </div>
    <div className="agent-deck__view">
      {webgl ? <><Canvas shadows="percentage" dpr={[1, 1.75]} frameloop={visible ? "always" : "never"}
        camera={CAMERA} onCreated={({ camera }) => camera.lookAt(VIEW.target)}>
        <color attach="background" args={["#04040a"]} />
        <hemisphereLight args={["#cfc6ee", "#1d1a24", 0.8]} />
        <directionalLight position={[-6, 16, 12]} intensity={2.4} color="#ffe2c4" castShadow shadow-mapSize={[2048, 2048]}
          shadow-camera-left={-14} shadow-camera-right={14} shadow-camera-top={14} shadow-camera-bottom={-14} shadow-camera-far={70} shadow-bias={-0.0004} />
        <directionalLight position={[-12, 6, -12]} intensity={0.9} color="#a98cff" />
        <Suspense fallback={null}>
          <Space world={world} assets={assets} />
          <StationModel world={world} assets={assets} />
          <Lines world={world} />
          <Packets world={world} />
          {UNITS.map(u => <Robot key={u} unit={u} url={assets.robot(u)} station={LAYOUT.stations[u]} world={world} onPick={follow} />)}
          <Ready onReady={() => setReady(true)} />
        </Suspense>
        <Director world={world} queue={queue} working={states} />
        <Labels tags={tags} world={world} />
        {/* Zoom runs from close on a robot to the whole station small in space, towards the pointer; turning stays on the
            cut-away (camera) side of the ring. "Reset view" returns to the opening view. */}
        <OrbitControls ref={controls} enablePan={false} zoomToCursor zoomSpeed={2.5} target={VIEW.target} minDistance={4.5} maxDistance={HUB_CAMERA.distance * 3.5}
          minPolarAngle={0.12} maxPolarAngle={1.45} minAzimuthAngle={HUB_CAMERA.azimuth - 0.9} maxAzimuthAngle={HUB_CAMERA.azimuth + 0.9} />
        <SaveView controls={controls} />
        <Follow controls={controls} world={world} />
      </Canvas>
      {/* Name plates: plain elements placed over the canvas each frame (no extra React roots inside the scene); a click
          follows that agent. */}
      {UNITS.map(u => { const l = states[u]
        return <div key={u} ref={el => { tags.current[u] = el }} onClick={() => follow(u)} title={`Follow ${names[u]}`}
          style={{ opacity: 0, ...(l.working ? { background: ROLE[u].color } : {}) }}
          className={l.working ? "agent-deck__plate agent-deck__plate--working" : "agent-deck__plate"}>
          <b>{ROLE[u].code}</b> {names[u]} · {l.label}{tools[u] && l.working ? ` · ${tools[u]}` : ""}</div> })}
      <div ref={el => { tags.current.analyst = el }} style={{ opacity: 0 }} className="agent-deck__plate agent-deck__plate--bay">Docking bay · {names.analyst}</div>
      {!ready && <span className="agent-deck__loading">Loading the station…</span>}</> : <div className="agent-deck__nogl">This browser has no WebGL, so the agent deck cannot draw.</div>}
    </div>
    <div className="agent-deck__status">
      {latest ? <span><b>{latest.kind === "dispatch" ? `${names.lead} → ${names[latest.agent]}` : latest.kind === "return" ? `${names[latest.agent]} → ${names.lead}` : `${names.report} → ${names.analyst}`}</b>
        <span className="agent-deck__muted"> · {latest.label || (latest.kind === "dispatch" ? "no brief" : latest.kind === "return" ? "nothing saved" : "the finished result")}</span></span>
        : live ? `Cases run down the spokes between the rooms and the ${names.lead}'s hub as calls start and end.` : "The run is not active: the robots are off duty in their rooms."}
      {still ? " Reduced motion: the robots stay at their posts and no cases travel." : ""}
    </div>
  </div>
}

function Ready({ onReady }: { onReady: () => void }) {
  useEffect(onReady, [onReady])
  return null
}

/** Records the opening view once the controls have taken it, so "Reset view" comes back to it. */
function SaveView({ controls }: { controls: Controls }) {
  const saved = useRef(false)
  useFrame(() => {
    if (saved.current || !controls.current) return
    controls.current.update(); controls.current.saveState(); saved.current = true
  })
  return null
}

/** Follows the chosen agent: glides the view's centre onto it, closes in for the first moments (after that the zoom is
 *  the viewer's), and keeps it in view as it walks. Dragging still turns round it. */
function Follow({ controls, world }: { controls: Controls; world: MutableRefObject<World> }) {
  const [step, offset] = useMemo(() => [new THREE.Vector3(), new THREE.Vector3()], [])
  useFrame(({ camera, clock }, dt) => {
    const w = world.current, c = controls.current, at = w.focus ? w.at[w.focus] : undefined
    if (!c || !at) return
    if (w.focusSince < 0) w.focusSince = clock.elapsedTime
    step.set(at.x, 1.0 * ROBOT_SCALE, at.z).sub(c.target).multiplyScalar(Math.min(1, dt * 4))
    c.target.add(step); camera.position.add(step)
    if (clock.elapsedTime - w.focusSince < 1.5) {
      offset.copy(camera.position).sub(c.target)
      offset.setLength(offset.length() + (11 - offset.length()) * Math.min(1, dt * 3))
      camera.position.copy(c.target).add(offset)
    }
    c.update()
  })
  return null
}

/** Keeps each name plate over its robot's head (and the docking bay's over the bay) by projecting it every frame. Plates
 *  fade out as the camera pulls far back, where they would crowd a station that small. */
function Labels({ tags, world }: { tags: Tags; world: MutableRefObject<World> }) {
  const v = useMemo(() => new THREE.Vector3(), [])
  useFrame(({ camera, size }) => {
    const far = camera.position.distanceTo(VIEW.target) / HUB_CAMERA.distance, fade = Math.min(1, Math.max(0, (2.2 - far) / 0.8))
    for (const p of [...UNITS, "analyst"] as Place[]) {
      const el = tags.current[p], at = p === "analyst" ? undefined : world.current.at[p]
      if (!el) continue
      if (at) v.set(at.x, HEAD, at.z)
      else v.set(LAYOUT.analyst.x, 0.7, LAYOUT.analyst.z)
      v.project(camera)
      el.style.transform = `translate(${((v.x + 1) / 2) * size.width}px, ${((1 - v.y) / 2) * size.height}px) translate(-50%, -50%)`
      el.style.opacity = v.z < 1 ? String(fade) : "0"
      el.style.pointerEvents = v.z < 1 && fade > 0.5 ? "auto" : "none"
    }
  })
  return null
}

const settle = (e: Errand, now: number) => { if (e.kind === "pickup") e.packet.picked = true; else e.packet.start ??= now }

/** Drives the world from the live run: who works, which cases are on their way and which robot must fetch or drop one at
 *  its terminal (or, for the finished result, throw it into the docking bay). The lead hands each case over as it leaves
 *  the table and takes each result as it arrives; the Report robot cheers when the result lands in the bay. */
function Director({ world, queue, working }: { world: MutableRefObject<World>; queue: MutableRefObject<DeckEvent[]>; working: Record<Unit, { working: boolean }> }) {
  useFrame(({ clock }) => {
    const w = world.current, now = w.now = clock.elapsedTime
    w.working = new Set(UNITS.filter(u => working[u]?.working))
    for (const event of queue.current.splice(0)) {
      if (w.still) continue
      const dispatch = event.kind === "dispatch", thrown = event.kind === "deliver"
      const packet: Packet = { event, line: thrown ? "throw" : event.agent as LineId, fromTerminal: !dispatch, start: dispatch ? now : null, arrived: false, picked: false }
      w.packets.push(packet)
      if (dispatch) w.emotes.set("lead", "Give")
      const errands = w.errands[thrown ? "report" : event.agent]
      errands.push({ kind: dispatch ? "pickup" : thrown ? "throw" : "dropoff", packet, since: now })
      if (errands.length > 6) settle(errands.shift()!, now)
    }
    for (const p of w.packets) if (p.start !== null && !p.arrived && now - p.start >= flight(p)) {
      p.arrived = true
      if (p.event.kind === "return") w.emotes.set("lead", "Receive")
      else if (p.event.kind === "deliver") w.emotes.set("report", "Cheer")
    }
    // A robot that cannot get to its terminal in time never holds a case back.
    for (const u of UNITS) { const errands = w.errands[u]; while (errands[0] && now - errands[0].since > WAIT) settle(errands.shift()!, now) }
    w.packets = w.packets.filter(p => !p.arrived || (p.fromTerminal ? now - p.start! - flight(p) < 0.6 : !p.picked))
  })
  return null
}

/** One robot, standing in a halo of its role's colour (so it reads from afar; it pulses while the agent works): collects
 *  and drops cases at its terminal, works at its desk while its agent works, and otherwise wanders its own room. */
function Robot({ unit, url, station, world, onPick }: { unit: Unit; url: string; station: Station; world: MutableRefObject<World>; onPick: (u: Unit) => void }) {
  const gltf = useGLTF(url)
  const rig = useMemo(() => {
    const scene = cloneSkinned(gltf.scene)
    // Skinned bounds are the rest pose's: never cull a robot mid-gesture.
    scene.traverse(o => { if ((o as THREE.Mesh).isMesh) { o.frustumCulled = false; o.castShadow = true } })
    const mixer = new THREE.AnimationMixer(scene)
    const actions = Object.fromEntries(gltf.animations.map(c => [c.name, mixer.clipAction(c)])) as Partial<Record<Clip, THREE.AnimationAction>>
    for (const name of ["Give", "Receive", "Cheer"] as const) { const a = actions[name]; if (a) { a.setLoop(THREE.LoopOnce, 1); a.clampWhenFinished = true } }
    return { scene, mixer, actions }
  }, [gltf])
  const body = useRef<THREE.Group>(null)
  const halo = useRef<THREE.MeshBasicMaterial>(null)
  const mind = useRef<{ base: Clip; emote: string; target: Spot; rest: number }>({ base: "Idle", emote: "", target: station.home, rest: 1 + Math.random() * 3 })
  useEffect(() => {
    rig.actions.Idle?.play()
    // A gesture plays once: when it ends, fade it out and go back to walking, working or standing.
    const done = (e: { action: THREE.AnimationAction }) => { e.action.fadeOut(0.25); mind.current.emote = ""; rig.actions[mind.current.base]?.reset().fadeIn(0.25).play() }
    rig.mixer.addEventListener("finished", done)
    return () => { rig.mixer.removeEventListener("finished", done); rig.mixer.stopAllAction() }
  }, [rig])
  useFrame(({ clock }, dt) => {
    const g = body.current, m = mind.current, w = world.current
    if (!g) return
    w.at[unit] = g.position
    rig.mixer.update(dt)
    const working = w.working.has(unit), errand = w.errands[unit][0]
    if (halo.current) halo.current.opacity = working && !w.still ? 0.65 + Math.sin(clock.elapsedTime * 3) * 0.3 : 0.7
    // Where to be: at the terminal for a hand-over (at the throw spot to throw the result), at the desk while working,
    // otherwise home or a spot in its room.
    const errandSpot = errand ? (errand.kind === "throw" ? station.throw : station.terminal) : undefined
    if (errandSpot) m.target = errandSpot
    else if (working) m.target = station.desk
    else if (w.still || m.target === station.desk || m.target === station.terminal || m.target === station.throw) m.target = station.home
    const dx = m.target.x - g.position.x, dz = m.target.z - g.position.z, dist = Math.hypot(dx, dz), far = dist > ARRIVE
    if (far && !m.emote) {
      const step = w.still ? dist : Math.min(dist, SPEED * dt)
      g.position.x += dx / dist * step; g.position.z += dz / dist * step
    } else if (!far && errand && m.target === errandSpot && !m.emote) {
      // There: drop the result off or throw the finished result (either leaves at once), or take the case once it has arrived.
      if (errand.kind !== "pickup") {
        errand.packet.start ??= w.now; errand.packet.from = { x: g.position.x, z: g.position.z }
        w.errands[unit].shift(); w.emotes.set(unit, "Give")
      } else if (errand.packet.arrived) { errand.packet.picked = true; w.errands[unit].shift(); w.emotes.set(unit, "Receive") }
    } else if (!far && !errand && !working && !w.still && (m.rest -= dt) < 0) {
      // One of the two nearest spots, so the lead steps round its table instead of through it.
      const spots = [station.home, ...station.wander].filter(s => s !== m.target)
        .sort((a, b) => Math.hypot(a.x - g.position.x, a.z - g.position.z) - Math.hypot(b.x - g.position.x, b.z - g.position.z))
      m.target = spots[Math.random() < 0.5 ? 0 : Math.min(1, spots.length - 1)] ?? station.home
      m.rest = 1.5 + Math.random() * 3
    }
    // Face the way it walks; once there, face the spot's own way (its desk, its terminal, the bay, or the room from home).
    const want = far && !w.still && !m.emote ? Math.atan2(dx, dz)
      : m.target === station.desk || m.target === station.terminal || m.target === station.throw ? m.target.yaw : station.home.yaw
    const turn = Math.atan2(Math.sin(want - g.rotation.y), Math.cos(want - g.rotation.y))
    g.rotation.y += w.still ? turn : turn * Math.min(1, dt * 8)
    const base: Clip = far && !w.still ? "Walk" : working && m.target === station.desk ? "Work" : "Idle"
    const emote = w.emotes.get(unit)
    if (emote && !w.still) {
      w.emotes.delete(unit)
      rig.actions[m.base]?.fadeOut(0.2); rig.actions[emote]?.reset().fadeIn(0.2).play(); m.emote = emote
    }
    if (!m.emote && base !== m.base) { rig.actions[m.base]?.fadeOut(0.25); rig.actions[base]?.reset().fadeIn(0.25).play(); m.base = base }
    else if (m.emote) m.base = base
  })
  // A click (not the end of a drag) follows this robot.
  return <group ref={body} position={[station.home.x, 0, station.home.z]} rotation-y={station.home.yaw}
    onClick={e => { if (e.delta < 6) { e.stopPropagation(); onPick(unit) } }}>
    <primitive object={rig.scene} scale={ROBOT_SCALE} />
    <mesh rotation-x={-Math.PI / 2} position-y={0.02}><ringGeometry args={[0.72, 0.9, 48]} />
      <meshBasicMaterial ref={halo} color={ROLE[unit].color} transparent opacity={0.7} depthWrite={false} toneMapped={false} /></mesh>
    <mesh rotation-x={-Math.PI / 2} position-y={0.015}><circleGeometry args={[0.72, 48]} />
      <meshBasicMaterial color={ROLE[unit].color} transparent opacity={0.14} depthWrite={false} toneMapped={false} /></mesh>
  </group>
}

/** The lines in their channels: dim in the role's colour, brighter and pulsing while that room has a call open. */
function Lines({ world }: { world: MutableRefObject<World> }) {
  const materials = useRef<Partial<Record<LineId, THREE.MeshStandardMaterial | null>>>({})
  const tubes = useMemo(() => Object.fromEntries(LINE_IDS.map(id => {
    const points = LAYOUT.lines[id], path = new THREE.CurvePath<THREE.Vector3>()
    points.slice(1).forEach((p, i) => path.add(new THREE.LineCurve3(new THREE.Vector3(points[i].x, 0.05, points[i].z), new THREE.Vector3(p.x, 0.05, p.z))))
    return [id, new THREE.TubeGeometry(path, 24 * (points.length - 1), 0.07, 8, false)]
  })) as Record<LineId, THREE.TubeGeometry>, [])
  useFrame(({ clock }) => {
    const w = world.current
    for (const id of LINE_IDS) {
      const m = materials.current[id]
      if (!m) continue
      const open = w.working.has(id), want = open && !w.still ? 0.8 + Math.sin(clock.elapsedTime * 2.5) * 0.25 : open ? 0.8 : 0.25
      m.emissiveIntensity += (want - m.emissiveIntensity) * 0.1
    }
  })
  return <>{LINE_IDS.map(id => <mesh key={id} geometry={tubes[id]}>
    <meshStandardMaterial ref={el => { materials.current[id] = el }} color="#1b1a20" emissive={ROLE[id].color} emissiveIntensity={0.25} toneMapped={false} /></mesh>)}</>
}

/** Cases on their way: a bright head with a fading tail in the role's colour. A case rises out of (or onto) its room's
 *  kiosk, runs along the spoke's channel and sinks into the lead's table; a dispatched case hovers over the kiosk until
 *  its robot takes it. The finished result flies in a high arc from the Report robot's hands into the docking bay. */
function Packets({ world }: { world: MutableRefObject<World> }) {
  const pool = useRef<(THREE.Group | null)[]>([])
  useFrame(({ clock }) => {
    const w = world.current
    pool.current.forEach((g, i) => {
      if (!g) return
      const p = w.packets[i]
      g.visible = !!p && p.start !== null
      if (!p || p.start === null) return
      const t = Math.min(1, (w.now - p.start) / flight(p)), waiting = p.arrived && !p.fromTerminal
      g.children.forEach((c, k) => {
        const mesh = c as THREE.Mesh<THREE.BufferGeometry, THREE.MeshBasicMaterial>
        mesh.visible = k === 0 || !p.arrived
        if (p.line === "throw") {
          // From the robot's hands (about 1.4 m up) over a 2.4 m high arc down onto the bay; the tail trails behind.
          const from = p.from ?? LAYOUT.stations.report.throw ?? LAYOUT.analyst, to = LAYOUT.analyst, u = Math.max(0, t - k * 0.05)
          mesh.position.set(from.x + (to.x - from.x) * u, 1.4 * (1 - u) + 0.15 * u + Math.sin(u * Math.PI) * 2.4, from.z + (to.z - from.z) * u)
          mesh.material.color.set(ROLE.report.color)
          return
        }
        // s: how far from the kiosk end, 0–1; the tail trails a little behind the head.
        const s = Math.min(1, Math.max(0, p.fromTerminal ? t - k * 0.04 : 1 - t + k * 0.04)), at = pointAlong(LAYOUT.lines[p.line], s)
        const lift = waiting ? 1.2 + Math.sin(clock.elapsedTime * 3) * 0.05 : 0.14 + Math.max(0, 1 - s / 0.15) * 1.05
        mesh.position.set(at.x, lift, at.z)
        mesh.material.color.set(ROLE[p.line].color)
      })
    })
  })
  return <>{Array.from({ length: 10 }, (_, i) => <group key={i} ref={el => { pool.current[i] = el }} visible={false}>
    {[0.17, 0.13, 0.1, 0.07].map((r, k) => <mesh key={k}><sphereGeometry args={[r, 16, 12]} /><meshBasicMaterial toneMapped={false} transparent opacity={1 - k * 0.22} /></mesh>)}
  </group>)}</>
}

/** The modelled station. It brings no lights: the scene's lights fall on it and the robots' shadows on its deck. Glass and
 *  lights take no shadows. Each role's screens (the meshes `screen.<role>`: desk monitors and kiosk light; for the lead,
 *  its table top and hologram) glow dimly and come up to full while that role works, and the docking-bay pad (`st.pad`)
 *  flashes green as a thrown result lands on it. Materials are found by name: the loader strips the dots from object
 *  names, not from material names. */
function StationModel({ world, assets }: { world: MutableRefObject<World>; assets: Assets }) {
  const { scene } = useGLTF(assets.station)
  const { screens, pad, padColour } = useMemo(() => {
    const screens = Object.fromEntries(UNITS.map(u => [u, new Set<THREE.MeshStandardMaterial>()])) as unknown as Record<Unit, Set<THREE.MeshStandardMaterial>>
    let pad: THREE.MeshStandardMaterial | undefined
    scene.traverse(o => {
      const mesh = o as THREE.Mesh<THREE.BufferGeometry, THREE.MeshStandardMaterial>
      if (!mesh.isMesh) return
      const m = mesh.material, name = m.name ?? "", role = /^screen\.(\w+)\./.exec(name)?.[1] as Unit | undefined
      const lamp = name.startsWith("light.") || !!role
      mesh.receiveShadow = !m.transparent && !lamp
      mesh.castShadow = !m.transparent && !lamp
      if (role && UNITS.includes(role)) { m.userData.base ??= m.emissiveIntensity; screens[role].add(m) }
      if (name === "st.pad") pad = m
    })
    return { screens, pad, padColour: pad?.emissive.clone() }
  }, [scene])
  const flash = useRef(0)
  const green = useMemo(() => new THREE.Color(ROLE.report.color), [])
  useFrame(({ clock }, dt) => {
    const w = world.current
    for (const u of UNITS) {
      const on = w.working.has(u), pulse = on && !w.still ? 0.9 + Math.sin(clock.elapsedTime * 2.5) * 0.1 : 1
      for (const m of screens[u]) m.emissiveIntensity += ((m.userData.base as number) * (on ? pulse : 0.45) - m.emissiveIntensity) * Math.min(1, dt * 4)
    }
    if (!pad || !padColour) return
    const landed = w.packets.some(p => p.line === "throw" && p.arrived)
    flash.current += ((landed ? 1 : 0) - flash.current) * Math.min(1, dt * (landed ? 12 : 3))
    pad.emissive.copy(padColour).lerp(green, flash.current)
    pad.emissiveIntensity = 1 + flash.current * 2
  })
  return <primitive object={scene} />
}

/** Where the Earth hangs: far off, peeking in at the lower left of the opening view, so the station keeps dark space
 *  behind it (where its robots stand out). */
const EARTH = { position: [-347, -510, -121] as const, radius: 90 }

/** Space round the station: a fixed field of stars, soft nebulae, the Earth turning slowly far below, and the six small
 *  ships circling (each modelled nose along +Z). */
function Space({ world, assets }: { world: MutableRefObject<World>; assets: Assets }) {
  const fleet = useGLTF(assets.ships), planet = useGLTF(assets.earth)
  const { stars, nebulae, ships, earth, globe } = useMemo(() => {
    // A seeded generator, so the sky is the same every time.
    let seed = 7
    const rand = () => (seed = (seed * 16807) % 2147483647) / 2147483647
    const points = new Float32Array(3000 * 3)
    for (let i = 0; i < 3000; i++) {
      const u = rand() * 2 - 1, a = rand() * Math.PI * 2, r = 420 + rand() * 60, s = Math.sqrt(1 - u * u)
      points.set([r * s * Math.cos(a), r * u, r * s * Math.sin(a)], i * 3)
    }
    const stars = new THREE.BufferGeometry().setAttribute("position", new THREE.BufferAttribute(points, 3))
    const cloud = (color: string) => {
      const c = document.createElement("canvas")
      c.width = c.height = 128
      const g = c.getContext("2d")!, r = g.createRadialGradient(64, 64, 0, 64, 64, 64)
      r.addColorStop(0, color); r.addColorStop(1, "rgba(0,0,0,0)")
      g.fillStyle = r; g.fillRect(0, 0, 128, 128)
      return new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(c), transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false })
    }
    const nebulae = [["rgba(122,63,191,0.9)", -170, -270, -290, 380], ["rgba(42,143,138,0.8)", -280, -260, -120, 330], ["rgba(59,79,191,0.8)", -110, -320, -160, 300],
      ["rgba(150,60,140,0.6)", -330, -170, -300, 260]].map(([color, x, y, z, size]) => {
      const s = new THREE.Sprite(cloud(color as string))
      s.position.set(x as number, y as number, z as number); s.scale.setScalar(size as number)
      return s
    })
    // Radius, height, speed (radians a second; negative: the other way round) and starting angle of each ship's orbit.
    const orbits = [[15.5, 1.8, 0.11, 0.4], [18.5, -2.6, -0.08, 2.2], [21.5, 3.2, 0.06, 4.1], [17, -4.4, 0.09, 5.4], [24, 0.8, -0.05, 1.2], [19.5, 5.4, 0.07, 3.0]]
    const ships = fleet.scene.children.slice(0, orbits.length).map((model, i) => { const [r, y, speed, phase] = orbits[i]; return { r, y, speed, phase, mesh: model.clone() } })
    // The globe spins inside a frame tipped so its poles sit on the rim and the camera sees the equator.
    const earth = planet.scene.clone(), globe = new THREE.Group()
    earth.scale.setScalar(EARTH.radius)
    globe.add(earth)
    globe.position.set(...EARTH.position)
    const toCamera = VIEW.position.clone().sub(globe.position).normalize(), up = new THREE.Vector3(0, 1, 0)
    globe.quaternion.setFromUnitVectors(up, up.clone().addScaledVector(toCamera, -toCamera.y).normalize())
    return { stars, nebulae, ships, earth, globe }
  }, [fleet, planet])
  useFrame(({ clock }) => {
    const t = world.current.still ? 0 : clock.elapsedTime
    earth.rotation.y = t * 0.01
    for (const s of ships) {
      const a = s.phase + s.speed * t, dir = Math.sign(s.speed)
      s.mesh.position.set(s.r * Math.cos(a), s.y, s.r * Math.sin(a))
      s.mesh.rotation.y = Math.atan2(-Math.sin(a) * dir, Math.cos(a) * dir)  // facing along its orbit
    }
  })
  return <>
    <points geometry={stars}><pointsMaterial color="#dfe6ff" size={1.6} sizeAttenuation={false} toneMapped={false} /></points>
    {nebulae.map((n, i) => <primitive key={`n${i}`} object={n} />)}
    <primitive object={globe} />
    <mesh position={EARTH.position}><sphereGeometry args={[EARTH.radius * 1.06, 48, 32]} />
      <meshBasicMaterial color="#7fb8ff" transparent opacity={0.16} side={THREE.BackSide} blending={THREE.AdditiveBlending} depthWrite={false} toneMapped={false} /></mesh>
    {ships.map((s, i) => <primitive key={`s${i}`} object={s.mesh} />)}
  </>
}

# Robot

Part of the [3D designs collection](../../README.md): five rigged, animated robot characters, one per role of the
[3D Agent Deck](../../3D%20Agent%20Deck/). Each is a single self-contained `.glb` (glTF 2.0 binary) that drops into
three.js, React Three Fiber, Babylon.js, Unity, Godot, Blender or any other glTF viewer.

| | | |
|---|---|---|
| ![Case Lead](screenshots/lead.jpg) | ![Investigation](screenshots/investigation.jpg) | ![Correlation](screenshots/correlation.jpg) |
| **Case Lead** · [`lead.glb`](lead.glb) | **Investigation** · [`investigation.glb`](investigation.glb) | **Correlation** · [`correlation.glb`](correlation.glb) |
| ![Judge](screenshots/judge.jpg) | ![Report](screenshots/report.jpg) | |
| **Judge** · [`judge.glb`](judge.glb) | **Report** · [`report.glb`](report.glb) | |

## The five robots

All five share one body: cream glossy plates split by dark seams, warm-violet graphite joints, a dark glass visor and
lights in the robot's own colour. Each has its own head, prop and colour.

| Robot | File | Colour | Triangles | Size | What sets it apart |
|---|---|---|---|---|---|
| Case Lead | `lead.glb` | violet `#af61f6` | 18,256 | 825 KB | Graphite crest with a violet chevron, two antennae, a dark tablet with a glowing edge |
| Investigation | `investigation.glb` | violet `#a65bf5` | 17,402 | 808 KB | One camera lens with a large violet iris, a crest with a violet plate, one antenna on a big ear pod |
| Correlation | `correlation.glb` | cyan `#35e9fd` | 18,288 | 832 KB | Glowing cyan forehead plate, cyan strips on arms and legs, a transparent network tablet held diagonally |
| Judge | `judge.glb` | amber `#fcb935` | 19,520 | 899 KB | Snail-shell curls, a crest with an amber bar, slanted eyes, a big gavel held diagonally |
| Report | `report.glb` | green `#acf95d` | 18,008 | 824 KB | Green forehead plate, an olive printer back pack, a lit printer slot in the chest feeding a page into its hands |

## Scale, axes and pivot

- 1 unit = 1 metre. Each robot is about 1.5 m to the top of its head (1.63 m to the antenna tips).
- +Y is up and the robot faces **+Z**. The origin is on the floor between its feet.
- No lights, cameras or external files inside: buffers and any textures are embedded. No Draco compression, so no
  decoder is needed.

## Rig

One skinned mesh per robot (`robot.<role>.body`) under its armature (`robot.<role>`). Every part is bound fully to one
bone, so poses stay clean and each robot draws as one call per material.

Bones: `root`, `hips`, `spine`, `head`, `upperarm.L/R`, `forearm.L/R`, `hand.L/R`, `thigh.L/R`, `shin.L/R`, `foot.L/R`
and `prop` (a child of `hand.R`, holding the robot's prop). `.L` is the robot's own left.

## Animations

Six clips at 30 fps. They play in place, with no root motion: move and turn the robot yourself. Every clip starts and
ends in the same stance, so they cross-fade cleanly.

| Clip | Length | Loops | Motion |
|---|---|---|---|
| `Idle` | 3.6 s | yes | Standing stance, breathing, a slow look round (as in the pictures above) |
| `Walk` | 1.0 s | yes | Two steps; the planted feet move back at 1.2 m/s, so move the robot at 1.2 m/s (times its scale) and its feet won't slide |
| `Work` | 2.0 s | yes | Its job: the Lead gestures over a table, Investigation sweeps its scanner, Correlation taps its tablet, the Judge taps its gavel, Report holds its page out |
| `Give` | 1.0 s | no | Holds something out, then back |
| `Receive` | 1.0 s | no | Reaches out, takes it to the chest, nods |
| `Cheer` | 1.2 s | no | Arms out wide and a hop |

## Use them

### three.js

```js
import * as THREE from "three"
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js"

const gltf = await new GLTFLoader().loadAsync("/robots/judge.glb")
scene.add(gltf.scene)

const mixer = new THREE.AnimationMixer(gltf.scene)
const clip = name => mixer.clipAction(THREE.AnimationClip.findByName(gltf.animations, name))
clip("Idle").play()

// every frame: mixer.update(deltaSeconds)
```

Showing the same robot more than once? Clone it with `SkeletonUtils.clone(gltf.scene)` (from
`three/addons/utils/SkeletonUtils.js`), not `scene.clone()`, so each copy gets its own skeleton.

### React Three Fiber

```tsx
import { useAnimations, useGLTF } from "@react-three/drei"
import { useEffect } from "react"

export function Robot({ role = "judge", clip = "Idle" }) {
  const { scene, animations } = useGLTF(`/robots/${role}.glb`)
  const { actions } = useAnimations(animations, scene)
  useEffect(() => {
    actions[clip]?.reset().fadeIn(0.25).play()
    return () => { actions[clip]?.fadeOut(0.25) }
  }, [actions, clip])
  return <primitive object={scene} />
}
```

### Other engines

Import the `.glb` as any glTF 2.0 model. The materials are glTF metallic-roughness with emissive glows, plus two
extensions: `KHR_materials_clearcoat` and `KHR_materials_specular`. An engine without them still loads the robots, only
a little less glossy.

## How they were made

Modelled, rigged and animated in Blender 5.2 by script, from the 3D Agent Deck's own concept paintings. No third-party
model, texture or HDRI was used. The full build record (materials, proportions, rig and clip details) is in
[3D Agent Deck/assets/agent-deck-3d/README.md](../../3D%20Agent%20Deck/assets/agent-deck-3d/README.md). These files
are the same as the deck's `robots/` folder.

The pictures above are three.js renders of each robot in its `Idle` pose.

## License

MIT, like the rest of this repository. See [LICENSE](../../LICENSE).

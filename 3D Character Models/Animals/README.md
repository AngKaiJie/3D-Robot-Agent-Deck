# Animals

Glossy vinyl designer-toy animals, modelled, rigged and animated in Blender entirely by script. Each one is a single
self-contained `.glb` (glTF 2.0 binary) that drops into three.js, React Three Fiber, Babylon.js, Unity, Godot,
Blender or any other glTF viewer. The build plan is in [PLAN.md](PLAN.md).

**Status (2026-12-31):** the red fox, the first pilot of the `quadruped` generator, is built and passed Gate 1. The
clownfish, the first pilot of the `fish` generator, is built and passed its gate.

## The animals

| Animal | File | Generator | Triangles | Size | Real size | Clips | Ground speed |
|---|---|---|---|---|---|---|---|
| Red fox (*Vulpes vulpes*) | `Mammals/red-fox.glb` | `quadruped` | 10,720 | 412 KB | head-body 0.69 m, shoulder 0.44 m, tail 0.43 m | Idle, Walk, Run, Eat, Look, Sit | Walk 0.38 m/s, Run 1.50 m/s |
| Ocellaris clownfish (*Amphiprion ocellaris*) | `Fish/clownfish.glb` | `fish` | 11,414 | 296 KB | total length 0.08 m | Swim, Idle, Dart | Swim 0.095 m/s |

## Scale, axes and pivot

- Real size: 1 unit = 1 metre.
- +Y is up and the animal faces **+Z**. `.L` bones are on the animal's own left, which is +X.
- The origin is on the floor under the body (in the middle of the body for swimmers).
- No lights, cameras or external files inside: everything is embedded. No Draco or meshopt compression, so no decoder
  is needed. Materials are glTF metallic-roughness plus `KHR_materials_clearcoat` for the vinyl gloss; an engine
  without the extension still shows the colours, only less glossy.
- To keep files small, rotation keys are stored as normalized 16-bit integers and skin weights as normalized 8-bit
  integers. Both are core glTF 2.0, and three.js, Babylon.js, Unity glTFast and Godot all read them.

## Rig

One armature with a `root` bone and one skinned mesh (`<id>.body`), at most 4 bones per vertex. Soft bodies use smooth
weights worked out from the shapes they're built from. Flexi segments (insects, spiders, crabs, snakes, octopus arms)
will be bound fully to one bone each.

### `quadruped` (red fox)

- Bones: `root`, `hips`, `spine.1`, `spine.2`, `chest`, `neck.1`, `neck.2`, `head`, `jaw`, `ear.L/R`,
  `tail.1` to `tail.6`; front legs `upperarm`, `forearm`, `frontfoot`, `fronttoe`; hind legs `thigh`, `shin`,
  `hindfoot`, `hindtoe`; each leg `.L` and `.R`. 33 bones.
- `hips` is the only bone that moves (translates) as well as turns; every other bone only rotates.

### `fish` (clownfish)

- Bones: `root`, `spine.1` to `spine.6` (the body from just behind the head to the base of the tail, front to
  back), `head` (forward from the front of `spine.1`), `jaw`, `tailfin`, `pectoral.L/R`, `pelvic.L/R`,
  `dorsal.1` (the spiny front of the dorsal fin), `dorsal.2` (its soft rear part), `anal`. 17 bones.
- `spine.1` is the only bone that moves (translates) as well as turns; every other bone only rotates. The origin is
  in the middle of the body.
- The roots of the dorsal and anal fins ride the spine, so they bend with the body; their own bones fold and sway the
  upper part of the fin.
- Other fish will use the same names: more spine bones for longer bodies (up to `spine.12` for an eel), and only
  the fins a species has.

## Animations

Clips at 30 fps. They play in place, with no root motion: move and turn the animal yourself.

### `quadruped` (red fox)

| Clip | Length | Loops | Motion |
|---|---|---|---|
| `Idle` | 4.0 s | yes | Breathing, a slow tail sway, an ear flick on each side, small head moves |
| `Walk` | 0.8 s | yes | Lateral-sequence walk (left hind, left fore, right hind, right fore); planted paws move back at 0.38 m/s |
| `Run` | 0.4 s | yes | Gallop with the spine flexing and a flight phase; planted paws move back at 1.50 m/s |
| `Eat` | 3.2 s | no | Bows down until the nose reaches the ground, nibbles, looks up again |
| `Look` | 3.0 s | no | Turns its head to its left, then to its right, then back |
| `Sit` | 4.0 s | no | Sits down (hind paws step in and fold flat, the tail curls round), holds, stands up |

Move the animal at a gait's ground speed (times any scale you apply) and its planted feet won't slide.

Every clip except the two gaits starts and ends exactly in the rest pose, the animal's natural standing stance. A
walk or run cycle can't have all four feet on their rest spots at once, so `Walk` and `Run` instead start and end on
the same frame of the cycle and loop seamlessly. Cross-fade into and out of them, as you would with any gait.

### `fish` (clownfish)

| Clip | Length | Loops | Motion |
|---|---|---|---|
| `Swim` | 0.5 s | yes | A side-to-side wave down the body, growing toward the tail; the head recoils a little, the pectoral fins row, the dorsal and anal fins trail; cruising speed 0.095 m/s |
| `Idle` | 4.0 s | yes | Hovers: the pectoral fins scull in figure eights, left and right in turn; a gentle sway and bob, the tail fin flutters, the mouth breathes |
| `Dart` | 1.2 s | no | A C-start escape: curls into a C with its fins tucked back, whips the other way, beats its tail fast, then glides and spreads its fins again |

Move the fish forward at the Swim speed (times any scale you apply) while `Swim` plays. The speed comes from the
tail beat: fish cruise at a Strouhal number of about 0.3 (tail-beat frequency times the tail tip's side-to-side
travel, divided by speed). `Idle` and `Dart` start and end in the rest pose; `Swim` closes on itself like a gait.
`Dart` plays in place: move the fish forward in a quick burst while it plays. No fin passes through the body in
any frame: each fin's swing is kept inside limits measured against the body.

## No toon outline

Gate 1 (2026-12-31) decided that the models carry no toon outline, so the whole triangle budget goes to a smoother
body. The kit can still make one for testing (`--outline on`): a slightly larger copy of the body with its faces
flipped, as its own skinned node (`<id>.outline`, one-sided black material), which engines draw as a dark rim
around the silhouette.

## Use them

### three.js

```js
import * as THREE from "three"
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js"

const gltf = await new GLTFLoader().loadAsync("Mammals/red-fox.glb")
scene.add(gltf.scene)

const mixer = new THREE.AnimationMixer(gltf.scene)
const clip = name => mixer.clipAction(THREE.AnimationClip.findByName(gltf.animations, name))
clip("Idle").play()

// every frame: mixer.update(deltaSeconds)
```

Showing the same animal more than once? Clone it with `SkeletonUtils.clone(gltf.scene)`, not `scene.clone()`.

### React Three Fiber

```tsx
import { useAnimations, useGLTF } from "@react-three/drei"
import { useEffect } from "react"

export function Animal({ url = "Mammals/red-fox.glb", clip = "Idle" }) {
  const { scene, animations } = useGLTF(url)
  const { actions } = useAnimations(animations, scene)
  useEffect(() => {
    actions[clip]?.reset().fadeIn(0.25).play()
    return () => { actions[clip]?.fadeOut(0.25) }
  }, [actions, clip])
  return <primitive object={scene} />
}
```

## Build them

Everything is made by the scripts in `build/`; the `.blend` files in `build/.blend/` are only for inspection.

```
blender --background --factory-startup --python build/build.py -- --species red-fox
blender --background --factory-startup --python build/build.py -- --plan quadruped
blender --background --factory-startup --python build/build.py -- --all
blender --background --factory-startup --python build/build.py -- --test-cube
```

Options: `--outline on|off` (default off: see above), `--no-render`, `--quick` (low-sample pictures),
`--only review,gallery,frames`. Pass `--factory-startup` so no user add-on loads into the build.

Each build writes `<folder>/<id>.glb`, checks it (Step 5 of the plan: clip names and lengths, start and end poses,
triangles, file size, embedded files, extensions, origin, facing, size against the plan within 5 %, and planted feet
moving at the ground speed) into `build/.renders/<id>/checks.txt`, saves `build/.blend/<id>.blend`, and renders the
review sheet `build/.renders/<id>/review.jpg` and the gallery picture `<folder>/screenshots/<id>.jpg`. The fox builds
in about 6 seconds and renders in about 2 minutes on a CPU.

- `build/common/`: the shared kit. `shapes.py` (smooth signed-distance shapes meshed with OpenVDB and decimated),
  `patterns.py` (crisp-edged colour zones cut into the mesh), `materials.py`, `outline.py`, `rig.py` (armatures and
  skin weights), `anim.py` (FK, leg IK, gaits), `export.py`, `glbopt.py` (packs the file), `glbcheck.py` (the
  checks), `render.py` (Cycles review sheets and pictures), `loft.py` (a body lofted through cross-sections and fins
  as rounded plates, for swimmers), `refine.py` (splits triangles where a colour zone is narrower than they are,
  before `patterns.py` cuts it), `sheets.py` (finds the views on a model sheet whose animal has white markings).
- `build/plans/<generator>.py`: one generator per body plan, with a shape preset per species read off its model sheet.
- `build/species/<id>.json`: the species plans (sizes, pose, anatomy, colours).

## How they were made

Modelled, rigged and animated in Blender 5.2 by script, from generated model sheets (`build/.reference/`, not
committed) that guide the shapes and are never part of a model. No third-party model, texture or HDRI was used.
Pictures are Cycles renders on the CPU.

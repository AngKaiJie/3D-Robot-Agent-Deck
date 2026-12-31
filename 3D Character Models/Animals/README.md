# Animals

Glossy vinyl designer-toy animals, modelled, rigged and animated in Blender entirely by script. Each one is a single
self-contained `.glb` (glTF 2.0 binary) that drops into three.js, React Three Fiber, Babylon.js, Unity, Godot,
Blender or any other glTF viewer. The build plan is in [PLAN.md](PLAN.md).

**Status (2026-12-31):** the red fox, the first pilot of the `quadruped` generator, is built and passed Gate 1. The
pigeon, the pilot of the `bird` generator, is built and passed its gate. The other 11 pilots are not built yet.

## The animals

| Animal | File | Generator | Triangles | Size | Real size | Clips | Ground speed |
|---|---|---|---|---|---|---|---|
| Red fox (*Vulpes vulpes*) | `Mammals/red-fox.glb` | `quadruped` | 10,720 | 412 KB | head-body 0.69 m, shoulder 0.44 m, tail 0.43 m | Idle, Walk, Run, Eat, Look, Sit | Walk 0.38 m/s, Run 1.50 m/s |
| Rock dove (*Columba livia*) | `Birds/pigeon.glb` | `bird` | 10,372 | 316 KB | length 0.33 m, wingspan 0.65 m | Idle, Walk, Peck, Fly, Glide | Walk 0.25 m/s |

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

### `bird` (pigeon)

- Bones: `root`, `hips`, `chest`, `neck.1` to `neck.3` (3 to 8 by species), `head`, `beak.upper`, `beak.lower`,
  `tail.1` (base), `tail.2` (centre feathers), `tail.L/R` (side feathers); wings `upperarm`, `forearm`, `hand`,
  `secondaries`, `primaries.1` to `primaries.5`; legs `thigh`, `shin`, `foot`, `toe`; each wing and leg `.L` and
  `.R`. 39 bones.
- The body, neck and head are one smooth skin. The wings, tail feathers, bill and legs are rigid pieces, each fully on
  one bone, like the parts of an articulated toy, so nothing stretches.
- Each wing is one outline (thick along the leading edge, thin at the scalloped trailing edge) cut into rigid pieces:
  the inner wing rides on `secondaries`, and the outer wing is a fan of five primary sectors about one pivot at the
  wrist, each on its own `primaries.N` bone. Spread, the pieces join back into the one wing, the feathers overlapping
  slightly; folded, the fan closes and the sectors stack under the first.
- The wing folds like a real one: in the rest pose the upper arm points back, the forearm forward and the hand back,
  with the closed primaries under the inner wing. Spread (as in `Glide`), the same bones lay the wing out flat at the
  real wingspan.
- `hips` is the only bone that moves (translates) as well as turns; every other bone only rotates.

## Animations

Clips at 30 fps. They play in place, with no root motion: move and turn the animal yourself.

### `quadruped`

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

### `bird`

| Clip | Length | Loops | Motion |
|---|---|---|---|
| `Idle` | 4.0 s | yes | Breathing, quick looks to each side with the head tilted, a tail flick and a wing shuffle |
| `Walk` | 0.6 s | yes | Walk with the pigeon head-bob (the head holds still while the body walks under it, then thrusts forward, once per step); planted feet move back at 0.25 m/s |
| `Peck` | 2.4 s | no | Leans forward over its planted feet, pecks the ground three times (the bill touches it), stands up again |
| `Fly` | 0.3 s | yes | Flapping flight with the feet tucked: a full downstroke, then an upstroke with the wrist flexed and the primaries swept back |
| `Glide` | 2.0 s | yes | Wings spread to the full wingspan, tail fanned, banking gently one way and the other, feet tucked |

`Idle` and `Peck` start and end exactly in the rest pose. `Walk`, `Fly` and `Glide` loop on themselves instead (a
bird in the air can't start from its standing pose); cross-fade into and out of them. `Fly` and `Glide` keep the
bird at its standing height: lift it into the air yourself.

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
moving at the ground speed; for birds so far also the floor check: every frame of every clip skinned from the file, no
point more than 3 mm under the floor and planted feet within 3 mm of it) into `build/.renders/<id>/checks.txt`, saves `build/.blend/<id>.blend`, and renders the
review sheet `build/.renders/<id>/review.jpg` and the gallery picture `<folder>/screenshots/<id>.jpg`. The fox builds
in about 6 seconds and renders in about 2 minutes on a CPU.

- `build/common/`: the shared kit. `shapes.py` (smooth signed-distance shapes meshed with OpenVDB and decimated),
  `patterns.py` (crisp-edged colour zones cut into the mesh), `materials.py`, `outline.py`, `rig.py` (armatures and
  skin weights), `anim.py` (FK, leg IK, gaits), `export.py`, `glbopt.py` (packs the file), `glbcheck.py` (the
  checks), `render.py` (Cycles review sheets and pictures), `pieces.py` (rigid pieces drawn in one pose and moved
  into another, flat blades cut from one outline for wings and fins, skinned positions of a posed `.glb`), `floorcheck.py` (nothing goes through the floor in any frame,
  planted feet stay on it).
- `build/plans/<generator>.py`: one generator per body plan, with a shape preset per species read off its model sheet.
- `build/species/<id>.json`: the species plans (sizes, pose, anatomy, colours).

## How they were made

Modelled, rigged and animated in Blender 5.2 by script, from generated model sheets (`build/.reference/`, not
committed) that guide the shapes and are never part of a model. No third-party model, texture or HDRI was used.
Pictures are Cycles renders on the CPU.

# Animals

Glossy vinyl designer-toy animals, modelled, rigged and animated in Blender entirely by script. Each one is a single
self-contained `.glb` (glTF 2.0 binary) that drops into three.js, React Three Fiber, Babylon.js, Unity, Godot,
Blender or any other glTF viewer. The build plan is in [PLAN.md](PLAN.md).

**Status (2026-12-31):** the red fox, the first pilot of the `quadruped` generator, is built and passed Gate 1. The
`arthropod` generator's three pilots (honeybee, garden spider, crab) are built. The other 9 pilots are not built yet.

## The animals

| Animal | File | Generator | Triangles | Size | Real size | Clips | Ground speed |
|---|---|---|---|---|---|---|---|
| Red fox (*Vulpes vulpes*) | `Mammals/red-fox.glb` | `quadruped` | 10,720 | 412 KB | head-body 0.69 m, shoulder 0.44 m, tail 0.43 m | Idle, Walk, Run, Eat, Look, Sit | Walk 0.38 m/s, Run 1.50 m/s |
| Western honey bee (*Apis mellifera*) | `Insects and Arachnids/honeybee.glb` | `arthropod` | 10,854 | 365 KB | body 12.5 mm, wingspan 18 mm | Idle, Walk, Fly, Sting | Walk 0.0075 m/s |
| European garden spider (*Araneus diadematus*) | `Insects and Arachnids/garden-spider.glb` | `arthropod` | 11,588 | 348 KB | body 13 mm, leg span 35 mm | Idle, Walk, Bite | Walk 0.010 m/s |
| Sally Lightfoot crab (*Grapsus grapsus*) | `Crustaceans/crab.glb` | `arthropod` | 11,876 | 391 KB | carapace 60 mm | Idle, Walk, Pinch | Walk 0.063 m/s, sideways |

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
are bound fully to one bone each, so they never stretch.

### `quadruped` (red fox)

- Bones: `root`, `hips`, `spine.1`, `spine.2`, `chest`, `neck.1`, `neck.2`, `head`, `jaw`, `ear.L/R`,
  `tail.1` to `tail.6`; front legs `upperarm`, `forearm`, `frontfoot`, `fronttoe`; hind legs `thigh`, `shin`,
  `hindfoot`, `hindtoe`; each leg `.L` and `.R`. 33 bones.
- `hips` is the only bone that moves (translates) as well as turns; every other bone only rotates.

### `arthropod` (honeybee, garden spider, crab)

Every piece (each body segment, bead, eye and wing) rides fully on one bone.

- The hub, the only bone that moves (translates) as well as turns: `thorax` (insects), `cephalothorax` (spiders),
  `carapace` (crabs). On an animal this small the hub stays still in a clip where it would move less than 0.25 mm.
- Body: `head` and `abdomen` where the animal has them (the crab's abdomen is folded under its carapace). The bee's
  abdomen is two pieces, `abdomen` and `abdomen.2`, hinged at its second stripe so the back half can curl under.
- Legs: `leg.<n>.coxa`, `leg.<n>.femur`, `leg.<n>.tibia`, `leg.<n>.tarsus`, `.L` and `.R`, with `n` = 1 at the
  front (the crab's walking legs are 1-4; its claws are separate). Each `tarsus` starts at the planted point.
- Parts, `.L` and `.R` unless noted: `antenna.1` to `antenna.4` and `mandible` (bee); `fang` and `palp.1` to
  `palp.3` (spider); `eyestalk`, `antenna.1`, `antenna.2`, the claws `arm.1`, `arm.2`, `claw` (the hand with its
  fixed finger) and `finger` (the moving finger) (crab); `forewing`, `hindwing` and `stinger` (one bone) on the bee.
- 44 bones on the bee, 43 on the spider, 48 on the crab.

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

### `arthropod` (honeybee, garden spider, crab)

| Clip | Length | Loops | Who | Motion |
|---|---|---|---|---|
| `Idle` | 4.0 s | yes | all | Breathing, antenna flicks, palp taps, eye stalks looking round, a claw opening, one front leg lifting and setting down |
| `Walk` | bee 0.33 s, spider 0.53 s, crab 0.40 s | yes | all | Alternating tripod (insects) or tetrapod gait (spiders, crabs): bee and spider walk forward, the crab sideways to its left; planted feet move at the ground speed in the table above |
| `Fly` | 0.8 s | yes | winged (bee) | Hovers a little above its standing height, legs swung back under the body (front pair under the head, hind pair trailing under the abdomen), wings out and beating 15 times a second (up one frame, down the next, so they read as a blur) |
| `Sting` | 2.0 s | no | stinger (bee) | Braces its hind feet, leans forward, curls the back half of the abdomen down and forward under the body and jabs the stinger twice, wings buzzing |
| `Pinch` | 2.0 s | no | pincers (crab) | Reaches both claws forward, low in front of the shell with the fingers pointing ahead, opens the moving fingers wide and snaps them shut twice, folds the claws back in |
| `Bite` | 2.0 s | no | neither (spider) | Rears up with the front legs raised, spreads the fangs and strikes |

`Idle`, `Sting`, `Pinch` and `Bite` start and end in the rest pose. `Walk` and `Fly` are loops that start and end on
the same frame instead. The crab walks sideways: move it along its own +X (its left) at the ground speed.

Insect wings are clear panes: their material is translucent and two-sided (glTF alpha blending, core glTF, no
extension), with an opaque dark rim and veins. At rest they lie flat over the abdomen in a narrow V, each over its
own half, so the stripes show between them and the tip and stinger show behind. Each wing turns about a hinge on the
side of the thorax.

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
in about 6 seconds and renders in about 2 minutes on a CPU. The `arthropod` generator also skins the mesh in every
frame of every clip (`common/posecheck.py`) and checks that no vertex goes below the floor (3 mm, or 1% of the
animal's size if that is smaller), that planted feet sit on the floor during `Walk`, and that no piece sinks into a
body segment it clears at rest.

- `build/common/`: the shared kit. `shapes.py` (smooth signed-distance shapes meshed with OpenVDB and decimated),
  `patterns.py` (crisp-edged colour zones cut into the mesh), `materials.py`, `outline.py`, `rig.py` (armatures and
  skin weights), `anim.py` (FK, leg IK, gaits), `export.py`, `glbopt.py` (packs the file), `glbcheck.py` (the
  checks), `render.py` (Cycles review sheets and pictures).
- `build/plans/<generator>.py`: one generator per body plan, with a shape preset per species read off its model sheet.
- `build/species/<id>.json`: the species plans (sizes, pose, anatomy, colours).

## How they were made

Modelled, rigged and animated in Blender 5.2 by script, from generated model sheets (`build/.reference/`, not
committed) that guide the shapes and are never part of a model. No third-party model, texture or HDRI was used.
Pictures are Cycles renders on the CPU.

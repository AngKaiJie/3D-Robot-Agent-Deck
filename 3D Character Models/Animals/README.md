# Animals

Glossy vinyl designer-toy animals, modelled, rigged and animated in Blender entirely by script. Each one is a single
self-contained `.glb` (glTF 2.0 binary) that drops into three.js, React Three Fiber, Babylon.js, Unity, Godot,
Blender or any other glTF viewer. The build plan is in [PLAN.md](PLAN.md).

**Status (2027-01-01):** the red fox, the first pilot of the `quadruped` generator, is built and passed Gate 1. The
pigeon, the pilot of the `bird` generator, the clownfish, the first pilot of the `fish` generator, the
`arthropod` generator's three pilots (honeybee, garden spider, crab), the `sprawler` generator's two (green
iguana, green sea turtle), the bottlenose dolphin, the pilot of the `marine-mammal` generator, the common octopus, the
pilot of the `soft-body` generator, the king cobra, the pilot of the `limbless` generator, the chimpanzee, the pilot of
the `upright` generator, and the common frog, the pilot of the `hopper` generator, are built and passed their gates:
every generator now has a built pilot.

## The animals

| Animal | File | Generator | Triangles | Size | Real size | Clips | Ground speed |
|---|---|---|---|---|---|---|---|
| Red fox (*Vulpes vulpes*) | `Mammals/red-fox.glb` | `quadruped` | 10,710 | 411 KB | head-body 0.69 m, shoulder 0.44 m, tail 0.43 m | Idle, Walk, Run, Eat, Look, Sit | Walk 0.38 m/s, Run 1.50 m/s |
| Arctic fox (*Vulpes lagopus*) | `Mammals/arctic-fox.glb` | `quadruped` | 9,200 | 377 KB | head-body 0.54 m, shoulder 0.28 m, tail 0.31 m | Idle, Walk, Run, Eat, Look, Sit | Walk 0.32 m/s, Run 1.26 m/s |
| Fennec fox (*Vulpes zerda*) | `Mammals/fennec-fox.glb` | `quadruped` | 10,986 | 417 KB | head-body 0.37 m, shoulder 0.20 m, tail 0.24 m | Idle, Walk, Run, Eat, Look, Sit | Walk 0.21 m/s, Run 0.82 m/s |
| Coyote (*Canis latrans*) | `Mammals/coyote.glb` | `quadruped` | 10,698 | 411 KB | head-body 0.87 m, shoulder 0.58 m, tail 0.36 m | Idle, Walk, Run, Eat, Look, Sit | Walk 0.44 m/s, Run 1.75 m/s |
| Grey wolf (*Canis lupus*) | `Mammals/grey-wolf.glb` | `quadruped` | 11,110 | 421 KB | head-body 1.30 m, shoulder 0.76 m, tail 0.40 m | Idle, Walk, Run, Eat, Look, Sit | Walk 0.67 m/s, Run 2.65 m/s |
| German shepherd (*Canis familiaris*) | `Mammals/german-shepherd.glb` | `quadruped` | 10,924 | 416 KB | head-body 1.00 m, shoulder 0.60 m, tail 0.40 m | Idle, Walk, Run, Eat, Look, Sit | Walk 0.50 m/s, Run 1.99 m/s |
| Siberian husky (*Canis familiaris*) | `Mammals/siberian-husky.glb` | `quadruped` | 10,704 | 412 KB | head-body 0.82 m, shoulder 0.55 m, tail 0.33 m | Idle, Walk, Run, Eat, Look, Sit | Walk 0.45 m/s, Run 1.76 m/s |
| Golden retriever (*Canis familiaris*) | `Mammals/golden-retriever.glb` | `quadruped` | 9,308 | 380 KB | head-body 0.98 m, shoulder 0.57 m, tail 0.38 m | Idle, Walk, Run, Eat, Look, Sit | Walk 0.50 m/s, Run 1.99 m/s |
| Dachshund (*Canis familiaris*) | `Mammals/dachshund.glb` | `quadruped` | 8,958 | 372 KB | head-body 0.60 m, shoulder 0.22 m, tail 0.20 m | Idle, Walk, Run, Eat, Look, Sit | Walk 0.30 m/s, Run 1.20 m/s |
| Domestic shorthair cat (*Felis catus*) | `Mammals/house-cat.glb` | `quadruped` | 11,874 | 471 KB | head-body 0.46 m, shoulder 0.24 m, tail 0.30 m | Idle, Walk, Run, Eat, Look, Sit | Walk 0.28 m/s, Run 1.10 m/s |
| Eurasian lynx (*Lynx lynx*) | `Mammals/lynx.glb` | `quadruped` | 11,182 | 449 KB | head-body 0.90 m, shoulder 0.65 m, tail 0.18 m | Idle, Walk, Run, Eat, Look, Sit | Walk 0.55 m/s, Run 2.18 m/s |
| Cheetah (*Acinonyx jubatus*) | `Mammals/cheetah.glb` | `quadruped` | 11,404 | 476 KB | head-body 1.30 m, shoulder 0.80 m, tail 0.70 m | Idle, Walk, Run, Eat, Look, Sit | Walk 0.77 m/s, Run 2.57 m/s |
| African leopard (*Panthera pardus pardus*) | `Mammals/leopard.glb` | `quadruped` | 10,988 | 476 KB | head-body 1.37 m, shoulder 0.63 m, tail 0.84 m | Idle, Walk, Run, Eat, Look, Sit | Walk 0.78 m/s, Run 2.61 m/s |
| African lion (*Panthera leo*) | `Mammals/lion.glb` | `quadruped` | 11,578 | 431 KB | head-body 1.95 m, shoulder 1.20 m, tail 0.88 m | Idle, Walk, Run, Eat, Look, Sit | Walk 1.09 m/s, Run 3.44 m/s |
| African lioness (*Panthera leo*) | `Mammals/lioness.glb` | `quadruped` | 10,816 | 415 KB | head-body 1.72 m, shoulder 1.10 m, tail 0.80 m | Idle, Walk, Run, Eat, Look, Sit | Walk 0.98 m/s, Run 3.27 m/s |
| Bengal tiger (*Panthera tigris tigris*) | `Mammals/tiger.glb` | `quadruped` | 11,882 | 480 KB | head-body 1.85 m, shoulder 1.00 m, tail 0.95 m | Idle, Walk, Run, Eat, Look, Sit | Walk 1.02 m/s, Run 3.42 m/s |
| Jaguar (*Panthera onca*) | `Mammals/jaguar.glb` | `quadruped` | 10,956 | 496 KB | head-body 1.50 m, shoulder 0.69 m, tail 0.60 m | Idle, Walk, Run, Eat, Look, Sit | Walk 0.83 m/s, Run 2.77 m/s |
| Rock dove (*Columba livia*) | `Birds/pigeon.glb` | `bird` | 10,128 | 315 KB | length 0.33 m, wingspan 0.65 m | Idle, Walk, Peck, Fly, Glide | Walk 0.25 m/s |
| European robin (*Erithacus rubecula*) | `Birds/robin.glb` | `bird` | 8,936 | 291 KB | length 0.135 m, wingspan 0.21 m | Idle, Hop, Peck, Fly, Glide | Hop 0.11 m/s |
| House sparrow (*Passer domesticus*) | `Birds/sparrow.glb` | `bird` | 10,709 | 343 KB | length 0.16 m, wingspan 0.22 m | Idle, Hop, Peck, Fly, Glide | Hop 0.12 m/s |
| Blue jay (*Cyanocitta cristata*) | `Birds/blue-jay.glb` | `bird` | 10,846 | 349 KB | length 0.26 m, wingspan 0.39 m | Idle, Hop, Peck, Fly, Glide | Hop 0.20 m/s |
| Northern cardinal (*Cardinalis cardinalis*) | `Birds/cardinal.glb` | `bird` | 7,946 | 268 KB | length 0.22 m, wingspan 0.28 m | Idle, Hop, Peck, Fly, Glide | Hop 0.17 m/s |
| Carrion crow (*Corvus corone*) | `Birds/crow.glb` | `bird` | 7,330 | 256 KB | length 0.50 m, wingspan 0.92 m | Idle, Walk, Peck, Fly, Glide | Walk 0.34 m/s |
| Common kingfisher (*Alcedo atthis*) | `Birds/kingfisher.glb` | `bird` | 9,466 | 302 KB | length 0.16 m, wingspan 0.25 m | Idle, Hop, Peck, Fly, Glide | Hop 0.14 m/s |
| Great spotted woodpecker (*Dendrocopos major*) | `Birds/woodpecker.glb` | `bird` | 11,834 | 365 KB | length 0.22 m, wingspan 0.37 m | Idle, Hop, Peck, Fly, Glide | Hop 0.17 m/s |
| African grey parrot (*Psittacus erithacus*) | `Birds/parrot.glb` | `bird` | 8,230 | 275 KB | length 0.33 m, wingspan 0.49 m | Idle, Walk, Peck, Fly, Glide | Walk 0.26 m/s |
| Scarlet macaw (*Ara macao*) | `Birds/macaw.glb` | `bird` | 9,794 | 311 KB | length 0.86 m, wingspan 1.03 m | Idle, Walk, Peck, Fly, Glide | Walk 0.51 m/s |
| Sulphur-crested cockatoo (*Cacatua galerita*) | `Birds/cockatoo.glb` | `bird` | 9,592 | 306 KB | length 0.50 m, wingspan 1.03 m | Idle, Walk, Peck, Fly, Glide | Walk 0.39 m/s |
| Toco toucan (*Ramphastos toco*) | `Birds/toucan.glb` | `bird` | 11,854 | 355 KB | length 0.58 m, wingspan 0.74 m | Idle, Hop, Peck, Fly, Glide | Hop 0.39 m/s |
| Barn owl (*Tyto alba*) | `Birds/owl.glb` | `bird` | 10,678 | 335 KB | length 0.34 m, wingspan 0.88 m | Idle, Walk, Peck, Fly, Glide | Walk 0.30 m/s |
| Ocellaris clownfish (*Amphiprion ocellaris*) | `Fish/clownfish.glb` | `fish` | 11,414 | 296 KB | total length 0.08 m | Swim, Idle, Dart | Swim 0.095 m/s |
| Common goldfish (*Carassius auratus*) | `Fish/goldfish.glb` | `fish` | 8,818 | 237 KB | total length 0.17 m | Swim, Idle, Dart | Swim 0.228 m/s |
| Kohaku koi (*Cyprinus rubrofuscus*) | `Fish/koi.glb` | `fish` | 9,478 | 251 KB | total length 0.60 m | Swim, Idle, Dart | Swim 0.669 m/s |
| Atlantic salmon (*Salmo salar*) | `Fish/salmon.glb` | `fish` | 7,662 | 218 KB | total length 0.74 m | Swim, Idle, Dart | Swim 1.015 m/s |
| Rainbow trout (*Oncorhynchus mykiss*) | `Fish/trout.glb` | `fish` | 11,124 | 294 KB | total length 0.50 m | Swim, Idle, Dart | Swim 0.716 m/s |
| Channel catfish (*Ictalurus punctatus*) | `Fish/catfish.glb` | `fish` | 11,598 | 302 KB | total length 0.50 m | Swim, Idle, Dart | Swim 0.741 m/s |
| Red-bellied piranha (*Pygocentrus nattereri*) | `Fish/piranha.glb` | `fish` | 10,540 | 276 KB | total length 0.25 m | Swim, Idle, Dart | Swim 0.283 m/s |
| Atlantic bluefin tuna (*Thunnus thynnus*) | `Fish/tuna.glb` | `fish` | 7,710 | 219 KB | total length 2.25 m | Swim, Idle, Dart | Swim 3.182 m/s |
| Great barracuda (*Sphyraena barracuda*) | `Fish/barracuda.glb` | `fish` | 11,520 | 305 KB | total length 0.80 m | Swim, Idle, Dart | Swim 1.185 m/s |
| Western honey bee (*Apis mellifera*) | `Insects and Arachnids/honeybee.glb` | `arthropod` | 10,854 | 365 KB | body 12.5 mm, wingspan 18 mm | Idle, Walk, Fly, Sting | Walk 0.0075 m/s |
| European garden spider (*Araneus diadematus*) | `Insects and Arachnids/garden-spider.glb` | `arthropod` | 11,588 | 348 KB | body 13 mm, leg span 35 mm | Idle, Walk, Bite | Walk 0.010 m/s |
| Sally Lightfoot crab (*Grapsus grapsus*) | `Crustaceans/crab.glb` | `arthropod` | 11,876 | 391 KB | carapace 60 mm | Idle, Walk, Pinch | Walk 0.063 m/s, sideways |
| Green iguana (*Iguana iguana*) | `Reptiles/green-iguana.glb` | `sprawler` | 11,838 | 383 KB | snout-vent 0.36 m, tail 1.05 m | Idle, Walk, Run, Look | Walk 0.22 m/s, Run 0.85 m/s |
| Green sea turtle (*Chelonia mydas*) | `Reptiles/sea-turtle.glb` | `sprawler` (shell, swimmer) | 11,854 | 332 KB | carapace 0.95 m | Idle, Walk, Look, Swim | Walk (crawl) 0.08 m/s, Swim 0.55 m/s |
| Common bottlenose dolphin (*Tursiops truncatus*) | `Mammals/bottlenose-dolphin.glb` | `marine-mammal` | 9,716 | 256 KB | length 3.0 m (beak tip to fluke notch) | Swim, Idle, Breach | Swim 2.29 m/s, Breach 5.0 m/s |
| Common octopus (*Octopus vulgaris*) | `Molluscs and Others/octopus.glb` | `soft-body` | 11,596 | 449 KB | length 0.60 m (mantle plus arms), arm span 0.90 m | Idle, Swim, Crawl | Crawl 0.05 m/s, Swim (jet) 0.40 m/s |
| King cobra (*Ophiophagus hannah*) | `Reptiles/king-cobra.glb` | `limbless` (hood) | 11,444 | 409 KB | length 3.6 m along the body | Slither, Idle, Strike | Slither 0.80 m/s |
| Common chimpanzee (*Pan troglodytes*) | `Mammals/chimpanzee.glb` | `upright` | 11,772 | 361 KB | head-body 0.78 m (lips to rump) | Idle, Walk, Sit, Look | Walk (knuckle-walk) 0.24 m/s |
| Common frog (*Rana temporaria*) | `Amphibians/frog.glb` | `hopper` | 11,790 | 317 KB | snout-vent 0.08 m | Idle, Hop, Croak, Swim | Hop 0.43 m/s (0.26 m a hop), Swim 0.09 m/s |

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
- The arctic fox, fennec fox, coyote, grey wolf, German shepherd, Siberian husky, golden retriever, dachshund,
  house cat, Eurasian lynx, cheetah, African leopard, African lion, African lioness, Bengal tiger and jaguar are
  presets of the same generator with the same 33 bones: only the bone positions, the shape and the colours differ.
- The golden retriever and dachshund have drop ears: `ear.L/R` point down and the ears hang flat against the
  cheeks. The dachshund's trunk is stretched between its legs, which stay short.
- The cats' spots, rosettes, tabby stripes and tail rings are inlays: thin pieces laid just off the body in the
  same mesh, skinned like the surface under them, so their edges stay round and clean. Their noses are inlaid pads
  too. The lynx has ear tufts on `ear.L/R` and a ruff down each side of the jaw. The cheetah and leopard run with a
  shorter stride (`run_stride` 0.85), so their Run is slower than the others' for their size.
- The Siberian husky's eyes have an ice-blue iris round a black pupil (`iris`).
- The big cats (lion, lioness, tiger, jaguar) have short round ears (`ear_round`) and run with a shorter stride
  (`run_stride` 0.85, the lion 0.8). The lion's mane (`mane`, `mane_ring`, `mane_bib`) is one smooth shape: a ring
  round the face, a mass over the neck to the shoulders and a bib down the chest, skinned along `chest`, `neck.1`,
  `neck.2` and `head`. The lion and lioness have a dark tuft on the tail tip (`tail_tuft`). The lion bows deeper
  in `Eat` (its front legs fold further) so its face stays in front of the mane.
- The tiger's stripes are inlaid bands that swell in the middle and taper to points, some paired or forked. The
  jaguar's rosettes are broken rings of three to five black arcs round a darker tan middle with one to three
  dots; its head, legs, shoulders and haunches have solid spots.

### `bird`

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
- The other birds (robin, sparrow, blue jay, cardinal, crow, kingfisher, woodpecker, parrot, macaw, cockatoo, toucan, owl) fold differently: the inner wing is shaped to the flank, and the
  primaries go inside the body, except the first, which lies on the flank as the wing's back tip. Spread, they join into
  the same kind of wing as above. The sparrow's tail is one notched fan, skinned across `tail.2` and `tail.L/R`.
- The woodpecker, parrot, macaw, cockatoo and toucan have two toes forward and two back, on the same single `toe`
  bone. Hooked and curved bills (parrot, crow, macaw, cockatoo, toucan, owl) are bent tubes; the halves still ride
  on `beak.upper` and `beak.lower`, also where a bill has two colours or painted marks (macaw, toucan).
- In the macaw, cockatoo and owl all five primaries go inside the folded body, with no back tip. The cockatoo's
  crest (three moulded feathers) and the owl's face rim ride on the head; the owl's feathered legs on its leg bones.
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
- Goldfish and koi have one dorsal fin (`dorsal.1`, no `dorsal.2`). Salmon and trout have `spine.1` to `spine.8`,
  one dorsal fin, and an adipose fin with no bone of its own: it rides the spine. The koi's barbels ride `head`.
- The catfish has `spine.1` to `spine.8`; its adipose fin and long anal fin ride the spine (no `anal` bone), and its
  eight barbels ride `head`. The piranha has `spine.1` to `spine.6` and an adipose fin; its two teeth ride `jaw`.
- The tuna has `spine.1` to `spine.8`. Its folded first dorsal fin and its twelve finlets ride the spine (no
  `dorsal.1` bone); it has `dorsal.2`, and `keel.L` and `keel.R` on `spine.8`. The barracuda has `spine.1` to
  `spine.8` and two dorsal fins, `dorsal.1` and `dorsal.2`.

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

### `sprawler` (green iguana, green sea turtle)

- Bones: `root`, `hips` (the pelvis), `spine.1` to `spine.N` (4 for the iguana; none for turtles, whose spine is fused
  to the shell), `chest` (the shoulders), `neck.1`, `neck.2`, `head`, `jaw`, `dewlap` (lizards that have one),
  `tail.1` to `tail.K` (10 for the iguana, 2 for the sea turtle); front legs `upperarm`, `forearm`, `frontfoot`,
  `fronttoe`; hind legs `thigh`, `shin`, `hindfoot`, `hindtoe`; each leg `.L` and `.R`. 38 bones for the iguana, 26
  for the sea turtle.
- The legs sprawl: the upper arm and thigh stick out sideways, the elbows and knees are out and up, and the forearms
  and shins come down to feet planted flat. A planted foot keeps its own orientation, so its long toes never tip.
- Lizards: the body, neck, head, dewlap, legs and tail are one smooth skin. Each foot (a palm on the foot bone and five
  long toes on the toe bone) and each soft spine of the dorsal crest (rigid on the bone under its base) is meshed on
  its own, so they never fuse with the body.
- Turtles (option `shell`): the shell, carapace and plastron, rides rigidly on `chest`, with grooves and painted seams
  between its plates. Each flipper is a flat paddle bound along its four bones: `upperarm` (or `thigh`) lies inside
  the shell, `forearm` (or `shin`) is the paddle's root, `frontfoot` and `fronttoe` (or `hindfoot` and `hindtoe`) its
  blade and tip.
- `hips` is the only bone that moves (translates) as well as turns; every other bone only rotates.

### `marine-mammal` (bottlenose dolphin)

- Bones: `root`, `spine.1` to `spine.7` (the body from behind the head to the flukes, front to back; closer together
  in the tail stock, which does the bending), `head` (forward from the front of `spine.1` to the tip of the beak),
  `jaw`, `flukes`, `flipper.L/R`. 13 bones.
- `spine.1` is the only bone that moves (translates) as well as turns; every other bone only rotates. The origin is
  in the middle of the body.
- Each flipper is hinged where it leaves the body. Its moves are a sweep about the body's surface normal at the hinge
  (the root slides round the body, so it swings back along it without passing into it), a lift away from the belly and
  a feather about its own span, each kept inside limits measured by sweeping the flipper against the body.
- The model sheet shows the dolphin as a toy resting on a table, its tail drooping onto it; the plan's pose is straight
  and level, so behind the dorsal fin the body is lifted back onto its axis: deepest just behind the eyes and flippers,
  the back and belly then run in long, nearly straight lines into a thick tail stock that flows into the flukes.
- The head is one smooth moulded surface: the beak joins the melon with a crisp crease, and the lower jaw flows into
  the throat. The mouth is a painted line, nearly straight, curving up gently at its back end.
- Other marine mammals will use the same names: whales and the manatee the dolphin's set (the manatee's paddle on
  `flukes`); seals, sea lions, the walrus and the sea otter add neck bones, arm bones above `flipper.L/R` and hind
  flippers.

### `soft-body` (common octopus)

- Bones: `root`, `body` (the hub: the crown under the head, where the arms leave it), `head` (eyes and the base of the
  siphon), `mantle`, `siphon`, and `arm.<n>.<k>.L/.R` for the eight arms, numbered 1 to 4 from the front on each side
  as cephalopod biologists do, with 9 bones each from the base (`k` = 1) to the tip (`k` = 9). 77 bones.
- `body` is the only bone that moves (translates) as well as turns. `mantle` also scales: it breathes, and squeezes
  for the jet, so it has no children. Every other bone only rotates. The origin is on the floor under the crown.
- Each arm's bones are chained base to tip and lie along the arm's rest curve: flat on the floor with a gentle sideways
  S, the tip curling up and back. Bend an arm by turning its bones; the skin blends smoothly across every joint.
- The head, mantle, siphon, the web between the arm bases and the first 9.5 cm of each arm are one moulded surface, so
  the arms grow out of the body. Past that, each arm is its own smooth tapered tube stitched on without a seam; its
  pale underside is painted along the tube, and two staggered rows of round suckers ride on it.
- One short siphon sits under the left eye. Round light spots lie on the mantle only, as the model sheet draws them.
  There is no mouth or face on the head.
- The arms are smooth, not the bead-like flexi segments of the model sheet, and long, as the plan's measurements set
  them (about 2.4 times the mantle), not the sheet's short toy arms.
- The other soft bodies will use the same names: the squid and cuttlefish add two `tentacle` chains, the starfish has
  five `arm.<n>` chains without `.L/.R`, the jellyfish and sea anemone a ring of tentacle chains under a `mantle` bell
  or on a column, and the snail and slug a `foot.1` to `foot.N` chain under the `mantle` (the snail's `shell` rigid on
  it).

### `limbless` (king cobra)

- Bones: `root`, then one long chain: `spine.1` to `spine.23` and `tail.1` to `tail.12` (behind the vent), front to
  back, and `neck.1` (at `spine.1`) to `neck.4` (behind the head), `head`, `jaw`, `tongue`. Hooded snakes add
  `hood.up.1-3` and `hood.low.1-3`, `.L` and `.R`, each riding on the neck bone it lies along. 55 bones.
- The body behind the neck is a string of rigid beads, one per bone, like the segments of an articulated toy, each
  with its pale belly and chevron band. Bead lengths follow the body's width, so the tail's beads are short.
- The head and neck are one smooth, closed surface, a tube of rings from the tip of the snout to a rounded end
  inside the first bead. The head plates are outlined in black and the neck's chevrons painted on.
- The hood is the neck itself: folded, a plain round neck no wider than the head. Opening it, each side's upper hood
  bone turns the top of the neck up and out and the lower one the bottom down and out, so each ring flattens into a
  wide, thin shield with the neck inside it, widest a third of the way down; pale in front, olive with chevrons
  behind.
- `spine.1` is the only bone that moves (translates) as well as turns; every other bone only rotates.

### `upright` (chimpanzee)

- Bones: `root`, `hips`, `spine.1`, `spine.2`, `chest`, `neck.1`, `neck.2`, `head`, `jaw`, `ear.L/R`, `tail.1` to
  `tail.K` (none for the chimpanzee); arms `shoulder` (the clavicle), `upperarm`, `forearm`, `hand`, `fingers.1`,
  `fingers.2`, `thumb`; legs `thigh`, `shin`, `foot`, `toes`, `bigtoe`; each limb bone `.L` and `.R`. 35 bones.
- On all fours the chimpanzee stands on the knuckles of its curled fingers (`fingers.2` is the planted bone) and
  on flat feet (`toes`), the shoulders above the hips and the back sloping down to the rump. Planted hands and feet
  keep their own orientation.
- `hips` and `neck.1` are the only bones that move (translate) as well as turn: `neck.1` lifts in `Sit`, so the neck
  lengthens and the big head clears the shoulders. Every other bone only rotates.
- The body, head and face are one smooth skin with the face's skin colour painted on: its edge is one smooth curve,
  two arches over the brows, down the cheeks and under the jaw. The ears, hands and feet are meshed on their own;
  each hand and foot wears a short skin-coloured cuff over the end of the black limb, so the line between hair and
  skin is crisp. The skin above each shoulder joint follows the shoulder bone, not the upper arm.
- Other upright animals will use the same names: apes and monkeys the chimpanzee's set, with `tail.1` to `tail.K`
  for the monkeys and the lemur; the kangaroo, meerkat, koala and sloth the same limbs with their own hands and feet.

### `hopper` (common frog)

- Bones: `root`, `hips`, `spine.1`, `chest`, `head`, `jaw`, `throat` (under the chin, a child of `jaw`), and four
  bones a leg: `upperarm`, `forearm`, `frontfoot`, `fronttoe` in front and `thigh`, `shin`, `hindfoot`, `hindtoe`
  behind, each `.L/.R`. 23 bones.
- `hips` is the only bone that moves (translates) as well as turns; `throat` also scales, to blow up the pouch. Every
  other bone only rotates. The origin is on the floor under the body.
- The rest pose is the model sheet's compact crouch: the trunk tilted 40 degrees nose up with the back rising over the
  hips, the head level, the front legs propped straight under the chest, and the back legs folded in a Z (the thick
  thigh along the flank, the shin folded back over it, the long webbed foot forward beside the body).
- The trunk, head, jaw, eye sockets and the two ridges along the back are one moulded surface. Each leg is separate
  pieces that meet at ball joints (hip, knee and ankle behind; shoulder, elbow and wrist in front); the thigh and shin
  are plain ring tubes whose dark bars fall between rings, so they cost no triangles.
- The glossy black eyes sit in sockets: the lower half sunk into the head, a lid over the top. A round eardrum sits in
  the dark mask behind each eye. The lip line is the edge of the cream along the jaw, with no dark mouth line. The skin
  is satin, not the glossy vinyl of the other animals, so no white patch of light sits on the back.
- The other hoppers (toad, tree frog, poison dart frog, bullfrog) will use the same names.

## Animations

Clips at 30 fps. They play in place, with no root motion: move and turn the animal yourself.

### `quadruped`

| Clip | Length | Loops | Motion |
|---|---|---|---|
| `Idle` | 4.0 s | yes | Breathing, a slow tail sway, an ear flick on each side, small head moves |
| `Walk` | 0.8 s | yes | Lateral-sequence walk (left hind, left fore, right hind, right fore); planted paws move back at the animal's Walk speed (table above; red fox 0.38 m/s) |
| `Run` | 0.4 s | yes | Gallop with the spine flexing and a flight phase; planted paws move back at the animal's Run speed (red fox 1.50 m/s) |
| `Eat` | 3.2 s | no | Bows down until the nose reaches the ground, nibbles, looks up again |
| `Look` | 3.0 s | no | Turns its head to its left, then to its right, then back |
| `Sit` | 4.0 s | no | Sits down (the body tips back as far as the animal's legs allow, the hind paws step in and fold down, the tail curls round), holds, stands up |

Move the animal at a gait's ground speed (times any scale you apply) and its planted feet won't slide.
No vertex goes more than 5 mm under the floor at any moment of any clip (checked at 120 Hz).
In the dogs' `Eat` the bow stops before the chest or chin would reach the floor; the dachshund bows only a
little and lowers its head on its neck. The dogs' sitting hocks lie on the floor.

Every clip except the two gaits starts and ends exactly in the rest pose, the animal's natural standing stance. A
walk or run cycle can't have all four feet on their rest spots at once, so `Walk` and `Run` instead start and end on
the same frame of the cycle and loop seamlessly. Cross-fade into and out of them, as you would with any gait.

### `bird`

| Clip | Length | Loops | Motion |
|---|---|---|---|
| `Idle` | 4.0 s | yes | Breathing, quick looks to each side with the head tilted, a tail flick and a wing shuffle |
| `Walk` | 0.6 s | yes | Pigeon, crow, parrot, macaw, cockatoo and owl: walk with the head-bob (the head holds still while the body walks under it, then thrusts forward, once per step); planted feet move back at the ground speed in the table above |
| `Hop` | 0.4 s | yes | The other birds, in place of `Walk`: a hop on both feet with a small wing lift; planted feet move back at the ground speed in the table above |
| `Peck` | 2.4 s | no | Leans forward over its planted feet, pecks the ground three times (the bill touches it), stands up again |
| `Fly` | 0.3 s | yes | Flapping flight with the feet tucked: a full downstroke, then an upstroke with the wrist flexed and the primaries swept back |
| `Glide` | 2.0 s | yes | Wings spread to the full wingspan, tail fanned, banking gently one way and the other, feet tucked |

`Idle` and `Peck` start and end exactly in the rest pose. `Walk`, `Hop`, `Fly` and `Glide` loop on themselves instead (a
bird in the air can't start from its standing pose); cross-fade into and out of them. `Fly` and `Glide` keep the
bird at its standing height: lift it into the air yourself.

### `fish`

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

### `arthropod`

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

### `sprawler`

| Clip | Length | Loops | Motion |
|---|---|---|---|
| `Idle` | 4.0 s | yes | Iguana: breathing, a slow look round, the head-bob display (three quick bobs with the dewlap spread), the tail tip swaying. Sea turtle: two slow breaths that lift the head, a look round |
| `Walk` | iguana 0.9 s, sea turtle 2.4 s | yes | Iguana: diagonal pairs of legs (each hind foot lands a frame before its fore foot) while the trunk bends from side to side in a standing wave, the shoulders and hips turning opposite ways, and the tail follows it in an S; planted feet move back at 0.22 m/s. Sea turtle: the green turtle's crawl on land: both front flippers reach forward together and pull while both hind flippers push, the body surges forward, then rests on its plastron while the flippers come forward again; planted flippers move back at 0.08 m/s |
| `Run` | 0.4 s | yes | Lizards: a fast trot with a bigger body wave and the tail lifted off the floor near its base; planted feet move back at 0.85 m/s |
| `Look` | 3.0 s | no | Turns its head to its left, then to its right, then back. The sea turtle draws its neck back a little between the two looks: a sea turtle cannot pull its head into its shell |
| `Swim` | 1.8 s | yes | Swimmers. Sea turtle: the flying stroke: both front flippers beat down and back with the leading edge pitched down, then up and forward pitched up; the hind flippers trail as rudders with small steering strokes; 0.55 m/s |

Move the animal at a gait's ground speed (times any scale you apply) and its planted feet won't slide. The sea
turtle's crawl surges: its body speeds up and stops again within each stroke, so move the model at the steady 0.08
m/s and the clip does the surging. `Swim` holds the turtle about 24 cm above its resting height, so the bottom of
the downstroke clears the floor; in water, place it where you like. `Idle` and `Look` start and end in the rest pose;
`Walk`, `Run` and `Swim` close on themselves. In no frame of any clip does anything go under the floor, a flipper or
the head into the shell, or the tail into a hind leg.

### `marine-mammal`

| Clip | Length | Loops | Motion |
|---|---|---|---|
| `Swim` | 1.0 s | yes | The flukes beat up and down (never side to side): a wave runs down the body, least just behind the head and growing through the tail stock, the flukes tilting most mid-stroke; the front takes the recoil, the flippers hold close and steer; cruising speed 2.29 m/s |
| `Idle` | 4.0 s | yes | Hovers under the surface: two slow, gentle fluke strokes, a slow look to each side (head turn and a roll that lifts the other eye), the flippers sculling in turn, a small bob |
| `Breach` | 3.0 s | no | Two hard strokes from a slight dip, a steep climb, a leap (the centre of mass flies a true parabola 1.6 m high while the body turns to follow its path, flippers swept back), re-entry head first, a dive under and a gentle stroke back up |

Move the dolphin forward at the Swim speed (times any scale you apply) while `Swim` plays; the speed comes from the
fluke beat at a Strouhal number of 0.27, the mean measured for toothed whales. `Breach` rises and falls in the clip
but plays in place forward: move the dolphin forward at 5 m/s while it plays, and the leap is a true parabola.
`Idle` and `Breach` start and end in the rest pose; `Swim` closes on itself like a gait. No flipper or fluke passes
into the body in any frame (checked on the exported file).

### `soft-body`

| Clip | Length | Loops | Motion |
|---|---|---|---|
| `Idle` | 4.0 s | yes | Rests on the seabed breathing: the mantle swells and eases twice, the body lifts a hair with each breath, the siphon puffs, every arm tip curls and uncurls slowly in its own time, and one front arm lifts its tip to feel about |
| `Swim` | 1.2 s | yes | A jet, mantle first, held 0.22 m above the floor: each cycle the mantle squeezes and the arms sweep back together into a bundle trailing behind the head (the push, with a small surge forward), then the mantle refills as the arms open out again; one push per cycle; speed 0.40 m/s |
| `Crawl` | 1.6 s | yes | The arms step in two alternating groups of four round the crown, so a lifted arm's neighbours are down: each lifts with its tip curling, reaches, sets a stretch of itself on the floor and grips there without sliding while the body glides on over it, the front arms drawing in and the rear arms pushing out as they straighten (the part between the grip and the body arches and curves sideways to take up the length); speed 0.05 m/s |

Move the octopus forward at the Crawl speed (times any scale you apply) while `Crawl` plays: each arm's planted stretch
then stays fixed on the ground. During `Swim` move it mantle first at the Swim speed. Both speeds are estimates: no
measured figures were found. `Idle` starts and ends in the rest pose; `Swim` and `Crawl` close on themselves like
gaits. No arm sinks into the floor, passes through another arm or goes into the head or mantle in any frame (checked
on the exported file).

### `limbless`

| Clip | Length | Loops | Motion |
|---|---|---|---|
| `Slither` | 2.0 s | yes | Serpentine: the body follows one fixed wavy track, the head leading, every bead sliding along its own length with no sideways slip; 0.80 m/s |
| `Idle` | 5.0 s | yes | Lies in its S: the head lifts a little and looks round, two tongue flicks, two slow breaths that flare the hood a little |
| `Strike` | 3.6 s | no | Hooded snakes: rears the front third up off the ground in a smooth curve, spreads the hood, sways, lunges forward with the mouth closed (a bluff strike) and back, then lowers itself and folds the hood |

Move the snake forward at 0.80 m/s (times any scale you apply) while `Slither` plays and its beads won't slide
sideways. `Idle` and `Strike` start and end in the rest pose; `Slither` closes on itself. In no frame of any clip
does a bead lying on the ground leave it, the body pass through itself or the hood into the body.

### `upright`

| Clip | Length | Loops | Motion |
|---|---|---|---|
| `Idle` | 4.0 s | yes | Stands on its knuckles: two slow breaths, a small sway, a glance to one side, and the right hand lifts and sets down again |
| `Walk` | 0.93 s | yes | A knuckle-walk, the diagonal sequence of apes (left foot, right hand, right foot, left hand): hands land on their knuckles, feet flat with the heel peeling up at the end of the stance; the shoulders and hips ride over the planted limbs and the shoulders reach forward with each arm; planted knuckles and feet move back at 0.24 m/s |
| `Sit` | 4.5 s | no | Sits back on its rump: the hips drop and roll under, the back rises and rounds, the neck lifts the head so the face looks forward, the feet step forward with the knees up, and the hands walk in to rest on their knuckles just ahead of the feet; it holds, breathing, then stands up the same way |
| `Look` | 3.0 s | no | Turns its head, with its shoulders a little, to its left, then to its right, then back |

Move the chimpanzee forward at the Walk speed (times any scale you apply) while `Walk` plays and its planted hands and
feet won't slide. `Idle`, `Sit` and `Look` start and end in the rest pose; `Walk` closes on itself. In no frame of any
clip does anything go under the floor or one part pass into another (checked on the exported file).

### `hopper`

| Clip | Length | Loops | Motion |
|---|---|---|---|
| `Idle` | 4.0 s | yes | The crouch held with every foot planted: slow breathing, a quick flutter of the throat, a small tilt and turn of the head |
| `Hop` | 0.6 s | yes | One hop, in place: the back legs unfold fast (in 0.13 s) into a straight line behind as the feet roll over their toe tips, the body flies forward and up in an arc, the front feet reach forward and land first (0.37 s), then the back legs fold in again (0.43 s) as it settles into the crouch; 0.26 m a hop, speed 0.43 m/s |
| `Croak` | 2.4 s | no | Two croaks: the throat under the chin swells into a round pale pouch about twice its size and goes down again; the mouth stays shut and the body keeps still apart from a small lift of the chest |
| `Swim` | 1.0 s | yes | A frog kick with the body level and raised 12 mm off the floor: both back legs fold (the feet drawn up by the rump, turned out), spread wide, then drive back straight together and glide; the front legs stay tucked back along the body; speed 0.09 m/s |

Move the frog forward at the Hop speed (times any scale you apply) while `Hop` plays: each planted foot then stays
fixed on the ground. During `Swim` move it at the Swim speed. `Idle`, `Hop` and `Croak` start and end in the rest
crouch; `Swim` closes on itself like a gait. No leg goes into the body in any frame, and no point sinks more than 3 mm
under the floor at any moment, sampled 120 times a second between the 30 fps keys as engines blend them (checked on
the exported file).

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
moving at the ground speed; for birds and sprawlers so far also the floor check: every frame of every clip skinned from
the file, no point more than 3 mm under the floor and planted feet within 3 mm of it; for sprawlers also that nothing
passes through the body: no flipper or head vertex into the shell, the tail clear of the hind legs, each hind foot
clear of its front foot; for marine mammals, that no flipper or fluke passes into the body in any frame and that
Swim beats up and down, not side to side, with a wave that grows toward the tail; for soft bodies, that each arm's
planted stretch stays on the floor and that no arm passes through another arm or into the head and mantle in any frame;
for the `limbless` generator, that every bead lying on the ground stays on it, that the beads slide along their own
length in `Slither`, that no part of the body passes through another and, for hooded snakes, that the folded hood keeps
the neck no wider than the head, that the spread hood is at least 1.35 times as wide as the head and that head, neck and
hood are one watertight surface; for hoppers, the floor check sampled 120 times a second as well, since engines blend
between the 30 fps keys, that no leg goes into the body, and that the back legs unfold fast, the front feet land first
and the body lies level in Swim) into
`build/.renders/<id>/checks.txt`, saves `build/.blend/<id>.blend`, and renders the
review sheet `build/.renders/<id>/review.jpg` and the gallery picture `<folder>/screenshots/<id>.jpg`. The fox builds
in about 6 seconds and renders in about 2 minutes on a CPU. The `arthropod` generator also skins the mesh in every
frame of every clip (`common/posecheck.py`) and checks that no vertex goes below the floor (3 mm, or 1% of the
animal's size if that is smaller), that planted feet sit on the floor during `Walk`, and that no piece sinks into a
body segment it clears at rest.

- `build/common/`: the shared kit. `shapes.py` (smooth signed-distance shapes meshed with OpenVDB and decimated),
  `patterns.py` (crisp-edged colour zones cut into the mesh), `materials.py`, `outline.py`, `rig.py` (armatures and
  skin weights), `anim.py` (FK, leg IK, gaits), `export.py`, `glbopt.py` (packs the file), `glbcheck.py` (the
  checks), `render.py` (Cycles review sheets and pictures), `loft.py` (a body lofted through cross-sections and fins
  as rounded plates, for swimmers), `refine.py` (splits triangles where a colour zone is narrower than they are,
  before `patterns.py` cuts it), `sheets.py` (finds the views on a model sheet whose animal has white markings),
  `pieces.py` (rigid pieces drawn in one pose and moved into another, flat blades cut from one outline for wings and
  fins, skinned positions of a posed `.glb`), `floorcheck.py` (nothing goes through the floor in any frame, planted
  feet stay on it), `beads.py` (flexi segments: closed lathes for legs, antennae and wings, chained along joints,
  with small raised decals for spots), `posecheck.py` (the `arthropod` floor and planted-feet checks on the skinned
  mesh in every frame), `lines.py` (lines narrower than the triangles, both edges cut exactly into the mesh: along
  the walls between hand-placed cells, such as a snake's head plates, or along a smooth field's zero line).
- A generator can add its own checks on the exported file with `extra_checks(path, model, report)`, which
  `build.py` calls after the standard checks.
- `build/plans/<generator>.py`: one generator per body plan, with a shape preset per species read off its model sheet.
  `sprawler.py` also paints lines narrower than its triangles (a turtle's scute seams and the pale outlines of its
  scales): each line's two edges are cut exactly into the mesh, then the triangles between them are painted.
- `build/species/<id>.json`: the species plans (sizes, pose, anatomy, colours).

## How they were made

Modelled, rigged and animated in Blender 5.2 by script, from generated model sheets (`build/.reference/`, not
committed) that guide the shapes and are never part of a model. No third-party model, texture or HDRI was used.
Pictures are Cycles renders on the CPU.

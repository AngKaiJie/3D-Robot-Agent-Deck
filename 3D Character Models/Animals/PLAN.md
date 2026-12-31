# Animals: build plan

Part of the [3D designs collection](../../README.md). The goal: as many rigged, animated animal models as possible,
of every kind, made the same way as the [Robot](../Robot/) characters. That means modelled, rigged and animated in
Blender by script, working from generated reference images, as the robots were built from generated paintings. The
images guide the modelling and are never part of a model. No third-party models, textures, HDRIs or image-to-3D
services are used. Each animal is exported as a self-contained `.glb` that the React app finds on its own.

**Status (2026-12-31): planned, not built.** The style is chosen: glossy vinyl designer toys (see
[The style](#the-style-glossy-vinyl-designer-toys)). Every animal has a plan in `build/species/` and a reference-image
prompt in `build/prompts/`. The style anchor is made, and so are all 209 model sheets: the fox and the 12 pilots that
test the body plans on 2026-12-30, the other 196 on 2026-12-31. Nothing is modelled yet, and Blender is not installed
on this machine yet (Step 0). On 2026-12-30 the dinosaurs, the pterosaur and the Ice Age mammals moved to a collection
of their own beside this one, [Dinosaurs](../Dinosaurs/PLAN.md), which now plans 56 prehistoric animals. This folder's
generators and prompt script build them too.

## How to get a lot of animals

Modelling each animal by hand does not scale to hundreds. Instead the work is split in two:

- **One generator per body plan.** A generator is a Blender Python script that builds the mesh, rig and animation
  clips for a whole family of animals from a set of numbers. For example, one quadruped generator makes a fox, a
  giraffe and an elephant, because they share a skeleton and gaits and differ mainly in proportions and parts.
- **One plan file per species** (`build/species/<id>.json`). It holds proportions (taken from real measurements),
  colours, pattern and optional parts (horns, antlers, trunk, tusks, mane, hump, shell, crest, fins).

Most of the work is in about ten generators. Once a generator works, each new species in its family is a plan plus
one review round. That is how the catalogue below reaches over 200 species.

## The style: glossy vinyl designer toys

Chosen on 2026-12-30 from the research in `reports/Open source 3D animal style gaps.md` (at the repo root). Free
animal models crowd into two styles, faceted low-poly and unrigged photoreal scans. No free, openly licensed, rigged set
of toon or toy animals was found, while paid cute and toon packs sell well.

- **Shapes:** smooth, rounded bodies built from simple forms, with chibi proportions: big heads, compact bodies,
  short limbs. Smooth shading, no facets.
- **Colour:** flat painted colour zones with crisp edges, like factory-painted vinyl. Markings (stripes, spots, a white
  chest) are simple shapes, not textures. No fur, feather or scale detail.
- **Finish:** glossy: low roughness with a clear coat (`KHR_materials_clearcoat`, which the robots already use), so
  every animal reads as a moulded toy.
- **Eyes:** big glossy black eyes with one highlight, friendly and calm.
- **Flexi segments:** animals with many legs, many arms or a long body (snakes, worms, caterpillars, insects, spiders,
  scorpions, crabs, lobsters, and the arms of octopus and squid) are built from rounded bead-like segments with small
  visible joints, like an articulated flexi toy. The whole set stays in one toy look.
- **To test at Gate 1, an optional toon outline:** a slightly larger copy of the body with flipped normals, as its own
  node that can be hidden or deleted, so engines with toon shading can show the animals as cartoons. It doubles the
  triangle count, so it goes into every model only if you approve it at Gate 1.

## The body plans

| # | Generator | Covers | Rig (main chains) | Clips |
|---|---|---|---|---|
| 1 | `quadruped` | dogs, cats, bears, hoofed animals, elephants, rodents, rabbits | spine ×4, neck ×2–6, head, jaw, ears, 4 legs (upper, lower, foot, toe), tail ×0–8; optional trunk chain | Idle, Walk, Run, Eat, Look, Sit; Hop for rabbits |
| 2 | `upright` | apes, monkeys, lemurs, kangaroos, meerkats, climbers (koala, sloth) | like `quadruped`, with arms and hands that grip, and a hip that stands upright | Idle, Walk (knuckle or two legs), Sit, Look; Hop for kangaroos |
| 3 | `bird` | perching birds, birds of prey, waterbirds, flightless birds; with options for bats and pterosaurs (membrane wings) and theropod dinosaurs (small arms, no wings) | spine, neck ×3–8, head, beak (upper, lower), wings (3 bones + feather groups), legs, tail fan | Idle, Walk or Hop, Peck, Fly (flap loop), Glide; Swim for waterbirds |
| 4 | `fish` | bony fish, sharks, rays, eels, seahorses | spine chain ×6–12 to the tail fin, jaw, pectoral, dorsal and pelvic fins | Swim, Idle (hover), Dart |
| 5 | `marine-mammal` | dolphins, whales, seals, sea lions, walruses, manatees | spine chain with a flat tail stroke (up and down, not side to side), flippers, jaw | Swim, Idle, Breach or Dive; Haul-out for seals |
| 6 | `sprawler` | lizards, crocodiles, salamanders, axolotls; turtles with the shell option | spine ×6, neck, head, jaw, 4 legs splayed out sideways, long tail ×6–10 | Idle, Walk (body wave), Run, Look; Swim for crocodiles and turtles |
| 7 | `limbless` | snakes, worms, caterpillars | one long chain ×20–40, head, jaw; optional cobra hood | Slither, Idle (coiled), Strike; Crawl for worms and caterpillars |
| 8 | `hopper` | frogs, toads | short spine, head, jaw, long folding back legs, short front legs | Idle, Hop, Croak (throat), Swim |
| 9 | `arthropod` | insects (6 legs), spiders and scorpions (8), crabs, lobsters and shrimp (10) | body segments, head, antennae, mandibles or pincers, N legs of 3–4 bones, wings and stinger as options | Idle, Walk (tripod or wave gait), Fly for winged insects, Pinch or Sting |
| 10 | `soft-body` | octopus, squid, jellyfish, snails, slugs, starfish, urchins | radial arm chains ×5–10, or a mantle plus a foot | Idle (drift), Swim (jet or pulse), Crawl |

Every rig follows the robots' conventions: clear bone names, `.L` meaning the animal's own left, and a `root` bone.
Soft bodies bend smoothly, so they use smooth skin weights, at most 4 bones per vertex (the glTF limit that every
engine supports). The flexi segments are each bound fully to one bone, as the robots' parts are, so they need no
weight painting and never stretch.

## The species catalogue

The pilot species of each generator is in **bold**: the first one built, which proves the generator works.

1. **Quadruped (62):** **red fox**, grey wolf, coyote, arctic fox, fennec fox, hyena, domestic dog (shepherd,
   retriever, dachshund, husky), house cat, lion (male and lioness), tiger, leopard, jaguar, cheetah, snow leopard,
   lynx, brown bear, polar bear, giant panda, red panda, raccoon, horse, zebra, donkey, cow, bull, bison, sheep, goat,
   pig, wild boar, deer, moose, reindeer, antelope, giraffe, camel, llama, African elephant, Asian elephant,
   rhinoceros, hippopotamus, rabbit, squirrel, mouse, rat, hamster, hedgehog, porcupine, skunk, badger, otter, beaver,
   capybara, armadillo, anteater, mole, ferret, opossum.
2. **Upright (10):** **chimpanzee**, gorilla, orangutan, macaque, baboon, ring-tailed lemur, kangaroo, meerkat,
   koala, sloth.
3. **Bird (39):** **pigeon**, sparrow, robin, cardinal, blue jay, crow, parrot, macaw, cockatoo, owl, bald eagle,
   hawk, falcon, vulture, seagull, albatross, duck, swan, goose, flamingo, heron, stork, pelican, toucan, hummingbird,
   kingfisher, woodpecker, chicken, rooster, turkey, peacock, ostrich, emu, kiwi, emperor penguin, puffin; with the
   membrane-wing option: fruit bat, vampire bat; and the dodo, extinct since the late 1600s.
4. **Fish (23):** **clownfish**, goldfish, koi, betta, angelfish, salmon, trout, tuna, swordfish, marlin, barracuda,
   piranha, catfish, pufferfish, lionfish, anglerfish, great white shark, hammerhead shark, whale shark, manta ray,
   stingray, eel, seahorse.
5. **Marine mammal (12):** **bottlenose dolphin**, orca, blue whale, humpback whale, sperm whale, narwhal, beluga,
   seal, sea lion, walrus, manatee, sea otter.
6. **Sprawler (17):** **green iguana**, gecko, chameleon, komodo dragon, monitor lizard, bearded dragon, frilled
   lizard, crocodile, alligator, gharial, salamander, axolotl, newt; with the shell option: **sea turtle**, tortoise,
   snapping turtle, box turtle.
7. **Limbless (6):** **king cobra**, python, rattlesnake, viper, earthworm, caterpillar.
8. **Hopper (5):** **frog**, toad, tree frog, poison dart frog, bullfrog.
9. **Arthropod (25):** **honeybee**, ant, wasp, bumblebee, monarch butterfly, moth, dragonfly, ladybug, stag beetle,
   rhinoceros beetle, grasshopper, praying mantis, housefly, firefly, cicada, **garden spider**, tarantula, jumping
   spider, scorpion, **crab**, hermit crab, lobster, shrimp, crayfish, horseshoe crab.
10. **Soft-body (10):** **octopus**, squid, cuttlefish, jellyfish, nautilus, snail, slug, starfish, sea urchin, sea
    anemone.
209 in all, plus 56 in [Dinosaurs](../Dinosaurs/PLAN.md): dinosaurs, pterosaurs, sea reptiles and other prehistoric
animals, built by the generators here. Every one is a generic real species. None is a copy of a named character,
mascot or a model from a game or film. The exact species behind each name (for example, "parrot" is the African grey
parrot) is in its plan, `build/species/<id>.json`.

## Steps

### Step 0. Set up (once)

1. Install Blender. The robots were built in Blender 5.2; use the current release.
   `winget install --id BlenderFoundation.Blender -e`
2. Check that it runs without a window, which is how the batch build runs:
   `blender --background --python-expr "import bpy; print(bpy.app.version_string)"`
3. Optional: the Blender MCP add-on, for live, interactive review in a Blender window (the robots were built through
   it). The batch build does not need it.
4. Add the review renders (`build/.renders/`) and the reference images (`build/.reference/`) of every collection
   (`3D Character Models/*/build/`) and Blender backup files (`*.blend1`) to `.gitignore`. Renders and
   references go in folders whose names start with a dot because the React app serves every picture in the repo and
   `npm run build` copies them all into the built site, but it skips dot folders. (Done on 2026-12-30.)

**Gate 0:** a test cube, built and exported by script, shows up in the React app.

### Step 1. Decide the look and the rules (with you)

1. **Style images.** The style is chosen (see [The style](#the-style-glossy-vinyl-designer-toys)). The first two
   prompts in `build/prompts.md` preview it. The first shows five animals from different body plans in a row: a fox,
   a macaw, a frog, an octopus and a stag beetle. Five body plans in one picture show whether the style works for
   feathers, smooth skin and flexi segments, not only fur. The second shows the fox as a model sheet. Both are made
   in Google Flow with Nano Banana 2.1.
2. You pick the best result, or ask for changes until it is right. It becomes the **style anchor**
   (`build/.reference/style.jpg`). Every later image prompt attaches it, so all the references share one look.
3. The other decisions:

| Decision | Options | Recommendation |
|---|---|---|
| Art style | Decided on 2026-12-30: glossy vinyl designer toys, with flexi segments | See [The style](#the-style-glossy-vinyl-designer-toys) |
| Scale | real size (ant about 1 cm, blue whale 25 m) or every animal resized to about 1 m | real size, 1 unit = 1 m, like the robots. The app already frames any size to fit the view. |
| Budget per file | triangles and kilobytes | 2,000–12,000 triangles and at most 500 KB. 200 animals × 500 KB is about 100 MB in git, which is still fine without Git LFS. |
| Clips | the lists in the body plan table, fewer, or more | the table's lists |
| Order | which families come first | the order of Step 3 |

**Gate 1:** the pilot fox built from its reference images and rendered from the same angles, beside them: front, ¾,
side and back, and its silhouette laid over a side-view outline drawn from real fox measurements. It is rendered once
plain and once with the toon outline under toon shading, so you can decide whether every model carries the outline.

**Rules for the reference images:**

- Every species gets one **model sheet**: the same animal four times in one image, as the fox's sheet showed works.
  Land animals get front, side, back and three-quarter views; swimmers, sprawlers, snakes, arthropods and soft bodies
  get a top view instead of the back view; anything that flies adds a top view with its wings spread; and a plan can
  add a view (the peacock's fanned train, the cobra's spread hood). That makes 209 sheets here and 8 in Dinosaurs,
  one generation each. Every sheet has a plain white background, the full body, even light, and no perspective on
  the flat views.
- The prompts are not written by hand. `build/make_prompts.py` builds each one from the animal's plan in
  `build/species/` plus the house rules, so every sheet asks for the same style, and writes them to `build/prompts/`, one
  file per generator, with a table of which sheets are made.
- The images decide the look: shapes, eyes and expression, colours, and where the pattern goes. Real measurements
  decide the anatomy: proportions, and how many legs, toes and wings. When they disagree, the measurements win,
  because image models often get legs and toes wrong and draw side and front views that do not match.
- Every animal is shown in its natural resting stance, never standing up like a cartoon character: a beetle low and
  flat with its legs splayed, a frog crouched, an octopus with its arms spread on the ground. That stance becomes the
  rest pose of its rig, the pose every clip starts and ends in, so the cuteness comes from proportions and eyes, not
  posture.
- I check every image before I use it, and ask for a new one when its anatomy is wrong.
- They are kept as `build/.reference/<id>/model-sheet.jpg`. Git ignores that folder, because the sheets are too big
  for the repo, and the React app skips it. The plans and prompts are committed, so the images can be made again. The
  guide lists them as generated images, with the model and date, as the Robot guide does for its paintings.
- Video tools like Flow are not used. Real animal gaits are well documented, and generated motion is often wrong.

### Step 2. Build the shared kit (`build/common/`)

Every generator uses these, so all the animals stay consistent and each fix reaches all of them:

- `shapes.py`: the building blocks: rounded bodies lofted along a curve with a changing cross-section, tapered limbs,
  heads built from snout length, skull width and jaw depth, chibi proportions applied on top of the real
  measurements, mirrored left and right, smooth normals; and the bead-like flexi segments with their joint gaps.
- `materials.py`: glossy vinyl in each colour of a species' palette (low roughness with a clear coat), a satin
  variant for horn, hoof, claw, beak and shell, and glossy eyes. glTF metallic-roughness plus
  `KHR_materials_clearcoat`; an engine without the extension still shows them, only less glossy.
- `patterns.py`: the painted colour zones: stripes (zebra, tiger), spots (leopard, cheetah, ladybug), patches
  (giraffe, cow), rosettes (jaguar), a lighter belly, wing bands. Each is a crisp-edged region of the mesh with its own
  material, so most animals need no textures at all. A zone too fine for the mesh is baked to a small WebP inside the
  `.glb`.
- `outline.py`: the optional toon outline shell, as its own node (Gate 1 decides whether it ships).
- `rig.py`: bone chains, IK for the legs, smooth weights from Blender's automatic weights, then cleaned up and limited
  to 4 bones per vertex; flexi segments bound fully to one bone each.
- `anim.py`: gaits worked out from the footfall order (walk, trot, gallop, tripod gait for insects), with feet planted
  by IK and keyed every frame so they do not slide; waves along chains (tails, snakes, fish, octopus arms); wing flaps
  and glides; one NLA track per clip.
- `export.py`: glTF 2.0 binary with the repo's settings: +Y up, the animal facing +Z, the origin on the floor under
  its body (in the middle of the body for swimmers), no cameras or lights, textures inside the file, no Draco.
- `render.py`: review sheets (turnaround and clip frames) and the gallery picture `screenshots/<name>.jpg`.
- `build.py`: the entry point.
  `blender --background --python build/build.py -- --species red-fox` (or `--plan quadruped`, or `--all`).

Done when: the test cube goes through export, checks and picture with one command.

### Step 3. Write the generators, one gate each

Order by how many species each one unlocks: `quadruped` (62), `bird` (39), `arthropod` (25), `fish` (23),
`sprawler` (17), `marine-mammal` (12), `upright` (10), `soft-body` (10), `limbless` (6), `hopper` (5). The Dinosaurs
species join the batches of the generator that builds them: five on `quadruped`, three on `bird`.

For each generator:

1. Write it, and build its pilot species from the pilot's reference images.
2. Render the review sheet: a turnaround from the same angles as the references, beside them, a frame from every
   clip, and the side-view outline from real measurements.
3. **Gate:** you review it. Fix it and render again until you approve it.
4. Build 3–5 more species that push its numbers to the edges (the longest neck, the shortest legs, the biggest and
   smallest body), so it is clear the generator bends without breaking.
5. Lock its bone names and clip names. Later species rely on them.

### Step 4. Fill in the species, in batches of about 10

For each species:

1. Its plan, `build/species/<id>.json` (written for all of them on 2026-12-30): the exact species, real measurements with
   their sources, its natural rest pose, the counts its anatomy must get right, its colour zones with hex values and
   the parts that are bead-segmented. Lessons from earlier batches go back into the plans, and `make_prompts.py`
   rebuilds the prompts from them.
2. Its model sheet, made from its prompt in `build/prompts/` just before the batch is built, and checked against its
   plan.

Build the batch, then review one contact sheet with every animal in the batch beside its ¾ reference, and the whole
batch side by side at true relative size.

### Step 5. Check every file automatically

- After each export, `export.py` checks the clip names and lengths, that every clip starts and ends in the same pose
  (so clips cross-fade cleanly), triangles and file size within budget, no external files, only allowed glTF
  extensions, the origin, the facing, and the size against the plan's real measurements (within 5 %).
- Walking and running feet do not slide: while a foot is planted, it moves back at exactly the ground speed written
  in the guide (as the robots' `Walk` does at 1.2 m/s).
- A test in `react/`, like `react/Robot Agent Deck/tests/deckAssets.test.mjs`, reads every `.glb` under `Animals/` and `Dinosaurs/`
  and checks the same rules, so a broken file fails `npm test`.

### Step 6. Show them in the app and document them

- The app already lists every `.glb` in the repo. Folders per animal class give it groups like
  "3D Character Models / Animals / Mammals". With 200 models the side list gets long, so add a search box to it
  (`react/src/App.tsx`).
- Write `README.md` in this folder, like [Robot's](../Robot/README.md): a table of every animal (file, triangles,
  size, clips), scale and axes, each body plan's bones and clips, and how to use them in three.js and React Three Fiber.
- Add Animals and Dinosaurs rows to "What's here" in the [root README](../../README.md).

### Step 7. Commit one batch at a time

After you approve a batch: its generator changes, plans, `.glb` files and pictures go in as one commit.

## Folder layout

```
3D Character Models/Animals/
  PLAN.md                this plan
  README.md              the guide, once there are animals to use (Step 6)
  build/                 everything that makes the models, committed so anyone can rebuild them
    build.py             entry point: --species, --plan or --all
    common/              shapes, materials, patterns, outline, rig, anim, export, render (Step 2)
    plans/               one generator per body plan: quadruped.py, bird.py, fish.py ...
    species/             one plan per species (red-fox.json, giraffe.json ...) and README.md, the plan format
    make_prompts.py      checks every plan, here and in Dinosaurs, and writes each collection's build/prompts/
    prompts.md           the style-preview prompts and fixes that made the style anchor
    prompts/             the model-sheet prompt for every species, one file per generator (generated)
    .reference/          style.jpg and <id>/model-sheet.jpg for each species (not committed)
    .renders/            review sheets (not committed; the app skips dot folders)
  Mammals/               red-fox.glb ... and screenshots/red-fox.jpg ...
  Birds/
  Fish/
  Reptiles/
  Amphibians/
  Insects and Arachnids/
  Crustaceans/
  Molluscs and Others/
```

Unlike the robots, whose Blender scripts were kept outside the repo, the build scripts here are committed, so the whole
collection can be rebuilt and changed with one command.

## What I need from you

1. Install Blender, or tell me to install it with `winget`.
2. The reference images. I have no image tool in this session, so there are two ways:
   - You make them in batches from the prompts in `build/prompts/`, attaching `style.jpg` to each, and save them where
     each prompt says.
   - Or, so you don't make them all by hand: put a Gemini API key in an environment variable on this machine (never in the
     chat), and I write a script that makes them all from the same prompts, with the style anchor attached.
3. The decisions in Step 1: the style anchor image, scale, budget, clips and order.
4. A review at each gate. Nothing is committed until you approve it.

## Limits to know about

- The look is a toy by design: no strands of fur or feathers, and markings are painted shapes, not real textures.
- Flexi segments move a little more stiffly than a soft body. That is part of the toy look.
- Species that differ mostly in fine detail (many songbirds, many beetles) will differ mostly in colour, pattern and
  proportions.
- At real size the smallest animals are tiny next to the largest. Scale them yourself in a scene.
- Each generator has to be right before its species are worth building, so the first animal of each family takes the
  most time. After that, species come quickly.

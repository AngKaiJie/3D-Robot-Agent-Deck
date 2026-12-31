# Species plans

One JSON file per animal: `<id>.json`, where `id` is the file name without `.json`. Each file is that animal's plan:
what it is, how big it really is, how it stands, its colours and the parts that make it recognisable. Two things read
these files:

- `build/make_prompts.py` turns them into the reference-image prompts in `build/prompts/` (run it after any change;
  never edit `build/prompts/` by hand).
- The Blender generators (Step 3 of [PLAN.md](../../PLAN.md)) will build each model from them.

[`red-fox.json`](red-fox.json) is the worked example. The [Dinosaurs](../../../Dinosaurs/PLAN.md) collection keeps its
plans in the same format, in `Dinosaurs/build/species/`.

## Fields

| Field | Type | Required | What it holds |
|---|---|---|---|
| `id` | string | yes | Same as the file name: lowercase, words joined by `-` (`red-fox`). |
| `name` | string | yes | The common name of the exact species shown, in sentence case (`Red fox`, `Scarlet macaw`). |
| `scientific_name` | string | yes | Its scientific name (`Vulpes vulpes`). For a breed: the species plus the breed (`Canis familiaris (German Shepherd)`). |
| `generator` | string | yes | The body plan that builds it: `quadruped`, `upright`, `bird`, `fish`, `marine-mammal`, `sprawler`, `limbless`, `hopper`, `arthropod` or `soft-body`. |
| `options` | list of strings | yes (may be empty) | Generator options, from this list only: `hop` (moves by hopping: rabbit, kangaroo), `trunk` (elephants, mammoth), `flightless` (birds that do not fly), `membrane-wings` (bats, pterosaurs), `theropod` (two-legged dinosaurs on the bird generator), `shell` (turtles, tortoises, hermit crab's borrowed shell, snail), `hood` (cobra), `winged` (arthropods that fly), `pincers` (claws on crabs, lobsters, scorpions), `stinger` (bees, wasps, scorpions), `swimmer` (waterbirds and other animals that swim as well as walk), `flat` (animals best seen from above: rays, starfish, crabs, flatfish). |
| `folder` | string | yes | Where its `.glb` goes, inside its collection's folder. Animals: `Mammals`, `Birds`, `Fish`, `Reptiles`, `Amphibians`, `Insects and Arachnids`, `Crustaceans` or `Molluscs and Others`. Dinosaurs: `Paleozoic`, `Triassic`, `Jurassic`, `Cretaceous`, `Cenozoic` (after the dinosaurs, before the Ice Age) or `Ice Age`. |
| `pilot` | boolean | yes | `true` only for the first species built by its generator (the bold names in PLAN.md). |
| `sex` | string | yes | `male`, `female` or `either`: which one the model shows. Use `male` where the male is the iconic look (maned lion, antlered deer, peacock, rooster, mallard drake). |
| `size` | object | yes | A typical adult, in metres and kilograms: the middle of the usual adult range, not a record. See "Sizes" below. |
| `size_notes` | string | yes | The real ranges, in words, and what each number measures (`head-body 46–90 cm, tail 30–55 cm, shoulder 35–50 cm`). |
| `pose` | string | yes | Its natural resting stance, which becomes the rig's rest pose: one or two sentences, never upright like a cartoon character. Head facing straight ahead along the body, so the side and back views are clean. |
| `anatomy` | string | yes | The counts and parts the image must get right (`Four legs, one bushy tail, two large pointed ears.`). Always state legs, arms, wings, fins, tails, horns or antennae counts where the animal has them. |
| `features` | string | yes | What makes this species recognisable at a glance, in shapes (`Large pointed ears, a narrow pointed muzzle and a thick bushy tail.`). |
| `colours` | list of objects | yes | 2–6 flat colour zones, each `{"zone": "...", "colour": "...", "hex": "#rrggbb"}`. Real colouring simplified to crisp painted zones, slightly brighter than life, like a painted toy. List the main body colour first. The prompt reads "<colour> <zone>" (for example "black lower legs and nose"), so a zone never starts with "a", "an", "the" or a word of its own colour. |
| `eyes` | string or null | yes | `null` for the house style (big glossy black eyes with one small white highlight). Only where the eye colour defines the species, describe it (`big glossy red eyes with vertical black pupils` for the red-eyed tree frog). |
| `segmented` | string or null | yes | Which parts are built from bead-like flexi segments, or `null`. Use it for long or many-jointed parts: a snake's or worm's whole body, insect, spider, crab and lobster legs and antennae, octopus and squid arms, a scorpion's tail. |
| `extra_views` | list of strings | yes (may be empty) | Views to add beyond the generator's standard ones, only where needed (`"a view of the train fanned out"` for the peacock). Wings-spread and top views are added automatically; do not repeat them here. |
| `avoid` | string or null | yes | Species-specific things to keep out of the image, written without naming any film, game or brand character (`no smile, no stripe pattern beyond the three white bands`). `null` if nothing beyond the house rules. |
| `sources` | list of strings | yes | URLs the sizes and colours came from (Wikipedia, Animal Diversity Web, Britannica, museum or zoo pages). At least one. |

## Sizes

All numbers in metres (mass in kg), for a typical adult. Use `null` where a measure does not apply or is not known.

| Generator | `length_m` (required) | `height_m` | `tail_m` | `span_m` |
|---|---|---|---|---|
| `quadruped` | head-body length, nose to the base of the tail | shoulder height | tail length | — |
| `upright` | head-body length | standing or sitting height in its natural pose, if known | tail length | arm span, if known |
| `bird` | total length, bill tip to tail tip | standing height, if known | — | wingspan |
| `fish` | total length | body depth, if known | — | disc width for rays and other flat fish |
| `marine-mammal` | total length | — | — | flipper or fluke span, if known |
| `sprawler` | snout-vent length (turtles: carapace length) | height at the hips, if known | tail length | — |
| `limbless` | total length | body diameter, if known | — | — |
| `hopper` | snout-vent length | sitting height, if known | — | — |
| `arthropod` | body length, without legs, antennae or mandibles | standing height, if known | — | leg span, or wingspan for flying insects |
| `soft-body` | total length (octopus and squid: mantle plus arms; snail and slug: foot) | — | — | arm span, bell diameter or shell width |

Plus `mass_kg` (typical adult mass, or `null`). The `size` object always has all five keys.

## The house rules every prompt adds

`make_prompts.py` adds these to every prompt, so the plans do not repeat them: the vinyl designer-toy style of the
attached style image (`build/.reference/style.jpg`), chibi proportions, crisp colour zones, glossy black eyes unless
`eyes` says otherwise, no fur, feather or scale texture, no smile or humanlike expression, no clothing or accessories,
a plain white background and no text. It also picks the views from the generator: front, side, back and three-quarter
for land animals; a top view instead of the back view for swimmers, sprawlers, snakes, arthropods and soft bodies; and
a wings-spread top view for anything that flies.

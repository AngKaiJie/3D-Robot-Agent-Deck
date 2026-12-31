"""Check every species plan and write the reference-image prompts, for the three collections that share this pipeline:
Animals (this folder), Dinosaurs (3D Character Models/Dinosaurs/: dinosaurs and other prehistoric animals) and Mythical Creatures
(3D Character Models/Mythical Creatures/: legendary creatures from old myths and folklore).

    python make_prompts.py            check the plans, then write each collection's build/prompts/ (and
                                      build/prompts/queue.txt, every prompt not made yet, one per line, for pasting
                                      in bulk)
    python make_prompts.py --check    only check the plans

Each collection keeps its plans in build/species/<id>.json (the format is in Animals/build/species/README.md), its
prompts in build/prompts/ and its model sheets in build/.reference/. Every prompt is built from one plan plus the house
rules below, so all the reference images ask for the same style. Never edit build/prompts/ by hand: change a plan or
this script and run it again.
"""
import json
import re
import sys
from pathlib import Path

BUILD = Path(__file__).resolve().parent
# Each collection's build folder, holding species/, prompts/ and .reference/.
COLLECTIONS = {"Animals": BUILD, "Dinosaurs": BUILD.parent.parent / "Dinosaurs" / "build",
               "Mythical Creatures": BUILD.parent.parent / "Mythical Creatures" / "build"}

# The catalogue in each collection's PLAN.md, by generator, in build order. Pilots come first in each list. The
# Dinosaurs and Mythical Creatures have no pilots of their own: they reuse generators whose pilots are Animals.
CATALOGUE = {
    "Animals": {
        "quadruped": [
            "red-fox", "grey-wolf", "coyote", "arctic-fox", "fennec-fox", "hyena", "german-shepherd",
            "golden-retriever", "dachshund", "siberian-husky", "house-cat", "lion", "lioness", "tiger", "leopard",
            "jaguar", "cheetah", "snow-leopard", "lynx", "brown-bear", "polar-bear", "giant-panda", "red-panda",
            "raccoon",
            "horse", "zebra", "donkey", "cow", "bull", "bison", "sheep", "goat", "pig", "wild-boar", "deer", "moose",
            "reindeer", "antelope", "giraffe", "camel", "llama", "african-elephant", "asian-elephant", "rhinoceros",
            "hippopotamus",
            "rabbit", "squirrel", "mouse", "rat", "hamster", "hedgehog", "porcupine", "skunk", "badger", "otter",
            "beaver", "capybara", "armadillo", "anteater", "mole", "ferret", "opossum",
        ],
        "bird": [
            "pigeon", "sparrow", "robin", "cardinal", "blue-jay", "crow", "parrot", "macaw", "cockatoo", "owl",
            "bald-eagle", "hawk", "falcon", "vulture", "seagull", "albatross", "duck", "swan", "goose", "flamingo",
            "heron", "stork", "pelican", "toucan", "hummingbird", "kingfisher", "woodpecker", "chicken", "rooster",
            "turkey", "peacock", "ostrich", "emu", "kiwi", "emperor-penguin", "puffin", "fruit-bat", "vampire-bat",
            "dodo",
        ],
        "arthropod": [
            "honeybee", "garden-spider", "crab", "ant", "wasp", "bumblebee", "monarch-butterfly", "moth", "dragonfly",
            "ladybug", "stag-beetle", "rhinoceros-beetle", "grasshopper", "praying-mantis", "housefly", "firefly",
            "cicada", "tarantula", "jumping-spider", "scorpion", "hermit-crab", "lobster", "shrimp", "crayfish",
            "horseshoe-crab",
        ],
        "fish": [
            "clownfish", "goldfish", "koi", "betta", "angelfish", "salmon", "trout", "tuna", "swordfish", "marlin",
            "barracuda", "piranha", "catfish", "pufferfish", "lionfish", "anglerfish", "great-white-shark",
            "hammerhead-shark", "whale-shark", "manta-ray", "stingray", "eel", "seahorse",
        ],
        "sprawler": [
            "green-iguana", "sea-turtle", "gecko", "chameleon", "komodo-dragon", "monitor-lizard", "bearded-dragon",
            "frilled-lizard", "crocodile", "alligator", "gharial", "salamander", "axolotl", "newt", "tortoise",
            "snapping-turtle", "box-turtle",
        ],
        "marine-mammal": [
            "bottlenose-dolphin", "orca", "blue-whale", "humpback-whale", "sperm-whale", "narwhal", "beluga", "seal",
            "sea-lion", "walrus", "manatee", "sea-otter",
        ],
        "upright": [
            "chimpanzee", "gorilla", "orangutan", "macaque", "baboon", "ring-tailed-lemur", "kangaroo", "meerkat",
            "koala", "sloth",
        ],
        "soft-body": [
            "octopus", "squid", "cuttlefish", "jellyfish", "nautilus", "snail", "slug", "starfish", "sea-urchin",
            "sea-anemone",
        ],
        "limbless": ["king-cobra", "python", "rattlesnake", "viper", "earthworm", "caterpillar"],
        "hopper": ["frog", "toad", "tree-frog", "poison-dart-frog", "bullfrog"],
    },
    "Dinosaurs": {
        "quadruped": [
            "triceratops", "stegosaurus", "brachiosaurus", "mammuthus", "smilodon",
            "diplodocus", "brontosaurus", "amargasaurus", "kentrosaurus", "ankylosaurus", "styracosaurus",
            "protoceratops", "parasaurolophus", "iguanodon", "edmontosaurus",
            "woolly-rhinoceros", "megaloceros", "dire-wolf", "megatherium", "glyptodon",
        ],
        "bird": [
            "tyrannosaurus", "velociraptor", "pteranodon",
            "coelophysis", "plateosaurus", "allosaurus", "ceratosaurus", "dilophosaurus", "compsognathus",
            "spinosaurus", "carnotaurus", "giganotosaurus", "baryonyx", "therizinosaurus", "oviraptor", "gallimimus",
            "pachycephalosaurus", "psittacosaurus",
            "archaeopteryx", "microraptor", "rhamphorhynchus", "dimorphodon", "quetzalcoatlus", "terror-bird",
        ],
        "sprawler": ["dimetrodon", "deinosuchus", "plesiosaurus", "liopleurodon", "mosasaurus"],
        "fish": ["tiktaalik", "ichthyosaurus", "megalodon"],
        "arthropod": ["elrathia", "meganeura"],
        "soft-body": ["dactylioceras"],
        "limbless": ["titanoboa"],
    },
    "Mythical Creatures": {
        "quadruped": [
            "pegasus", "griffin", "hippogriff", "unicorn", "sleipnir", "chimera", "cerberus", "yale", "horned-hare",
            "questing-beast", "mushussu", "ammit", "qilin", "xiezhi", "nine-tailed-fox", "nekomata", "baku", "nue",
            "ahuizotl", "hodag", "squonk", "cadejo",
        ],
        "bird": ["phoenix", "wyvern", "cockatrice", "senmurv", "anzu", "bi-fang"],
        "upright": ["jersey-devil"],
        "fish": ["hippocampus", "ketos"],
        "sprawler": ["lindworm", "tarasque", "zmey-gorynych", "chinese-dragon", "bixi"],
        "limbless": ["hydra", "amphisbaena", "jormungandr", "hoop-snake"],
    },
}
PILOTS = {"red-fox", "chimpanzee", "pigeon", "clownfish", "bottlenose-dolphin", "green-iguana", "sea-turtle",
          "king-cobra", "frog", "honeybee", "garden-spider", "crab", "octopus"}
OPTIONS = {"hop", "trunk", "flightless", "membrane-wings", "theropod", "shell", "hood", "winged", "pincers", "stinger",
           "swimmer", "flat"}
# The folders inside each collection that its .glb files go in.
FOLDERS = {
    "Animals": {"Mammals", "Birds", "Fish", "Reptiles", "Amphibians", "Insects and Arachnids", "Crustaceans",
                "Molluscs and Others"},
    "Dinosaurs": {"Paleozoic", "Triassic", "Jurassic", "Cretaceous", "Cenozoic", "Ice Age"},
    "Mythical Creatures": {"Greek and Roman", "Europe", "Middle East and Egypt", "Asia", "Americas"},
}
SEXES = {"male", "female", "either"}
FIELDS = {
    "id": str, "name": str, "scientific_name": str, "generator": str, "options": list, "folder": str, "pilot": bool,
    "sex": str, "size": dict, "size_notes": str, "pose": str, "anatomy": str, "features": str, "colours": list,
    "eyes": (str, type(None)), "segmented": (str, type(None)), "extra_views": list, "avoid": (str, type(None)),
    "sources": list,
}
# Mythical Creatures plans have no scientific name. Instead: origin, where the creature comes from and the sources its
# look follows, read after "a legendary creature from"; individual, true for one named creature (Pegasus, the Chimera),
# which the prompt names without "a"; and parts, the parts it has that no animal has, each "kind:value" (see PARTS).
MYTH_FIELDS = {**{k: v for k, v in FIELDS.items() if k != "scientific_name"},
               "origin": str, "individual": bool, "parts": list}
PARTS = {"heads", "tails", "legs", "wings", "head", "forelegs", "hindlegs", "feet", "tail", "tail-tip", "horns", "back"}
PART = re.compile(r"^([a-z-]+):([a-z0-9-]+)$")
SIZE_KEYS = ("length_m", "height_m", "tail_m", "span_m", "mass_kg")
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")

# Views per generator. Front, side, back and top views are drawn flat (orthographic); the three-quarter view is not.
LAND = ["front view", "side view facing left", "back view", "three-quarter view"]
SWIMMER = ["side view facing left", "front view", "top view", "three-quarter view"]
LOW = ["front view", "side view facing left", "top view", "three-quarter view"]
VIEWS = {"quadruped": LAND, "upright": LAND, "bird": LAND, "hopper": LAND, "fish": SWIMMER,
         "marine-mammal": SWIMMER, "sprawler": LOW, "limbless": LOW, "arthropod": LOW, "soft-body": LOW}
WINGS_VIEW = "a top view with the wings fully spread"
NUMBERS = {3: "three", 4: "four", 5: "five", 6: "six", 7: "seven"}
# First words kept capitalised inside a sentence. A miss only changes a capital letter, which the image model ignores.
PROPER = {"african", "american", "arctic", "asian", "atlantic", "bornean", "burmese", "california", "canada",
          "bengal", "boer", "egyptian", "eurasian", "european", "gaboon", "galápagos", "german", "hereford",
          "hercules", "holstein", "indian", "irish", "japanese", "komodo", "mexican", "nile", "north", "pacific",
          "siberian", "suffolk", "virginia", "west", "chinese"}


def fields(collection: str) -> dict:
    return MYTH_FIELDS if collection == "Mythical Creatures" else FIELDS


def problems(path: Path, plan: dict, collection: str) -> list[str]:
    """Everything wrong with one plan in one collection, as messages. Empty if the plan is sound."""
    out = []
    for key, kind in fields(collection).items():
        if key not in plan:
            out.append(f"missing {key}")
        elif not isinstance(plan[key], kind):
            out.append(f"{key} has the wrong type")
    if out:
        return out
    if plan["id"] != path.stem:
        out.append(f"id {plan['id']!r} does not match the file name")
    if plan["generator"] not in VIEWS:
        out.append(f"unknown generator {plan['generator']!r}")
    elif plan["id"] not in CATALOGUE[collection].get(plan["generator"], []):
        home = [c for c, cat in CATALOGUE.items() if plan["id"] in cat.get(plan["generator"], [])]
        out.append(f"not in the {collection} {plan['generator']} catalogue"
                   + (f"; it belongs in {home[0]}/build/species/" if home else ""))
    out += [f"unknown option {o!r}" for o in plan["options"] if o not in OPTIONS]
    if plan["folder"] not in FOLDERS[collection]:
        out.append(f"unknown folder {plan['folder']!r} for {collection}")
    if plan["sex"] not in SEXES:
        out.append(f"unknown sex {plan['sex']!r}")
    if plan["pilot"] != (plan["id"] in PILOTS):
        out.append("pilot should be " + str(plan["id"] in PILOTS).lower())
    size = plan["size"]
    if set(size) != set(SIZE_KEYS):
        out.append(f"size must have exactly {', '.join(SIZE_KEYS)}")
    else:
        for key in SIZE_KEYS:
            value = size[key]
            if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0):
                out.append(f"size.{key} must be a positive number or null")
        if size["length_m"] is None:
            out.append("size.length_m is required")
    if not 2 <= len(plan["colours"]) <= 6:
        out.append("colours must have 2-6 zones")
    for zone in plan["colours"]:
        if not isinstance(zone, dict) or set(zone) != {"zone", "colour", "hex"}:
            out.append("each colour needs exactly zone, colour and hex")
        elif not HEX.match(zone["hex"]):
            out.append(f"bad hex {zone['hex']!r}")
        else:
            # The prompt reads "<colour> <zone>", so "the two stripes" or "white edges" after a colour reads badly.
            first = zone["zone"].split()[0].lower()
            if first in ("a", "an", "the") or first in zone["colour"].lower().split():
                out.append(f"zone {zone['zone']!r} must not start with an article or repeat its colour")
    if not plan["sources"] or not all(isinstance(s, str) and s.startswith("http") for s in plan["sources"]):
        out.append("sources must be one or more URLs")
    named = "origin" if collection == "Mythical Creatures" else "scientific_name"
    for key in ("name", named, "size_notes", "pose", "anatomy", "features"):
        if not plan[key].strip():
            out.append(f"{key} is empty")
    for part in plan.get("parts", []):
        m = PART.match(part) if isinstance(part, str) else None
        if not m or m.group(1) not in PARTS:
            out.append(f"unknown part {part!r}")
    return out


def flies(plan: dict) -> bool:
    o = set(plan["options"])
    if any(p.startswith("wings:") for p in plan.get("parts", [])):
        return True
    if plan["generator"] == "bird":
        return "membrane-wings" in o or not ({"flightless", "theropod"} & o)
    return plan["generator"] == "arthropod" and "winged" in o


def views(plan: dict) -> list[str]:
    out = list(VIEWS[plan["generator"]])
    if "flat" in plan["options"] and "top view" not in out:
        out[out.index("back view")] = "top view"
    if flies(plan):
        # A creature given wings as a new part (a winged sprawler such as Zmey Gorynych) swaps its plain top view
        # for the wings-spread one, so the sheet has one top view. Animals keep both, as their sheets were made.
        winged_part = any(p.startswith("wings:") for p in plan.get("parts", []))
        if winged_part and "top view" in out:
            out[out.index("top view")] = WINGS_VIEW
        else:
            out.append(WINGS_VIEW)
    return out + plan["extra_views"]


def in_sentence(name: str) -> str:
    """The common name as it reads mid-sentence: "Red fox" becomes "red fox"; "African elephant" and names with a
    capital further on, such as "Holstein Friesian cow", stay as they are."""
    words = name.split()
    if words[0].lower() in PROPER or any(w[0].isupper() for w in words[1:]):
        return name
    return name[0].lower() + name[1:]


def article(words: str) -> str:
    vowel = words[0].lower() in "aeiou" and not words.lower().startswith(("eu", "uni", "one"))
    return "an" if vowel else "a"


def listing(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def sentence(text: str) -> str:
    text = text.strip()
    return text if text.endswith((".", "!", "?")) else text + "."


def prompt(plan: dict) -> str:
    myth, individual = "origin" in plan, plan.get("individual", False)
    # A named creature reads without "a": "Pegasus", or "the Chimera" for a name that starts with "The".
    the = individual and plan["name"].startswith("The ")
    name = plan["name"][4:] if the else plan["name"] if individual else in_sentence(plan["name"])
    subject = name if plan["sex"] == "either" else f"adult {plan['sex']} {name}"
    called = ("the " if the else "") + subject if individual else f"{article(subject)} {subject}"
    label = f"a legendary creature from {plan['origin'].rstrip('.')}" if myth else plan["scientific_name"]
    stance = ("This is the creature's natural stance as the old sources and artwork show it" if myth else
              "This is the real animal's natural stance")
    shown = views(plan)
    flat = [v.split(" view")[0] for v in shown if v.split()[0] in ("front", "side", "back", "top") and "spread" not in v]
    eyes = plan["eyes"] or "big glossy black eyes, each with one small white highlight"
    colours = "; ".join(f"{z['colour']} {z['zone']}" for z in plan["colours"])
    special = (["the wings-spread view"] if WINGS_VIEW in shown else []) + [
        "the view " + v[len("a view "):] if v.startswith("a view ") else v for v in plan["extra_views"]]
    shows = "which shows the pose it describes" if len(special) == 1 else "which show the poses they describe"
    pose_tail = f", except {listing(special)}, {shows}" if special else ""
    parts = [
        f"Using the attached image as the style reference, create a character model sheet of {called} "
        f"({label}) as a vinyl designer-toy figure, in exactly the same style as the animals in the "
        f"attached image: a smooth, glossy soft-vinyl surface, chibi proportions (an oversized head, a compact body and "
        f"short limbs), crisp solid colour zones and {eyes}.",
        f"Show the same {name} {NUMBERS[len(shown)]} times in a row, evenly spaced and all the same size: "
        f"{listing(shown)}. The {listing(flat)} views are flat orthographic views with no perspective, so they line up "
        f"like a 3D modelling reference.",
        f"Pose: {sentence(plan['pose'])} {stance}, not a cartoon character's "
        f"humanlike pose, and it is the same in every view{pose_tail}.",
        f"Colours: {colours}. Markings are simple painted shapes with crisp edges.",
        f"Anatomy, keep it correct: {sentence(plan['anatomy'])} {sentence(plan['features'])}",
    ]
    if plan["segmented"]:
        parts.append(f"Its {plan['segmented'].rstrip('.')} are built from rounded bead-like segments with small "
                     f"visible joints, like an articulated flexi toy.")
    if plan["avoid"]:
        parts.append(f"Also: {sentence(plan['avoid'])}")
    parts.append("Smooth surfaces everywhere: no fur, feather or scale texture and no sculpted fur lines. No smile, no "
                 "humanlike expression, no eyebrows, no clothing or accessories. Plain white background, soft even "
                 "studio lighting, faint contact shadows. No text, no labels, no grid, no props.")
    return "\n\n".join(parts)


def done(plan: dict, build: Path) -> bool:
    return (build / ".reference" / plan["id"] / "model-sheet.jpg").exists()


def notes(collection: str) -> tuple[str, str]:
    """The "generated by" line and the how-to paragraph at the top of each prompts file, with paths as seen from the
    collection's own folder."""
    if collection == "Animals":
        script, anchor = "build/make_prompts.py", "the style anchor, `build/.reference/style.jpg`"
        run = "`python make_prompts.py`"
    else:
        script, anchor = "../Animals/build/make_prompts.py", "the Animals style anchor, `../Animals/build/.reference/style.jpg`"
        run = f"`python {script}`"
    generated = f"Generated by `{script}` from the plans in `build/species/`. Do not edit by hand."
    each = "creature" if collection == "Mythical Creatures" else "animal"
    how = (f"For each {each}: in Google Flow, choose **Image**, **Nano Banana 2.1**, **16:9**, Thinking **High** and "
           f"Extra thorough **x2**. Attach {anchor}, paste the prompt, and save the result you choose as "
           f"`build/.reference/<id>/model-sheet.jpg` (the path under each {each}). Then run {run} again to tick it off "
           f"here.")
    return generated, how


def label(plan: dict) -> str:
    """The line under each prompt's heading: the scientific name, or for a legendary creature its origin."""
    if "origin" in plan:
        return "From " + plan["origin"].rstrip(".")
    return f"*{plan['scientific_name']}*"


def write(collection: str, plans: dict[str, dict]) -> Path:
    build = COLLECTIONS[collection]
    prompts = build / "prompts"
    prompts.mkdir(parents=True, exist_ok=True)
    generated, how = notes(collection)
    made_one = lambda p: done(p, build)
    kind = "Creature" if collection == "Mythical Creatures" else "Animal"
    for old in prompts.glob("*.md"):
        old.unlink()
    index = ["# Reference prompts", "", generated, "", how, "",
             f"| File | Generator | {kind}s | Done |", "|---|---|---|---|"]
    for n, (generator, ids) in enumerate(CATALOGUE[collection].items(), 1):
        present = [plans[i] for i in ids if i in plans]
        file = f"{n:02d}-{generator}.md"
        made = sum(map(made_one, present))
        index.append(f"| [{file}]({file}) | `{generator}` | {len(present)} of {len(ids)} | {made} |")
        lines = [f"# Reference prompts: `{generator}`", "", generated, "",
                 how, "", f"| # | {kind} | Folder | Done |", "|---|---|---|---|"]
        for k, p in enumerate(present, 1):
            pilot = " (pilot)" if p["pilot"] else ""
            lines.append(f"| {k} | [{p['name']}](#{p['id']}){pilot} | {p['folder']} | {'yes' if made_one(p) else ''} |")
        missing = [i for i in ids if i not in plans]
        if missing:
            lines += ["", f"Plans not written yet: {', '.join(missing)}."]
        for k, p in enumerate(present, 1):
            status = "Done: the reference exists." if made_one(p) else "Not made yet."
            lines += ["", f'<a id="{p["id"]}"></a>', "", f"## {k}. {p['name']}" + (" (pilot)" if p["pilot"] else ""),
                      "", f"{label(p)} · `{p['id']}` · {p['folder']} · {status}", "",
                      f"Save as `build/.reference/{p['id']}/model-sheet.jpg`.", "", "```", prompt(p), "```"]
        (prompts / file).write_text("\n".join(lines) + "\n", encoding="utf-8")
    total = sum(len(ids) for ids in CATALOGUE[collection].values())
    made = sum(map(made_one, plans.values()))
    index += ["", f"{len(plans)} of {total} plans written, {made} model sheet{'' if made == 1 else 's'} made."]
    # The queue: every prompt not made yet, pilots first, then build order. One prompt per line with a blank line
    # between, the format bulk-paste tools take, and a triple-click selects one whole prompt in a text editor.
    ordered = [plans[i] for ids in CATALOGUE[collection].values() for i in ids if i in plans]
    queue = [p for p in ordered if p["pilot"] and not made_one(p)] + \
            [p for p in ordered if not p["pilot"] and not made_one(p)]
    line = lambda p: " ".join(prompt(p).split("\n\n")) + "\n\n"
    (prompts / "queue.txt").write_text("".join(map(line, queue)), encoding="utf-8")
    # The pilots alone, while any are left: each one tests a whole body plan before the rest of its family is made.
    pilots = [p for p in queue if p["pilot"]]
    (prompts / "pilots.txt").unlink(missing_ok=True)
    if pilots:
        (prompts / "pilots.txt").write_text("".join(map(line, pilots)), encoding="utf-8")
        index += ["", f"[pilots.txt](pilots.txt) holds just the {len(pilots)} pilot prompt{'' if len(pilots) == 1 else 's'} "
                  "not made yet, in the same format. Make these first."]
    index += ["", f"[queue.txt](queue.txt) holds the {len(queue)} prompt{'' if len(queue) == 1 else 's'} not made yet, "
              f"one per line with a blank line between, {'pilots first and then ' if pilots else ''}in build order, "
              "for pasting in bulk. "
              "Each one still needs `style.jpg` attached. It shrinks each time this script runs."]
    (prompts / "README.md").write_text("\n".join(index) + "\n", encoding="utf-8")
    return prompts


def load(collection: str) -> tuple[dict[str, dict], int]:
    """The sound plans in one collection's build/species/, and how many problems the others have (printed)."""
    plans, errors = {}, 0
    for path in sorted((COLLECTIONS[collection] / "species").glob("*.json")):
        try:
            plan = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            print(f"{collection}/{path.name}: not valid JSON: {e}")
            errors += 1
            continue
        found = problems(path, plan, collection) if isinstance(plan, dict) else ["not a JSON object"]
        for message in found:
            print(f"{collection}/{path.name}: {message}")
        errors += len(found)
        if not found:
            plans[plan["id"]] = plan
    return plans, errors


def main() -> int:
    loaded, errors = {}, 0
    for collection, catalogue in CATALOGUE.items():
        plans, found = load(collection)
        loaded[collection] = plans
        errors += found
        expected = {i for ids in catalogue.values() for i in ids}
        print(collection)
        for generator, ids in catalogue.items():
            print(f"  {generator:14} {sum(i in plans for i in ids):3} of {len(ids)}")
        print(f"  {'total':14} {len(plans):3} of {len(expected)}, {found} problem(s)")
        missing = sorted(expected - set(plans))
        if missing:
            print("  missing or invalid: " + ", ".join(missing))
    if "--check" not in sys.argv:
        for collection, plans in loaded.items():
            print(f"wrote {write(collection, plans)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

# Mythical Creatures: build plan

Part of the [3D designs collection](../../README.md): rigged, animated legendary creatures from old myths and folklore
around the world, in the same glossy vinyl designer-toy style as the [Animals](../Animals/PLAN.md) and
[Dinosaurs](../Dinosaurs/PLAN.md), and built by the same generators.

**Status (2026-12-31): creature list planned.** This page lists 40 creatures and the rules for choosing them, and each
one was checked against its old sources. There are no creature plans, prompts or model sheets yet, and nothing is
modelled.

## How the creatures are chosen

1. **Old and public domain.** Each creature comes from myth or folklore written down before 1930, and its look follows
   the oldest texts and old artwork: vase paintings, carvings, bestiaries, scrolls and woodcuts. Never a design from a
   modern game, film, book, show, toy or logo.
2. **Animal bodies only.** The animal generators build them, so no creature has a human head, face or torso. That
   leaves out centaurs, mermaids, sphinxes, harpies, manticores, minotaurs and the kappa. It also keeps the house rule
   of no humanlike faces.
3. **Respect for living beliefs.** No gods, and no beings that are still sacred in a living religion or that belong to
   Indigenous communities' own traditions. That leaves out, for example, Garuda, the naga, the Thunderbird, the
   wendigo, the Rainbow Serpent, taniwha and shrine guardians such as komainu. It is also why Oceania has no entries
   and sub-Saharan Africa very few: most of their creatures belong in this group.
4. **A body of its own.** Each creature has a shape that can't be mistaken for an ordinary animal. Giant versions of
   real animals, such as Fenrir or the Nemean lion, are left out.
5. **Spread out.** Across the world, and across the generators.

## How they are built

Everything in the [Animals plan](../Animals/PLAN.md) applies here: the style, the rules for the reference images, the
shared kit, the automatic checks, the gates and one commit per approved batch. This page lists only what differs.

- **The Animals generators, with new parts.** No creature needs a generator of its own, but many need parts that the
  animals don't have. They go into the shared kit, so any generator can use them:

  | New part | Creatures |
  |---|---|
  | Extra heads | chimera (a goat head on its back), cerberus (3), hydra (9), Zmey Gorynych (3), amphisbaena (one at the tail end) |
  | Extra tails | nine-tailed fox (9), nekomata (2) |
  | Other numbers of legs | Sleipnir (8), tarasque (6), lindworm (front legs only), Bi Fang (1) |
  | Feathered wings on a four-legged body | Pegasus, griffin, hippogriff |
  | Bat wings on a four-legged or upright body | Zmey Gorynych, Jersey Devil (the wyvern and cockatrice use the bird generator's membrane wings) |
  | A head from another kind of animal | griffin and hippogriff (eagle), wyvern, bixi and qilin (dragon), Jersey Devil (horse), Questing Beast and Mušḫuššu (snake), ammit (crocodile), nue (monkey), anzu (lion, on a bird), senmurv (dog, on a bird), hippocampus (horse, on a fish), ketos (beast, on a fish) |
  | Mixed legs and feet | griffin and hippogriff (eagle forelegs), Mušḫuššu (eagle hind feet), ammit (hippopotamus hindquarters), senmurv (lion forelegs), Questing Beast (deer feet), Jersey Devil and cadejo (hooves) |
  | A fin crest along the back | Jörmungandr |
  | Tail ends | snake head (chimera, cerberus, nue), sting (hoop snake), hand (ahuizotl), spear (hodag), peacock fan (senmurv) |

- **Plans** use the Animals plan format with three changes, described in [the creature plan format](build/species/README.md):
  `origin` (where it comes from and the sources its look follows) instead of `scientific_name`, `individual` for one
  named creature such as Pegasus, and a `parts` list for the new parts.
- **Prompts:** `../Animals/build/make_prompts.py` gets this collection too. Its prompts name the origin instead of a
  scientific name, and ask for the creature as the old sources and artwork show it, instead of "the real animal's
  natural stance".
- **Sizes** come from the sources where they give one. Otherwise the plan picks a size that sits well beside the
  animals, and says so.
- **Colours and looks** are the ones most people know, from old artwork, religious art, picture books and films, such
  as the white unicorn, the red and gold phoenix and the black Cerberus, as long as they belong to the creature and not
  to one film's or game's design. Where there is no familiar picture, they follow the sources, and otherwise the plan
  picks them and says so.

## The creatures

Generators and options as in the [plan format](../Animals/build/species/README.md); the new parts are in the table
above.

| Region (folder) | Creature | Oldest sources followed | Plan | Generator | New parts |
|---|---|---|---|---|---|
| Greek and Roman | Pegasus, the winged horse | Hesiod, *Theogony* (c. 700 BC); Corinthian coins | `pegasus` | `quadruped` | feathered wings |
| Greek and Roman | Griffin | Greek art; medieval bestiaries and heraldry | `griffin` | `quadruped` | eagle head, feathered wings, taloned forelegs |
| Greek and Roman | Hippocampus, the sea-horse | Greek vase painting (6th century BC); Pausanias 2.1.9 | `hippocampus` | `fish` | horse head and forelegs |
| Greek and Roman | Chimera | Homer, *Iliad* 6; Hesiod; the Chimera of Arezzo (c. 400 BC) | `chimera` | `quadruped` | goat head on the back, snake-head tail |
| Greek and Roman | Cerberus | Apollodorus, *Library* 2.5.12; Greek vase painting | `cerberus` | `quadruped` | three heads, snake tail |
| Greek and Roman | Lernaean Hydra | Apollodorus 2.5.2; the Caeretan hydria (c. 525 BC) | `hydra` | `limbless` | nine heads |
| Greek and Roman | Phoenix | Herodotus 2.73; Pliny, *Natural History* 10.2; later tales of its rebirth from fire | `phoenix` | `bird` | none |
| Greek and Roman | Ketos, the sea monster | Corinthian vase painting (6th century BC) | `ketos` | `fish` | beast head with a long snout |
| Greek and Roman | Amphisbaena | Nicander, *Theriaca*; Lucan, *Pharsalia* 9 | `amphisbaena` | `limbless` | second head at the tail end |
| Greek and Roman | Yale | Pliny, *Natural History* 8.30; Beaufort heraldry (15th century) | `yale` | `quadruped` | horns that swivel apart |
| Europe | Sleipnir, the eight-legged horse | *Prose Edda* (c. 1220); the Tjängvide picture stone (8th century) | `sleipnir` | `quadruped` | eight legs |
| Europe | Jörmungandr, the world serpent | *Prose Edda*; the Altuna and Gosforth stones (11th century) | `jormungandr` | `limbless` | fin crest along the back, fins at the head |
| Europe | Lindworm | Central European folklore and heraldry | `lindworm` | `sprawler` | front legs only |
| Europe | Wyvern | English heraldry (from 1312); Guillim (1610) | `wyvern` | `bird`, membrane wings | dragon head, serpent tail |
| Europe | Unicorn | The Unicorn Tapestries (1495-1505) | `unicorn` | `quadruped` | none |
| Europe | Cockatrice | Medieval bestiaries and heraldry | `cockatrice` | `bird`, membrane wings | serpent tail |
| Europe | Hippogriff | Ariosto, *Orlando Furioso* (1516); Doré (1879) | `hippogriff` | `quadruped` | eagle head, feathered wings, taloned forelegs |
| Europe | Tarasque | *Life of St Martha* (c. 1200); *Golden Legend* (c. 1260) | `tarasque` | `sprawler`, shell | six legs, lion head |
| Europe | Horned hare | Gessner, *Historia animalium* (1550s) | `horned-hare` | `quadruped`, hop | none |
| Europe | Zmey Gorynych | Russian folk tales, lubok prints and paintings | `zmey-gorynych` | `sprawler` | three heads, bat wings |
| Europe | Questing Beast | Malory, *Le Morte d'Arthur* (1485) | `questing-beast` | `quadruped` | snake head, deer feet |
| Middle East and Egypt | Mušḫuššu | The Ishtar Gate, Babylon (c. 575 BC) | `mushussu` | `quadruped` | snake head, eagle hind feet |
| Middle East and Egypt | Senmurv | Sasanian silks and silver (6th-7th century) | `senmurv` | `bird` | dog head, lion forelegs, peacock tail |
| Middle East and Egypt | Ammit | The Papyrus of Hunefer (c. 1275 BC) | `ammit` | `quadruped` | crocodile head, hippopotamus hindquarters |
| Middle East and Egypt | Anzu | The Imdugud relief, Tell al-Ubaid (c. 2500 BC) | `anzu` | `bird` | lion head |
| Asia | Chinese dragon (*long*) | Wang Fu's nine resemblances (quoted in the 12th century); festival and temple art | `chinese-dragon` | `sprawler` | none |
| Asia | Qilin | *Shuowen* (c. 100 AD); Ming and Qing carvings and paintings | `qilin` | `quadruped` | dragon head |
| Asia | Bixi, the stele-bearing turtle | Stele tortoises (from c. 205 AD); Qing carvings | `bixi` | `sprawler`, shell | dragon head |
| Asia | Nine-tailed fox | *Shan Hai Jing* (c. 475-141 BC); *Wu Yue Chunqiu* (1st century) | `nine-tailed-fox` | `quadruped` | nine tails |
| Asia | Xiezhi | Wang Chong, *Lunheng* (c. 80 AD) | `xiezhi` | `quadruped` | none |
| Asia | Bi Fang | *Shan Hai Jing*, Xishan jing | `bi-fang` | `bird` | one leg |
| Asia | Baku | Bai Juyi (9th century); Edo-period netsuke | `baku` | `quadruped`, trunk | none |
| Asia | Nue | *Heike Monogatari* (13th century); Toriyama Sekien (1779) | `nue` | `quadruped` | monkey head, snake tail |
| Asia | Nekomata | *Yamato Kaiki* (1708); Toriyama Sekien (1776) | `nekomata` | `quadruped` | two tails |
| Americas | Ahuizotl | The Florentine Codex, book 11 (1577) | `ahuizotl` | `quadruped` | hand at the tail tip |
| Americas | Hodag | Eugene Shepard (1893); Cox (1910) | `hodag` | `quadruped` | spear-tipped tail |
| Americas | Squonk | Cox, *Fearsome Creatures of the Lumberwoods* (1910) | `squonk` | `quadruped` | none |
| Americas | Hoop snake | American folklore (from 1784); the mud snake's colours | `hoop-snake` | `limbless` | sting at the tail tip |
| Americas | Jersey Devil | The Philadelphia *Evening Bulletin* drawing (1909) | `jersey-devil` | `upright` | horse head, bat wings, hooves |
| Americas | Cadejo | Central American folklore; Recinos (1916) | `cadejo` | `quadruped` | goat hooves |

40 in all: 10 Greek and Roman, 11 from the rest of Europe, 4 from the Middle East and Egypt, 9 from Asia and 6 from the
Americas.

## Left out, and why

- **Part human:** centaurs, mermaids, sphinxes, harpies, manticores, minotaurs, the kappa and the tengu.
- **Sacred or belonging to living traditions:** Garuda, the naga and makara, the Thunderbird, the wendigo, the Rainbow
  Serpent, taniwha, the bunyip, komainu and shisa. The nine-tailed fox follows the old Chinese texts, not the fox
  messengers of Shinto shrines, and the Chinese dragon has no temple or imperial symbols.
- **Too new:** the tsuchinoko (its look comes from the 1970s), the jackalope (1930s), the chupacabra and Mothman.
- **Too little old evidence:** the dahu, the look of the bakunawa, and the name Wolpertinger (the horned hare it grew
  from is in instead).
- **Only a giant real animal:** the kraken, Fenrir, the Nemean lion and the roc.
- **Too close to famous modern designs, or to each other:** the generic four-legged winged dragon, the fenghuang, the
  pixiu (beside the qilin and xiezhi), the firebird (beside the phoenix) and the manuscript simurgh (the senmurv is in
  instead).

Each plan's `avoid` line steers away from the well-known modern versions of its creature, without naming them.

## Folder layout

```
3D Character Models/Mythical Creatures/
  PLAN.md          this plan
  README.md        the guide, once there are models to use
  build/
    fact-check.md  what the check of the old sources found, for writing the plans
    species/       one plan per creature, and README.md
    prompts/       the model-sheet prompts (generated by ../Animals/build/make_prompts.py)
    .reference/    <id>/model-sheet.jpg for each creature (not committed)
    .renders/      review sheets (not committed; the app skips dot folders)
  Greek and Roman/ <id>.glb and screenshots/ for each creature from there, as in the table
  Europe/
  Middle East and Egypt/
  Asia/
  Americas/
```

## Next steps

1. Write a plan for each creature in `build/species/`, from its sources and the notes in `build/fact-check.md`.
2. Add this collection, `origin` and `parts` to `make_prompts.py` and the plan format.
3. Make the model sheets in Google Flow, as for the Animals and Dinosaurs.
4. Build the new parts into the shared kit, then each creature once its generator has passed its gate.

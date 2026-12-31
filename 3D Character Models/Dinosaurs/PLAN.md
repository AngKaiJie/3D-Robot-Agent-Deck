# Dinosaurs: build plan

Part of the [3D designs collection](../../README.md): rigged, animated dinosaurs and other prehistoric animals, in the
same glossy vinyl designer-toy style as the [Animals](../Animals/PLAN.md), and built the same way. The first 8 were
part of the Animals catalogue until 2026-12-30, when they moved to this folder of their own. On 2026-12-31 the
catalogue grew to 56, from the Cambrian to the Ice Age.

**Status (2026-12-31): planned, not built.** Every species has a plan in `build/species/`, a model-sheet prompt in
`build/prompts/` and a model sheet in `build/.reference/`. Nothing is modelled. Tiktaalik took Dunkleosteus's place
on 2026-12-31, because Google Flow refused to draw Dunkleosteus.

## How they are built

Everything in the [Animals plan](../Animals/PLAN.md) applies here: the style, the rules for the reference images, the
shared kit, the automatic checks, the gates and one commit per approved batch. This page lists only what differs.

- **No generators of their own.** The Animals generators build these too (`quadruped`, `bird`, `sprawler`, `fish`,
  `arthropod`, `soft-body` and `limbless`), so each species comes after its generator has passed its gate with its
  Animals pilot.
- **Plans** are in `build/species/`, in the same format as the Animals plans ([the format](../Animals/build/species/README.md)).
- **Prompts:** `../Animals/build/make_prompts.py` checks these plans along with the Animals ones and writes
  `build/prompts/`. Run it after changing a plan.
- **Model sheets** are saved here as `build/.reference/<id>/model-sheet.jpg`, made with the Animals style anchor,
  `../Animals/build/.reference/style.jpg`, attached. Git ignores `build/.reference/` and `build/.renders/`.
- **Current science.** Most colours are reconstructions, and each prompt says so; where fossils preserve colour
  (Microraptor, Archaeopteryx, Psittacosaurus) the plan follows them. The poses follow current science: tails held
  clear of the ground, lips over theropod teeth, palms facing inwards, feathers where the evidence shows them (drawn as
  smooth sculpted shapes, like all fur in this style), sea reptiles that never come ashore, and pterosaurs that rest
  on all fours.

## The species

Generators and options as in the [plan format](../Animals/build/species/README.md); `theropod` on the bird generator
means any dinosaur that walks on two legs.

| Era (folder) | Species | Plan | Generator |
|---|---|---|---|
| Paleozoic | Elrathia (*Elrathia kingii*), a trilobite | `elrathia` | `arthropod`, flat |
| Paleozoic | Tiktaalik (*Tiktaalik roseae*), a lobe-finned fish | `tiktaalik` | `fish` |
| Paleozoic | Meganeura (*Meganeura monyi*), a griffinfly | `meganeura` | `arthropod`, winged |
| Paleozoic | Dimetrodon (*Dimetrodon limbatus*), not a dinosaur | `dimetrodon` | `sprawler` |
| Triassic | Coelophysis (*Coelophysis bauri*) | `coelophysis` | `bird`, theropod |
| Triassic | Plateosaurus (*Plateosaurus trossingensis*) | `plateosaurus` | `bird`, theropod |
| Jurassic | Stegosaurus (*Stegosaurus stenops*) | `stegosaurus` | `quadruped` |
| Jurassic | Brachiosaurus (*Brachiosaurus altithorax*) | `brachiosaurus` | `quadruped` |
| Jurassic | Diplodocus (*Diplodocus carnegii*) | `diplodocus` | `quadruped` |
| Jurassic | Brontosaurus (*Brontosaurus excelsus*) | `brontosaurus` | `quadruped` |
| Jurassic | Kentrosaurus (*Kentrosaurus aethiopicus*) | `kentrosaurus` | `quadruped` |
| Jurassic | Allosaurus (*Allosaurus fragilis*) | `allosaurus` | `bird`, theropod |
| Jurassic | Ceratosaurus (*Ceratosaurus nasicornis*) | `ceratosaurus` | `bird`, theropod |
| Jurassic | Dilophosaurus (*Dilophosaurus wetherilli*) | `dilophosaurus` | `bird`, theropod |
| Jurassic | Compsognathus (*Compsognathus longipes*) | `compsognathus` | `bird`, theropod |
| Jurassic | Archaeopteryx (*Archaeopteryx lithographica*) | `archaeopteryx` | `bird` |
| Jurassic | Rhamphorhynchus (*Rhamphorhynchus muensteri*), a pterosaur | `rhamphorhynchus` | `bird`, membrane wings |
| Jurassic | Dimorphodon (*Dimorphodon macronyx*), a pterosaur | `dimorphodon` | `bird`, membrane wings |
| Jurassic | Plesiosaurus (*Plesiosaurus dolichodeirus*) | `plesiosaurus` | `sprawler`, swimmer |
| Jurassic | Liopleurodon (*Liopleurodon ferox*) | `liopleurodon` | `sprawler`, swimmer |
| Jurassic | Ichthyosaurus (*Ichthyosaurus communis*) | `ichthyosaurus` | `fish` |
| Jurassic | Dactylioceras (*Dactylioceras commune*), an ammonite | `dactylioceras` | `soft-body`, shell |
| Cretaceous | Triceratops (*Triceratops horridus*) | `triceratops` | `quadruped` |
| Cretaceous | Amargasaurus (*Amargasaurus cazaui*) | `amargasaurus` | `quadruped` |
| Cretaceous | Ankylosaurus (*Ankylosaurus magniventris*) | `ankylosaurus` | `quadruped` |
| Cretaceous | Styracosaurus (*Styracosaurus albertensis*) | `styracosaurus` | `quadruped` |
| Cretaceous | Protoceratops (*Protoceratops andrewsi*) | `protoceratops` | `quadruped` |
| Cretaceous | Parasaurolophus (*Parasaurolophus walkeri*) | `parasaurolophus` | `quadruped` |
| Cretaceous | Iguanodon (*Iguanodon bernissartensis*) | `iguanodon` | `quadruped` |
| Cretaceous | Edmontosaurus (*Edmontosaurus annectens*) | `edmontosaurus` | `quadruped` |
| Cretaceous | Tyrannosaurus (*Tyrannosaurus rex*) | `tyrannosaurus` | `bird`, theropod |
| Cretaceous | Velociraptor (*Velociraptor mongoliensis*) | `velociraptor` | `bird`, theropod |
| Cretaceous | Spinosaurus (*Spinosaurus aegyptiacus*) | `spinosaurus` | `bird`, theropod |
| Cretaceous | Carnotaurus (*Carnotaurus sastrei*) | `carnotaurus` | `bird`, theropod |
| Cretaceous | Giganotosaurus (*Giganotosaurus carolinii*) | `giganotosaurus` | `bird`, theropod |
| Cretaceous | Baryonyx (*Baryonyx walkeri*) | `baryonyx` | `bird`, theropod |
| Cretaceous | Therizinosaurus (*Therizinosaurus cheloniformis*) | `therizinosaurus` | `bird`, theropod |
| Cretaceous | Oviraptor (*Oviraptor philoceratops*) | `oviraptor` | `bird`, theropod |
| Cretaceous | Gallimimus (*Gallimimus bullatus*) | `gallimimus` | `bird`, theropod |
| Cretaceous | Pachycephalosaurus (*Pachycephalosaurus wyomingensis*) | `pachycephalosaurus` | `bird`, theropod |
| Cretaceous | Psittacosaurus (*Psittacosaurus mongoliensis*) | `psittacosaurus` | `bird`, theropod |
| Cretaceous | Microraptor (*Microraptor*), four-winged | `microraptor` | `bird` |
| Cretaceous | Pteranodon (*Pteranodon longiceps*), a pterosaur | `pteranodon` | `bird`, membrane wings |
| Cretaceous | Quetzalcoatlus (*Quetzalcoatlus northropi*), a pterosaur | `quetzalcoatlus` | `bird`, membrane wings |
| Cretaceous | Mosasaurus (*Mosasaurus hoffmannii*) | `mosasaurus` | `sprawler`, swimmer |
| Cretaceous | Deinosuchus (*Deinosuchus riograndensis*) | `deinosuchus` | `sprawler` |
| Cenozoic | Titanoboa (*Titanoboa cerrejonensis*) | `titanoboa` | `limbless` |
| Cenozoic | Terror bird (*Phorusrhacos longissimus*) | `terror-bird` | `bird`, flightless |
| Cenozoic | Megalodon (*Otodus megalodon*) | `megalodon` | `fish` |
| Ice Age | Mammuthus (*Mammuthus primigenius*), the woolly mammoth | `mammuthus` | `quadruped`, trunk |
| Ice Age | Smilodon (*Smilodon fatalis*), a sabre-toothed cat | `smilodon` | `quadruped` |
| Ice Age | Woolly rhinoceros (*Coelodonta antiquitatis*) | `woolly-rhinoceros` | `quadruped` |
| Ice Age | Megaloceros (*Megaloceros giganteus*), the giant deer, also called the Irish elk | `megaloceros` | `quadruped` |
| Ice Age | Dire wolf (*Aenocyon dirus*) | `dire-wolf` | `quadruped` |
| Ice Age | Megatherium (*Megatherium americanum*), a giant ground sloth | `megatherium` | `quadruped` |
| Ice Age | Glyptodon (*Glyptodon clavipes*) | `glyptodon` | `quadruped` |

56 in all. The dodo stayed in Animals, with the birds: it died out in the late 1600s, so it is not prehistoric.

## Folder layout

```
3D Character Models/Dinosaurs/
  PLAN.md          this plan
  README.md        the guide, once there are models to use
  build/
    species/       one plan per species, and README.md
    prompts/       the model-sheet prompts (generated by ../Animals/build/make_prompts.py)
    .reference/    <id>/model-sheet.jpg for each species (not committed)
    .renders/      review sheets (not committed; the app skips dot folders)
  Paleozoic/       <id>.glb and screenshots/ for each species of that era, as in the table
  Triassic/
  Jurassic/
  Cretaceous/
  Cenozoic/        after the dinosaurs, before the Ice Age
  Ice Age/
```

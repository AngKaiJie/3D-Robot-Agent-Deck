# Species plans

One JSON file per species, in the same format as the Animals plans: see
[the plan format](../../../Animals/build/species/README.md). The only difference is `folder`, the era: `Paleozoic`,
`Triassic`, `Jurassic`, `Cretaceous`, `Cenozoic` (after the dinosaurs, before the Ice Age) or `Ice Age`.

[`make_prompts.py`](../../../Animals/build/make_prompts.py), in Animals, checks these plans and writes this collection's
`build/prompts/` from them. Run it after any change, and never edit `build/prompts/` by hand.

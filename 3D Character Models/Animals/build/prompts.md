# Style-preview prompts

The prompts that found the style and made the style anchor, `build/.reference/style.jpg`, kept as a record. The
style is **glossy vinyl designer-toy animals**, with segmented "flexi toy" joints for animals with many legs or arms,
chosen from the research in `reports/Open source 3D animal style gaps.md`.

**The model-sheet prompt for every animal is in [prompts/](prompts/README.md)**, generated from the plans in
`species/` by `make_prompts.py`.

Made in Google Flow: **Image** mode, model **Nano Banana 2.1**. Save each image you keep in `build/.reference/`.

## Style preview 1: five animals in a row

Settings: 16:9, Thinking **High**, Extra thorough **x2**.

To keep the look of an earlier result and change only the poses, attach that image as a reference and add this line
at the start of the prompt: `Keep the exact style, colours and materials of the attached image; change only the poses.`

```
A 3D render of five collectible vinyl designer-toy animals side by side in a row, all in exactly the same style, shown at similar sizes for comparison: a red fox, a scarlet macaw, a green tree frog, an octopus and a stag beetle.

Style: smooth, rounded, glossy soft-vinyl figures, like injection-moulded designer toys. Chibi proportions: oversized heads, compact bodies, short stubby limbs. Simple shapes a 3D modeller could build from spheres, capsules and rounded cones. Clean solid colour zones with crisp edges, like factory-painted vinyl: the fox is orange with a white chest and tail tip and black socks; the macaw is red with yellow and blue wing bands. No fur, no feather strands, no scales, no fine texture: markings are simple painted shapes. Big glossy black eyes with one small white highlight, friendly and calm. Glossy surface with soft, slightly satin highlights.

Poses: every animal stands or rests the way the real animal does, never upright like a cartoon character. The fox stands on all four feet, its tail relaxed behind it. The macaw stands on its two feet with its body tilted slightly forward and its wings folded against its sides. The frog sits crouched low, front legs propped straight under its chest and back legs folded beside its body. The octopus rests on the ground with its eight arms spread out flat around it and its rounded mantle rising behind its eyes. The stag beetle stands flat on the ground with its body horizontal and low, its six legs splayed out to the sides and its antler-like mandibles pointing forward. Each animal is turned three-quarters towards the viewer so its face shows. The stag beetle is as chunky and toy-like as the others and the same size as the frog, with big glossy eyes on the front of its head and thick legs.

Anatomy, keep it correct: the fox has four legs and a bushy tail; the macaw has two legs and folded wings; the frog has four legs; the octopus has exactly eight arms, none hidden behind the others, and no mouth on its face; the beetle has exactly six legs, two short antennae and large antler-like mandibles. The octopus arms and the beetle legs are built from rounded bead-like segments with small visible joints, like an articulated flexi toy.

Presentation: three-quarter view from slightly above, so the backs of the frog, octopus and beetle show, soft even studio lighting, light warm-grey seamless background, soft contact shadow under each figure. No props, no text, no logos, no packaging.

Not low-poly, not faceted, not voxel, not plush, not clay, not photorealistic.
```

## Fix: the beetle drifted out of the style

In the natural-pose lineup the poses came out right, but the beetle came out small, thin-legged and realistic. Attach
that image and edit only the beetle. Same settings.

```
Keep everything in the attached image exactly the same: the fox, macaw, frog and octopus, their poses, the camera, the lighting and the background. Change only the stag beetle on the right.

Make the stag beetle a glossy vinyl designer toy in exactly the same style as the other four: the same size as the frog, a chunky rounded body and an oversized rounded head with two big glossy black eyes, each with one small white highlight, on the front of the head, turned three-quarters towards the viewer. Keep its natural pose: body horizontal and low, flat on the ground, with exactly six thick legs splayed out to the sides, each built from rounded bead-like segments with small visible joints, like the octopus arms. Two short antennae, and large rounded antler-like mandibles pointing forward. Deep glossy navy-purple vinyl. The whole beetle sits inside the frame, spaced like the others.
```

## Style preview 2: the fox as a model sheet

Attach the style anchor, `build/.reference/style.jpg` (the approved lineup), as a reference image first.

Settings: 16:9, Thinking **High**, Extra thorough **x2**.

```
Using the attached image as the reference, create a character model sheet of the red fox on the left of it: the same vinyl designer-toy figure, with the same design, proportions, colours and materials.

Show the same fox four times in a row, evenly spaced, all the same size, standing in the same natural pose with all four feet on the ground, its head facing straight ahead along its body and its tail relaxed straight out behind it: front view, side view facing left, back view, and three-quarter view. The front, side and back views are flat orthographic views with no perspective, so they line up like a 3D modelling reference.

Keep: the smooth glossy soft-vinyl surface, chibi proportions (oversized head, compact body, short legs), crisp solid colour zones (rust-orange body, white chest, cheeks and tail tip, black socks, dark ear tips), big glossy black eyes with one small highlight. Smooth surfaces everywhere: no sculpted fur lines in the ears or on the chest, no texture.

Plain white background, soft even studio lighting, faint contact shadows. No text, no labels, no grid, no props.
```

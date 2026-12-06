# 3D designs

A collection of 3D designs made in Blender: characters, scenes and interactive React components, free to use in your
own apps, games and sites (MIT). Every model is a standard glTF file (`.glb`), so it works in three.js, React Three
Fiber, Babylon.js, Unity, Godot, Blender and any other glTF viewer.

The repo comes with a **React app** that shows all of it in one place: every model in the repo, which you can turn,
zoom, animate and download, and the interactive designs running live.

![The React app showing the Judge robot playing its Work animation](docs/gallery.jpg)

## What's here

| Design | What it is | Guide |
|---|---|---|
| **3D Agent Deck** | A live 3D view of a multi-agent run, as a React component: five robots on a space station hand cases to each other as your agents' calls start and end. | [3D Agent Deck](3D%20Agent%20Deck/) |
| **Robot** | Five rigged, animated robot characters (Idle, Walk, Work, Give, Receive, Cheer), one `.glb` each. | [3D Character Models/Robot](3D%20Character%20Models/Robot/) |

[![The 3D Agent Deck during a run](3D%20Agent%20Deck/docs/deck.gif)](3D%20Agent%20Deck/)

| | | | | |
|---|---|---|---|---|
| ![Case Lead](3D%20Character%20Models/Robot/screenshots/lead.jpg) | ![Investigation](3D%20Character%20Models/Robot/screenshots/investigation.jpg) | ![Correlation](3D%20Character%20Models/Robot/screenshots/correlation.jpg) | ![Judge](3D%20Character%20Models/Robot/screenshots/judge.jpg) | ![Report](3D%20Character%20Models/Robot/screenshots/report.jpg) |

## Use the React app

You need [Node.js](https://nodejs.org) 20 or newer.

```sh
git clone https://github.com/AngKaiJie/3D-Robot-Agent-Deck.git
cd 3D-Robot-Agent-Deck/react
npm install
npm run dev
```

Then open http://127.0.0.1:5174.

- **Down the side:** the interactive designs first, then every model in the repo, grouped by the folder it is in.
- **Pick a model** to see it: drag to turn it, right-drag to move, scroll to zoom. Its animations are buttons along the
  bottom, with its triangle count. **Download** saves the `.glb`.
- **Pick an interactive design** to see it running. The 3D Agent Deck runs a made-up agent system, one case after
  another.
- **Every view has its own address**, like `#3D Character Models/Robot/judge.glb`, so you can bookmark or share it.

### Add a model

Save a `.glb` or `.gltf` anywhere in the repo outside `react/`. It shows up in the app at once, with no list to edit
and no restart. A `.gltf` can keep its `.bin` and textures beside it.

To give it a picture in the side list, save one as `screenshots/<model name>.jpg` (or `.png`, `.webp`) in the model's
folder, as `3D Character Models/Robot/screenshots/judge.jpg` does for `judge.glb`.

### Add an interactive design

An interactive design is a React component in its own package under `react/`, like `react/Robot Agent Deck/`:

1. Add the package's folder name to `workspaces` in [react/package.json](react/package.json).
2. Point its name at its source in `resolve.alias` in [react/vite.config.ts](react/vite.config.ts) and in `paths` in
   [react/tsconfig.json](react/tsconfig.json), so the app runs it without building it first.
3. Add a line for it to `SHOWCASES` in [react/src/showcases.tsx](react/src/showcases.tsx). Load its models with
   `fileUrl("<path in the repo>")`.

### Put it online

```sh
npm run build
```

`react/dist/` is then a static site, with every model copied in at `models/<its path in the repo>`. Host it anywhere
that serves files (GitHub Pages, Netlify, an S3 bucket). Serving it from a sub-path, such as a GitHub Pages project
site? Build it with that path: `npm run build -- --base=/3D-Robot-Agent-Deck/`.

### Other commands

Run these in `react/`:

| Command | What it does |
|---|---|
| `npm test` | Every package's tests |
| `npm run typecheck` | Type-checks the app and every package |
| `npm run build -w "Robot Agent Deck"` | Builds one package into its `dist/` |
| `npm pack -w "Robot Agent Deck"` | Packs one package into a `.tgz` you can `npm install` in another app |

## Use a design in your own app

Each design's folder has a guide to using it outside this repo:

- **3D Agent Deck:** install the React package and feed it your agents' run. See [3D Agent Deck](3D%20Agent%20Deck/).
- **Robot:** load the `.glb` files in three.js, React Three Fiber or any engine. See
  [3D Character Models/Robot](3D%20Character%20Models/Robot/).

## How the repo is laid out

```
3D Agent Deck/            the Agent Deck's models (assets/), pictures (docs/) and guide
3D Character Models/
  Robot/                  five robot .glb files, a picture of each, and a guide
react/                    the React app
  src/                    the app: model list, model viewer, interactive designs
  modelsPlugin.ts         finds every model in the repo and serves it to the app
  Robot Agent Deck/       the Agent Deck's React package (3d-robot-agent-deck)
docs/                     pictures for this page
```

## License

MIT, for everything in this repo: the models, pictures and code. See [LICENSE](LICENSE).

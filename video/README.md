# Demo video

A [Remotion](https://www.remotion.dev) project that makes [../docs/demo.mp4](../docs/demo.mp4): a title, the deck
running live with captions, a code card and an outro (42 s, 1920×1080, 30 fps).

The deck animates with React Three Fiber's own clock, which Remotion cannot step frame by frame. So the deck is not
rendered inside Remotion: `record.mjs` records the real example app running in a headless browser on your GPU, and
the video plays that footage (`public/footage.mp4`) under its captions.

## Make the video

```sh
npm install
# 1. In the repo root, start the example app (http://127.0.0.1:5174):
npm --prefix .. run dev
# 2. Record one whole run of it to public/footage.mp4 (about 50 s; needs Edge, or Chrome with BROWSER=chrome):
node record.mjs
# 3. Preview and edit in Remotion Studio, then render:
npm run dev
npx remotion render DemoVideo ../docs/demo.mp4 --crf=20
```

`public/footage.mp4` is not committed (13 MB): record it before rendering.

## Scenes

| File | Scene |
|---|---|
| `src/Intro.tsx` | The title |
| `src/DeckScene.tsx` | The footage at 1.5x with captions timed to the example's run (a moment `T` seconds into the run is at frame `(T - 2) * 20`) |
| `src/CodeScene.tsx` | Install and use |
| `src/Outro.tsx` | The repository |
| `src/DemoVideo.tsx` | The scenes in order, with fades |

The captions' timings follow the made-up run in `../examples/demo/fakeAgents.ts`; change one, change the other.

Remotion is free for individuals and small teams; see [its license](https://www.remotion.dev/docs/license).

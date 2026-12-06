// Records the example app's deck through one whole made-up run, as public/footage.mp4 (30 fps, starting the moment the
// run starts), for the video to build on. Start the example first (`npm run dev` in the repo root), then:
//   node record.mjs [url]
// Needs Microsoft Edge or Google Chrome installed (set BROWSER=chrome for Chrome). The browser runs headless on the GPU.
import { spawnSync } from "node:child_process"
import { mkdirSync, rmSync, writeFileSync } from "node:fs"
import { chromium } from "playwright-core"

const URL = process.argv[2] ?? "http://127.0.0.1:5174/"
const LENGTH = 47  // seconds of the run: it completes at 44 s and the result lands in the bay
const FPS = 30
const FRAMES = "footage-frames"
// What the camera does, in seconds from the run's start: follow the Judge while it works, then back to the whole station.
const SHOTS = [[25.5, ".agent-deck__chip[title='Follow Judge']"], [32, ".agent-deck__button"]]

rmSync(FRAMES, { recursive: true, force: true })
mkdirSync(FRAMES)
const browser = await chromium.launch({ channel: process.env.BROWSER === "chrome" ? "chrome" : "msedge", headless: true,
  args: ["--enable-gpu", "--ignore-gpu-blocklist", "--use-angle=d3d11"] })
const page = await browser.newPage({ viewport: { width: 1232, height: 920 }, deviceScaleFactor: 1.5 })
const cdp = await page.context().newCDPSession(page)
const frames = []
cdp.on("Page.screencastFrame", ({ data, metadata, sessionId }) => {
  frames.push({ at: metadata.timestamp * 1000, data })
  cdp.send("Page.screencastFrameAck", { sessionId }).catch(() => {})
})
await cdp.send("Page.startScreencast", { format: "jpeg", quality: 95, maxWidth: 1848, maxHeight: 1380 })
await page.goto(URL)
// The example's agents start when its script runs, just before DOMContentLoaded.
const start = await page.evaluate(() => performance.timeOrigin + performance.getEntriesByType("navigation")[0].domContentLoadedEventStart)
for (const [at, selector] of SHOTS) {
  await page.waitForTimeout(Math.max(0, start + at * 1000 - Date.now()))
  await page.click(selector)
}
await page.waitForTimeout(Math.max(0, start + LENGTH * 1000 - Date.now()))
await cdp.send("Page.stopScreencast")
await browser.close()

// Constant frame rate: each output frame shows the last frame painted by its time.
let k = 0
for (let i = 0; i < LENGTH * FPS; i++) {
  const t = start + i * 1000 / FPS
  while (k + 1 < frames.length && frames[k + 1].at <= t) k++
  writeFileSync(`${FRAMES}/${String(i).padStart(5, "0")}.jpg`, Buffer.from(frames[k].data, "base64"))
}
console.log(`${frames.length} frames painted in ${LENGTH} s; writing public/footage.mp4`)
const ffmpeg = spawnSync("npx", ["remotion", "ffmpeg", "-y", "-framerate", String(FPS), "-i", `${FRAMES}/%05d.jpg`,
  "-c:v", "libx264", "-crf", "16", "-preset", "slow", "-pix_fmt", "yuv420p", "public/footage.mp4"], { stdio: "inherit", shell: true })
rmSync(FRAMES, { recursive: true, force: true })
process.exit(ffmpeg.status ?? 1)

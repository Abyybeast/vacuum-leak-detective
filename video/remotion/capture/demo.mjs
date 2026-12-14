// Scripted capture of the interactive demo (demo/index.html) for the `use_demo` scene.
//
//   node capture/demo.mjs <demo-url> <out-dir> [frames]
//
// One 1920x1080 screenshot per video frame (30 fps). The curves tab has no time-based
// animation (only the 3D tab runs requestAnimationFrame), so the frames are deterministic
// without faking the clock: each frame is the page after the scripted input for that frame.
// Script: hold on the default chamber, move the leak-rate slider from its default to the
// case-study leak (2e-5 Pa m3/s, the demo's "Real leak" preset), run the rate-of-rise test,
// press Diagnose (rule baseline), hold.
import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";

const [url, out, framesArg] = process.argv.slice(2);
if (!url || !out) {
  console.error("usage: node capture/demo.mjs <demo-url> <out-dir> [frames]");
  process.exit(2);
}
const FRAMES = Number(framesArg || 750);
const CASE_LEAK = 2e-5; // same value as the demo preset 'Real leak' and video_numbers.json
const cue = (s) => Math.round(s * FRAMES); // cue points as fractions of the scene
const SLIDE_FROM = cue(0.08), SLIDE_TO = cue(0.26), ROR_AT = cue(0.38), DIAG_AT = cue(0.56);

fs.mkdirSync(out, { recursive: true });
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
const errors = [];
page.on("pageerror", (e) => errors.push(String(e)));
page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
await page.goto(url, { waitUntil: "networkidle" });
await page.waitForSelector("#fig_pd .main-svg");

// slider position (0..1000, log scale) of the default and the case-study leak rate
const pos = await page.evaluate((q) => {
  const s = document.getElementById("s_q_leak");
  const lo = Math.log10(1e-11), hi = Math.log10(1e-4); // CONTROLS q_leak range in app.js
  return { from: Number(s.value), to: Math.round(((Math.log10(q) - lo) / (hi - lo)) * 1000) };
}, CASE_LEAK);

const setSlider = (v) =>
  page.evaluate((val) => {
    const s = document.getElementById("s_q_leak");
    s.value = String(val);
    s.dispatchEvent(new Event("input", { bubbles: true }));
  }, v);
const ease = (t) => (t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t));

for (let f = 1; f <= FRAMES; f++) {
  if (f >= SLIDE_FROM && f <= SLIDE_TO) {
    const t = ease((f - SLIDE_FROM) / (SLIDE_TO - SLIDE_FROM));
    await setSlider(Math.round(pos.from + (pos.to - pos.from) * t));
  }
  if (f === ROR_AT) await page.click("#btn_ror");
  if (f === DIAG_AT) await page.click("#btn_diag");
  await page.screenshot({ path: path.join(out, `frame_${String(f).padStart(4, "0")}.png`) });
}
const label = await page.textContent("#diagnosis h3, #diagnosis .label, #diagnosis").catch(() => "");
await browser.close();
console.log(`frames ${FRAMES} -> ${out}`);
console.log(`diagnosis: ${String(label).trim().split("\n")[0]}`);
if (errors.length) {
  console.error("page errors:\n" + errors.join("\n"));
  process.exit(1);
}

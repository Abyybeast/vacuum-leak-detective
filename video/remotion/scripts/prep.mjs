// Gather everything the Remotion composition reads into src/generated/data.json and link the
// media folders into public/ (junctions on Windows, symlinks elsewhere).
//
//   node scripts/prep.mjs
//
// Inputs (all produced by the Python side, see video/README.md):
//   video/timeline.json, video/audio.json, video/build/captions.json,
//   video/build/manifest.json (vld video check), video/build/terminal/*.txt,
//   docs/media/numbers.json, video/build/video_numbers.json
// Media: public/video -> $VLD_RESULTS_DIR/video, public/media -> docs/media
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const project = path.resolve(here, "..");
const repo = path.resolve(project, "..", "..");
const videoDir = path.join(repo, "video");
const build = path.join(videoDir, "build");

const readJson = (p) => JSON.parse(fs.readFileSync(p, "utf-8"));

function envValue(name) {
  if (process.env[name]) return process.env[name];
  const env = path.join(repo, ".env");
  if (!fs.existsSync(env)) return undefined;
  for (const line of fs.readFileSync(env, "utf-8").split(/\r?\n/)) {
    const m = line.match(/^\s*([A-Z_]+)\s*=\s*(.*)\s*$/);
    if (m && m[1] === name) return m[2].replace(/^["']|["']$/g, "");
  }
  return undefined;
}

// Terminal logs: UTF-8, or UTF-16 with a BOM (older PowerShell Tee-Object runs).
function readLog(p) {
  const b = fs.readFileSync(p);
  const text = b[0] === 0xff && b[1] === 0xfe ? b.subarray(2).toString("utf16le") : b.toString("utf-8");
  return text.replace(/\r/g, "").replace(/\s+$/, "").split("\n");
}

function link(name, target) {
  const at = path.join(project, "public", name);
  fs.mkdirSync(path.dirname(at), { recursive: true });
  let exists = true;
  try {
    fs.lstatSync(at);
  } catch {
    exists = false;
  }
  if (!exists) {
    fs.symlinkSync(target, at, process.platform === "win32" ? "junction" : "dir");
    return;
  }
  let real = null;
  try {
    real = fs.realpathSync(at);
  } catch {
    /* broken link */
  }
  if (real !== fs.realpathSync(target)) {
    throw new Error(`public/${name} exists and does not point at ${target}; move it away first`);
  }
}

// Frame numbers present on disk, as [first, last] ranges (laptop and Mac fill different ranges).
function haveRanges(folder) {
  if (!fs.existsSync(folder)) return [];
  const nums = fs
    .readdirSync(folder)
    .map((f) => /^frame_(\d{4})\.png$/.exec(f))
    .filter(Boolean)
    .map((m) => Number(m[1]))
    .sort((a, b) => a - b);
  const ranges = [];
  for (const n of nums) {
    const last = ranges[ranges.length - 1];
    if (last && n === last[1] + 1) last[1] = n;
    else ranges.push([n, n]);
  }
  return ranges;
}

const results = envValue("VLD_RESULTS_DIR");
if (!results) throw new Error("VLD_RESULTS_DIR is not set (repo .env)");
const videoMedia = path.join(results, "video");
link("video", videoMedia);
link("media", path.join(repo, "docs", "media"));

const timeline = readJson(path.join(videoDir, "timeline.json"));
const manifestPath = path.join(build, "manifest.json");
if (!fs.existsSync(manifestPath)) throw new Error("run `uv run vld video check --allow-incomplete` first");
const manifest = readJson(manifestPath);
for (const scene of Object.values(manifest)) scene.have = haveRanges(path.join(videoMedia, scene.folder));

// Commands exactly as scripts/fresh_clone_check.ps1 ran them.
const ps1 = fs.readFileSync(path.join(repo, "scripts", "fresh_clone_check.ps1"), "utf-8");
const commands = Object.fromEntries([...ps1.matchAll(/name = "([^"]+)"; cmd = "([^"]+)"/g)].map((m) => [m[1], m[2]]));
const terminal = ["vld-generate", "vld-diagnose"].map((name, i) => ({
  command: commands[name],
  output: readLog(path.join(build, "terminal", `${i + 2}-${name}.txt`)),
}));

const numbers = readJson(path.join(repo, "docs", "media", "numbers.json"));
const data = {
  timeline,
  captions: readJson(path.join(build, "captions.json")),
  audio: readJson(path.join(videoDir, "audio.json")),
  manifest,
  terminal,
  accuracy: { rules: numbers.diagnosis.rules_accuracy, ml: numbers.diagnosis.ml_accuracy, n: numbers.diagnosis.n_scenarios },
  case: readJson(path.join(build, "video_numbers.json")).values,
};
const out = path.join(project, "src", "generated", "data.json");
fs.mkdirSync(path.dirname(out), { recursive: true });
fs.writeFileSync(out, JSON.stringify(data, null, 1));
const incomplete = Object.entries(manifest).filter(([, s]) => !s.ok).map(([k]) => k);
console.log(`data        : ${out}`);
console.log(`incomplete  : ${incomplete.length ? incomplete.join(", ") : "none"}`);

// node scripts/render.mjs explainer | loop | still [scene ...]
//   explainer -> $VLD_RESULTS_DIR/video/vacuum-leak-detective-explainer.mp4 (refuses to start
//                unless `uv run vld video check` passes: every frame rendered, none empty)
//   loop      -> docs/media/explainer_loop.mp4 (README loop, no sound, must stay < 5 MB)
//   still     -> $VLD_RESULTS_DIR/video/stills/<scene>.png, one still per scene (middle frame)
import { execFileSync, execSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const project = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const repo = path.resolve(project, "..", "..");
const mode = process.argv[2];
const run = (cmd, cwd = project) => execSync(cmd, { cwd, stdio: "inherit" });

function results() {
  const line = fs.readFileSync(path.join(repo, ".env"), "utf-8").split(/\r?\n/).find((l) => l.startsWith("VLD_RESULTS_DIR="));
  if (!line) throw new Error("VLD_RESULTS_DIR is not set (repo .env)");
  return line.slice("VLD_RESULTS_DIR=".length).replace(/^["']|["']$/g, "");
}

if (mode === "explainer" || mode === "loop") {
  run("uv run vld video check", repo); // exits non-zero when any frame is missing
  run("node scripts/prep.mjs");
}

if (mode === "explainer") {
  const out = path.join(results(), "video", "vacuum-leak-detective-explainer.mp4");
  run(`npx remotion render Explainer "${out}" --codec h264 --crf 18 --audio-bitrate 192k --concurrency 50%`);
  console.log(`video       : ${out}`);
} else if (mode === "loop") {
  const out = path.join(repo, "docs", "media", "explainer_loop.mp4");
  run(`npx remotion render ReadmeLoop "${out}" --codec h264 --crf 30 --muted --concurrency 50%`);
  const mb = fs.statSync(out).size / 1e6;
  console.log(`loop        : ${out} (${mb.toFixed(2)} MB)`);
  if (mb >= 5) throw new Error("README loop is 5 MB or larger; raise --crf");
} else if (mode === "still") {
  const data = JSON.parse(fs.readFileSync(path.join(project, "src", "generated", "data.json"), "utf-8"));
  const wanted = new Set(process.argv.slice(3));
  const dir = path.join(results(), "video", "stills");
  fs.mkdirSync(dir, { recursive: true });
  let from = 0;
  for (const sec of data.timeline.sections) {
    for (const s of sec.scenes) {
      if (!wanted.size || wanted.has(s.id)) {
        const at = from + Math.floor(s.frames * 0.6);
        execFileSync("npx", ["remotion", "still", "Explainer", path.join(dir, `${s.id}.png`), `--frame=${at}`], {
          cwd: project,
          stdio: "inherit",
          shell: true,
        });
      }
      from += s.frames;
    }
  }
  console.log(`stills      : ${dir}`);
} else {
  console.error("usage: node scripts/render.mjs explainer | loop | still [scene ...]");
  process.exit(2);
}

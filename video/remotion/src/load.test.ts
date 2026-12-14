// node --test src/load.test.ts   (Node 24 strips the types itself)
import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { captionsFor, has, sceneTable, sfxCues, totalFrames } from "./load.ts";

const here = path.dirname(fileURLToPath(import.meta.url));
const video = path.resolve(here, "..", "..");
const read = (p: string) => JSON.parse(fs.readFileSync(path.join(video, p), "utf-8"));
const timeline = read("timeline.json");

test("timeline total matches Explainer duration", () => {
  assert.equal(totalFrames(timeline), 6900);
});

test("scenes follow each other without gaps", () => {
  const table = sceneTable(timeline);
  table.forEach((s, i) => assert.equal(s.from, i === 0 ? 0 : table[i - 1].from + table[i - 1].frames));
  assert.equal(table[0].sectionStart, true);
  assert.equal(table.filter((s) => s.sectionStart).length, timeline.sections.length);
});

test("every scene with a frame source has its frame count in the manifest", () => {
  const manifest = read("build/manifest.json");
  for (const s of sceneTable(timeline).filter((x) => ["blender", "chart", "capture"].includes(x.source))) {
    assert.ok(manifest[s.id], `${s.id} missing from manifest (run vld video check)`);
    assert.equal(manifest[s.id].frames, s.frames, s.id);
  }
});

test("captions stay inside their scene", () => {
  const table = sceneTable(timeline);
  const captions = read("build/captions.json");
  for (const s of table) for (const c of captionsFor(captions, s.id)) assert.ok(c.start >= 0 && c.end <= s.frames, `${s.id}: ${c.text}`);
  assert.equal(table.reduce((n, s) => n + captionsFor(captions, s.id).length, 0), captions.length);
});

test("sound effects land inside the composition at scene offset + cue", () => {
  const table = sceneTable(timeline);
  const cues = sfxCues(read("audio.json"), table);
  assert.ok(cues.length > 0);
  const hook = table.find((s) => s.id === "case_leak_check")!;
  assert.ok(cues.some((c) => c.from >= hook.from && c.from < hook.from + hook.frames && c.file === "beep.mp3"));
  for (const c of cues) assert.ok(c.from >= 0 && c.from < totalFrames(timeline));
});

test("frame ranges answer whether a frame exists", () => {
  assert.equal(has([[1, 21], [187, 187]], 21), true);
  assert.equal(has([[1, 21], [187, 187]], 22), false);
  assert.equal(has([], 1), false);
});

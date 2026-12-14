// Pure timeline helpers: no Remotion imports, so `node --test` can run them directly.

export type Source = "blender" | "chart" | "capture" | "remotion" | "existing";

export interface Timeline {
  fps: number;
  width: number;
  height: number;
  sections: { id: string; scenes: { id: string; frames: number; source: Source }[] }[];
}

export interface Scene {
  id: string;
  section: string;
  source: Source;
  from: number;
  frames: number;
  sectionStart: boolean;
}

export interface Caption {
  scene: string;
  start: number;
  end: number;
  style: "title" | "caption" | "lower_third" | "callout" | "note";
  text: string;
}

export interface AudioJson {
  files: { id: string; file: string }[];
  cues: { id: string; use: "music" | "sfx"; scene?: string; at?: number; volume: number }[];
}

export interface Cue {
  file: string;
  from: number;
  volume: number;
}

export type Ranges = [number, number][];

export function sceneTable(timeline: Timeline): Scene[] {
  const table: Scene[] = [];
  let from = 0;
  for (const section of timeline.sections) {
    section.scenes.forEach((s, i) => {
      table.push({ id: s.id, section: section.id, source: s.source, from, frames: s.frames, sectionStart: i === 0 });
      from += s.frames;
    });
  }
  return table;
}

export function totalFrames(timeline: Timeline): number {
  return timeline.sections.reduce((n, sec) => n + sec.scenes.reduce((m, s) => m + s.frames, 0), 0);
}

export function captionsFor(captions: Caption[], scene: string): Caption[] {
  return captions.filter((c) => c.scene === scene);
}

function fileOf(audio: AudioJson, id: string): string {
  const f = audio.files.find((x) => x.id === id);
  if (!f) throw new Error(`audio.json: no file for cue id ${id}`);
  return f.file;
}

export function sfxCues(audio: AudioJson, table: Scene[]): Cue[] {
  return audio.cues
    .filter((c) => c.use === "sfx")
    .map((c) => {
      const scene = table.find((s) => s.id === c.scene);
      if (!scene) throw new Error(`audio.json: unknown scene ${c.scene}`);
      return { file: fileOf(audio, c.id), from: scene.from + (c.at ?? 0), volume: c.volume };
    });
}

export function musicCue(audio: AudioJson): Cue | undefined {
  const c = audio.cues.find((x) => x.use === "music");
  return c ? { file: fileOf(audio, c.id), from: 0, volume: c.volume } : undefined;
}

export function has(ranges: Ranges, n: number): boolean {
  return ranges.some(([a, b]) => n >= a && n <= b);
}

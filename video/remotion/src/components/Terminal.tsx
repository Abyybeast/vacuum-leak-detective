import React from "react";
import { useCurrentFrame } from "remotion";
import { C, prog } from "../theme";

export interface Run {
  command: string;
  output: string[];
}

const CHARS_PER_FRAME = 2;
const PROGRESS_FRAMES = 90; // tqdm lines replay in place over 3 s (the real run took 12 s)
const LINE_FRAMES = 5;

/** Frames one run needs: typing, progress replay, then the remaining lines one by one. */
function plan(run: Run, start: number) {
  const progress = run.output.filter((l) => /^\w+:\s+\d+%/.test(l));
  const rest = run.output.filter((l) => !progress.includes(l));
  const typed = start + Math.ceil(run.command.length / CHARS_PER_FRAME);
  const progEnd = typed + 12 + (progress.length ? PROGRESS_FRAMES : 0);
  return { progress, rest, typed, progEnd, end: progEnd + rest.length * LINE_FRAMES };
}

/**
 * Terminal window replaying the real output saved by scripts/fresh_clone_check.ps1.
 * Nothing is retyped by hand: commands and output come from the run itself.
 */
export const Terminal: React.FC<{ runs: Run[]; start: number; gap: number }> = ({ runs, start, gap }) => {
  const frame = useCurrentFrame();
  const lines: React.ReactNode[] = [];
  let t = start;
  runs.forEach((run, r) => {
    const p = plan(run, t);
    if (frame >= t) {
      const shownChars = Math.min(run.command.length, Math.floor((frame - t) * CHARS_PER_FRAME));
      const cursor = frame < p.typed + 8 && Math.floor(frame / 15) % 2 === 0;
      lines.push(
        <div key={`c${r}`}>
          <span style={{ color: C.green }}>PS&gt; </span>
          <span style={{ color: C.text }}>{run.command.slice(0, shownChars)}</span>
          {cursor && <span style={{ background: C.text }}>&nbsp;</span>}
        </div>,
      );
    }
    if (p.progress.length && frame >= p.typed + 12) {
      const i = Math.min(p.progress.length - 1, Math.floor(prog(frame, p.typed + 12, p.progEnd) * (p.progress.length - 1)));
      lines.push(
        <div key={`p${r}`} style={{ color: C.dim }}>
          {p.progress[i]}
        </div>,
      );
    }
    p.rest.forEach((l, k) => {
      if (frame >= p.progEnd + k * LINE_FRAMES) lines.push(<div key={`o${r}-${k}`}>{l}</div>);
    });
    t = p.end + gap;
  });
  return (
    <div
      style={{
        width: 1640,
        height: 640,
        borderRadius: 12,
        overflow: "hidden",
        background: "#0C0E11",
        boxShadow: "0 24px 80px rgba(0,0,0,0.55)",
        border: "1px solid #2B3139",
      }}
    >
      <div style={{ height: 52, background: "#232830", display: "flex", alignItems: "center", gap: 12, paddingLeft: 22 }}>
        {[C.orange, C.yellow, C.green].map((c) => (
          <div key={c} style={{ width: 16, height: 16, borderRadius: 8, background: c }} />
        ))}
        <div style={{ marginLeft: 18, color: C.dim, fontSize: 24 }}>fresh clone of vacuum-leak-detective</div>
      </div>
      <div
        style={{
          padding: "26px 34px",
          fontFamily: "Consolas, 'Cascadia Mono', 'Courier New', monospace",
          fontSize: 27,
          lineHeight: 1.45,
          color: "#D5DAE0",
          whiteSpace: "pre",
        }}
      >
        {lines}
      </div>
    </div>
  );
};

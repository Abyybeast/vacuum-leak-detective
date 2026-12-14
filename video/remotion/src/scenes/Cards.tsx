import React from "react";
import { AbsoluteFill, Img, Sequence, staticFile, useCurrentFrame } from "remotion";
import { Video } from "@remotion/media";
import type { Caption } from "../load";
import { Terminal, type Run } from "../components/Terminal";
import { C, prog, shown } from "../theme";

const CAUSE_COLOURS = [C.orange, C.yellow, C.purple, C.cyan, C.green];

/** The five causes, named from their own lower-third captions ("Real leak: ..."). */
export const CausesIntro: React.FC<{ captions: Caption[] }> = ({ captions }) => {
  const frame = useCurrentFrame();
  const names = captions
    .filter((c) => c.scene.startsWith("cause_") && c.style === "lower_third")
    .map((c) => c.text.split(":")[0]);
  return (
    <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", paddingTop: 150 }}>
      <div style={{ display: "flex", gap: 28 }}>
        {names.map((n, i) => {
          const v = shown(frame, 30 + i * 12, 142);
          return (
            <div
              key={n}
              style={{
                opacity: v,
                transform: `translateY(${(1 - v) * 30}px)`,
                display: "flex",
                alignItems: "center",
                gap: 14,
                padding: "20px 28px",
                borderRadius: 10,
                background: C.panel,
                border: `1px solid #2E353E`,
                fontSize: 36,
                color: C.text,
              }}
            >
              <div style={{ width: 18, height: 18, borderRadius: 9, background: CAUSE_COLOURS[i % CAUSE_COLOURS.length] }} />
              {n}
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

// Chamber gas balance (CLAUDE.md "Physics model (v1)"; O'Hanlon, A User's Guide to Vacuum Technology)
const TERMS: { tex: React.ReactNode; label: string; colour: string }[] = [
  { tex: <>V&thinsp;dP/dt =</>, label: "change in chamber gas", colour: C.text },
  { tex: <>Q<sub>out</sub>(t)</>, label: "walls (outgassing)", colour: C.yellow },
  { tex: <>+ Q<sub>leak</sub></>, label: "real leak", colour: C.orange },
  { tex: <>+ Q<sub>virt</sub>(t)</>, label: "trapped pocket", colour: C.purple },
  { tex: <>+ Q<sub>perm</sub></>, label: "permeation", colour: C.dim },
  { tex: <>− S<sub>eff</sub>(P)·(P − P<sub>ult</sub>)</>, label: "pump through its line", colour: C.blue },
];

export const HowEquation: React.FC = () => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", paddingBottom: 40 }}>
      <div style={{ display: "flex", gap: 30, alignItems: "flex-start" }}>
        {TERMS.map((t, i) => {
          const v = prog(frame, 30 + i * 25, 45 + i * 25);
          return (
            <div key={t.label} style={{ opacity: v, transform: `translateY(${(1 - v) * 20}px)`, textAlign: "center" }}>
              <div style={{ fontSize: 64, color: C.text, fontStyle: "italic", fontFamily: "'Cambria Math', Cambria, Georgia, serif", whiteSpace: "nowrap" }}>
                {t.tex}
              </div>
              <div style={{ height: 5, marginTop: 16, borderRadius: 3, background: t.colour, opacity: i === 0 ? 0 : 1 }} />
              <div style={{ marginTop: 14, fontSize: 26, color: C.dim, maxWidth: 260, marginInline: "auto" }}>{i === 0 ? "" : t.label}</div>
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

/** 10,000 chambers as a grid of squares, then rule baseline vs ML accuracy on the test set. */
export const HowDataset: React.FC<{ accuracy: { rules: number; ml: number }; nScenarios: number }> = ({ accuracy, nScenarios }) => {
  const frame = useCurrentFrame();
  const cols = 25;
  const rows = 8;
  const per = Math.round(nScenarios / (cols * rows));
  const grid = 1 - prog(frame, 150, 168);
  const bars = prog(frame, 175, 235);
  const fmt = (x: number) => `${(x * 100).toFixed(1)} %`;
  return (
    <AbsoluteFill style={{ justifyContent: "center", alignItems: "center" }}>
      {grid > 0 && (
        <div style={{ opacity: grid, display: "flex", flexDirection: "column", alignItems: "center", gap: 22 }}>
          <div style={{ display: "grid", gridTemplateColumns: `repeat(${cols}, 34px)`, gap: 8 }}>
            {Array.from({ length: cols * rows }, (_, i) => {
              const v = prog(frame, 25 + ((i % cols) + Math.floor(i / cols)) * 2.2, 40 + ((i % cols) + Math.floor(i / cols)) * 2.2);
              return <div key={i} style={{ width: 34, height: 34, borderRadius: 4, background: C.blue, opacity: 0.25 + 0.75 * v, transform: `scale(${0.4 + 0.6 * v})` }} />;
            })}
          </div>
          <div style={{ fontSize: 26, color: C.dim }}>{`each square = ${per} simulated chambers`}</div>
        </div>
      )}
      {bars > 0 && (
        <div style={{ position: "absolute", width: 1300, display: "flex", flexDirection: "column", gap: 44, opacity: Math.min(1, bars * 3) }}>
          {[
            { name: "Rule baseline", value: accuracy.rules, colour: "#8B949E" },
            { name: "Machine learning (gradient boosting)", value: accuracy.ml, colour: C.blue },
          ].map((b) => (
            <div key={b.name}>
              <div style={{ fontSize: 34, color: C.text, marginBottom: 12, display: "flex", justifyContent: "space-between" }}>
                <span>{b.name}</span>
                <span style={{ fontWeight: 700 }}>{fmt(b.value * bars)}</span>
              </div>
              <div style={{ height: 46, background: C.panel, borderRadius: 6, overflow: "hidden" }}>
                <div style={{ height: "100%", width: `${b.value * bars * 100}%`, background: b.colour }} />
              </div>
            </div>
          ))}
          <div style={{ fontSize: 24, color: C.dim }}>accuracy on the held-out test chambers</div>
        </div>
      )}
    </AbsoluteFill>
  );
};

export const UseTerminal: React.FC<{ runs: Run[] }> = ({ runs }) => (
  <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", paddingBottom: 120 }}>
    <Terminal runs={runs} start={25} gap={45} />
  </AbsoluteFill>
);

/** Existing renders of the CAD model: turntable, exploded view, technical drawing. */
export const CloseRenders: React.FC = () => {
  const frame = useCurrentFrame();
  const z = 1 + 0.06 * prog(frame, 200, 300);
  return (
    <AbsoluteFill style={{ background: "#000" }}>
      <Sequence durationInFrames={100}>
        <Video src={staticFile("media/turntable.mp4")} muted style={{ width: 1920, height: 1080 }} />
      </Sequence>
      <Sequence from={100} durationInFrames={100}>
        <Video src={staticFile("media/exploded.mp4")} muted trimBefore={60} style={{ width: 1920, height: 1080 }} />
      </Sequence>
      <Sequence from={200} durationInFrames={100}>
        <AbsoluteFill style={{ background: "#fff", justifyContent: "center", alignItems: "center" }}>
          <Img src={staticFile("media/chamber_drawing.png")} style={{ height: 1000, transform: `scale(${z})` }} />
        </AbsoluteFill>
      </Sequence>
    </AbsoluteFill>
  );
};

export const CloseSummary: React.FC = () => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill>
      <Img
        src={staticFile("media/hero.jpg")}
        style={{ width: 1920, height: 1080, objectFit: "cover", transform: `scale(${1.04 + 0.05 * prog(frame, 0, 300)})`, opacity: 0.32 }}
      />
      <AbsoluteFill style={{ background: "linear-gradient(to bottom, rgba(20,23,28,0.35), rgba(20,23,28,0.92))" }} />
    </AbsoluteFill>
  );
};

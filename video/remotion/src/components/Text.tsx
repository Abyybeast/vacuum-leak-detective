import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import type { Caption, Source } from "../load";
import { C, SIZE, shown } from "../theme";

// Where a caption goes depends on what is behind it:
//   overlay - full-frame picture (Blender, demo capture, existing renders)
//   band    - chart sequence (1920x880) with a 200 px text band below it
//   card    - Remotion title card (dark background)
export type Layout = "overlay" | "band" | "card";
export const layoutOf = (source: Source): Layout =>
  source === "chart" ? "band" : source === "remotion" ? "card" : "overlay";

const rise = (v: number, px = 24): React.CSSProperties => ({ opacity: v, transform: `translateY(${(1 - v) * px}px)` });

export const Note: React.FC<{ c: Caption; dark?: boolean; foot?: boolean }> = ({ c, dark, foot }) => {
  const v = shown(useCurrentFrame(), c.start, c.end);
  if (foot) {
    return (
      <AbsoluteFill style={{ justifyContent: "flex-end", alignItems: "center", paddingBottom: 110 }}>
        <div style={{ ...rise(v, 12), fontSize: 32, color: C.dim, textAlign: "center", whiteSpace: "pre-line", lineHeight: 1.4 }}>{c.text}</div>
      </AbsoluteFill>
    );
  }
  return (
    <div style={{ position: "absolute", top: 48, right: 56, ...rise(v, -12) }}>
      <div
        style={{
          fontSize: SIZE.note,
          letterSpacing: 1.5,
          textTransform: "uppercase",
          padding: "8px 16px",
          borderRadius: 6,
          color: dark ? C.ink : C.text,
          background: dark ? "rgba(255,255,255,0.75)" : "rgba(20,23,28,0.72)",
          border: `1px solid ${dark ? "rgba(0,0,0,0.15)" : "rgba(255,255,255,0.25)"}`,
        }}
      >
        {c.text}
      </div>
    </div>
  );
};

export const LowerThird: React.FC<{ c: Caption }> = ({ c }) => {
  const v = shown(useCurrentFrame(), c.start, c.end);
  return (
    <div style={{ position: "absolute", left: 72, bottom: 72, maxWidth: 1500, opacity: v, transform: `translateX(${(1 - v) * -40}px)` }}>
      <div
        style={{
          display: "flex",
          alignItems: "stretch",
          background: "rgba(20,23,28,0.86)",
          borderRadius: 6,
          overflow: "hidden",
          boxShadow: "0 8px 30px rgba(0,0,0,0.35)",
        }}
      >
        <div style={{ width: 10, background: C.orange }} />
        <div style={{ padding: "22px 34px", fontSize: SIZE.lower, lineHeight: 1.25, color: C.text }}>{c.text}</div>
      </div>
    </div>
  );
};

export const Callout: React.FC<{ c: Caption }> = ({ c }) => {
  const v = shown(useCurrentFrame(), c.start, c.end);
  return (
    <AbsoluteFill style={{ alignItems: "center", paddingTop: 56 }}>
      <div
        style={{
          ...rise(v, -16),
          fontSize: SIZE.callout,
          fontWeight: 700,
          color: C.ink,
          background: C.yellow,
          padding: "18px 34px",
          borderRadius: 8,
          maxWidth: 1600,
          textAlign: "center",
          boxShadow: "0 8px 30px rgba(0,0,0,0.3)",
        }}
      >
        {c.text}
      </div>
    </AbsoluteFill>
  );
};

/** Title or caption over a picture: bottom centre on a soft dark scrim. */
export const OverlayText: React.FC<{ c: Caption }> = ({ c }) => {
  const v = shown(useCurrentFrame(), c.start, c.end);
  const big = c.style === "title";
  return (
    <AbsoluteFill style={{ justifyContent: "flex-end", alignItems: "center" }}>
      <div
        style={{
          position: "absolute",
          inset: 0,
          opacity: v,
          background: "linear-gradient(to top, rgba(10,12,15,0.85) 0%, rgba(10,12,15,0.55) 22%, rgba(10,12,15,0) 42%)",
        }}
      />
      <div
        style={{
          ...rise(v),
          marginBottom: 90,
          maxWidth: 1600,
          textAlign: "center",
          color: C.text,
          fontSize: big ? SIZE.title : SIZE.caption,
          fontWeight: big ? 700 : 400,
          lineHeight: 1.15,
          textShadow: "0 2px 12px rgba(0,0,0,0.5)",
        }}
      >
        {c.text}
      </div>
    </AbsoluteFill>
  );
};

/** Chart band: line 1 = title or callout (bold), line 2 = caption. */
export const Band: React.FC<{ captions: Caption[] }> = ({ captions }) => {
  const frame = useCurrentFrame();
  const head = captions.filter((c) => c.style === "title" || c.style === "callout");
  const body = captions.filter((c) => c.style === "caption");
  return (
    <div style={{ position: "absolute", left: 0, right: 0, top: 880, height: 200, background: C.figure }}>
      <div style={{ position: "absolute", left: 120, right: 120, top: 0, height: 2, background: "#D0D4D8" }} />
      {head.map((c) => {
        const v = shown(frame, c.start, c.end);
        return (
          <div
            key={c.text}
            style={{
              position: "absolute",
              left: 120,
              right: 120,
              top: 26,
              ...rise(v, 12),
              fontSize: SIZE.callout,
              fontWeight: 700,
              color: c.style === "callout" ? C.orange : C.ink,
            }}
          >
            {c.text}
          </div>
        );
      })}
      {body.map((c) => {
        const v = shown(frame, c.start, c.end);
        return (
          <div
            key={c.text}
            style={{ position: "absolute", left: 120, right: 120, top: head.length ? 98 : 64, ...rise(v, 12), fontSize: SIZE.caption, color: C.ink }}
          >
            {c.text}
          </div>
        );
      })}
    </div>
  );
};

/** Text on a dark card: title at the top (or centred), caption at the bottom. */
export const CardText: React.FC<{ captions: Caption[]; centred: boolean }> = ({ captions, centred }) => {
  const frame = useCurrentFrame();
  return (
    <>
      {captions
        .filter((c) => c.style === "title")
        .map((c) => {
          const v = shown(frame, c.start, c.end);
          return (
            <AbsoluteFill
              key={c.text}
              style={{ justifyContent: centred ? "center" : "flex-start", alignItems: "center", paddingTop: centred ? 0 : 110 }}
            >
              <div style={{ ...rise(v), fontSize: centred ? 88 : SIZE.title, fontWeight: 700, color: C.text, maxWidth: 1760, textAlign: "center", lineHeight: 1.12, whiteSpace: "pre-line" }}>
                {c.text}
              </div>
              <div style={{ marginTop: 28, height: 6, borderRadius: 3, width: 160 * v, background: C.orange }} />
            </AbsoluteFill>
          );
        })}
      {captions
        .filter((c) => c.style === "caption")
        .map((c) => {
          const v = shown(frame, c.start, c.end);
          return (
            <AbsoluteFill key={c.text} style={{ justifyContent: "flex-end", alignItems: "center", paddingBottom: centred ? 250 : 90 }}>
              <div style={{ ...rise(v), fontSize: SIZE.caption, color: C.dim, maxWidth: 1600, textAlign: "center", lineHeight: 1.25 }}>{c.text}</div>
            </AbsoluteFill>
          );
        })}
    </>
  );
};

export const CaptionLayer: React.FC<{ captions: Caption[]; layout: Layout; centred?: boolean }> = ({ captions, layout, centred = false }) => (
  <AbsoluteFill>
    {layout === "band" && <Band captions={captions} />}
    {layout === "card" && <CardText captions={captions} centred={centred} />}
    {layout === "overlay" &&
      captions.filter((c) => c.style === "title" || c.style === "caption").map((c) => <OverlayText key={c.text} c={c} />)}
    {layout !== "band" && captions.filter((c) => c.style === "callout").map((c) => <Callout key={c.text} c={c} />)}
    {captions.filter((c) => c.style === "lower_third").map((c) => <LowerThird key={c.text} c={c} />)}
    {captions.filter((c) => c.style === "note").map((c) => <Note key={c.text} c={c} dark={layout === "band"} foot={layout === "card" && centred} />)}
  </AbsoluteFill>
);

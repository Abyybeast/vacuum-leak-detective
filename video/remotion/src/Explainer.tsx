import React from "react";
import { AbsoluteFill, interpolate, Sequence, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Audio } from "@remotion/media";
import data from "./generated/data.json";
import { captionsFor, musicCue, sceneTable, sfxCues, type AudioJson, type Caption, type Ranges, type Scene, type Timeline } from "./load";
import { CaptionLayer, layoutOf } from "./components/Text";
import { FrameSequence } from "./components/FrameSequence";
import { CausesIntro, CloseRenders, CloseSummary, HowDataset, HowEquation, UseTerminal } from "./scenes/Cards";
import { C, fontFamily } from "./theme";

const timeline = data.timeline as unknown as Timeline;
const captions = data.captions as unknown as Caption[];
const audio = data.audio as unknown as AudioJson;
const manifest = data.manifest as unknown as Record<string, { folder: string; have: Ranges }>;
export const TABLE = sceneTable(timeline);

// Title cards whose title sits in the middle of the frame (no other visual).
const CENTRED = new Set(["case_intro", "case_diagnosis", "close_summary"]);
const SECTION_FADE = 12;

const Picture: React.FC<{ scene: Scene }> = ({ scene }) => {
  const m = manifest[scene.id];
  switch (scene.source) {
    case "blender":
    case "capture":
      return <FrameSequence folder={m.folder} have={m.have} />;
    case "chart":
      return (
        <AbsoluteFill style={{ background: C.figure }}>
          <FrameSequence folder={m.folder} have={m.have} height={880} />
        </AbsoluteFill>
      );
    case "existing":
      return <CloseRenders />;
    case "remotion":
      switch (scene.id) {
        case "causes_intro":
          return <CausesIntro captions={captions} />;
        case "how_equation":
          return <HowEquation />;
        case "how_dataset":
          return <HowDataset accuracy={data.accuracy} nScenarios={data.accuracy.n} />;
        case "use_terminal":
          return <UseTerminal runs={data.terminal} />;
        case "close_summary":
          return <CloseSummary />;
        default:
          return null; // plain title card
      }
  }
};

export const SceneView: React.FC<{ scene: Scene }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const fadeIn = scene.sectionStart ? interpolate(frame, [0, SECTION_FADE], [1, 0], { extrapolateRight: "clamp" }) : 0;
  return (
    <AbsoluteFill style={{ background: C.bg }}>
      <Picture scene={scene} />
      <CaptionLayer captions={captionsFor(captions, scene.id)} layout={layoutOf(scene.source)} centred={CENTRED.has(scene.id)} />
      {fadeIn > 0 && <AbsoluteFill style={{ background: "#000", opacity: fadeIn }} />}
    </AbsoluteFill>
  );
};

const Soundtrack: React.FC = () => {
  const { durationInFrames } = useVideoConfig();
  const music = musicCue(audio);
  return (
    <>
      {music && (
        <Audio
          src={staticFile(`video/audio/${music.file}`)}
          volume={(f) =>
            music.volume *
            interpolate(f, [0, 45, durationInFrames - 90, durationInFrames], [0, 1, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })
          }
        />
      )}
      {sfxCues(audio, TABLE).map((c, i) => (
        <Sequence key={i} from={c.from} durationInFrames={90} name={`sfx ${c.file}`}>
          <Audio src={staticFile(`video/audio/${c.file}`)} volume={c.volume} />
        </Sequence>
      ))}
    </>
  );
};

export const Explainer: React.FC = () => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const end = interpolate(frame, [durationInFrames - 24, durationInFrames - 1], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ background: C.bg, fontFamily }}>
      {TABLE.map((s) => (
        <Sequence key={s.id} from={s.from} durationInFrames={s.frames} name={s.id}>
          <SceneView scene={s} />
        </Sequence>
      ))}
      <Soundtrack />
      {end > 0 && <AbsoluteFill style={{ background: "#000", opacity: end }} />}
    </AbsoluteFill>
  );
};

// README loop: four short cuts, no sound (GitHub plays README videos muted).
export const LOOP_CUTS: { scene: string; at: number; frames: number }[] = [
  { scene: "cause_real_leak", at: 20, frames: 60 },
  { scene: "chart_real_leak", at: 90, frames: 60 },
  { scene: "case_leak_check", at: 180, frames: 60 },
  { scene: "chart_case_after", at: 60, frames: 60 },
];
export const LOOP_FRAMES = LOOP_CUTS.reduce((n, c) => n + c.frames, 0);

export const ReadmeLoop: React.FC = () => {
  const { width } = useVideoConfig();
  let from = 0;
  return (
    <AbsoluteFill style={{ background: C.bg, fontFamily, overflow: "hidden" }}>
      <div style={{ width: 1920, height: 1080, transform: `scale(${width / 1920})`, transformOrigin: "top left" }}>
        {LOOP_CUTS.map((c) => {
          const scene = TABLE.find((s) => s.id === c.scene)!;
          const el = (
            <Sequence key={c.scene} from={from} durationInFrames={c.frames} name={c.scene}>
              <Sequence from={-c.at}>
                <SceneView scene={{ ...scene, sectionStart: false }} />
              </Sequence>
            </Sequence>
          );
          from += c.frames;
          return el;
        })}
      </div>
    </AbsoluteFill>
  );
};

import React from "react";
import { Composition } from "remotion";
import data from "./generated/data.json";
import { totalFrames, type Timeline } from "./load";
import { Explainer, LOOP_FRAMES, ReadmeLoop } from "./Explainer";

const timeline = data.timeline as unknown as Timeline;

export const RemotionRoot: React.FC = () => (
  <>
    <Composition
      id="Explainer"
      component={Explainer}
      durationInFrames={totalFrames(timeline)}
      fps={timeline.fps}
      width={timeline.width}
      height={timeline.height}
    />
    <Composition id="ReadmeLoop" component={ReadmeLoop} durationInFrames={LOOP_FRAMES} fps={timeline.fps} width={1280} height={720} />
  </>
);

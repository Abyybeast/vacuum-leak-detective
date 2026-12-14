import React from "react";
import { AbsoluteFill, Img, staticFile, useCurrentFrame } from "remotion";
import { has, type Ranges } from "../load";
import { C } from "../theme";

/**
 * One PNG per video frame from $VLD_RESULTS_DIR/video/<folder>/ (linked as public/video).
 * A frame not rendered yet shows a placeholder, so Studio works while Blender is still
 * rendering; the final render refuses to start unless `vld video check` passes.
 */
export const FrameSequence: React.FC<{ folder: string; have: Ranges; height?: number }> = ({ folder, have, height = 1080 }) => {
  const n = useCurrentFrame() + 1;
  if (!has(have, n)) {
    return (
      <AbsoluteFill style={{ height, background: C.panel, justifyContent: "center", alignItems: "center", color: C.dim, fontSize: 36 }}>
        {`${folder} · frame ${n} not rendered yet`}
      </AbsoluteFill>
    );
  }
  return <Img src={staticFile(`video/${folder}/frame_${String(n).padStart(4, "0")}.png`)} style={{ width: 1920, height, display: "block" }} />;
};

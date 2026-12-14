import { loadFont } from "@remotion/google-fonts/Inter";
import { Easing, interpolate } from "remotion";

// Inter, SIL Open Font License 1.1
export const { fontFamily } = loadFont("normal", { weights: ["400", "700"], subsets: ["latin"] });

// MATLAB default line colours (project palette) + dark title-card neutrals
export const C = {
  blue: "#0072BD",
  orange: "#D95319",
  yellow: "#EDB120",
  purple: "#7E2F8E",
  green: "#77AC30",
  cyan: "#4DBEEE",
  figure: "#F0F0F0",
  bg: "#14171C",
  panel: "#1E232A",
  text: "#F4F5F6",
  dim: "#A3ACB6",
  ink: "#1B1F24",
};

export const SIZE = { title: 76, caption: 44, lower: 44, callout: 42, note: 26 };

const EASE = Easing.bezier(0.22, 1, 0.36, 1); // ease-out
export const IN = 10; // ~330 ms at 30 fps
export const OUT = 8;

/** 0..1 visibility of an element shown from `start` to `end` (scene frames), eased in and out. */
export function shown(frame: number, start: number, end: number): number {
  if (frame < start || frame > end) return 0;
  const a = interpolate(frame, [start, start + IN], [0, 1], { extrapolateRight: "clamp", easing: EASE });
  const b = interpolate(frame, [end - OUT, end], [1, 0], { extrapolateLeft: "clamp", easing: EASE });
  return Math.min(a, b);
}

/** eased 0..1 progress between two frames */
export function prog(frame: number, a: number, b: number): number {
  return interpolate(frame, [a, b], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: EASE });
}

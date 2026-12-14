"""Explainer video: check that every frame sequence is complete before Remotion assembles it.

A scene folder is complete when it holds exactly frame_0001.png .. frame_NNNN.png for the
scene's frame count in video/timeline.json, none of them empty, and no Syncthing conflict
copies (two machines render into the same synced folder).
"""

from __future__ import annotations

import json
from pathlib import Path

# timeline "source" -> sub-folder of $VLD_RESULTS_DIR/video/
STAGE_OF_SOURCE = {"blender": "blender", "chart": "charts", "capture": "capture"}


def frame_scenes(timeline: dict) -> dict[str, tuple[str, int]]:
    """Scenes that come from a frame sequence: {scene: (source, frames)}."""
    return {s["id"]: (s["source"], s["frames"]) for sec in timeline["sections"]
            for s in sec["scenes"] if s["source"] in STAGE_OF_SOURCE}


def check(scenes: dict[str, tuple[str, int]], video_root: Path) -> dict[str, dict]:
    """Report per scene: found frames, missing and empty frame numbers, conflict files, ok."""
    report = {}
    for scene, (source, n) in scenes.items():
        folder = video_root / STAGE_OF_SOURCE[source] / scene
        files = list(folder.glob("*.png")) if folder.is_dir() else []
        conflicts = sorted(p.name for p in files if ".sync-conflict-" in p.name)
        frames = {p.name: p for p in files if ".sync-conflict-" not in p.name}
        missing, empty = [], []
        for i in range(1, n + 1):
            p = frames.get(f"frame_{i:04d}.png")
            if p is None:
                missing.append(i)
            elif p.stat().st_size == 0:
                empty.append(i)
        found = n - len(missing)
        report[scene] = {
            "source": source, "folder": f"{STAGE_OF_SOURCE[source]}/{scene}", "frames": n,
            "found": found, "missing": missing, "empty": empty, "conflicts": conflicts,
            "ok": not missing and not empty and not conflicts,
        }
    return report


def write_manifest(report: dict[str, dict], path: Path) -> None:
    """Manifest read by video/remotion (scripts/prep.mjs)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    slim = {k: {kk: v[kk] for kk in ("source", "folder", "frames", "found", "ok")}
            | {"missing": v["missing"][:50]} for k, v in report.items()}
    path.write_text(json.dumps(slim, indent=1), encoding="utf-8")

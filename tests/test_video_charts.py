"""Explainer video: animated chart frame sequences."""

import json
from pathlib import Path

import numpy as np
from PIL import Image

from vld.video.charts import CHART_SCENES, render_sequence

ROOT = Path(__file__).resolve().parents[1]
SMALL = (480, 270)


def _orange_pixels(path: Path) -> int:
    a = np.asarray(Image.open(path).convert("RGB")).astype(int)
    return int((np.abs(a - [0xD9, 0x53, 0x19]).sum(axis=2) < 60).sum())


def test_sequence_length_matches_request(tmp_path) -> None:
    n = render_sequence("chart_real_leak", tmp_path, frames=12, size=SMALL)
    assert n == 12
    assert sorted(p.name for p in tmp_path.glob("frame_*.png"))[-1] == "frame_0012.png"


def test_first_frame_shows_less_curve_than_last(tmp_path) -> None:
    render_sequence("chart_real_leak", tmp_path, frames=12, size=SMALL)
    assert _orange_pixels(tmp_path / "frame_0001.png") < _orange_pixels(tmp_path / "frame_0012.png")


def test_frames_have_the_requested_size(tmp_path) -> None:
    render_sequence("chart_ror_shapes", tmp_path, frames=2, size=SMALL)
    assert Image.open(tmp_path / "frame_0002.png").size == SMALL


def test_every_chart_scene_in_timeline_is_known() -> None:
    tl = json.loads((ROOT / "video/timeline.json").read_text(encoding="utf-8"))
    charts = {s["id"] for sec in tl["sections"] for s in sec["scenes"] if s["source"] == "chart"}
    assert charts == set(CHART_SCENES)

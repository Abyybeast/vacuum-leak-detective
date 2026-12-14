"""Explainer video: Blender scenes (video/blender/scenes.py). Renders skip without Blender."""

import json
import os
from pathlib import Path

import pytest

from vld import render

if not Path(os.environ.get("VLD_BLENDER", "missing")).is_file():
    from dotenv import find_dotenv, load_dotenv

    load_dotenv(find_dotenv(usecwd=True))
HAS_BLENDER = Path(os.environ.get("VLD_BLENDER", "missing")).is_file()
ROOT = Path(__file__).resolve().parents[1]
VIDEO_SCRIPT = ROOT / "video" / "blender" / "scenes.py"
TIMELINE = json.loads((ROOT / "video" / "timeline.json").read_text(encoding="utf-8"))
BLENDER_SCENES = [s["id"] for sec in TIMELINE["sections"] for s in sec["scenes"]
                  if s["source"] == "blender"]


def test_every_blender_scene_has_a_builder() -> None:
    text = VIDEO_SCRIPT.read_text(encoding="utf-8")
    for scene in BLENDER_SCENES:
        assert f'"{scene}"' in text, scene


def test_run_script_rejects_a_missing_script(tmp_path) -> None:
    with pytest.raises(render.RenderError, match="no Blender script"):
        render.run_script(tmp_path / "nope.py", "hook_gauge", tmp_path)


@pytest.mark.skipif(not (HAS_BLENDER and (render.default_parts() / "body.stl").is_file()),
                    reason="needs Blender and the part STL files")
@pytest.mark.parametrize("scene", BLENDER_SCENES)
def test_scene_renders_one_tiny_frame(tmp_path, scene) -> None:
    res = render.run_script(VIDEO_SCRIPT, scene, tmp_path, frames="1-1", samples=4, percent=10,
                            device="CPU")
    assert len(res.frames) == 1 and res.frames[0].path.stat().st_size > 1000
    assert res.resolution == "1920x1080"

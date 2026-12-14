"""Explainer video: timeline, on-screen script and caption resolver."""

import json
import re
from pathlib import Path

import pytest

from vld.video.captions import load_numbers, resolve, to_srt

ROOT = Path(__file__).resolve().parents[1]
TIMELINE = json.loads((ROOT / "video/timeline.json").read_text(encoding="utf-8"))
SCRIPT = json.loads((ROOT / "video/script.json").read_text(encoding="utf-8"))


def scene_frames() -> dict[str, int]:
    return {s["id"]: s["frames"] for sec in TIMELINE["sections"] for s in sec["scenes"]}


def test_resolve_fills_placeholders() -> None:
    out = resolve([{"scene": "how", "start": 0, "end": 60, "text": "ML {ml_accuracy}",
                    "style": "caption"}], {"ml_accuracy": "87.7 %"})
    assert out[0]["text"] == "ML 87.7 %"


def test_resolve_names_missing_key() -> None:
    with pytest.raises(KeyError, match="rules_accuracy"):
        resolve([{"scene": "how", "start": 0, "end": 1, "text": "{rules_accuracy}",
                  "style": "caption"}], {})


def test_script_has_no_bare_digits() -> None:
    """Digits only inside {placeholders}: every number on screen comes from a numbers file."""
    for item in SCRIPT:
        assert not re.search(r"\d", re.sub(r"\{[a-z0-9_]+\}", "", item["text"])), item


def test_script_scenes_exist_and_fit() -> None:
    frames = scene_frames()
    for item in SCRIPT:
        assert item["scene"] in frames, item
        assert 0 <= item["start"] < item["end"] <= frames[item["scene"]], item
        assert item["style"] in {"title", "caption", "lower_third", "callout", "note"}, item


def test_timeline_length_between_3_and_4_minutes() -> None:
    total = sum(scene_frames().values())
    assert 180 * TIMELINE["fps"] <= total <= 240 * TIMELINE["fps"]


def test_timeline_scene_ids_are_unique() -> None:
    ids = [s["id"] for sec in TIMELINE["sections"] for s in sec["scenes"]]
    assert len(ids) == len(set(ids))


def test_srt_times_are_absolute() -> None:
    timeline = {"fps": 30, "sections": [{"id": "a", "scenes": [
        {"id": "s1", "frames": 90, "source": "remotion"},
        {"id": "s2", "frames": 60, "source": "remotion"}]}]}
    srt = to_srt([{"scene": "s1", "start": 0, "end": 30, "text": "first", "style": "caption"},
                  {"scene": "s2", "start": 0, "end": 45, "text": "second", "style": "caption"}],
                 timeline)
    assert "1\n00:00:00,000 --> 00:00:01,000\nfirst\n" in srt
    assert "2\n00:00:03,000 --> 00:00:04,500\nsecond\n" in srt


def test_load_numbers_rejects_duplicate_keys(tmp_path) -> None:
    media, build = tmp_path / "media", tmp_path / "build"
    media.mkdir()
    build.mkdir()
    (media / "numbers.json").write_text(json.dumps({"readme": {"a": "1"}}), encoding="utf-8")
    (build / "video_numbers.json").write_text(json.dumps({"captions": {"a": "2"}}),
                                              encoding="utf-8")
    with pytest.raises(ValueError, match="a"):
        load_numbers(media, build)


def test_load_numbers_merges(tmp_path) -> None:
    media, build = tmp_path / "media", tmp_path / "build"
    media.mkdir()
    build.mkdir()
    (media / "numbers.json").write_text(json.dumps({"readme": {"a": "1"}}), encoding="utf-8")
    (build / "video_numbers.json").write_text(json.dumps({"captions": {"b": "2"}}),
                                              encoding="utf-8")
    assert load_numbers(media, build) == {"a": "1", "b": "2"}

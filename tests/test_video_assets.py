"""Explainer video: completeness check of the frame sequences (`vld video check`)."""

from pathlib import Path

from vld.video.assets import STAGE_OF_SOURCE, check

SCENES = {"cause_real_leak": ("blender", 3), "chart_real_leak": ("chart", 2)}


def _write(folder: Path, n: int) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for i in range(1, n + 1):
        (folder / f"frame_{i:04d}.png").write_bytes(b"png")


def _fill(root: Path) -> None:
    for scene, (source, n) in SCENES.items():
        _write(root / STAGE_OF_SOURCE[source] / scene, n)


def test_complete_folders_pass(tmp_path) -> None:
    _fill(tmp_path)
    report = check(SCENES, tmp_path)
    assert all(r["ok"] for r in report.values())
    assert report["cause_real_leak"]["found"] == 3


def test_missing_frame_is_reported(tmp_path) -> None:
    _fill(tmp_path)
    (tmp_path / "blender" / "cause_real_leak" / "frame_0002.png").unlink()
    r = check(SCENES, tmp_path)["cause_real_leak"]
    assert not r["ok"]
    assert r["missing"] == [2]


def test_zero_byte_frame_is_reported(tmp_path) -> None:
    _fill(tmp_path)
    (tmp_path / "charts" / "chart_real_leak" / "frame_0001.png").write_bytes(b"")
    r = check(SCENES, tmp_path)["chart_real_leak"]
    assert not r["ok"]
    assert r["empty"] == [1]


def test_sync_conflict_file_is_reported(tmp_path) -> None:
    _fill(tmp_path)
    folder = tmp_path / "blender" / "cause_real_leak"
    (folder / "frame_0001.sync-conflict-20261214-120000-ABC.png").write_bytes(b"png")
    r = check(SCENES, tmp_path)["cause_real_leak"]
    assert not r["ok"]
    assert len(r["conflicts"]) == 1


def test_missing_folder_is_reported(tmp_path) -> None:
    r = check(SCENES, tmp_path)["chart_real_leak"]
    assert not r["ok"]
    assert r["found"] == 0

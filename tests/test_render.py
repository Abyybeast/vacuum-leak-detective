"""Phase 4d: Blender render wrapper. The real render test is skipped without Blender."""

import os
from pathlib import Path

import pytest

from vld import render

if not Path(os.environ.get("VLD_BLENDER", "missing")).is_file():
    from dotenv import find_dotenv, load_dotenv

    load_dotenv(find_dotenv(usecwd=True))
HAS_BLENDER = Path(os.environ.get("VLD_BLENDER", "missing")).is_file()
PARTS = render.default_parts()

TABLE = """# Machines

## Render benchmark (Blender)

| date | scene | mode | machine | device | resolution | samples | frames | sec/frame | wall-clock | notes |
|---|---|---|---|---|---|---|---|---|---|---|
| 2026-01-01 | chamber | hero | laptop | OPTIX | 3840x2160 | 256 | 1 | 9.0 | 12 s | old |

## Split-render experiment

| date | frames |
|---|---|
"""


def test_parse_frames() -> None:
    assert render.parse_frames("5-10", 120) == (5, 10)
    assert render.parse_frames("7", 120) == (7, 7)
    assert render.parse_frames(None, 120) == (1, 120)
    for bad in ("0-3", "10-5", "1-121", "a-b"):
        with pytest.raises(render.RenderError):
            render.parse_frames(bad, 120)


def test_benchmark_row_goes_into_the_render_table(tmp_path) -> None:
    md = tmp_path / "machines.md"
    md.write_text(TABLE, encoding="utf-8")
    render.append_benchmark(md, ["2026-12-14", "chamber", "turntable", "laptop", "OPTIX",
                                 "1920x1080", "96", "2", "3.10", "8 s", "test"])
    lines = md.read_text(encoding="utf-8").splitlines()
    i = lines.index("| 2026-12-14 | chamber | turntable | laptop | OPTIX | 1920x1080 | 96 | 2 "
                    "| 3.10 | 8 s | test |")
    assert lines[i - 1].startswith("| 2026-01-01")  # after the existing rows
    assert lines[i + 1] == ""  # and before the next section
    assert lines[i + 2] == "## Split-render experiment"


def test_blender_path_must_be_set(monkeypatch) -> None:
    monkeypatch.delenv("VLD_BLENDER", raising=False)
    with pytest.raises(render.RenderError, match="VLD_BLENDER"):
        render.blender()


@pytest.mark.skipif(not (HAS_BLENDER and (PARTS / "body.stl").is_file()),
                    reason="Blender or cad/out/parts missing (run `vld cad`)")
def test_one_small_frame_renders(tmp_path) -> None:
    seen = []
    res = render.run("turntable", tmp_path, frames="3-3", samples=4, percent=10,
                     device="CPU", on_frame=seen.append)
    assert (tmp_path / "frame_0003.png").stat().st_size > 1000
    assert [f.number for f in res.frames] == [3] == [f.number for f in seen]
    assert res.frames[0].seconds > 0
    assert res.resolution == "1920x1080" and res.samples == 4
    assert not list(tmp_path.glob(".*part*"))  # no half-written frame left behind


def test_parts_fall_back_to_the_synced_copy(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(render, "DEFAULT_PARTS", tmp_path / "no_cad_here")
    synced = tmp_path / "results" / "cad" / "parts"
    synced.mkdir(parents=True)
    (synced / "body.stl").write_bytes(b"solid")
    monkeypatch.setenv("VLD_RESULTS_DIR", str(tmp_path / "results"))
    assert render.default_parts() == synced


def test_cad_parts_are_published_to_results(tmp_path) -> None:
    from vld import cad

    parts = tmp_path / "out" / "parts"
    parts.mkdir(parents=True)
    for name in ("body", "lid"):
        (parts / f"{name}.stl").write_bytes(b"solid " + name.encode())
    dest = cad.publish_parts(tmp_path / "out", tmp_path / "results")
    assert dest == tmp_path / "results" / "cad" / "parts"
    assert sorted(p.name for p in dest.iterdir()) == ["body.stl", "lid.stl"]


def test_length_changes_the_frame_range() -> None:
    assert render.frame_count("turntable", None) == 120
    assert render.frame_count("turntable", 240) == 240
    assert render.frame_count("hero", 240) == 1


def test_missing_frames_skips_finished_ones(tmp_path) -> None:
    for n in (1, 2, 5):
        (tmp_path / f"frame_{n:04d}.png").write_bytes(b"png")
    (tmp_path / ".frame_0003.png.part.png").write_bytes(b"half")  # interrupted, not finished
    assert render.missing_frames(tmp_path, 1, 6) == [3, 4, 6]
    assert render.missing_frames(tmp_path / "new", 1, 3) == [1, 2, 3]

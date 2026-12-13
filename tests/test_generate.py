"""Phase 2: batch generator, Parquet output and manifest."""

import json

import numpy as np
import pandas as pd

from vld import faults, generate


def test_run_scenario_shapes() -> None:
    params = faults.sample_params(np.random.default_rng(1), "normal")
    curves = generate.run_scenario(params, rng=np.random.default_rng(2))
    assert curves["pd_p"].shape == (generate.N_PUMPDOWN,)
    assert curves["ror_p"].shape == (301,)
    assert np.all(curves["pd_p"] > 0) and np.all(curves["ror_p"] > 0)


def test_generate_writes_chunks_and_manifest(tmp_path) -> None:
    out = tmp_path / "run"
    manifest = generate.generate(n=12, seed=3, out=out, workers=1, chunk_size=5, progress=False)
    assert sorted(p.name for p in out.glob("*.parquet")) == [
        "part-00000.parquet", "part-00001.parquet", "part-00002.parquet",
    ]
    on_disk = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    for key in ("seed", "n", "git_commit", "machine", "start", "end", "duration_s", "workers"):
        assert key in on_disk
    assert on_disk == manifest
    df, man = generate.load(out)
    assert len(df) == 12 and man["n"] == 12
    assert df["label"].value_counts().to_dict() == {label: 2 for label in faults.FAULTS}
    assert len(df["ror_p"].iloc[0]) == 301
    assert len(man["pd_t"]) == generate.N_PUMPDOWN


def test_same_seed_gives_identical_data_for_any_chunking(tmp_path) -> None:
    generate.generate(n=8, seed=11, out=tmp_path / "a", workers=1, chunk_size=8, progress=False)
    generate.generate(n=8, seed=11, out=tmp_path / "b", workers=2, chunk_size=3, progress=False)
    a, _ = generate.load(tmp_path / "a")
    b, _ = generate.load(tmp_path / "b")
    pd.testing.assert_frame_equal(a, b)

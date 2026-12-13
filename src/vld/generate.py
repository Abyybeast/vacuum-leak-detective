"""Parallel batch scenario generation written to Parquet with a manifest.

Reproducibility: scenario i always uses the random stream SeedSequence(seed, spawn_key=(i,))
and label FAULTS[i % 6], so the data depend only on (seed, n), not on the number of workers
or the chunk size.

Memory: each worker simulates one chunk and writes its own Parquet file, so curves are never
collected in the parent process.
"""

import datetime as dt
import json
import math
import os
import platform
import subprocess
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from vld import __version__, faults, simulate
from vld.resources import resolve_workers

N_PUMPDOWN = 201  # t = 0 plus 200 log-spaced samples up to t_iso
ROR_DURATION = 300.0  # s
ROR_DT = 1.0  # s


def run_scenario(params: dict, rng: np.random.Generator | None) -> dict:
    """Simulate one scenario. With `rng=None` the curves are noise-free (true pressure)."""
    system = faults.build_system(params)
    t_iso = params["t_iso"]
    pd_res = simulate.pumpdown(system, t_end=t_iso, n_points=N_PUMPDOWN)
    ror = simulate.rate_of_rise(
        system.chamber, t_iso, pd_res.p[-1], pd_res.pt[-1], duration=ROR_DURATION, dt=ROR_DT
    )
    pd_p, ror_p = pd_res.p, ror.p
    if rng is not None:
        kw = {
            "pirani_noise": params["gauge_noise"],
            "ion_noise": params["gauge_noise"],
            "scale_pirani": params["gauge_scale_pirani"],
            "scale_ion": params["gauge_scale_ion"],
        }
        pd_p = simulate.gauge(pd_p, rng, **kw)
        ror_p = simulate.gauge(ror_p, rng, **kw)
    return {
        "pd_t": pd_res.t,
        "pd_p": pd_p,
        "ror_p": ror_p,
        "t_cross": np.nan if pd_res.t_cross is None else pd_res.t_cross,
    }


def scenario(seed: int, i: int) -> dict:
    """Parameters plus measured curves of scenario i (one row of the dataset)."""
    rng = np.random.default_rng(np.random.SeedSequence(seed, spawn_key=(i,)))
    params = faults.sample_params(rng, faults.FAULTS[i % len(faults.FAULTS)])
    curves = run_scenario(params, rng)
    row = {"scenario": i, **params, "t_cross": curves["t_cross"]}
    row["pd_p"] = curves["pd_p"].astype(np.float32)
    row["ror_p"] = curves["ror_p"].astype(np.float32)
    return row


def _write_chunk(seed: int, start: int, stop: int, path: str) -> int:
    rows = [scenario(seed, i) for i in range(start, stop)]
    columns = {k: [r[k] for r in rows] for k in rows[0] if k not in ("pd_p", "ror_p")}
    table = pa.table(columns)
    for k in ("pd_p", "ror_p"):
        table = table.append_column(
            k, pa.array([r[k] for r in rows], type=pa.list_(pa.float32()))
        )
    pq.write_table(table, path, compression="zstd")
    return stop - start


def _git_commit() -> str:
    here = Path(__file__).resolve().parent
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=here, capture_output=True, text=True, check=True
        ).stdout.strip()
        dirty = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=no"],
            cwd=here, capture_output=True, text=True, check=True,
        ).stdout.strip()
        return commit + ("-dirty" if dirty else "")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def generate(
    n: int,
    seed: int,
    out: str | Path,
    workers: str | int = "auto",
    chunk_size: int | None = None,
    progress: bool = True,
) -> dict:
    """Generate n scenarios into `out` (Parquet chunks + manifest.json). Returns the manifest."""
    out = Path(out)
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"{out} is not empty; choose a new --out folder")
    out.mkdir(parents=True, exist_ok=True)
    n_workers = min(resolve_workers(workers), n)
    if chunk_size is None:
        chunk_size = max(10, min(500, math.ceil(n / (n_workers * 4))))
    chunks = [
        (seed, s, min(s + chunk_size, n), str(out / f"part-{k:05d}.parquet"))
        for k, s in enumerate(range(0, n, chunk_size))
    ]

    start_wall = dt.datetime.now().astimezone()
    t0 = time.perf_counter()
    bar = None
    if progress:
        from tqdm import tqdm

        bar = tqdm(total=n, unit="scenario", desc="generate")
    if n_workers == 1:
        for c in chunks:
            done = _write_chunk(*c)
            if bar:
                bar.update(done)
    else:
        from joblib import Parallel, delayed

        jobs = Parallel(n_jobs=n_workers, return_as="generator_unordered")(
            delayed(_write_chunk)(*c) for c in chunks
        )
        for done in jobs:
            if bar:
                bar.update(done)
    if bar:
        bar.close()
    duration = time.perf_counter() - t0
    end_wall = dt.datetime.now().astimezone()

    pd_t = simulate.pumpdown(
        faults.build_system(faults.sample_params(np.random.default_rng(0), "normal")),
        t_end=faults.T_ISO, n_points=N_PUMPDOWN,
    ).t
    manifest = {
        "seed": seed,
        "n": n,
        "classes": faults.FAULTS,
        "workers": n_workers,
        "chunk_size": chunk_size,
        "files": [Path(c[3]).name for c in chunks],
        "git_commit": _git_commit(),
        "package_version": __version__,
        "machine": os.getenv("VLD_MACHINE", "unset"),
        "platform": platform.platform(),
        "start": start_wall.isoformat(timespec="seconds"),
        "end": end_wall.isoformat(timespec="seconds"),
        "duration_s": round(duration, 3),
        "scenarios_per_s": round(n / duration, 2) if duration > 0 else None,
        "t_iso": faults.T_ISO,
        "pd_t": [float(x) for x in pd_t],
        "ror_t": [float(x) for x in np.arange(0.0, ROR_DURATION + ROR_DT / 2, ROR_DT)],
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    return manifest


def load(data_dir: str | Path) -> tuple[pd.DataFrame, dict]:
    """Read a generated run: (DataFrame sorted by scenario, manifest)."""
    data_dir = Path(data_dir)
    manifest = json.loads((data_dir / "manifest.json").read_text(encoding="utf-8"))
    parts = [pq.read_table(data_dir / f).to_pandas() for f in manifest["files"]]
    df = pd.concat(parts, ignore_index=True).sort_values("scenario", ignore_index=True)
    return df, manifest

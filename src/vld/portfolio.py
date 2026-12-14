"""Portfolio assets for the README: headline figure, curated media and numbers.json.

`vld portfolio` reads the results files (diagnosis metrics, handoff/machines.md, renders, CAD
drawing), copies a small curated set into docs/media/ and writes docs/media/numbers.json.
The README quotes only values from numbers.json; tests/test_readme.py checks that every
formatted value in numbers.json["readme"] appears in README.md, so the README cannot drift
from the results.
"""

import dataclasses
import json
import re
import shutil
from pathlib import Path

from vld import simulate
from vld.faults import T_ISO
from vld.units import pa_to_torr

# Headline leak: 2e-5 Pa m^3/s, inside the real_leak class range of faults.py (5e-7..5e-5).
HEADLINE_LEAK = 2e-5  # Pa m^3/s
ROR_DURATION = 300.0  # s, same rate-of-rise test as the dataset


def headline_case(q_leak: float = HEADLINE_LEAK) -> dict:
    """Default chamber with and without a real leak: pump-down to T_ISO, then a RoR test."""
    base = simulate.default_system()
    out = {"q_leak": q_leak, "t_iso": T_ISO, "volume": base.chamber.volume}
    for name, leak in (("normal", 0.0), ("leak", q_leak)):
        chamber = dataclasses.replace(base.chamber, q_leak=leak)
        system = dataclasses.replace(base, chamber=chamber)
        pd = simulate.pumpdown(system, t_end=T_ISO)
        ror = simulate.rate_of_rise(chamber, T_ISO, pd.p[-1], pd.pt[-1], duration=ROR_DURATION)
        out[name] = {
            "pumpdown": pd,
            "ror": ror,
            "p_end": float(pd.p[-1]),  # Pa, pressure when the valve closes
            "ror_slope": float((ror.p[-1] - ror.p[0]) / ROR_DURATION),  # Pa/s, mean slope
        }
    return out


def _table_rows(md: str, heading: str) -> list[list[str]]:
    """Body rows of the first markdown table after `heading` (cells stripped)."""
    start = md.find(heading)
    if start < 0:
        return []
    rows = []
    in_table = False
    for line in md[start:].splitlines()[1:]:
        if line.startswith("|"):
            in_table = True
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if not all(set(c) <= set("-: ") for c in cells):
                rows.append(cells)
        elif in_table or line.startswith("#"):
            break
    return rows[1:]  # drop the header row


def _seconds(cell: str) -> float:
    m = re.match(r"\s*([\d.]+)\s*s", cell)
    if not m:
        raise ValueError(f"no duration in {cell!r}")
    return float(m.group(1))


def machine_numbers(machines_md: str) -> dict:
    """Dataset generation time and the split-render experiment from handoff/machines.md."""
    out: dict = {}
    for row in _table_rows(machines_md, "## Benchmarks"):
        if row[1].startswith("vld generate seed 42 (full dataset)") and row[2] == "Mac":
            out["generate_10k_s"] = _seconds(row[4])
    split = _table_rows(machines_md, "## Split-render experiment")
    if split:
        row = split[-1]  # latest experiment
        out["split"] = {
            "frames": row[1],
            "laptop_s": _seconds(row[2]),
            "mac_s": _seconds(row[3]),
            "both_s": _seconds(row[4]),
            "split": row[5],
            "speedup": float(row[6].rstrip("x ")),
        }
    return out


def _sci(x: float, digits: int = 1) -> str:
    """1.3e-06 -> '1.3e-6' (no padded exponent)."""
    mant, exp = f"{x:.{digits}e}".split("e")
    return f"{mant}e{int(exp)}"


def collect(metrics: dict, machines_md: str, case: dict) -> dict:
    """All numbers the README quotes, with their sources and display strings."""
    rules, ml = metrics["rules"], metrics["ml"]
    worst = min(ml["recall"], key=ml["recall"].get)
    mach = machine_numbers(machines_md)
    n, le = case["normal"], case["leak"]
    numbers = {
        "sources": {
            "diagnosis": "results/full-10k/metrics.json",
            "machines": "handoff/machines.md",
            "headline": "vld.portfolio.headline_case (simulated here)",
        },
        "diagnosis": {
            "n_scenarios": metrics["data"]["n"],
            "n_test": metrics["split"]["test"],
            "rules_accuracy": rules["accuracy"],
            "ml_accuracy": ml["accuracy"],
            "rules_macro_f1": rules["macro_f1"],
            "ml_macro_f1": ml["macro_f1"],
            "ml_weakest_class": worst,
            "ml_weakest_recall": ml["recall"][worst],
        },
        "machines": mach,
        "headline": {
            "q_leak_pa_m3_s": case["q_leak"],
            "volume_m3": case["volume"],
            "t_iso_s": case["t_iso"],
            "p_end_normal_pa": n["p_end"],
            "p_end_leak_pa": le["p_end"],
            "ror_slope_normal_pa_s": n["ror_slope"],
            "ror_slope_leak_pa_s": le["ror_slope"],
        },
    }
    readme = {
        "n_scenarios": f"{metrics['data']['n']:,}",
        "n_test": f"{metrics['split']['test']:,}",
        "rules_accuracy": f"{100 * rules['accuracy']:.1f} %",
        "ml_accuracy": f"{100 * ml['accuracy']:.1f} %",
        "rules_macro_f1": f"{rules['macro_f1']:.3f}",
        "ml_macro_f1": f"{ml['macro_f1']:.3f}",
        "ml_weakest": f"{worst} ({100 * ml['recall'][worst]:.1f} %",
        "leak_rate": f"{_sci(case['q_leak'], 0)} Pa·m³/s",
        "p_end_normal": f"{_sci(pa_to_torr(n['p_end']))} Torr",
        "p_end_leak": f"{_sci(pa_to_torr(le['p_end']))} Torr",
        "ror_ratio": f"{le['ror_slope'] / n['ror_slope']:.1f}x",
    }
    if "generate_10k_s" in mach:
        readme["generate_10k"] = f"{mach['generate_10k_s']:.1f} s"
    if "split" in mach:
        s = mach["split"]
        readme["render_laptop"] = f"{s['laptop_s']:.0f} s"
        readme["render_mac"] = f"{s['mac_s']:.0f} s"
        readme["render_both"] = f"{s['both_s']:.0f} s"
        readme["render_speedup"] = f"{s['speedup']:.2f}x"
    numbers["readme"] = readme
    return numbers


def copy_media(results: Path, cad_out: Path, media: Path) -> list[Path]:
    """Copy the curated media into docs/media (hero as a 1920 px JPEG). Returns new files."""
    from PIL import Image

    media.mkdir(parents=True, exist_ok=True)
    written = []
    hero = results / "renders" / "hero" / "hero_hero.png"
    if hero.is_file():
        im = Image.open(hero).convert("RGB")
        im.thumbnail((1920, 1920))
        im.save(media / "hero.jpg", quality=88, optimize=True)
        written.append(media / "hero.jpg")
    for src, name in (
        (results / "renders" / "turntable.mp4", "turntable.mp4"),
        (results / "renders" / "exploded.mp4", "exploded.mp4"),
        (cad_out / "chamber_drawing.pdf", "chamber_drawing.pdf"),
        (cad_out / "chamber_drawing.png", "chamber_drawing.png"),
        (results / "full-10k" / "confusion.png", "confusion.png"),
    ):
        if src.is_file():
            shutil.copyfile(src, media / name)
            written.append(media / name)
    report = results / "full-10k" / "report.md"
    if report.is_file():
        # The report refers to its figures by bare name; they live in docs/media.
        text = report.read_text(encoding="utf-8")
        text = text.replace("Figures: confusion.png", "Figures: [confusion.png](media/confusion.png)")
        (media.parent / "report.md").write_text(text, encoding="utf-8")
        written.append(media.parent / "report.md")
    return written


def write_numbers(numbers: dict, path: Path) -> None:
    path.write_text(json.dumps(numbers, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

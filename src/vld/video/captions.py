"""On-screen text of the explainer video.

`video/script.json` holds every caption with numbers only as `{key}` placeholders. The keys
come from docs/media/numbers.json ("readme", written by `vld portfolio`) and
video/build/video_numbers.json ("captions", written by `vld video numbers`), so every number
on screen traces back to the code or a results file.
"""

import json
import re
from pathlib import Path

PLACEHOLDER = re.compile(r"\{([a-z0-9_]+)\}")


def load_numbers(media: Path, video_build: Path) -> dict[str, str]:
    """Merge numbers.json["readme"] and video_numbers.json["captions"]; a key in both is an
    error (it would be ambiguous which value is on screen)."""
    readme = json.loads((Path(media) / "numbers.json").read_text(encoding="utf-8"))["readme"]
    path = Path(video_build) / "video_numbers.json"
    video = json.loads(path.read_text(encoding="utf-8"))["captions"] if path.is_file() else {}
    both = sorted(set(readme) & set(video))
    if both:
        raise ValueError(f"keys in both numbers files: {', '.join(both)}")
    return {**readme, **video}


def resolve(script: list[dict], numbers: dict[str, str]) -> list[dict]:
    """Replace every {key} in the script; a missing key raises KeyError naming it."""
    out = []
    for item in script:
        def fill(m: re.Match, scene: str = item["scene"]) -> str:
            key = m.group(1)
            if key not in numbers:
                raise KeyError(f"no value for placeholder {{{key}}} (scene {scene})")
            return numbers[key]

        out.append({**item, "text": PLACEHOLDER.sub(fill, item["text"])})
    return out


def scene_offsets(timeline: dict) -> dict[str, int]:
    """Absolute start frame of every scene."""
    offsets, t = {}, 0
    for section in timeline["sections"]:
        for scene in section["scenes"]:
            offsets[scene["id"]] = t
            t += scene["frames"]
    return offsets


def _stamp(frame: int, fps: int) -> str:
    ms = round(frame * 1000 / fps)
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def to_srt(captions: list[dict], timeline: dict) -> str:
    """SubRip subtitles, in time order, with absolute times from the scene offsets."""
    fps, offsets = timeline["fps"], scene_offsets(timeline)
    rows = sorted(((offsets[c["scene"]] + c["start"], offsets[c["scene"]] + c["end"], c["text"])
                   for c in captions), key=lambda r: r[0])
    return "".join(f"{i}\n{_stamp(a, fps)} --> {_stamp(b, fps)}\n{text}\n\n"
                   for i, (a, b, text) in enumerate(rows, 1))

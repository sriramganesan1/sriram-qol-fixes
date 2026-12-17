"""Small settings file shared by all parts: ~/.cellmatchr/sriram_qol_fixes.json.
A missing or damaged file just means the defaults. Written by Claude (AI) for P36, 17 Dec 2026."""
import json
import os
from pathlib import Path

PATH = Path.home() / ".cellmatchr" / "sriram_qol_fixes.json"
DEFAULTS = {
    "switch_key": "X",          # add cells <-> remove cells
    "wand_key": "W",
    "grid_key": "G",
    "grid_on": False,
    "grid_square_px": 800,      # side of one grid square, in image pixels
    "grid_tint": True,          # colour the squares that contain cells you painted
    "wand_tolerance": 55,       # %
    "wand_largest_px": 110,     # furthest a cell may reach from the click, in image pixels
}


def load():
    values = dict(DEFAULTS)
    try:
        stored = json.loads(PATH.read_text(encoding="utf-8"))
        values.update({k: v for k, v in stored.items() if k in DEFAULTS and type(v) is type(DEFAULTS[k])})
    except (OSError, ValueError, AttributeError):
        pass
    return values


def save(values):
    try:
        PATH.parent.mkdir(parents=True, exist_ok=True)
        part = PATH.with_suffix(".tmp")
        part.write_text(json.dumps({k: values[k] for k in DEFAULTS}, indent=1), encoding="utf-8")
        os.replace(part, PATH)
    except OSError as e:
        print(f"[QOL] settings not saved: {e}")

# Sriram QOL fixes for CellMatchR: magic wand (v0.3.0, 18 Dec 2026)

Adds a magic wand to **Bulk Review** (Step 4): click a missed cell and it is outlined, instead of painting it by hand.
It changes no CellMatchR file. CellMatchR itself is by its authors (szhang99-bu/CellMatchR).
Code written by Claude (AI) at Sriram's request.

## Use
| Do | How |
|---|---|
| Turn the wand on or off | **W**, or the purple **Magic wand** button |
| Outline a cell | Click it |
| Grow or shrink the last outline | Tolerance slider, or **[** and **]** |
| Add a missed part to the last cell | **Alt**-click (Option on a Mac) |
| Undo | **Ctrl+Z** |
| Pan | Drag |

CellMatchR's own keys still work. **T** switches between Add and Remove, and comes back to the wand if you were using it.
Outlines are saved by CellMatchR's own Save, like painted cells. Touching cells get different colours by themselves, so they
stay separate. The Yellow, Cyan and Magenta brushes are also shown in those colours.

## Install
1. Download `sriram_qol_fixes-0.3.0-py3-none-any.whl` from `dist/`, or clone this repository.
2. CellMatchR > **Plugin Manager** > **Install**, choose the wheel, then **Enable**. (From an older version: **Update**.)
3. Close CellMatchR. From now on open it with **Start CellMatchR with QOL fixes** (`.cmd` on Windows, `.command` on a
   Mac), kept in this folder next to `start_qol.py`. The first time it may ask for the CellMatchR folder.

CellMatchR's normal icon opens it without the wand. A separate starter is needed because CellMatchR's plugin interface (v1)
only reaches Step 2, so a plugin cannot switch itself on in Step 4.

Needs CellMatchR of 18 Dec 2026 or later (tested on commit 9e8c3ab). On a version it does not fit, CellMatchR's normal
Bulk Review opens and the log says why.

## How the wand decides
A fixed grey-level tolerance, as in Photoshop, leaked out of most cells on grainy brightfield stain. Here each pixel is
scored from 0 (like the click) to 1 (like the typical surroundings), so one setting suits pale and dark cells. Specks are
filtered, thin bridges are cut, touching cells are split at the neck, and the tolerance is lowered by itself if the region
spills over. Details are at the top of `wand.py`.

**Outline accuracy has not been measured.** Check each outline by eye. If wand outlines are used to train a model, say so
in your methods.

## Files
| File | What it does |
|---|---|
| `start_qol.py` | asks Plugin Manager's store for this plugin, attaches it to the launcher in memory, opens CellMatchR |
| `Start CellMatchR with QOL fixes.*` | find CellMatchR and its Python, run `start_qol.py` |
| `sriram_qol_fixes/wand.py` | the wand's image processing |
| `sriram_qol_fixes/bulk_review.py` | clicks, keys and the panel box (a subclass of CellMatchR's `RoiEditorApp`) |
| `sriram_qol_fixes/launcher_hooks.py`, `run_bulk_review.py` | open Bulk Review with the wand |
| `sriram_qol_fixes/settings.py` | remembers the tolerance in `~/.cellmatchr/sriram_qol_fixes.json` (the key can be changed there) |
| `sriram_qol_fixes/panel.py` | the small "is it on?" panel Plugin Manager requires in Step 2 |

## Changes
- **0.3.0:** wand only. Removed the add/remove hotkey and the grid, which CellMatchR now has, and the Analysis parts
  (full-resolution masks, alignment buttons).
- **0.2.1 and earlier:** see the git history.

## Tests
`CELLMATCHR_SRC=<CellMatchR folder> python -m pytest tests` (12 tests; Linux needs `xvfb-run`). They drive CellMatchR's real
window with real key presses and mouse events. Passed 18 Dec 2026 on Linux. **Not yet run on Windows or a Mac.**

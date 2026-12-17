# Sriram QOL fixes for CellMatchR (v0.1.0, 17 Dec 2026)

Small additions to CellMatchR that change none of its files. Written by Claude (AI) at Sriram's request for Part II
Project 36; CellMatchR itself is by its authors (szhang99-bu/CellMatchR). Reviewed by Sriram (can explain it): PENDING.

| Where | What | How |
|---|---|---|
| Step 4, Bulk Review | Switch between add (green) and remove (red) | **X** |
| Step 4, Bulk Review | Magic wand: click a cell, it is outlined | **W**, then click. Slider or **[** **]** = tolerance, Alt-click = add to the last cell, Ctrl+Z = undo, drag = pan |
| Step 4, Bulk Review | Grid; the squares you have painted in get a green frame | **G**. Square size in the panel (800 px = 0.22 mm at 0.2738 um/px) |
| Step 5, ROI alignment window | "Use this alignment for all remaining", "Use whole image for all remaining" | buttons in the window |

Also fixed in Bulk Review: the Yellow / Cyan / Magenta brushes now paint in those colours, and the panel scrolls.

## Install (once per computer)
0. Get the files: `git clone https://github.com/sriramganesan1/sriram-qol-fixes.git` (later: `git pull` in that folder, then
   **Update** in Plugin Manager if `dist/` has a newer wheel).
1. CellMatchR > **Plugin Manager** > **Install** > `dist/sriram_qol_fixes-0.1.0-py3-none-any.whl` > **Enable**.
2. Close CellMatchR. From now on open it with **Start CellMatchR with QOL fixes** (`.cmd` on Windows, `.command` on
   a Mac), kept in this folder next to `start_qol.py`. The first time it may ask for the CellMatchR folder.

CellMatchR's normal icon still opens plain CellMatchR. Why a separate starter: CellMatchR's plugin interface (v1)
only reaches Step 2, so a plugin cannot switch itself on in Steps 4 and 5. Needs a CellMatchR with Plugin Manager
(7 Dec 2026 or later); tested against commit 4f4e974 (16 Dec 2026).

## Files
| File | What it does |
|---|---|
| `start_qol.py` | asks Plugin Manager's store for this plugin, attaches it to the launcher in memory, opens CellMatchR |
| `Start CellMatchR with QOL fixes.*` | find CellMatchR and its Python, run `start_qol.py` |
| `sriram_qol_fixes/launcher_hooks.py` | Step 4 button starts `run_bulk_review.py`; installs `alignment.py` |
| `sriram_qol_fixes/run_bulk_review.py` | opens CellMatchR's own Bulk Review with the additions, or unchanged if they do not fit |
| `sriram_qol_fixes/bulk_review.py` | hotkeys, wand clicks, panel box (a subclass of CellMatchR's `RoiEditorApp`) |
| `sriram_qol_fixes/wand.py` | the wand's image processing, explained at the top of the file |
| `sriram_qol_fixes/grid.py` | grid lines and frames |
| `sriram_qol_fixes/alignment.py` | the two alignment buttons and the checks behind them |
| `sriram_qol_fixes/settings.py` | remembers choices in `~/.cellmatchr/sriram_qol_fixes.json` (keys can be changed there) |
| `sriram_qol_fixes/panel.py` | the small "is it on?" panel Plugin Manager requires in Step 2 |

## How the wand decides
It is not Photoshop's fixed grey-level tolerance: on Eskimo A14R that leaked out of 73-96% of cells at 10-20 levels.
Each pixel is scored from 0 (like the click) to 1 (like the typical surroundings), so one setting suits pale and dark
cells. Specks are filtered, thin bridges cut, touching cells split at the neck, and the tolerance is lowered by itself if
the region spills. On the 188 cells Sriram had added by hand in Eskimo sl01 sec05 A14R h1, one click gave an outline for
about 88%; most refusals were cells that barely differ from their surroundings. **How accurate those outlines are has
not been measured** (186 of the 188 hand additions are identical brush discs, so there is no outline to compare with).
Check each one by eye. If wand outlines are used for training, say so in the Methods.

## "Use this alignment for all remaining": what is checked
An image is accepted without being shown only if exactly one mask has its name, CellMatchR proposes the same kind of
alignment as the one just approved, the mask loads and is not empty, and its proportions match the image (within 4%).
Anything else is shown as before, with the reason. Each image always gets its own mask.

## Tests
`CELLMATCHR_SRC=<CellMatchR folder> python -m pytest tests` (15 tests; Linux needs `xvfb-run`). They use CellMatchR's real
windows, with real key presses and mouse events. Passed 17 Dec 2026 on Linux (Python 3.11, napari 0.6.6, PyQt5).
**Not yet run on Windows or a Mac; the Windows starter has not been run at all.**

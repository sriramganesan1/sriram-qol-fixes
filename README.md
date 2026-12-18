# Sriram QOL fixes for CellMatchR (v0.2.1, 18 Dec 2026)

Small additions to CellMatchR that change none of its files. Written by Claude (AI) at Sriram's request for Part II
Project 36; CellMatchR itself is by its authors (szhang99-bu/CellMatchR). Reviewed by Sriram (can explain it): PENDING.

| Where | What | How |
|---|---|---|
| Step 4, Bulk Review | Switch between add (green) and remove (red) | **X** |
| Step 4, Bulk Review | Magic wand: click a cell, it is outlined | **W**, then click. Slider or **[** **]** = tolerance, Alt-click = add to the last cell, Ctrl+Z = undo, drag = pan |
| Step 4, Bulk Review | Grid; the squares you have painted in get a green frame | **G**. Square size in the panel (800 px = 0.22 mm at 0.2738 um/px) |
| Step 5, Analysis | ROI masks at full resolution, so the alignment window is no longer needed | automatic; nothing to press |
| Step 5, ROI alignment window | "Use this alignment for all remaining", "Use whole image for all remaining" | buttons in the window |

Also fixed in Bulk Review: the Yellow / Cyan / Magenta brushes now paint in those colours, and the panel scrolls.

## Install (once per computer)
0. Get the files: `git clone https://github.com/sriramganesan1/sriram-qol-fixes.git` (later: `git pull` in that folder, then
   **Update** in Plugin Manager if `dist/` has a newer wheel).
1. CellMatchR > **Plugin Manager** > **Install** > `dist/sriram_qol_fixes-0.2.1-py3-none-any.whl` > **Enable**.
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
| `sriram_qol_fixes/fullres_masks.py` | redraws each ROI mask at full resolution before Analysis; explained at the top of the file |
| `sriram_qol_fixes/alignment.py` | the two alignment buttons and the checks behind them |
| `sriram_qol_fixes/settings.py` | remembers choices in `~/.cellmatchr/sriram_qol_fixes.json` (keys can be changed there) |
| `sriram_qol_fixes/panel.py` | the small "is it on?" panel Plugin Manager requires in Step 2 |

## Full-resolution ROI masks (v0.2.1): why, and what changes
CellMatchR shows every slide 2,500 px wide and saves each ROI's **mask** at that size. The ROI **image** is exported at full
resolution, so cells and segmentation are not affected. On Mambo's whole-slide scans (172,000-217,000 px wide) one mask
pixel covers 69-87 image pixels (about 18 um), and Analysis stretches the mask over the image. This is CellMatchR's own
design and happens for hand-drawn ROIs too; it is not caused by Atlas Match.

Before Analysis, the plugin redraws each mask at full size from the outline CellMatchR saved with decimals
(`*_overview.geojson`), into `ROI_MASKS_FULL_RES` beside CellMatchR's own folder. No existing file changes. Each ROI's exact
place on the slide goes into `_roi_positions.csv` in the segmentation run; `summarise_counts.py` and `medial_lateral.py`
need it (versions of 18 Dec 2026 or later).
**ROIs and segmentation do not have to be redone; Analysis does.**

| Measured | CellMatchR's mask | Full-resolution mask |
|---|---|---|
| Area of atlas areas 11/14R/14C/25 at 77x (336 placements), median | +2.3 to +2.8% | reference |
| Two simulated ROIs at 77x, cells counted by CellMatchR's Analysis (true 3,209 and 2,240) | 3,310 and 2,335 | 3,209 and 2,240 |

Counts and areas fall together, so **density changes much less than counts**. On 74 real
Eskimo ROIs (10-19x) the small masks changed area and counts by 0.4% and pooled density by 0.01%.
If any ROI of a run cannot be redrawn (outline file missing, mask edited since, size differs), the whole run stays on
CellMatchR's masks and the log says why. By hand: `python sriram_qol_fixes/fullres_masks.py "<project>/VSI_Converted_TIFF"`.

## How the wand decides
It is not Photoshop's fixed grey-level tolerance: on Eskimo A14R that leaked out of 73-96% of cells at 10-20 levels.
Each pixel is scored from 0 (like the click) to 1 (like the typical surroundings), so one setting suits pale and dark
cells. Specks are filtered, thin bridges cut, touching cells split at the neck, and the tolerance is lowered by itself if
the region spills. On the 188 cells Sriram had added by hand in Eskimo sl01 sec05 A14R h1, one click gave an outline for
about 88%; most refusals were cells that barely differ from their surroundings. **How accurate those outlines are has
not been measured** (186 of the 188 hand additions are identical brush discs, so there is no outline to compare with).
Check each one by eye. If wand outlines are used for training, say so in the Methods.

## "Use this alignment for all remaining": what is checked
(Only needed when the full-resolution masks could not be made.) **Whole image** ignores the outline: cells outside the
region are counted too.

An image is accepted without being shown only if exactly one mask has its name, CellMatchR proposes the same kind of
alignment as the one just approved, the mask loads and is not empty, and its proportions match the image (within 4%).
Anything else is shown as before, with the reason. Each image always gets its own mask.

## Tests
`CELLMATCHR_SRC=<CellMatchR folder> python -m pytest tests` (20 tests; Linux needs `xvfb-run`). They use CellMatchR's real
windows, with real key presses and mouse events. Passed 18 Dec 2026 on Linux (Python 3.11, napari 0.6.6, PyQt5).
**Not yet run on Windows or a Mac; the Windows starter has not been run at all.**

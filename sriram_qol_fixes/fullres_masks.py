"""Full-resolution ROI masks for Analysis, rebuilt from the outlines CellMatchR already saved (v0.2.1).

The problem. CellMatchR shows every slide as an overview 2,500 px wide, and saves each ROI's mask at THAT size
(<name>_mask_overview.tif), while the ROI image is exported at full resolution. On Mambo's whole-slide scans
(172,000-217,000 px wide) one mask pixel covers 69-87 image pixels, about 18 um. Analysis then stretches the small
mask over the image, which (a) needs the alignment window for every image and (b) makes the region slightly too big
(measured on atlas areas 11, 14R, 14C, 25 at that scale: area +2.4%, 3% of the mask outside the outline).

Nothing is lost, though: the outline itself is saved with decimals next to the mask (<name>_overview.geojson), and
CellMatchR cuts the image with a fixed rule, so the exact mask can be drawn again at full size:

    scale   = scale_full_per_overview              (intermediate_files/<slide>_sliceNN_overview_meta.json)
    crop    = the outline's box rounded outwards to whole overview pixels, times scale   (CellMatchR's own rule)
    vertex  = (overview position + 0.5) * scale - 0.5 - crop corner     (centre of an overview pixel -> centre of
                                                                         the block of image pixels it stands for)

The new masks go into a separate folder, ROI_MASKS_FULL_RES, beside DONOTDELETE-MASK_FOR_VSI. No existing file is
changed. Because they have the image's exact size, Analysis uses them pixel for pixel and asks nothing.

Where each ROI sits on the slide goes into _roi_positions.csv in the segmentation run. Analysis writes that (as
overview_bounding_box_*) only for small masks, and summarise_counts.py and medial_lateral.py need it. Same column names,
but exact, with decimals: x_min * (image width / (x_max - x_min)) is the image's left edge in slide pixels.

Checks, per ROI: the outline must agree with the saved small mask (so an edited mask is never replaced by an old
outline), and the size must equal the segmented image's. If any ROI of a run fails, the whole run stays on
CellMatchR's own masks and the reason is shown: half-and-half would measure regions by two different rules.

By hand: python fullres_masks.py "<project>/VSI_Converted_TIFF"
Written by Claude (AI) for P36 at Sriram's request, 18 Dec 2026.
"""
import json
import os
import re
import sys

import cv2
import numpy as np
import tifffile

SMALL, FULL = "DONOTDELETE-MASK_FOR_VSI", "ROI_MASKS_FULL_RES"
POSITIONS = "_roi_positions.csv"
RULE = 1                     # raised if the way masks are drawn ever changes, so old ones are redrawn
AGREE = 0.80                 # least overlap (Dice) between the outline and the saved small mask
_NAME = re.compile(r"^(?P<base>.+)_slice(?P<slice>\d+)_roi(?P<roi>\d+)(?P<rest>.*)_mask_overview\.tiff?$", re.I)


def _path(p):
    """CellMatchR's helper for very long Windows paths, when it is there."""
    try:
        from cellmatchr.file_paths import filesystem_path
        return filesystem_path(str(p))
    except ImportError:
        return str(p)


def small_masks(folder):
    return sorted(n for n in os.listdir(_path(folder)) if not n.startswith("._") and _NAME.match(n))


def _fill(xy, shape):
    mask = np.zeros(shape, np.uint8)
    cv2.fillPoly(mask, [np.round(np.asarray(xy, float) * 256).astype(np.int32)], 1, shift=8)
    return mask


def outline_and_meta(folder, name):
    """-> (outline (n, 2) y, x in overview px; metadata dict; path of the outline file)."""
    m = _NAME.match(name)
    stem = name[:name.lower().rindex("_mask_overview.")]
    geo = os.path.join(folder, stem + "_overview.geojson")
    meta = os.path.join(os.path.dirname(os.path.normpath(folder)), "intermediate_files",
                        f"{m['base']}_slice{m['slice']}_overview_meta.json")
    for p, what in ((geo, "outline"), (meta, "slide size")):
        if not os.path.isfile(_path(p)):
            raise ValueError(f"its {what} file is missing ({os.path.basename(p)})")
    with open(_path(geo), encoding="utf-8") as f:
        xy = np.asarray(json.load(f)["features"][0]["geometry"]["coordinates"][0], float)
    with open(_path(meta), encoding="utf-8") as f:
        info = json.load(f)
    return xy[:-1, ::-1], info, geo


def crop_box(poly_yx, info):
    """CellMatchR's rule for the exported image (vsi_converter._roi_bbox_full_from_polygon): x, y, width, height."""
    w_ov, h_ov = info["overview_size_wh"]
    w_full, h_full = info["full_size_wh"]
    s = float(info["scale_overview_per_full"])
    lo, hi = np.floor(poly_yx.min(0)).astype(int), np.ceil(poly_yx.max(0)).astype(int)
    out = []
    for a, n_ov, n_full in ((1, w_ov, w_full), (0, h_ov, h_full)):
        v0, v1 = np.clip([lo[a], hi[a]], 0, n_ov - 1)
        f0, f1 = np.clip([int(np.floor(v0 / s)), int(np.ceil(v1 / s))], 0, n_full - 1)
        out.append((int(f0), int(max(1, f1 - f0 + 1))))
    return out[0][0], out[1][0], out[0][1], out[1][1]


def draw(poly_yx, info):
    """The exact mask (uint8 0/1), the size of the exported ROI image."""
    x0, y0, w, h = crop_box(poly_yx, info)
    (w_ov, h_ov), (w_full, h_full) = info["overview_size_wh"], info["full_size_wh"]
    s = np.array([h_full / h_ov, w_full / w_ov])      # per axis: the overview's height is rounded to whole pixels
    full = (poly_yx + 0.5) * s - 0.5 - [y0, x0]
    return _fill(full[:, ::-1], (h, w))


def check_outline(folder, name, poly_yx):
    """The saved small mask must show the same region as the outline."""
    small = tifffile.imread(_path(os.path.join(folder, name))) > 0
    again = _fill(poly_yx[:, ::-1], small.shape) > 0
    total = small.sum() + again.sum()
    if not total or 2.0 * (small & again).sum() / total < AGREE:
        raise ValueError("its saved mask does not match its outline (was the mask edited?)")


def build_one(folder, name, shape=None):
    """Make (or reuse) one full-resolution mask; returns (path, scale). shape: the segmented image's (h, w)."""
    poly, info, geo = outline_and_meta(folder, name)
    x0, y0, w, h = crop_box(poly, info)
    if shape is not None and tuple(shape) != (h, w):
        raise ValueError(f"the image is {shape[1]} x {shape[0]} px but the outline gives {w} x {h} px")
    st = os.stat(_path(geo))
    note = json.dumps({"made_by": "sriram_qol_fixes", "rule": RULE, "outline": [st.st_size, st.st_mtime_ns],
                       "crop_xywh": [x0, y0, w, h]})
    out_dir = os.path.join(os.path.dirname(os.path.normpath(folder)), FULL)
    out = os.path.join(out_dir, re.sub(r"_mask_overview\.tiff?$", ".tif", name, flags=re.I))
    scale = 1.0 / float(info["scale_overview_per_full"])
    if os.path.isfile(_path(out)):
        try:
            with tifffile.TiffFile(_path(out)) as t:
                if t.pages[0].description == note and t.pages[0].shape == (h, w):
                    return out, scale
        except (OSError, ValueError, IndexError):
            pass
    check_outline(folder, name, poly)
    mask = draw(poly, info)
    if not mask.any():
        raise ValueError("the full-resolution mask came out empty")
    os.makedirs(_path(out_dir), exist_ok=True)
    part = out + ".part"
    tifffile.imwrite(_path(part), mask * np.uint8(255), photometric="minisblack", compression="zlib", description=note,
                     metadata=None)
    os.replace(_path(part), _path(out))
    return out, scale


def samples_and_masks(run_folder, folder, channel):
    """[(sample, its small mask's name, segmented image's shape)] for every sample of the run with its own mask."""
    from cellmatchr.analysis import PRED_TIFF_PATTERN, find_one_file, get_project_folders
    from cellmatchr.roi_mask_matching import normalize_name_for_matching, roi_mask_shape
    by_name = {}
    for n in small_masks(folder):
        by_name.setdefault(normalize_name_for_matching(n), []).append(n)
    out = []
    for d in get_project_folders(run_folder):
        own = by_name.get(normalize_name_for_matching(os.path.basename(d)), [])
        label = find_one_file(d, PRED_TIFF_PATTERN.format(ch=channel), required=False)
        if len(own) > 1:
            raise ValueError(f"{os.path.basename(d)}: several masks have its name")
        if label and not own:
            raise ValueError(f"{os.path.basename(d)}: no mask has its name")
        if label:
            out.append((os.path.basename(d), own[0], roi_mask_shape(label)))
    return out


def write_positions(run_folder, rows):
    import csv
    out = os.path.join(run_folder, POSITIONS)
    with open(_path(out + ".part"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["project_name", "overview_bounding_box_x_min", "overview_bounding_box_x_max",
                    "overview_bounding_box_y_min", "overview_bounding_box_y_max",
                    "crop_x", "crop_y", "crop_width", "crop_height", "full_px_per_overview_px"])
        for sample, (x, y, cw, ch), s in rows:
            w.writerow([sample, *(repr(float(v)) for v in (x / s, (x + cw) / s, y / s, (y + ch) / s)), x, y, cw, ch, s])
    os.replace(_path(out + ".part"), _path(out))


def build_for_run(run_folder, folder, channel=0, progress=None):
    """Masks for every sample of a segmentation run. Returns (new folder, number, largest scale) or raises
    ValueError naming the first ROI that cannot be done."""
    todo, rows = samples_and_masks(run_folder, folder, channel), []
    if not todo:
        raise ValueError("no segmented image of this run has a drawn mask")
    for i, (sample, name, shape) in enumerate(todo):
        if progress:
            progress(i, len(todo), sample)
        try:
            scale = build_one(folder, name, shape)[1]
            rows.append((sample, crop_box(*outline_and_meta(folder, name)[:2]), scale))
        except (OSError, KeyError, IndexError, TypeError, ValueError) as e:
            raise ValueError(f"{sample}: {e}") from e
    write_positions(run_folder, rows)
    return os.path.join(os.path.dirname(os.path.normpath(folder)), FULL), len(todo), max(r[2] for r in rows)


# ---------------------------------------------------------------- in CellMatchR's launcher
class _Progress:
    """A small window while masks are drawn; CellMatchR calls this step on its window's own thread."""

    def __init__(self, root):
        import tkinter as tk
        self.top = tk.Toplevel(root)
        self.top.title("Full-resolution ROI masks")
        self.label = tk.Label(self.top, text="Preparing...", padx=24, pady=18, width=64)
        self.label.pack()
        self.top.update()

    def __call__(self, i, n, sample):
        self.label.config(text=f"Drawing mask {i + 1} of {n}\n{sample}")
        self.top.update()

    def close(self):
        self.top.destroy()


def install(launcher):
    import functools
    app = launcher.CellMatchrLauncher
    confirm0, paths0 = app._confirm_legacy_roi_matches, app._converter_roi_paths

    @functools.wraps(paths0)
    def paths(self):
        """Count the new folder as CellMatchR's own, so it does not ask about a "custom" mask folder."""
        found = set(paths0(self))
        return found | {os.path.normpath(os.path.join(os.path.dirname(p), FULL)) for p in found}

    @functools.wraps(confirm0)
    def confirm(self, run_folder, *, review=False, config=None):
        cfg = self.config if config is None else config
        before = str(cfg.get("ana_roi_mask_folder") or "").strip()
        small = before
        if os.path.basename(os.path.normpath(before or ".")) == FULL:
            small = os.path.join(os.path.dirname(os.path.normpath(before)), SMALL)

        def use(folder):
            if cfg is self.config:
                self._set_roi_mask_folder(folder)
            else:
                cfg["ana_roi_mask_folder"] = folder

        def say(text):
            print("[QOL] " + text, flush=True)
            try:
                self._log("[QOL] " + text)
            except Exception:  # noqa: BLE001
                pass

        if before and os.path.basename(os.path.normpath(small)) == SMALL and os.path.isdir(_path(small)):
            window = None
            try:
                window = _Progress(self.root)
                folder, n, scale = build_for_run(run_folder, small, int(cfg.get("ana_red_channel") or 0), window)
                use(folder)
                say(f"{n} ROI mask(s) at full resolution (CellMatchR's own were up to {scale:.0f}x smaller). "
                    f"Analysis uses: {folder}")
            except Exception as e:  # noqa: BLE001  never in the way of an analysis
                use(small)
                say(f"Full-resolution masks NOT used for this run, CellMatchR's own are: {e}")
            finally:
                if window is not None:
                    window.close()
        ok = confirm0(self, run_folder, review=review, config=config)
        if not ok:
            use(before)
        return ok

    app._converter_roi_paths = paths
    app._confirm_legacy_roi_matches = confirm


def main():
    if len(sys.argv) != 2:
        sys.exit('Use: python fullres_masks.py "<project>/VSI_Converted_TIFF"')
    folder = os.path.join(sys.argv[1], SMALL)
    names, bad = small_masks(folder), 0
    for n in names:
        try:
            out, scale = build_one(folder, n)
            print(f"ok   {os.path.basename(out)}  (was {scale:.1f}x smaller)")
        except (OSError, KeyError, IndexError, TypeError, ValueError) as e:
            bad += 1
            print(f"FAIL {n}: {e}")
    print(f"{len(names) - bad} of {len(names)} masks in {os.path.join(sys.argv[1], FULL)}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

"""Full-resolution ROI masks, from export to counts, with CellMatchR's own converter and Analysis code.

A simulated slide 192,500 px wide (overview 2,500 px: exactly 77x) holds dark regions of known outline with "cells" on
both sides of the border. CellMatchR's converter code saves the masks and cuts the images; its Analysis then counts with
its own small masks and with the rebuilt ones. Needs CELLMATCHR_SRC; the launcher tests need a display.
Written by Claude (AI) for P36, 18 Dec 2026."""
import json
import os
import subprocess
import sys

import cv2
import numpy as np
import pandas as pd
import pytest
import tifffile

SRC = os.environ.get("CELLMATCHR_SRC", "")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
pytestmark = pytest.mark.skipif(not SRC, reason="set CELLMATCHR_SRC")
sys.path[:0] = [HERE, SRC]
W, H = 192_500, 50_050
NAMES = ["Mambo_sl05_sec02_A25_h1_13.0mm", "Mambo_sl05_sec02_A14C_h2_13.0mm"]


def blob(cy, cx, ry, rx, n=60, seed=0):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    r = 1 + 0.18 * np.sin(3 * t + seed) + 0.07 * np.cos(7 * t)
    return np.c_[cy + ry * r * np.sin(t), cx + rx * r * np.cos(t)]


REGIONS = [blob(20_000, 60_000, 1900, 2600, seed=1), blob(30_000, 120_000, 2300, 1500, seed=2)]


def fill(poly_yx, shape, origin=(0, 0), f=1.0):
    m = np.zeros(shape, np.uint8)
    cv2.fillPoly(m, [np.round(((poly_yx - origin + 0.5) * f - 0.5)[:, ::-1] * 256).astype(np.int32)], 1, shift=8)
    return m > 0


class Scene:
    """Stands in for the slide reader: full resolution where asked, an area-averaged picture for the overview."""
    size, num_channels, name = (W, H), 3, "sim"

    def read_block(self, rect, size=None):
        x, y, w, h = rect
        f = 1.0 if size is None else size[0] / w
        shape = (h, w) if size is None else (size[1], size[0])
        img = np.full(shape + (3,), 235, np.uint8)
        for r in REGIONS:
            img[fill(r, shape, (y, x), f)] = 120
        return img


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    from cellmatchr import vsi_converter as vc
    root = tmp_path_factory.mktemp("proj")
    conv = root / "VSI_Converted_TIFF"
    cls = next(c for c in vars(vc).values() if isinstance(c, type) and hasattr(c, "export_all_rois_fullres"))
    app = object.__new__(cls)
    app.scene, app.is_czi, app.brightfield, app.scene_id = Scene(), False, True, 0
    app.overview, app.scale_overview_per_full = vc.compute_overview(app.scene, vc.OVERVIEW_WIDTH, brightfield=True)
    s = 1 / app.scale_overview_per_full
    assert s == 77
    app.vsi_path = app.vsi_base = app._export_base = "Mambo_NR2B_5"
    app.intermediate_dir, app.mask_dir, app.export_dir = (str(conv / n) for n in (
        "intermediate_files", "DONOTDELETE-MASK_FOR_VSI", "exports"))
    for d in (app.intermediate_dir, app.mask_dir, app.export_dir):
        os.makedirs(d)
    app._metadata_saved, app._slide_tools, app.roi_names = set(), None, NAMES[:]
    app._overview_metadata = dict(full_size_wh=[W, H], overview_size_wh=[app.overview.shape[1], app.overview.shape[0]],
                                  scale_overview_per_full=app.scale_overview_per_full, scale_full_per_overview=s)

    class Shapes:                        # the outlines as drawn on the overview, with decimals
        data = [(r + 0.5) / s - 0.5 for r in REGIONS]
    app.shapes = Shapes
    app.save_all_roi_masks_to_disk()
    exported = app.export_all_rois_fullres()
    run, truth = root / "Segmentation", {}
    rng = np.random.default_rng(0)
    for e, region in zip(exported, REGIONS):
        sample = os.path.basename(e["tiff_path"])[:-4]
        x, y, w, h = e["crop_xywh"]
        img = tifffile.imread(e["tiff_path"])
        assert img.shape == (h, w, 3)                                     # the ROI IMAGE is full resolution
        inside = fill(region, (h, w), (y, x))
        assert ((img[..., 0] < 180) == inside).mean() > 0.9999
        lab, n = np.zeros((h, w), np.uint16), 0
        for cy in range(30, h - 30, 70):
            for cx in range(30, w - 30, 70):
                n += 1
                cv2.circle(lab, (cx + int(rng.integers(-9, 10)), cy + int(rng.integers(-9, 10))), 15, n, -1)
        d = run / sample
        d.mkdir(parents=True)
        tifffile.imwrite(d / f"{sample}_split_ch0.tif", img[..., 0])
        tifffile.imwrite(d / f"{sample}_predict_original_ch0_x.tif", lab, compression="zlib")
        cents = [(c[1] / c[0], c[2] / c[0]) for c in _sums(lab)]
        truth[sample] = (sum(inside[int(round(a)), int(round(b))] for a, b in cents), int(inside.sum()), inside)
    (run / "_run_progress.json").write_text(json.dumps({"input_sources": {"converter_run": "VSI_Converted_TIFF"}}))
    return root, run, conv / "DONOTDELETE-MASK_FOR_VSI", truth


def _sums(lab):
    yy, xx = np.nonzero(lab)
    v = lab[yy, xx]
    n = np.bincount(v)[1:]
    return np.c_[n, np.bincount(v, yy)[1:], np.bincount(v, xx)[1:]]


def test_masks_fit_the_region(project):
    from cellmatchr.analysis import crop_and_resize_overview_roi_mask_to_image as stretch
    from sriram_qol_fixes import fullres_masks as fm
    root, run, masks, truth = project
    folder, n, scale = fm.build_for_run(str(run), str(masks))
    assert n == 2 and scale == 77
    for name, (sample, (_, area, inside)) in zip(fm.small_masks(str(masks)), truth.items()):
        new = tifffile.imread(os.path.join(folder, name.replace("_mask_overview", ""))) > 0
        old = stretch(tifffile.imread(masks / name), inside.shape)[0]
        assert new.shape == inside.shape and (new != inside).mean() < 0.001
        assert abs(new.sum() / area - 1) < 0.001 < old.sum() / area - 1
        print(f"{sample}: area error before {old.sum() / area - 1:+.2%}, now {new.sum() / area - 1:+.3%}")
    # the position table gives each ROI image's corner and size on the slide exactly, with the scripts' own formula
    pos = pd.read_csv(run / fm.POSITIONS).set_index("project_name")
    for sample, region in zip(truth, REGIONS):
        p, (fh, fw) = pos.loc[sample], truth[sample][2].shape
        sx = fw / (p.overview_bounding_box_x_max - p.overview_bounding_box_x_min)
        sy = fh / (p.overview_bounding_box_y_max - p.overview_bounding_box_y_min)
        x0, y0 = p.overview_bounding_box_x_min * sx, p.overview_bounding_box_y_min * sy
        assert abs(x0 - p.crop_x) < 1e-6 and abs(y0 - p.crop_y) < 1e-6
        # the crop starts at floor(outline in overview px); with the half-pixel convention the outline then starts
        # 0.5 to 1.5 overview px inside it
        for gap in (region[:, 1].min() - x0, region[:, 0].min() - y0):
            assert 0.5 * 77 - 1 <= gap <= 1.5 * 77
    # a second call reuses the files; CellMatchR's own are untouched
    t = {f: os.stat(os.path.join(folder, f)).st_mtime_ns for f in os.listdir(folder)}
    fm.build_for_run(str(run), str(masks))
    assert t == {f: os.stat(os.path.join(folder, f)).st_mtime_ns for f in os.listdir(folder)} and len(t) == 2
    assert len(fm.small_masks(str(masks))) == 2


def test_mismatches_are_refused(project, tmp_path):
    import shutil
    from sriram_qol_fixes import fullres_masks as fm
    root, run, masks, truth = project
    shutil.copytree(masks.parent, tmp_path / "VSI", ignore=shutil.ignore_patterns(fm.FULL))
    m = tmp_path / "VSI" / fm.SMALL
    name = fm.small_masks(str(m))[0]
    with pytest.raises(ValueError, match="outline gives"):
        fm.build_one(str(m), name, (100, 100))
    small = tifffile.imread(m / name)
    tifffile.imwrite(m / name, np.roll(small, 60, 1))
    with pytest.raises(ValueError, match="does not match its outline"):
        fm.build_one(str(m), name)
    os.remove(m / name.replace("_mask_overview.tif", "_overview.geojson"))
    with pytest.raises(ValueError, match="outline file is missing"):
        fm.build_for_run(str(run), str(m))


@pytest.fixture()
def launcher_app(project):
    import tkinter as tk
    from cellmatchr import launcher
    from sriram_qol_fixes import alignment, fullres_masks
    root, run, masks, truth = project
    L = launcher.CellMatchrLauncher
    keep = L._confirm_legacy_roi_matches, L._converter_roi_paths
    alignment.install(launcher)
    fullres_masks.install(launcher)
    tkroot = tk.Tk()
    tkroot.withdraw()
    app = object.__new__(L)
    app.root, app._vars, app._log = tkroot, {}, lambda t: None
    app.config = {"project_output_folder": str(root), "ana_roi_mask_folder": str(masks), "ana_red_channel": "0"}
    yield app
    L._confirm_legacy_roi_matches, L._converter_roi_paths = keep
    tkroot.destroy()


def analyse(root, run, config, out):
    """CellMatchR's real Analysis in its own process; returns its combined table."""
    cfg = dict(config, ana_microsam_output_root=str(run), output_root_folder=str(out), ana_enabled=True,
               ana_coloc_enabled=False, ana_pv_channel="0", ana_iou_threshold="0.35", ana_roi_cell_rule="centroid",
               ana_subfolder_name="analysis_results", ana_save_qc=False, slide_signal_type="brightfield")
    path = out.parent / (out.name + ".json")
    path.write_text(json.dumps(cfg))
    r = subprocess.run([sys.executable, os.path.join(SRC, "cellmatchr", "analysis.py"), "--config", str(path)],
                       capture_output=True, text=True, env=dict(os.environ, CELLMATCHR_CONFIG=str(path)))
    table = list(out.rglob("combined_analysis_summary.csv")) + list(out.rglob("combined_analysis_summary.xlsx"))
    assert table, r.stdout[-3000:] + r.stderr[-3000:]
    return (pd.read_csv if table[0].suffix == ".csv" else pd.read_excel)(table[0]), r.stdout


def test_analysis_counts_without_any_window(project, launcher_app, tmp_path):
    root, run, masks, truth = project
    app = launcher_app
    assert app._pair_roi_masks_with_run("Segmentation", confirm_unknown=True) is True
    assert app._confirm_legacy_roi_matches(str(run)) is True              # would wait for a click if a window opened
    assert app.config["ana_roi_mask_folder"].endswith("ROI_MASKS_FULL_RES")
    # choosing the run again is silent too (no "custom folder" question), and ends at the same masks
    assert app._pair_roi_masks_with_run("Segmentation", confirm_unknown=True) is True
    assert app._confirm_legacy_roi_matches(str(run)) is True
    out = tmp_path / "Analysis"
    out.mkdir()
    table, log = analyse(root, run, app.config, out)
    assert log.count("pixel dimensions match") == 2, log
    got = dict(zip(table["project_name"], table["channel_0_roi_count"].astype(int)))
    assert got == {n: t[0] for n, t in truth.items()}                     # exactly the cells inside the true outline
    # the same run with CellMatchR's small masks, each alignment accepted as it stands
    from cellmatchr.roi_mask_matching import roi_choice_context, roi_choice_record, roi_match_candidates
    files = [str(p) for p in sorted(masks.glob("*_mask_overview.tif"))]
    choices = {}
    for n, t in truth.items():
        mask = roi_match_candidates(n, files)[0]
        choices[n] = roi_choice_record(mask, str(run / n / f"{n}_split_ch0.tif"), t[2].shape, "overview")
    old_cfg = dict(app.config, ana_roi_mask_folder=str(masks),
                   ana_roi_mask_choices={"context": roi_choice_context(str(run), str(masks)), "samples": choices})
    out = tmp_path / "AnalysisOld"
    out.mkdir()
    old, _ = analyse(root, run, old_cfg, out)
    for n, c in zip(old["project_name"], old["channel_0_roi_count"].astype(int)):
        print(f"{n[:60]}: true {truth[n][0]}, small mask {c} ({c / truth[n][0] - 1:+.1%}), full-resolution mask {got[n]}")


def test_falls_back_to_cellmatchr_masks(project, launcher_app):
    root, run, masks, truth = project
    app = launcher_app
    geo = next(masks.glob("*_overview.geojson"))
    hidden = geo.with_suffix(".hidden")
    geo.rename(hidden)
    seen = []
    app._log = seen.append
    app.root.after(400, lambda: _press(app.root, "Cancel"))
    try:
        assert app._confirm_legacy_roi_matches(str(run)) is False        # CellMatchR's own window came up instead
        assert app.config["ana_roi_mask_folder"] == str(masks)
        assert any("NOT used" in t and "outline file is missing" in t for t in seen)
    finally:
        hidden.rename(geo)


def _press(root, text):
    import tkinter as tk
    from tkinter import ttk

    def walk(w):
        for c in w.winfo_children():
            yield c
            yield from walk(c)
    for w in walk(root):
        if isinstance(w, ttk.Button) and w.cget("text") == text and isinstance(w.winfo_toplevel(), tk.Toplevel):
            w.invoke()
            return
    root.after(200, lambda: _press(root, text))


def test_overview_pixel_convention():
    """Checks the +0.5 rule against CellMatchR's real tiled-pyramid reader (the one .ndpi uses)."""
    import tempfile
    from cellmatchr.slide_tiff import TiffSlide
    from cellmatchr.vsi_converter import compute_overview
    img = np.full((9216, 24576, 3), 230, np.uint8)
    discs = [(2000, 3000), (7000, 12000), (4000, 22000)]
    for y, x in discs:
        cv2.circle(img, (x, y), 700, (90, 90, 90), -1)
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "s.tif")
        with tifffile.TiffWriter(p) as t:
            opt = dict(tile=(512, 512), photometric="rgb", compression="zlib")
            t.write(img, subifds=3, **opt)
            for k in (1, 2, 3):
                t.write(cv2.resize(img, None, fx=.5 ** k, fy=.5 ** k, interpolation=cv2.INTER_AREA), subfiletype=1, **opt)
        slide = TiffSlide(p)
        ov, scale = compute_overview(slide.get_scene(0), 2500)
        slide.close()
    _, _, _, c = cv2.connectedComponentsWithStats((ov[..., 0] < 160).astype(np.uint8))
    s = 1 / scale
    for (x, y), (ty, tx) in zip(sorted(c[1:].tolist()), sorted(discs, key=lambda q: q[1])):
        err_half = np.hypot((x + .5) * s - .5 - tx, (y + .5) * s - .5 - ty)
        err_plain = np.hypot(x * s - tx, y * s - ty)
        print(f"centre off by {err_half:.1f} px with +0.5, {err_plain:.1f} px without (one overview px = {s:.1f})")
        assert err_half < err_plain

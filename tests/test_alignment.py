"""The two "for all remaining" buttons, in CellMatchR's real alignment window (tkinter).

Six images with their own drawn masks (exported-overview style, so each needs a reviewed alignment); two are
awkward on purpose: one mask has the wrong proportions, one image has no mask of exactly its name.
Needs CELLMATCHR_SRC and a display. Written by Claude (AI) for P36, 17 Dec 2026."""
import os
import sys

import numpy as np
import pytest
import tifffile

SRC = os.environ.get("CELLMATCHR_SRC", "")
pytestmark = pytest.mark.skipif(not SRC, reason="set CELLMATCHR_SRC")
sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), SRC]


@pytest.fixture()
def setting(tmp_path):
    import tkinter as tk
    from cellmatchr import launcher
    run, masks = tmp_path / "Segmentation", tmp_path / "VSI" / "DONOTDELETE-MASK_FOR_VSI"
    masks.mkdir(parents=True)
    names = []
    for n in range(1, 7):
        name = f"S_slice0{n}_roi01_FULLRES_A11"
        names.append(name)
        d = run / name
        d.mkdir(parents=True)
        shape = (300, 400)
        tifffile.imwrite(d / f"{name}_split_ch0.tif", np.full(shape, 100 + n, np.uint16))
        tifffile.imwrite(d / f"{name}_predict_original_ch0_x.tif", np.zeros(shape, np.uint16))
        over = np.zeros((200, 260), np.uint8)
        over[50:125 if n != 4 else 170, 60:160] = 255      # image 4: wrong proportions
        mask_name = f"S_slice0{n}_roi01_A11" if n != 5 else "S_slice05_roi01_A11_old"     # image 5: no exact name
        tifffile.imwrite(masks / f"{mask_name}_mask_overview.tif", over)
    root = tk.Tk()
    root.withdraw()
    app = object.__new__(launcher.CellMatchrLauncher)
    app.root, app.config, app._vars, app._log = root, {"ana_roi_mask_folder": str(masks), "ana_red_channel": "0"}, {}, lambda t: None
    before = launcher.CellMatchrLauncher._confirm_legacy_roi_matches
    from sriram_qol_fixes import alignment
    alignment.install(launcher)
    yield launcher, app, root, str(run), names
    launcher.CellMatchrLauncher._confirm_legacy_roi_matches = before
    root.destroy()


def answer(root, plan, shown):
    """Press the next planned button each time an alignment window is up."""
    import tkinter as tk
    from tkinter import ttk

    def all_widgets(w):
        for c in w.winfo_children():
            yield c
            yield from all_widgets(c)

    def look():
        for w in root.winfo_children():
            if isinstance(w, tk.Toplevel) and w.winfo_exists() and not getattr(w, "_answered", False):
                labels = [c.cget("text") for c in all_widgets(w) if isinstance(c, tk.Label)]
                buttons = {c.cget("text"): c for c in all_widgets(w) if isinstance(c, ttk.Button)}
                if plan and plan[0] in buttons:
                    w._answered = True
                    shown.append((labels[0], next((t for t in labels if t.startswith("Shown because")), "")))
                    buttons[plan.pop(0)].invoke()
                    break
        root.after(60, look)
    root.after(60, look)


def test_use_this_alignment_for_all(setting):
    launcher, app, root, run, names = setting
    shown = []
    answer(root, ["Use this alignment for all remaining", "Use this alignment", "Use whole image"], shown)
    assert app._confirm_legacy_roi_matches(run) is True
    assert [s[0] for s in shown] == [names[0], names[3], names[4]]        # only the first and the two awkward ones
    assert "proportions" in shown[1][1] and "exactly this image's name" in shown[2][1]
    got = app.config["ana_roi_mask_choices"]["samples"]
    assert set(got) == set(names) and got[names[4]] == ""
    from cellmatchr.roi_mask_matching import saved_roi_alignment
    for n in (0, 1, 2, 3, 5):
        rec = got[names[n]]
        image = os.path.join(run, names[n], f"{names[n]}_split_ch0.tif")
        assert f"slice0{n + 1}_" in os.path.basename(rec["path"])        # each image has its OWN mask
        assert saved_roi_alignment(rec, rec["path"], image, (300, 400)) == "overview"     # Analysis accepts it
    # a later round does not remember the bulk choice (and has nothing left to ask)
    assert app._confirm_legacy_roi_matches(run) is True


def test_use_whole_image_for_all(setting):
    launcher, app, root, run, names = setting
    shown = []
    answer(root, ["Use this alignment", "Use whole image for all remaining"], shown)
    assert app._confirm_legacy_roi_matches(run) is True
    got = app.config["ana_roi_mask_choices"]["samples"]
    assert isinstance(got[names[0]], dict) and [got[n] for n in names[1:]] == [""] * 5 and len(shown) == 2


def test_cancel_still_cancels(setting):
    launcher, app, root, run, names = setting
    answer(root, ["Cancel"], [])
    assert app._confirm_legacy_roi_matches(run) is False
    assert "ana_roi_mask_choices" not in app.config

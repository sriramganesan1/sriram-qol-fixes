"""Bulk Review additions in a real napari window, driven by real key presses and mouse events.

Makes a small segmentation run (stained "cells" on a grainy background, two images), opens it with
CellMatchR's own editor class plus the additions, and checks the hotkey, wand, slider, undo, grid and that
saving goes through CellMatchR's own code. Needs CELLMATCHR_SRC and a display (xvfb-run on Linux).
Run: CELLMATCHR_SRC=/path/to/CellMatchR python -m pytest tests -s

Written by Claude (AI) for P36, 17 Dec 2026."""
import os
import sys
import time

import numpy as np
import pytest
import tifffile
from scipy import ndimage as ndi

SRC = os.environ.get("CELLMATCHR_SRC", "")
pytestmark = pytest.mark.skipif(not SRC, reason="set CELLMATCHR_SRC")
sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), SRC]
CELLS = [(150, 200, 16, 1.0), (150, 420, 14, .5), (420, 240, 18, .8), (460, 700, 15, .6), (800, 900, 17, .9),
         (420, 274, 17, .8)]          # the last one touches the third


def make_run(folder, size=1000):
    rng = np.random.default_rng(1)
    yy, xx = np.mgrid[:size, :size]
    for n in (1, 2):
        d = folder / f"img{n}"
        d.mkdir(parents=True)
        img = np.full((size, size), 200.0)
        for r, c, rad, dark in CELLS:
            img -= 70 * dark * np.clip((rad + 1.5 - np.hypot(yy - r, xx - c)) / 3, 0, 1)
        img = ndi.gaussian_filter(img + rng.normal(0, 12, img.shape), 0.8) + rng.normal(0, 3, img.shape)
        mask = np.zeros((size, size), np.uint32)
        mask[np.hypot(yy - 800, xx - 900) < 17] = 7                # already found by the model
        tifffile.imwrite(d / f"img{n}_split_ch0.tif", np.clip(img, 0, 255).astype(np.uint16))
        tifffile.imwrite(d / f"img{n}_predict_original_ch0_x.tif", mask, compression="lzw")
    return folder


@pytest.fixture(scope="module")
def ed(tmp_path_factory):
    import napari
    from cellmatchr import roi_editor
    from sriram_qol_fixes import bulk_review, settings
    base = tmp_path_factory.mktemp("p")
    settings.PATH = base / "settings.json"
    run = make_run(base / "Segmentation")
    assert bulk_review.check(roi_editor.RoiEditorApp) == []
    app = bulk_review.with_fixes(roi_editor.RoiEditorApp)(str(run), 0)
    real, napari.run = napari.run, lambda *a, **k: None
    app.run()
    napari.run = real
    app.viewer.window._qt_window.resize(1400, 900)
    pump(0.5)
    app.viewer.reset_view()
    pump(0.2)
    yield app
    app.viewer.close()


def pump(t=0.1):
    from qtpy.QtWidgets import QApplication
    end = time.time() + t
    while time.time() < end:
        QApplication.processEvents()
        time.sleep(0.005)


def press(ed, key):
    from qtpy.QtCore import Qt
    from qtpy.QtTest import QTest
    QTest.keyClick(ed.viewer.window._qt_viewer.canvas.native, getattr(Qt, f"Key_{key}"))
    pump()


def click(ed, row, col, modifier=None, to=None):
    """A real mouse click on image pixel (row, col); to=(row, col) makes it a drag."""
    from qtpy.QtCore import QPoint, Qt
    from qtpy.QtTest import QTest
    canvas = ed.viewer.window._qt_viewer.canvas.native
    z, (cy, cx) = ed.viewer.camera.zoom, ed.viewer.camera.center[-2:]

    def at(r, c):
        return QPoint(int(round(canvas.width() / 2 + (c - cx) * z)), int(round(canvas.height() / 2 + (r - cy) * z)))
    mod = modifier or Qt.NoModifier
    p = at(row, col)
    QTest.mouseMove(canvas, p)
    pump(0.05)
    QTest.mousePress(canvas, Qt.LeftButton, mod, p)
    if to:
        from qtpy.QtGui import QMouseEvent
        from qtpy.QtCore import QEvent, QPointF
        from qtpy.QtWidgets import QApplication
        for t in np.linspace(0, 1, 6)[1:]:
            q = at(row + t * (to[0] - row), col + t * (to[1] - col))
            QApplication.sendEvent(canvas, QMouseEvent(QEvent.MouseMove, QPointF(q), Qt.NoButton, Qt.LeftButton, mod))
            pump(0.02)
        p = q
    QTest.mouseRelease(canvas, Qt.LeftButton, mod, p)
    pump(0.15)


def overlap(ed, cell):
    r, c, rad, _ = CELLS[cell]
    yy, xx = np.mgrid[:1000, :1000]
    true = np.hypot(yy - r, xx - c) <= rad
    lab = ed._add_lyr.native
    v = lab[r, c]
    got = ndi.label(lab == v)[0] if v else np.zeros_like(lab)
    got = (got == got[r, c]) & (got > 0)
    return (got & true).sum() / (got | true).sum()


def test_hotkey_switches_add_and_remove(ed):
    act = lambda: ed.viewer.layers.selection.active  # noqa: E731
    assert act() is ed._add_lyr
    press(ed, "X")
    assert act() is ed._erase_lyr and ed._erase_btn.isChecked() and not ed._add_btn.isChecked()
    press(ed, "X")
    assert act() is ed._add_lyr and ed._add_btn.isChecked() and ed._add_lyr.selected_label == 1
    assert str(ed._add_lyr.mode) == "paint"


def test_brush_still_paints(ed):
    click(ed, 600, 500, to=(600, 540))
    assert ed._add_lyr.native[600, 520] == 1
    ed._undo_addition()
    assert not ed._add_lyr.native.any()


def test_wand_outlines_cells(ed):
    press(ed, "W")
    assert ed._wand_on() and ed._wand_btn.isChecked() and not ed._add_btn.isChecked()
    for k in (0, 1, 3):                                # dark, pale, middling: one setting for all
        click(ed, *CELLS[k][:2])
        assert overlap(ed, k) > 0.75, (k, ed._status_lbl.text())
    n = ndi.label(ed._add_lyr.native > 0)[1]
    assert n == 3
    click(ed, 300, 850)                                # bare background: nothing, with a reason
    assert ndi.label(ed._add_lyr.native > 0)[1] == 3
    click(ed, 800, 900)                                # a cell that is already saved
    assert "already outlined" in ed._status_lbl.text() and ndi.label(ed._add_lyr.native > 0)[1] == 3


def test_touching_cells_stay_separate(ed):
    click(ed, 420, 236)
    click(ed, 420, 280)
    a, b = ed._add_lyr.native[420, 236], ed._add_lyr.native[420, 280]
    assert a and b and a != b                          # different colours, so CellMatchR saves two cells
    assert overlap(ed, 2) > 0.6 and overlap(ed, 5) > 0.6


def test_slider_adjusts_the_last_selection_and_undo_is_one_step(ed):
    before = (ed._add_lyr.native > 0).sum()
    ed._undo_addition()
    ed._undo_addition()
    click(ed, *CELLS[2][:2])
    ed._tol.setValue(30)
    small = (ed._add_lyr.native > 0).sum()
    ed._tol.setValue(80)
    large = (ed._add_lyr.native > 0).sum()
    assert large > small
    press(ed, "BracketLeft")
    assert ed._tol.value() == 75
    ed._tol.setValue(55)
    ed._undo_addition()                                # one Ctrl+Z removes it, whatever the slider did
    assert ndi.label(ed._add_lyr.native > 0)[1] == 3 and before > 0


def test_drag_with_the_wand_pans(ed):
    n, centre = (ed._add_lyr.native > 0).sum(), np.array(ed.viewer.camera.center)
    click(ed, 420, 240, to=(480, 300))
    assert (ed._add_lyr.native > 0).sum() == n and np.abs(np.array(ed.viewer.camera.center) - centre).max() > 20
    ed.viewer.reset_view()
    pump()


def test_hotkey_returns_to_the_wand(ed):
    press(ed, "X")
    assert ed.viewer.layers.selection.active is ed._erase_lyr
    click(ed, 800, 900)
    assert ed._erase_ids == {7}
    press(ed, "X")
    assert ed._wand_on()


def test_grid(ed):
    from sriram_qol_fixes.grid import LINES, TINT
    press(ed, "G")
    assert LINES in ed.viewer.layers and TINT in ed.viewer.layers
    assert ed.viewer.layers.selection.active is ed._add_lyr and ed._wand_on()
    ed._grid_changed(square=250)
    # cells 0 (row 150, col 200), 1 (150, 420), 3 (460, 700) -> squares (0,0), (0,1), (1,2)
    want = {(0, 0), (0, 1), (1, 2)}
    assert set(map(tuple, np.argwhere(ed._grid.painted))) == want, ed._grid.painted
    assert "Painted in 3 of 16" in ed._grid_lbl.text()
    frame = ed.viewer.layers[TINT]
    assert len(frame.data) == 4 * 3
    width = frame.edge_width * ed.viewer.camera.zoom
    ed.viewer.camera.zoom *= 5                         # zoomed in, the frame is no wider on screen
    assert np.isclose(frame.edge_width * ed.viewer.camera.zoom, width)
    ed.viewer.reset_view()
    ext = ed.viewer.layers.extent.world
    assert np.allclose(ext[1][-2:], 999.5, atol=1.5) and np.allclose(ext[0][-2:], -0.5, atol=1.5)


def test_save_goes_through_cellmatchr_and_the_grid_remembers(ed):
    s = ed.samples[0]
    ed._save_and_next()
    pump(0.6)
    assert ed.idx == 1 and ed._wand_on()               # the wand stays chosen on the next image
    saved = tifffile.imread(s["mask"])
    assert 7 not in saved and len(np.unique(saved)) - 1 == 3
    assert len(open(os.path.join(s["path"], "_manual_additions_ch0.tsv")).readlines()) == 4
    assert os.path.exists(os.path.join(s["path"], "_manual_deletions_ch0.tsv"))
    assert not ed._grid.painted.any()
    ed._prev()
    pump(0.6)
    assert set(map(tuple, np.argwhere(ed._grid.painted))) == {(0, 0), (0, 1), (1, 2)}
    press(ed, "G")
    assert "QOL grid" not in ed.viewer.layers


def test_panel_scrolls_on_a_small_screen(ed):
    from qtpy.QtWidgets import QScrollArea
    dock = ed.viewer.window._qt_window.findChild(QScrollArea, "qol_scroll")
    assert dock is not None
    win = ed.viewer.window._qt_window
    win.resize(900, 520)
    pump(0.3)
    assert win.height() <= 620
    assert dock.minimumWidth() <= 220 and dock.widget().height() > dock.height()     # it scrolls instead

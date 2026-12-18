"""Bulk Review with a magic wand: click a cell and it is outlined.

How it attaches: CellMatchR's own RoiEditorApp (cellmatchr/roi_editor.py) is used as it is, through a
subclass. Nothing of CellMatchR is copied or changed; loading, saving, undo and the logs are all its own
code. Wand selections go into the same "Add ROIs here" canvas as brush strokes, so Save, Ctrl+Z,
protection of saved cells and the additions log treat them like anything painted by hand. CellMatchR's own T key
(add <-> remove) returns to the wand if the wand was in use.

Written by Claude (AI) at Sriram's request, 17 Dec 2026. 18 Dec: the add/remove hotkey, the grid and the Analysis
parts were removed because CellMatchR now has its own.
"""
import numpy as np
from scipy import ndimage as ndi

from . import __version__, settings, wand

CLICK_PX = 5        # a press that moves less than this (screen px) is a click, more is a pan
NEEDED = ("run", "_build_dock", "_load_sample", "_setup_canvas_pan", "_select_add_brush", "_select_eraser",
          "_set_brush_colour", "_set_status", "_sync_tool_buttons", "_toggle_correction_tool", "_undo_addition")


def check(editor_class):
    """Names this file relies on that the installed CellMatchR does not have (empty list = fine)."""
    return [n for n in NEEDED if not hasattr(editor_class, n)]


def with_fixes(Base):
    """CellMatchR's editor class -> the same class with the wand."""

    class QolRoiEditor(Base):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._qol = settings.load()
            self._wand = False              # the wand is the chosen way of adding
            self._wand_last = None          # (row, col, label, applied) of the last click, for the slider
            self._wand_btn = self._tol = self._tol_lbl = None

        # ------------------------------------------------------------ set-up
        def _setup_canvas_pan(self):
            super()._setup_canvas_pan()     # run() calls this once the window, first image and dock exist
            self.viewer.mouse_drag_callbacks.append(self._wand_click)
            # on the layers too: the active layer's own keys come before the window's
            for target in (self.viewer, self._add_lyr, self._erase_lyr):
                target.bind_key(self._qol["wand_key"], lambda _=None: self._toggle_wand(), overwrite=True)
            self._add_lyr.bind_key("[", lambda layer: self._size_key(layer, -1), overwrite=True)
            self._add_lyr.bind_key("]", lambda layer: self._size_key(layer, +1), overwrite=True)

        def _build_dock(self):
            from qtpy.QtCore import Qt
            from qtpy.QtWidgets import QGroupBox, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout
            root = super()._build_dock()
            q = self._qol
            box = QGroupBox(f"Sriram QOL fixes {__version__}")
            lay = QVBoxLayout(box)

            self._wand_btn = QPushButton(f"Magic wand ({q['wand_key']})")
            self._wand_btn.setCheckable(True)
            self._wand_btn.setStyleSheet(
                "QPushButton { background:#4b3f8f; color:white; font-weight:bold; padding:8px; border-radius:5px; }"
                "QPushButton:checked { border:3px solid #c9bfff; }")
            self._wand_btn.setToolTip("Click a missed cell. Move the slider to grow or shrink the last selection. "
                                      "Alt-click adds to the last cell. Ctrl+Z undoes. Drag pans.")
            self._wand_btn.clicked.connect(lambda: self._use_wand(True))
            lay.addWidget(self._wand_btn)
            row = QHBoxLayout()
            self._tol_lbl = QLabel()
            self._tol = QSlider(Qt.Horizontal)
            self._tol.setRange(15, 95)
            self._tol.setValue(q["wand_tolerance"])
            self._tol.setToolTip("Low: only pixels very like the click. High: further out towards the background. "
                                 "Also [ and ] while the wand is on.")
            self._tol.valueChanged.connect(self._tolerance_changed)
            row.addWidget(self._tol_lbl)
            row.addWidget(self._tol, 1)
            lay.addLayout(row)
            self._tol_lbl.setText(f"Tolerance {self._tol.value()}%")

            outer = root.layout()
            at = outer.indexOf(self._erase_btn)
            outer.insertWidget(at + 1 if at >= 0 else 0, box)

            return root

        def _load_sample(self, idx):
            first = self._add_lyr is None
            super()._load_sample(idx)
            if first:
                # CellMatchR sets layer.color, which this napari ignores, so "Yellow" came out dark brown and wand
                # outlines were hard to see: use the colours of CellMatchR's own three buttons
                from napari.utils.colormaps import DirectLabelColormap
                self._add_lyr.colormap = DirectLabelColormap(
                    color_dict={None: "transparent", 0: "transparent", 1: "#e6d800", 2: "#00e5e5", 3: "#e500e5"})
            self._wand_last = None
            if self._wand:
                self._use_wand()

        def _reset_after_save(self, mask):
            super()._reset_after_save(mask)
            self._wand_last = None

        # ------------------------------------------------------------ CellMatchR's T key: add <-> remove
        def _toggle_correction_tool(self, _viewer=None):
            wand = self._wand
            super()._toggle_correction_tool(_viewer)
            if wand and self.viewer.layers.selection.active is self._add_lyr:
                self._use_wand(True)

        # ------------------------------------------------------------ magic wand
        def _wand_on(self):
            return (self._wand and self._add_lyr is not None and self.viewer is not None
                    and self.viewer.layers.selection.active is self._add_lyr and str(self._add_lyr.mode) == "pan_zoom")

        def _use_wand(self, say=False):
            self._wand = True
            self._add_lyr.mode = "pan_zoom"         # so napari's brush stays out of the way and a drag pans
            if self._add_lyr.selected_label not in (1, 2, 3):
                self._add_lyr.selected_label = 1
            self.viewer.layers.selection.active = self._add_lyr
            self._sync_tool_buttons()
            if say:
                self._set_status("Magic wand: click a missed cell.")

        def _toggle_wand(self):
            if self._wand_on():
                self._wand = False
                self._select_add_brush()
            else:
                self._use_wand(True)

        def _select_add_brush(self):
            self._wand = False
            super()._select_add_brush()

        def _set_brush_colour(self, label):
            super()._set_brush_colour(label)        # this turns the paintbrush on
            if self._wand:
                self._use_wand()

        def _sync_tool_buttons(self, event=None):
            super()._sync_tool_buttons(event)
            if self._wand_btn is not None:
                on = self._wand_on()
                self._wand_btn.setChecked(on)
                if on and self._add_btn is not None:
                    self._add_btn.setChecked(False)

        def _size_key(self, layer, step):
            if self._wand_on():
                self._tol.setValue(self._tol.value() + 5 * step)
            else:
                layer.brush_size = max(1, layer.brush_size + step)

        def _wand_click(self, viewer, event):
            if not self._wand_on() or getattr(event, "button", 1) != 1:
                return
            start = np.asarray(event.pos, float)
            far = False
            yield
            while event.type == "mouse_move":
                far = far or np.hypot(*(np.asarray(event.pos, float) - start)) > CLICK_PX
                yield
            if far:
                return
            row, col = np.floor(np.asarray(self._add_lyr.world_to_data(event.position))[-2:] + 0.5).astype(int)
            extend = "Alt" in {str(getattr(m, "name", m)) for m in (event.modifiers or ())}
            last = self._wand_last
            self._wand_last = None
            self._wand_apply(int(row), int(col), last[2] if (extend and last) else None, extend)

        def _wand_apply(self, row, col, label=None, extend=False):
            """Select at a full-resolution pixel and put the result on the canvas as one undoable step."""
            h, w = self._active_mask.shape
            if not (0 <= row < h and 0 <= col < w):
                return
            canvas, saved = self._add_lyr.native, self._active_mask
            if not extend and label is None and (canvas[row, col] or (saved[row, col] and int(saved[row, col]) not in self._erase_ids)):
                self._set_status("That cell is already outlined. Press "
                                 "T to remove saved ones, Ctrl+Z to undo new ones.", colour="#fab387")
                return
            s = self._scale
            got = wand.select(np.asarray(self._raw_lyr.data), row // s, col // s, self._tol.value() / 100.0,
                              largest=max(10, self._qol["wand_largest_px"] // s), smooth=max(2, round(6 / s)))
            keep = self._add_lyr.selected_label if self._add_lyr.selected_label in (1, 2, 3) else 1
            if got.mask is None:
                self._wand_last = (row, col, label or keep, False)
                self._set_status(got.problem, colour="#fab387")
                return
            mask = got.mask.repeat(s, 0).repeat(s, 1) if s > 1 else got.mask
            top, left = got.top * s, got.left * s
            mask = mask[:h - top, :w - left]
            box = np.s_[top:top + mask.shape[0], left:left + mask.shape[1]]
            if label is None:
                label = self._free_colour(mask, canvas[box], keep)
            free = mask & (canvas[box] == 0)
            before = int(free.sum())
            rows, cols = np.nonzero(free)
            if len(rows):
                self._add_lyr.data_setitem((rows + top, cols + left), label)    # skips pixels of saved cells
            added = int((canvas[box][free] == label).sum()) if before else 0
            self._wand_last = (row, col, label, added > 0)
            if not added:
                self._set_status("Those pixels already belong to other cells.", colour="#fab387")
                return
            self._set_status(f"Wand: {added:,} px at {got.tolerance:.0%} tolerance"
                             + (f" (lowered from {self._tol.value()}% because it spilled over)." if got.tightened else ".")
                             + " Slider adjusts it; Ctrl+Z undoes.")

        def _free_colour(self, mask, canvas, keep):
            """A brush colour no touching new cell has: CellMatchR joins touching cells of one colour."""
            ring = ndi.binary_dilation(np.pad(mask, 2), iterations=2)[2:-2, 2:-2] & (canvas > 0)
            touching = set(np.unique(canvas[ring]).tolist())
            return next((v for v in (keep, 1, 2, 3) if v not in touching), keep)

        def _tolerance_changed(self, value):
            self._tol_lbl.setText(f"Tolerance {value}%")
            self._qol["wand_tolerance"] = int(value)
            settings.save(self._qol)
            if self._wand_last is None or not self._wand_on():
                return
            row, col, label, applied = self._wand_last
            if applied:
                self._add_lyr.undo()                # take the last selection back, then select again
            self._wand_apply(row, col, label)

        def _undo_addition(self, layer=None):
            self._wand_last = None
            super()._undo_addition(layer)

    QolRoiEditor.__name__ = Base.__name__
    return QolRoiEditor

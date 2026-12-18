"""Bulk choices in "Review ROI mask alignment" (Step 5, Analysis).

CellMatchR shows that window once per image. Two buttons are added: "Use this alignment for all remaining"
and "Use whole image for all remaining". They last for one round of reviewing, then are forgotten.

"Use this alignment for all" does NOT accept blindly. For each remaining image it makes the same record the
window's own button would make, and only if
  * exactly one mask has that image's name (no guess between similar names),
  * CellMatchR proposes the same KIND of alignment as the one just approved (pixel, overview or fit), and
  * the mask loads, is not empty, and has the proportions of the image.
Any image that fails a check is shown as usual, with the reason.

Written by Claude (AI) for P36 at Sriram's request, 17 Dec 2026.
"""
import functools
import os
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace

MAX_STRETCH = 0.04        # mask and image proportions may differ by this much


class Round:
    """What was chosen during one round of reviewing."""

    def __init__(self):
        self.mode = None          # None, "align" or "whole"
        self.kind = None          # the approved alignment: "pixel", "overview" or "fit_image"
        self.auto, self.shown = 0, 0


def stretch(path, kind, target_shape):
    """How far the mask's proportions are from the image's (0 = the same)."""
    import numpy as np
    import tifffile
    from cellmatchr.file_paths import filesystem_path
    from cellmatchr.roi_mask_matching import roi_mask_plane
    if kind == "pixel":
        return 0.0
    with tifffile.TiffFile(filesystem_path(path)) as source:
        series = source.series[0]
        raw = series.asarray()[roi_mask_plane(series.shape, series.axes)] > 0
    if kind == "overview":          # CellMatchR maps the drawn region's bounds onto the exported crop
        rows, cols = np.flatnonzero(raw.any(1)), np.flatnonzero(raw.any(0))
        if not len(rows):
            return float("inf")
        h, w = rows[-1] - rows[0] + 1, cols[-1] - cols[0] + 1
    else:
        h, w = raw.shape
    slack = 2.0 / min(h, w)         # one overview pixel at each side is not a misfit
    return max(0.0, abs((h / w) / (target_shape[0] / target_shape[1]) - 1.0) - slack)


def automatic_choice(sample, candidates, image_path, target_shape, kind):
    """(record, None) if this image may be accepted without showing it, else (None, reason)."""
    from cellmatchr.analysis import load_roi_mask_from_file
    from cellmatchr.roi_mask_matching import (normalize_name_for_matching, roi_choice_record, roi_mask_shape,
                                              roi_preview_alignment)
    own = [p for p in candidates if normalize_name_for_matching(p) == normalize_name_for_matching(sample)]
    if len(own) != 1:
        return None, ("no mask has exactly this image's name" if not own else "several masks have this image's name")
    path = own[0]
    try:
        proposed = roi_preview_alignment(path, roi_mask_shape(path), target_shape)
        if proposed != kind:
            return None, "this mask needs a different kind of alignment"
        record = roi_choice_record(path, image_path, target_shape, proposed)
        mask, _ = load_roi_mask_from_file(path, target_shape, alignment=proposed)
        if not mask.any():
            return None, "the mask is empty"
        if stretch(path, proposed, target_shape) > MAX_STRETCH:
            return None, "the mask's proportions do not match the image"
        if record != roi_choice_record(path, image_path, target_shape, proposed):
            return None, "the files changed while loading"
    except (OSError, ValueError, ImportError, IndexError) as e:
        return None, str(e)
    return record, None


def make_dialog(Dialog, state):
    """CellMatchR's dialog class -> a stand-in that is called the same way."""

    class WithBulkButtons(Dialog):
        _reason = None

        def wait_window(self, window=None):
            # CellMatchR builds the whole window, then calls this to wait for an answer: the moment to add ours
            if window is self:
                self._add_bulk_buttons()
            super().wait_window(window)

        def _find(self, text):
            todo = [self]
            while todo:
                w = todo.pop()
                todo += w.winfo_children()
                if isinstance(w, ttk.Button) and str(w.cget("text")) == text:
                    return w
            return None

        def _add_bulk_buttons(self):
            use, whole = self._find("Use this alignment"), self._find("Use whole image")
            if use is None or whole is None:
                return                                  # a changed CellMatchR: leave its window as it is
            bg = self.cget("bg")
            row = tk.Frame(self, bg=bg)
            row.pack(fill="x", pady=(8, 0))

            def all_of(mode, button):
                if button.instate(["disabled"]):
                    return
                state.mode = mode
                button.invoke()                         # exactly what pressing CellMatchR's own button does
                if mode == "align":
                    state.kind = self.result.get("alignment") if isinstance(self.result, dict) else None
                    if state.kind is None:
                        state.mode = None

            mine = ttk.Button(row, text="Use this alignment for all remaining", command=lambda: all_of("align", use))
            mine.pack(side="right")
            ttk.Button(row, text="Use whole image for all remaining",
                       command=lambda: all_of("whole", whole)).pack(side="right", padx=6)
            note = ("Shown because " + self._reason + "." if self._reason else
                    "For all: images whose mask does not clearly fit are still shown one by one. "
                    "Whole image ignores your outline: cells outside the region are counted too.")
            tk.Label(self, text=note, bg=bg, fg="#f9e2af" if self._reason else "#a6adc8", wraplength=720,
                     justify="left").pack(anchor="w", pady=(6, 0))

            def follow():                               # greyed out whenever CellMatchR's button is
                if self.winfo_exists():
                    mine.state(["disabled"] if use.instate(["disabled"]) else ["!disabled"])
                    self.after(150, follow)
            follow()

    def dialog(parent, sample, candidates, *, image_path, target_shape, previous=None):
        reason = None
        if state.mode == "whole":
            state.auto += 1
            return SimpleNamespace(result="")
        if state.mode == "align":
            record, reason = automatic_choice(sample, candidates, image_path, target_shape, state.kind)
            if record is not None:
                state.auto += 1
                parent.update_idletasks()
                return SimpleNamespace(result=record)
        state.shown += 1
        WithBulkButtons._reason = reason
        return WithBulkButtons(parent, sample, candidates, image_path=image_path, target_shape=target_shape,
                               previous=previous)

    return dialog


def install(launcher):
    """Attach to the launcher module. Each round of reviewing gets a fresh state."""
    Dialog = launcher._ROIMaskChoiceDialog
    original = launcher.CellMatchrLauncher._confirm_legacy_roi_matches

    @functools.wraps(original)
    def confirm(self, *args, **kwargs):
        state = Round()
        launcher._ROIMaskChoiceDialog = make_dialog(Dialog, state)
        try:
            ok = original(self, *args, **kwargs)
        finally:
            launcher._ROIMaskChoiceDialog = Dialog
        if ok and state.auto:
            what = "the whole image" if state.mode == "whole" else f"their own mask ({state.kind} alignment)"
            text = f"[QOL] {state.auto} image(s) set to {what} in one go; {state.shown} shown one by one."
            print(text)
            try:
                self._log(text)
            except Exception:  # noqa: BLE001
                pass
        return ok

    launcher.CellMatchrLauncher._confirm_legacy_roi_matches = confirm

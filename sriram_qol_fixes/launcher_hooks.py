"""Attach the fixes to CellMatchR's launcher, in memory only: no CellMatchR file is changed.

  Step 4  the launcher starts run_bulk_review.py where it would start roi_editor.py (same arguments)
  Step 5  ROI masks are redrawn at full resolution before Analysis (fullres_masks.py)
  Step 5  the alignment window gets its two "for all remaining" buttons (alignment.py)
Each part is checked first and skipped, with a message, if this CellMatchR version does not have what it needs.
Written by Claude (AI) for P36, 17 Dec 2026."""
import os
import traceback

from . import __version__


def install(launcher):
    done, skipped = [], []
    app = getattr(launcher, "CellMatchrLauncher", None)
    here = os.path.dirname(os.path.abspath(__file__))
    host = os.path.dirname(os.path.dirname(os.path.abspath(launcher.__file__)))

    if app is not None and hasattr(app, "_script") and hasattr(app, "_launch_roi_editor"):
        original = app._script

        def script(self, name):
            return os.path.join(here, "run_bulk_review.py") if name == "roi_editor.py" else original(self, name)

        app._script = script
        os.environ["SRIRAM_QOL_CELLMATCHR"] = host        # inherited by the Bulk Review window
        done.append("Bulk Review (Step 4)")
    else:
        skipped.append("Bulk Review (Step 4)")

    try:
        if not (hasattr(launcher, "_ROIMaskChoiceDialog") and hasattr(app, "_confirm_legacy_roi_matches")):
            raise AttributeError("the alignment window was not found")
        from . import alignment
        alignment.install(launcher)
        done.append("ROI alignment (Step 5)")
        if hasattr(app, "_converter_roi_paths") and hasattr(app, "_set_roi_mask_folder"):
            from . import fullres_masks
            fullres_masks.install(launcher)         # after alignment: it runs first, and then nothing needs reviewing
            done.append("full-resolution ROI masks (Step 5)")
        else:
            skipped.append("full-resolution ROI masks (Step 5)")
    except Exception:  # noqa: BLE001
        print("[QOL] " + traceback.format_exc(limit=1))
        skipped.append("ROI alignment (Step 5)")

    os.environ["SRIRAM_QOL_ACTIVE"] = ", ".join(done)
    print(f"[QOL] Sriram QOL fixes {__version__} on: {', '.join(done) or 'nothing'}."
          + (f" NOT on (this CellMatchR version is different): {', '.join(skipped)}." if skipped else ""))
    return done, skipped

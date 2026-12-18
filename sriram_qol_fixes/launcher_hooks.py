"""Attach the wand to CellMatchR's launcher, in memory only: no CellMatchR file is changed.

The launcher starts run_bulk_review.py where it would start roi_editor.py (Step 4, same arguments). If this
CellMatchR version does not have what is needed, nothing is attached and a message says so.
Written by Claude (AI) at Sriram's request, 17 Dec 2026."""
import os

from . import __version__


def install(launcher):
    """-> True if the wand is attached."""
    app = getattr(launcher, "CellMatchrLauncher", None)
    here = os.path.dirname(os.path.abspath(__file__))
    host = os.path.dirname(os.path.dirname(os.path.abspath(launcher.__file__)))
    if app is None or not hasattr(app, "_script") or not hasattr(app, "_launch_roi_editor"):
        print(f"[QOL] Sriram QOL fixes {__version__} NOT on: this CellMatchR version is different.")
        return False
    original = app._script

    def script(self, name):
        return os.path.join(here, "run_bulk_review.py") if name == "roi_editor.py" else original(self, name)

    app._script = script
    os.environ["SRIRAM_QOL_CELLMATCHR"] = host        # inherited by the Bulk Review window
    os.environ["SRIRAM_QOL_ACTIVE"] = "1"
    print(f"[QOL] Sriram QOL fixes {__version__} on: magic wand in Bulk Review (Step 4).")
    return True

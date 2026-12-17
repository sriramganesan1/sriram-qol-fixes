"""Started by the launcher instead of cellmatchr/roi_editor.py, with the same arguments (see launcher_hooks.py).

Opens CellMatchR's Bulk Review with the additions. If anything about this CellMatchR version does not fit,
it opens CellMatchR's own Bulk Review unchanged and says why in the Terminal / log window.
Written by Claude (AI) for P36, 17 Dec 2026."""
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != HERE]      # our file names must not hide others
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.environ["SRIRAM_QOL_CELLMATCHR"])

from cellmatchr import roi_editor  # noqa: E402

if "--redraw-added" not in sys.argv:       # that mode is a different CellMatchR window: left alone
    try:
        from sriram_qol_fixes import bulk_review
        missing = bulk_review.check(roi_editor.RoiEditorApp)
        if missing:
            print(f"[QOL] This CellMatchR version changed ({', '.join(missing)} not found): standard Bulk Review opened.")
        else:
            roi_editor.RoiEditorApp = bulk_review.with_fixes(roi_editor.RoiEditorApp)
            print("[QOL] Bulk Review with Sriram QOL fixes.")
    except Exception:  # noqa: BLE001
        print("[QOL] Additions could not be loaded; standard Bulk Review opened.\n" + traceback.format_exc())

if __name__ == "__main__":
    roi_editor.main()

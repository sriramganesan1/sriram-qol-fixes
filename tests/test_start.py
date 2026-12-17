"""The whole chain: install the wheel with CellMatchR's Plugin Manager code, enable it, run start_qol.py, open Bulk
Review from the launcher. Checks that disabling the plugin gives plain CellMatchR and that no CellMatchR file changes.
Needs CELLMATCHR_SRC, a display and the built wheel in dist/. Written by Claude (AI) for P36, 17 Dec 2026."""
import glob
import hashlib
import os
import subprocess
import sys

import pytest

SRC = os.environ.get("CELLMATCHR_SRC", "")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WHEELS = sorted(glob.glob(os.path.join(HERE, "dist", "*.whl")))
pytestmark = pytest.mark.skipif(not (SRC and WHEELS), reason="set CELLMATCHR_SRC and build the wheel")

DRIVER = r'''
import sys, os, runpy, time
sys.argv = ["start_qol.py", os.environ["CELLMATCHR_SRC"]]
sys.path.insert(0, os.environ["CELLMATCHR_SRC"])
from cellmatchr import launcher
def fake_main():                       # CellMatchR's main(), but it presses "Review Segmented Images" and leaves
    import tkinter as tk
    app = object.__new__(launcher.CellMatchrLauncher)
    print("SCRIPT", app._script("roi_editor.py")); print("OTHER", app._script("analysis.py"))
    import subprocess
    p = subprocess.Popen([sys.executable, "-c", """
import sys, os, runpy
from qtpy.QtCore import QTimer
import napari
real = napari.run
def run(*a, **k):
    from qtpy.QtWidgets import QPushButton, QApplication
    w = napari.current_viewer().window._qt_window
    print('WAND', any('Magic wand' in b.text() for b in w.findChildren(QPushButton)))
    QTimer.singleShot(500, QApplication.quit); real(*a, **k)
napari.run = run
sys.argv = sys.argv[1:]; sys.path.insert(0, os.path.dirname(sys.argv[0]))
runpy.run_path(sys.argv[0], run_name='__main__')
""", app._script("roi_editor.py"), "--seg-folder", os.environ["RUN"], "--channel", "0"])
    print("EXIT", p.wait())
launcher.main = fake_main
runpy.run_path(os.path.join(os.environ["QOL"], "start_qol.py"), run_name="__main__")
'''


def tree(folder):
    out = {}
    for p in glob.glob(os.path.join(folder, "cellmatchr", "*.py")):
        out[p] = hashlib.md5(open(p, "rb").read()).hexdigest()
    return out


def start(home, run):
    env = dict(os.environ, HOME=str(home), USERPROFILE=str(home), RUN=str(run), QOL=HERE, PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([sys.executable, "-c", DRIVER], env=env, capture_output=True, text=True, timeout=170)
    return r.stdout + r.stderr


def test_install_start_and_disable(tmp_path):
    sys.path[:0] = [SRC, os.path.join(HERE, "tests")]
    from cellmatchr.plugin_manager import PluginStore
    from test_bulk_review import make_run
    home = tmp_path / "home"
    run = make_run(tmp_path / "proj" / "Segmentation")
    store = PluginStore(home / ".cellmatchr" / "plugins")
    before = tree(SRC)
    out = start(home, run)
    assert "not installed or not enabled" in out and "roi_editor.py" in out
    record = store.install(WHEELS[-1])
    assert record["name"] == "Sriram QOL fixes"
    store.set_enabled("sriram-qol-fixes", True)
    out = start(home, run)
    assert "on: Bulk Review (Step 4), ROI alignment (Step 5)" in out, out
    assert "run_bulk_review.py" in out and "WAND True" in out, out
    assert os.path.join("cellmatchr", "analysis.py") in out
    store.set_enabled("sriram-qol-fixes", False)
    out = start(home, run)
    assert "not installed or not enabled" in out and "WAND False" in out
    assert tree(SRC) == before


def test_changed_cellmatchr_falls_back():
    sys.path.insert(0, HERE)
    from types import SimpleNamespace
    from sriram_qol_fixes import bulk_review, launcher_hooks
    done, skipped = launcher_hooks.install(SimpleNamespace(__file__=os.path.join(SRC, "cellmatchr", "launcher.py")))
    assert done == [] and len(skipped) == 2
    assert "_build_dock" in bulk_review.check(object)

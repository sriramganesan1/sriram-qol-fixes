"""The small panel Plugin Manager needs (Step 2, Slide Scanner > tool list). It only reports whether the wand is
on: it works in Step 4, which CellMatchR's plugin interface (v1) does not reach.
Written by Claude (AI) at Sriram's request, 17 Dec 2026."""
import os

from qtpy.QtCore import Qt
from qtpy.QtWidgets import QLabel, QScrollArea

from . import __version__


def create_dock(context):
    on = os.environ.get("SRIRAM_QOL_ACTIVE", "")
    text = QLabel(
        f"<b>Sriram QOL fixes {__version__}</b><br><br>"
        + ("The magic wand is on." if on else
           "<b>Not on.</b> CellMatchR was opened with its normal icon. Close it and open it with "
           "<b>Start CellMatchR with QOL fixes</b>.")
        + "<br><br><b>Step 4, Bulk Review</b>: press W, then click a cell to outline it."
          "<br><br>There is nothing to do in this panel.")
    text.setWordWrap(True)
    text.setAlignment(Qt.AlignTop)
    text.setMargin(8)
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setWidget(text)
    return area

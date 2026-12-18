"""The small panel Plugin Manager needs (Step 2, Slide Scanner > tool list). It only reports whether the fixes
are on: they work in Steps 4 and 5, which CellMatchR's plugin interface (v1) does not reach.
Written by Claude (AI) for P36, 17 Dec 2026."""
import os

from qtpy.QtCore import Qt
from qtpy.QtWidgets import QLabel, QScrollArea

from . import __version__


def create_dock(context):
    on = os.environ.get("SRIRAM_QOL_ACTIVE", "")
    text = QLabel(
        f"<b>Sriram QOL fixes {__version__}</b><br><br>"
        + (f"On: {on}." if on else
           "<b>Not on.</b> CellMatchR was opened with its normal icon. Close it and open it with "
           "<b>Start CellMatchR with QOL fixes</b>.")
        + "<br><br><b>Step 4, Bulk Review</b>: X switches add / remove, W magic wand, G grid."
          "<br><b>Step 5, Analysis</b>: ROI masks at full resolution; alignment buttons for all remaining images."
          "<br><br>There is nothing to do in this panel.")
    text.setWordWrap(True)
    text.setAlignment(Qt.AlignTop)
    text.setMargin(8)
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setWidget(text)
    return area

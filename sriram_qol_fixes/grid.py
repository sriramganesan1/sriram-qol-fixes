"""The grid over the image in Bulk Review, with the squares you have painted in coloured.

Two napari layers that are only ever looked at, never edited or saved:
  "QOL grid"     the lines (Vectors; their width stays the same on screen at any zoom)
  "QOL painted"  a thin coloured frame just inside each painted square (Vectors too). Only a frame: a tint over
                 the tissue would change how dark the stain looks
A square counts as painted if it holds part of a cell drawn now, or the centre of one you added and saved
earlier (read from CellMatchR's own _manual_additions_ch<N>.tsv, if that cell is still in the mask).
Written by Claude (AI) for P36 at Sriram's request, 17 Dec 2026.
"""
import csv
import os

import numpy as np

LINES, TINT = "QOL grid", "QOL painted"
LINE_PX, FRAME_PX = 1.2, 4.0       # widths on screen
FRAME_COLOUR = "#28e6a0"


def painted_squares(levels, square, shape):
    """bool (rows, cols): which grid squares contain paint. levels: the brush layer's pyramid (level k is
    2^k times smaller, max-pooled), so a level a little finer than needed answers quickly."""
    rows, cols = -(-shape[0] // square), -(-shape[1] // square)
    out = np.zeros((rows, cols), bool)
    k = min(len(levels) - 1, max(0, int(np.log2(max(square / 100.0, 1.0)))))
    r, c = np.nonzero(np.asarray(levels[k]))
    f = 2 ** k
    r, c = (r * f + f // 2) // square, (c * f + f // 2) // square
    ok = (r < rows) & (c < cols)
    out[r[ok], c[ok]] = True
    return out


def saved_additions(sample_dir, channel, mask):
    """Centres (row, col) of cells added in earlier sessions that are still in the mask."""
    path = os.path.join(sample_dir, f"_manual_additions_ch{channel}.tsv")
    centres = []
    try:
        with open(path, newline="", encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                try:
                    box = np.s_[int(row["bbox_min_row"]):int(row["bbox_max_row"]),
                                int(row["bbox_min_col"]):int(row["bbox_max_col"])]
                    if (mask[box] == int(row["label_id"])).any():
                        centres.append((float(row["centroid_row"]), float(row["centroid_col"])))
                except (KeyError, TypeError, ValueError):
                    continue
    except OSError:
        pass
    return np.array(centres, float).reshape(-1, 2)


class Grid:
    def __init__(self, viewer):
        self.viewer = viewer
        self.shape, self.square, self.on, self.tint = (0, 0), 800, False, True
        self.levels, self.saved = None, np.zeros((0, 2))
        self.painted = np.zeros((0, 0), bool)

    def set_image(self, shape, levels, saved):
        self.shape, self.levels, self.saved = tuple(shape), levels, saved
        self.draw()

    def _count(self):
        hit = painted_squares(self.levels, self.square, self.shape)
        for r, c in (self.saved // self.square).astype(int):
            if 0 <= r < hit.shape[0] and 0 <= c < hit.shape[1]:
                hit[r, c] = True
        return hit

    def draw(self):
        """Rebuild both layers for the present image, square size and on/off state."""
        active = self.viewer.layers.selection.active
        self.remove()
        if self.on and self.levels is not None:
            h, w = self.shape
            s = self.square
            ys = np.append(np.arange(0, h, s), h) - 0.5
            xs = np.append(np.arange(0, w, s), w) - 0.5
            lines = [[[y, -0.5], [0, w]] for y in ys] + [[[-0.5, x], [h, 0]] for x in xs]
            self.painted = self._count()
            tint = self.viewer.add_vectors(self._frames(), name=TINT, edge_color=FRAME_COLOUR, vector_style="line",
                                           opacity=0.85, visible=self.tint)
            grid = self.viewer.add_vectors(np.array(lines, float), name=LINES, edge_color="#ffffff",
                                           vector_style="line", opacity=0.55)
            tint.mouse_pan = grid.mouse_pan = True
            self.rescale()
        if active is not None and active in self.viewer.layers:
            self.viewer.layers.selection.active = active

    def _frames(self):
        """Four strokes per painted square, set in by a few screen pixels so neighbours do not overlap."""
        z = max(float(self.viewer.camera.zoom), 1e-6)
        (h, w), s, out = self.shape, self.square, []
        for r, c in np.argwhere(self.painted):
            y0, x0, y1, x1 = r * s, c * s, min((r + 1) * s, h), min((c + 1) * s, w)
            d = min((FRAME_PX / 2 + 1) / z, (y1 - y0) / 4, (x1 - x0) / 4)
            y0, x0, y1, x1 = y0 + d - 0.5, x0 + d - 0.5, y1 - d - 0.5, x1 - d - 0.5
            out += [[[y0, x0], [0, x1 - x0]], [[y1, x0], [0, x1 - x0]], [[y0, x0], [y1 - y0, 0]], [[y0, x1], [y1 - y0, 0]]]
        return np.array(out, float).reshape(-1, 2, 2)

    def refresh(self):
        """Recolour the squares after a stroke; returns how many are painted."""
        if self.on and self.levels is not None and TINT in self.viewer.layers:
            now = self._count()
            if now.shape != self.painted.shape or (now != self.painted).any():
                self.painted = now
                self.viewer.layers[TINT].data = self._frames()
                self.rescale()
        return int(self.painted.sum()), self.painted.size

    def rescale(self, *_):
        """Keep line widths constant on screen (called on every zoom)."""
        z = max(float(self.viewer.camera.zoom), 1e-6)
        if LINES in self.viewer.layers:
            self.viewer.layers[LINES].edge_width = LINE_PX / z
        if TINT in self.viewer.layers:
            if len(self.viewer.layers[TINT].data):
                self.viewer.layers[TINT].data = self._frames()
            self.viewer.layers[TINT].edge_width = FRAME_PX / z

    def remove(self):
        for name in (TINT, LINES):
            if name in self.viewer.layers:
                self.viewer.layers.remove(name)

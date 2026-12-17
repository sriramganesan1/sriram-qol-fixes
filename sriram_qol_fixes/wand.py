"""Magic wand: one click -> the outline of the stained cell under the cursor.

Photoshop's wand takes every connected pixel within a fixed number of grey levels of the click. Tried on
real NR2B tissue that fails: at a tolerance of 10-15 levels it spilled out of 40-90% of cells, because the
stain is grainy and some cells are only slightly darker than what surrounds them. So these things differ:

1. Contrast, not grey levels. Every pixel gets a number: 0 = like the click, 1 = like the typical
   surroundings (the median of the window around the click). The tolerance is a share of that scale, so one
   setting suits a pale and a dark cell. Pixels even further from the surroundings than the click count as 0.
2. Specks and grain are removed first (median filter, then a light blur). This is only for finding the
   outline: the image itself is never changed.
3. Thin bridges are cut (morphological opening), so a cell does not run on along a fibre; and where two
   touching cells were selected together, the region is split at its narrow neck and only the cell that
   was clicked is kept.
4. If the region still grows past the largest cell size, the tolerance is lowered step by step until it
   fits, and the panel says so.

Pure image code: no Qt, no napari, so it can be tested alone.
Written by Claude (AI) for P36 at Sriram's request, 17 Dec 2026.
"""
from dataclasses import dataclass

import cv2
import numpy as np
from scipy import ndimage as ndi
from skimage.feature import peak_local_max
from skimage.segmentation import watershed

STEP = 0.05
LOWEST = 0.15
MIN_CONTRAST = 0.02      # of the image's full range: below this the click looks like its surroundings


@dataclass
class Selection:
    mask: np.ndarray = None      # bool, window-sized; None if nothing was selected
    top: int = 0                 # position of the window in the image
    left: int = 0
    tolerance: float = 0.0       # the one actually used (lower than asked if it had to be tightened)
    tightened: bool = False
    problem: str = ""


def _disk(r):
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))


def similarity(window, row, col, speck=5, blur=1.5):
    """0 at the click, 1 at the typical surroundings. window: (H, W) or (H, W, 3). None if the click
    does not differ from its surroundings."""
    w = np.asarray(window, np.float32)
    w = w if w.ndim == 3 else w[..., None]
    w = np.dstack([cv2.GaussianBlur(cv2.medianBlur(np.ascontiguousarray(w[..., c]), speck), (0, 0), blur)
                   for c in range(w.shape[2])])
    yy, xx = np.ogrid[:w.shape[0], :w.shape[1]]
    seed = np.median(w[(yy - row) ** 2 + (xx - col) ** 2 <= 9], axis=0)
    around = np.median(w.reshape(-1, w.shape[2]), axis=0)
    axis = around - seed
    length2 = float(axis @ axis)
    span = float(np.percentile(w, 99.5) - np.percentile(w, 0.5)) or 1.0
    if np.sqrt(length2) < MIN_CONTRAST * span * 2.5:
        return None
    return (w - seed) @ axis / length2


def clicked_cell(region, r, c, neck=0.72):
    """Split `region` at narrow necks and keep the part under the click. Two lobes count as two cells if
    the neck between them is narrower than `neck` x the thinner lobe (half-widths, from the distance
    to the region's edge); otherwise they are one cell of uneven shape."""
    depth = ndi.distance_transform_edt(np.pad(region, 1))[1:-1, 1:-1]
    depth = cv2.GaussianBlur(depth.astype(np.float32), (0, 0), 1.5)
    peaks = peak_local_max(depth, min_distance=6, threshold_abs=3.0, labels=region.astype(np.int32),
                           exclude_border=False)
    if len(peaks) < 2:
        return region
    marks = np.zeros(region.shape, np.int32)
    marks[tuple(peaks.T)] = np.arange(1, len(peaks) + 1)
    parts = watershed(-depth, marks, mask=region)
    top = {i + 1: float(depth[tuple(p)]) for i, p in enumerate(peaks)}
    # the widest passage between each two neighbouring parts
    passage = {}
    for dy, dx in ((0, 1), (1, 0)):
        a, b = parts[:parts.shape[0] - dy, :parts.shape[1] - dx], parts[dy:, dx:]
        at = (a != b) & (a > 0) & (b > 0)
        width = np.minimum(depth[:parts.shape[0] - dy, :parts.shape[1] - dx], depth[dy:, dx:])[at]
        for i, j, v in zip(a[at], b[at], width):
            key = (min(i, j), max(i, j))
            passage[key] = max(passage.get(key, 0.0), float(v))
    here = int(parts[r, c]) or int(parts[tuple(peaks[np.argmin(((peaks - (r, c)) ** 2).sum(1))])])
    keep, grow = {here}, True
    while grow:
        grow = False
        for (i, j), v in passage.items():
            if (i in keep) != (j in keep) and v >= neck * min(top[i], top[j]):
                keep |= {i, j}
                grow = True
    return np.isin(parts, list(keep))


def select(image, row, col, tolerance=0.6, largest=110, smooth=6, fill=True):
    """The region around pixel (row, col) of `image`.

    tolerance  0-1, how far towards the surroundings a pixel may be (0.5 = halfway);
    largest    the longest distance (px) a cell may reach from the click;
    smooth     radius (px) of the opening that cuts thin bridges and rounds the outline."""
    h, w = image.shape[:2]
    if not (0 <= row < h and 0 <= col < w):
        return Selection(problem="That is outside the image.")
    reach = int(largest * 1.5) + 8
    top, left = max(0, row - reach), max(0, col - reach)
    window = image[top:min(h, row + reach + 1), left:min(w, col + reach + 1)]
    r, c = row - top, col - left
    x = similarity(window, r, c)
    if x is None:
        return Selection(top=top, left=left, problem="Nothing stands out here: the click looks like its surroundings.")
    yy, xx = np.ogrid[:window.shape[0], :window.shape[1]]
    dist2 = (yy - r) ** 2 + (xx - c) ** 2
    beyond = dist2 > largest ** 2
    near = dist2 <= (smooth + 3) ** 2
    t = float(tolerance)
    while t >= LOWEST - 1e-9:
        m = (x <= t).astype(np.uint8)
        if smooth:
            m = cv2.morphologyEx(m, cv2.MORPH_OPEN, _disk(int(smooth)))
        _, lab = cv2.connectedComponents(m, connectivity=4)
        k = lab[r, c]
        if not k:                                    # the opening can remove the clicked pixel itself
            close = lab[near & (lab > 0)]
            k = np.bincount(close).argmax() if close.size else 0
        if not k:
            return Selection(top=top, left=left, tolerance=t, tightened=t < tolerance - 1e-9,
                             problem="Too little to select: raise the tolerance, or click the darkest part.")
        region = clicked_cell(ndi.binary_fill_holes(lab == k) if fill else lab == k, r, c)
        if not (region & beyond).any():
            if smooth:                               # close the notch a pale nucleus leaves at the edge
                pad = int(smooth) + 4
                closed = cv2.morphologyEx(np.pad(region, pad).astype(np.uint8), cv2.MORPH_CLOSE, _disk(int(smooth) + 2))
                region = ndi.binary_fill_holes(closed)[pad:-pad, pad:-pad] if fill else closed[pad:-pad, pad:-pad] > 0
            return Selection(region, top, left, t, t < tolerance - 1e-9)
        t -= STEP
    return Selection(top=top, left=left, problem="It runs into its surroundings at any tolerance. Paint this one.")

"""Finding the views on a model sheet whose animal has white markings.

render.figures() finds figures by their colour, so a white band that runs right round an animal (a clownfish's
bands, an orca's patches) splits one view into several boxes. find_views() instead fits the paper's soft lighting
gradient from the rows above and below the figures, takes anything clearly brighter than the paper (white
markings), clearly coloured or dark as figure, ignores the faint warm contact shadows, and splits the views at the
empty columns between them.
"""
import numpy as np


def _paper(lum, sat, rows_clear, step=4):
    """Smooth model of the paper's brightness (cubic in x and y), fitted on rows clear of figures."""
    H, W = lum.shape
    ys, xs = np.mgrid[0:H:step, 0:W:step]
    sel = rows_clear[ys] & (sat[::step, ::step] < 0.08)

    def basis(x, y):
        u, v = x / W, y / H
        return np.stack([np.ones_like(u), u, v, u * u, u * v, v * v, u ** 3, u * u * v, u * v * v, v ** 3], -1)

    coef, *_ = np.linalg.lstsq(basis(xs[sel].astype(float), ys[sel].astype(float)), lum[::step, ::step][sel],
                               rcond=None)
    YY, XX = np.mgrid[0:H, 0:W]
    return basis(XX.astype(float), YY.astype(float)) @ coef


def find_views(sheet, n, min_gap=3, min_width=8):
    """[(x0, y0, x1, y1)] of the n views left to right, in sheet pixels, or None if the sheet doesn't split into n."""
    rgb = sheet[..., :3]
    sat = rgb.max(2) - rgb.min(2)
    lum = rgb.mean(2)
    strong = (sat > 0.22) | (lum < 0.35)
    rows = np.nonzero(strong.sum(1) > 3)[0]
    if not len(rows):
        return None
    H = lum.shape[0]
    clear = np.ones(H, bool)
    clear[max(0, rows.min() - 20):min(H, rows.max() + 50)] = False
    paper = _paper(lum, sat, clear)
    mask = strong | (lum > paper + 0.04)
    mask[:max(0, rows.min() - 10)] = False
    mask[rows.max() + 10:] = False
    col = mask.sum(0) > 1
    runs, start = [], None
    for x, on in enumerate(np.append(col, False)):
        if on and start is None:
            start = x
        elif not on and start is not None:
            if runs and start - runs[-1][1] < min_gap:
                runs[-1][1] = x
            else:
                runs.append([start, x])
            start = None
    runs = [r for r in runs if r[1] - r[0] >= min_width]
    while len(runs) > n:                                  # stray specks: merge across the smallest gap
        i = int(np.argmin([runs[k + 1][0] - runs[k][1] for k in range(len(runs) - 1)]))
        runs[i:i + 2] = [[runs[i][0], runs[i + 1][1]]]
    if len(runs) != n:
        return None
    boxes = []
    for x0, x1 in runs:
        ys = np.nonzero(mask[:, x0:x1].sum(1) > 0)[0]
        boxes.append((int(x0), int(ys.min()), int(x1), int(ys.max()) + 1))
    return boxes

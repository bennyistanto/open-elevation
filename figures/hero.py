"""Hero image of the two home pages (en/index.qmd, id/index.qmd): the Taritatu belt pulled straight.

Reads output/taritatu_straight.tif, the river map (height above the riverbanks, from GEM-15) along the middle line of
the meander belt, written by Chapter 7: 44 km along, 7 km either side, 20 m cells. Draws it in the colours of the
chapters (figures/check_riverrem.py) with a light relief of its own. The corners of the strip lie beyond the river
map; the image is the largest window of the right shape that has none of them, so every cell shown is data.
Writes assets/hero/hero.webp, 1800 x 517 px like the hero of the other OSGeo Indonesia tutorials. Upstream (east) is on the right, as in Chapter 7.
Run after Chapter 7: python figures/hero.py
"""
from pathlib import Path

import numpy as np
import rasterio
from matplotlib.colors import LightSource, LinearSegmentedColormap
from PIL import Image
from scipy import ndimage

HERE = Path(__file__).resolve().parent.parent
W, H = 1800, 517
STOPS = [(-5, "#10344d"), (-3, "#1f6f8b"), (-1.5, "#63b3a6"), (0, "#f3ecd2"), (1.5, "#e3b778"), (3, "#b9734a"), (6, "#6e3b2e")]
river = LinearSegmentedColormap.from_list("rem", [((v + 5) / 11, c) for v, c in STOPS])

with rasterio.open(HERE / "output/taritatu_straight.tif") as f:
    rem = f.read(1, masked=True).filled(np.nan).astype(float)
    cell = f.res[0]

# Gaps that touch the top or bottom edge and are not the river itself (which runs the whole length) lie beyond the map.
gaps, count = ndimage.label(np.isnan(rem))
boxes = ndimage.find_objects(gaps)
beyond = [k for k in set(np.unique(np.r_[gaps[0], gaps[-1]])) - {0}
          if (gaps[boxes[k - 1]] == k).sum() > 1000 and boxes[k - 1][1].stop - boxes[k - 1][1].start < 0.8 * rem.shape[1]]
beyond = np.isin(gaps, beyond)
window = None
for rows in range(rem.shape[0], 300, -5):                            # tallest first, then the first fit from the top
    cols = round(rows * W / H)
    for top in range(0, rem.shape[0] - rows + 1, 5):
        hit = np.r_[0, np.cumsum(beyond[top:top + rows].any(axis=0))]
        fits = [x for x in range(rem.shape[1] - cols + 1) if hit[x + cols] == hit[x]]
        if fits:
            window = top, rows, fits[len(fits) // 2], cols
            break
    if window:
        break
top, rows, left, cols = window
rem = rem[top:top + rows, left:left + cols]

colour = river(np.clip((np.nan_to_num(rem, nan=-5) + 5) / 11, 0, 1))[..., :3]
colour[np.isnan(rem)] = (0.04, 0.10, 0.17)                           # open water, as in the chapters
shade = LightSource(azdeg=315, altdeg=45).hillshade(np.nan_to_num(np.clip(rem, -5, 6), nan=-5), vert_exag=6, dx=cell, dy=cell)
picture = colour * (0.82 + 0.18 * shade[..., None])                  # a light relief only
out = Image.fromarray((np.clip(picture, 0, 1) * 255).astype("uint8")).resize((W, H), Image.LANCZOS)
out.save(HERE / "assets/hero/hero.webp", quality=88, method=6)
print(f"{cols * cell / 1000:.1f} km along from {left * cell / 1000:.1f} km, {rows * cell / 1000:.1f} km across; "
      f"{(HERE / 'assets/hero/hero.webp').stat().st_size / 1e3:.0f} kB")

"""Follow today's rivers over the dry shelf of Chapter 12, and see which ones meet. Run after qgis/build_drowned.py <folder>:

  python figures/check_drowned.py <folder>
"""
import sys
from pathlib import Path

import numpy as np
import rasterio

# A place on each river today, not too close to the mouth
RIVERS = {"Musi (Palembang)": (104.76, -2.99), "Batang Hari (Jambi)": (103.61, -1.59), "Indragiri (Rengat)": (102.55, -0.37),
          "Kapuas (Sintang)": (111.49, 0.08), "Barito (Buntok)": (114.84, -1.72), "Bengawan Solo (Bojonegoro)": (111.88, -7.15)}
STEPS = {1: (-1, 1), 2: (-1, 0), 3: (-1, -1), 4: (0, -1), 5: (1, -1), 6: (1, 0), 7: (1, 1), 8: (0, 1)}     # GRASS: 1 is north-east, then against the clock

with rasterio.open(Path(sys.argv[1]) / "drain.tif") as src:
    drain, where, cell = src.read(1), src.transform, src.index
with rasterio.open(Path(sys.argv[1]) / "flow.tif") as src:
    flow = np.abs(src.read(1))


def follow(lon, lat):
    row, col = cell(lon, lat)
    part = flow[row - 6:row + 7, col - 6:col + 7]                 # go to the largest stream within about 11 km
    r, c = np.unravel_index(np.nanargmax(part), part.shape)
    row, col, path = row - 6 + r, col - 6 + c, []
    while 0 <= row < drain.shape[0] and 0 <= col < drain.shape[1] and (row, col) not in path[-3:]:
        path.append((row, col))
        step = STEPS.get(abs(int(drain[row, col])))
        if step is None:
            break
        row, col = row + step[0], col + step[1]
    return path


paths = {name: follow(*place) for name, place in RIVERS.items()}
for name, path in paths.items():
    lon, lat = where * (path[-1][1] + 0.5, path[-1][0] + 0.5)
    print(f"{name}: cells upstream at the start {flow[path[0]]:.0f}; ends at {lon:.2f}, {lat:.2f}")
    for other, way in paths.items():
        if other != name:
            cells = set(way)
            meet = next((p for p in path if p in cells), None)
            if meet:
                x, y = where * (meet[1] + 0.5, meet[0] + 0.5)
                print(f"    meets {other} at {x:.2f}, {y:.2f}")

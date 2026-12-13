"""Chapter 9: is the HAND tool of the chapter right, how much does HAND depend on the method, and how does it compare with
the river map?

  python figures/check_hand.py <folder>

Needs pysheds, which is not in environment.yml because readers do not need it.

<folder> holds the rasters of qgis/build_hand.py. Two checks with pysheds:

1. The code: pysheds follows the same GRASS drainage directions to the same GRASS streams. It should give the same numbers.
2. The method: pysheds finds its own flow directions and its own streams (the same 2000 cells, 0.45 km²). The difference
   shows how much HAND depends on how the water is routed.

All comparisons are made inside the box of the buildings, on cells that have a ground height of their own (not water).
"""
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from pysheds.grid import Grid
from pysheds.sview import Raster, ViewFinder

if not hasattr(np, "in1d"):      # pysheds 0.5 still calls np.in1d, which NumPy 2.4 removed
    np.in1d = np.isin

DATA = Path(__file__).resolve().parent.parent / "sample-data"
folder = Path(sys.argv[1])
GRASS_TO_PYSHEDS = {1: 128, 2: 64, 3: 32, 4: 16, 5: 8, 6: 4, 7: 2, 8: 1}    # pysheds: 64 north, 128 north-east, 1 east, ...

grid = Grid.from_raster(str(folder / "filled.tif"))
ground = grid.read_raster(str(folder / "filled.tif"))
view = ground.viewfinder


def raster(values, nodata):
    return Raster(values, viewfinder=ViewFinder(affine=view.affine, shape=view.shape, crs=view.crs, nodata=nodata))


def read(name):
    with rasterio.open(folder / f"{name}.tif") as src:
        return src.read(1, masked=True).astype(float).filled(np.nan), src.transform


streams, _ = read("streams")
drainage, _ = read("drainage")
stream_mask = raster(np.nan_to_num(streams) > 0, False)
grass_dir = np.zeros(view.shape, dtype=np.int64)
for g, p in GRASS_TO_PYSHEDS.items():
    grass_dir[drainage == g] = p
same_route = np.asarray(grid.compute_hand(raster(grass_dir, 0), ground, stream_mask), dtype=float)

own_dir = grid.flowdir(grid.resolve_flats(grid.fill_depressions(grid.fill_pits(ground))))
own_streams = raster(np.asarray(grid.accumulation(own_dir)) >= 2000, False)
own_route = np.asarray(grid.compute_hand(own_dir, ground, own_streams), dtype=float)

tool, transform = read("hand")
rem, _ = read("rem")
houses = gpd.read_file(DATA / "solo_buildings.fgb")
west, south, east, north = houses.total_bounds
col0, row0 = ~transform * (west, north)
col1, row1 = ~transform * (east, south)
box = np.s_[int(row0):int(row1) + 1, int(col0):int(col1) + 1]
with rasterio.open(DATA / "solo_dtm.tif") as src:
    land = ~src.read(1, masked=True).mask
t, a, b, r = tool[box], same_route[box], own_route[box], rem[box]
ok = land[box] & np.isfinite(t) & np.isfinite(a) & np.isfinite(b) & np.isfinite(r)
t, a, b, r = t[ok], a[ok], b[ok], r[ok]
print(f"cells compared: {ok.sum()} ({ok.mean():.0%} of the box)")
print(f"1. tool minus pysheds on the same route: largest difference {np.max(abs(t - a)):.4f} m")
d = t - b
print(f"2. tool minus pysheds on its own route: middle {np.median(d):+.2f} m, within 1 m at {np.mean(abs(d) <= 1):.0%}, "
      f"one in ten off by more than {np.percentile(abs(d), 90):.1f} m")
print(f"HAND below zero: {np.mean(t < 0):.1%} of the cells (lowest {t.min():.1f} m)")
print(f"correlation with the river map: {np.corrcoef(t, r)[0, 1]:.2f}")
print(f"land: HAND below 1 m {np.mean(t < 1):.0%}, river map below 0 m {np.mean(r < 0):.0%}, river map below -1 m {np.mean(r < -1):.0%}")
print(f"river map more than 1 m below the banks but HAND 2 m or more: {np.mean((r < -1) & (t >= 2)):.0%} of the land; "
      f"river map more than 1 m above the banks but HAND below 1 m: {np.mean((r > 1) & (t < 1)):.0%}")
rows, cols = rasterio.transform.rowcol(transform, houses.geometry.x, houses.geometry.y)
rows, cols = np.array(rows), np.array(cols)
EDGES = [-np.inf, 1, 2, 3, 5, np.inf]
for name, values in (("tool", tool), ("pysheds, own route", own_route)):
    v = values[rows, cols]
    v = v[np.isfinite(v)]
    share = np.histogram(v, EDGES)[0] / len(v)
    print(f"buildings by HAND of the {name} (below 1, 1-2, 2-3, 3-5, above 5 m): " + ", ".join(f"{x:.0%}" for x in share) + f" of {len(v)}")

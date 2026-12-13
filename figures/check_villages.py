"""Chapter 9: do the villages along the Bengawan Solo really stand on higher ground? Ask the laser points of Chapter 8.

  python figures/check_villages.py

Compares laser points in a village (3 or more buildings within 50 m) with the open land around them (no building within
150 m, at most 500 m away), once with the laser height and once with GEM-15.
"""
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from scipy.spatial import cKDTree

DATA = Path(__file__).resolve().parent.parent / "sample-data"
laser = gpd.read_file(DATA / "solo_laser.fgb")
houses = gpd.read_file(DATA / "solo_buildings.fgb")
west, south, east, north = houses.total_bounds
laser = laser.cx[west:east, south:north]
place = np.c_[laser.geometry.x, laser.geometry.y]
for name in ("dtm", "landcover"):
    with rasterio.open(DATA / f"solo_{name}.tif") as src:
        laser[name] = [v[0] for v in src.sample(place)]
keep = ((laser.dtm > 0) & (laser.dtm < 25) & (laser.landcover != 80)).to_numpy()          # dry land on the plain
laser, place = laser[keep], place[keep]

tree = cKDTree(np.c_[houses.geometry.x, houses.geometry.y])
village = np.array([len(i) for i in tree.query_ball_point(place, 50)]) >= 3
open_land = tree.query(place)[0] > 150
around = cKDTree(place[open_land]).query_ball_point(place[village], 500)
for name, words in (("ground_m", "laser"), ("dtm", "GEM-15")):
    inside, outside = laser[name].to_numpy()[village], laser[name].to_numpy()[open_land]
    step = [h - np.median(outside[i]) for h, i in zip(inside, around) if len(i) >= 3]
    print(f"{words}: {len(step)} village points, middle difference {np.median(step):+.2f} m, higher at {np.mean(np.array(step) > 0):.0%}")

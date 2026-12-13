"""Make the tile map of Chapter 3: one square per degree of Indonesia, with the addresses of the height data.

  python sample-data/make_tiles.py

Writes indonesia_tiles.fgb, next to this script. Columns:

  tile          the south-west corner, as Google names it: w112s0 is 112 to 113 E, 0 to 1 N; w111sm8 is 8 to 7 S
  gem15_dtm     address of the GEM-15 v1.1 ground height
  gem15_dsm     address of the GEM-15 v1.1 surface height
  copernicus    address of the Copernicus DEM GLO-30 surface height
  gem15_land    percentage of the land in the square that has a GEM-15 ground height, from a coarse look (about 1 km).
                Land: Copernicus height above 0.5 m. Lakes and wide rivers are empty in GEM-15, so 100 is rare.

Only squares with both datasets, over or near Indonesia. Needs: numpy, rasterio, geopandas, scipy.
"""
import json
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", AWS_NO_SIGN_REQUEST="YES")
import geopandas as gpd  # noqa: E402
import numpy as np  # noqa: E402
import rasterio  # noqa: E402
from rasterio.transform import from_origin  # noqa: E402
from rasterio.warp import Resampling, reproject  # noqa: E402
from shapely.geometry import box  # noqa: E402

HERE = Path(__file__).resolve().parent
GEM15 = "https://storage.googleapis.com/climate-and-sustainability/"
COPERNICUS = "https://copernicus-dem-30m.s3.amazonaws.com/"
WEST, SOUTH, EAST, NORTH = 95, -11, 141, 6


def names(folder):
    """Names of all files in one folder of Google's bucket."""
    url = ("https://storage.googleapis.com/storage/v1/b/climate-and-sustainability/o?fields=items(name),nextPageToken"
           f"&maxResults=1000&prefix={folder}")
    out, page = [], ""
    while page is not None:
        reply = json.load(urllib.request.urlopen(url + (f"&pageToken={page}" if page else "")))
        out += [i["name"] for i in reply.get("items", [])]
        page = reply.get("nextPageToken")
    return out


def coarse(address, lon, lat):
    """The square on a 120 by 120 grid, read from the small overviews in the file."""
    out = np.full((120, 120), np.nan, "f4")
    with rasterio.open(address) as src:
        level = max(0, min(len(src.overviews(1)) - 1, 4))
    with rasterio.open(address, overview_level=level) as src:
        reproject(rasterio.band(src, 1), out, dst_transform=from_origin(lon, lat + 1, 1 / 120, 1 / 120),
                  dst_crs="EPSG:4326", dst_nodata=np.nan, resampling=Resampling.nearest)
    return out


def square(job):
    lon, lat, dtm, dsm = job
    name = f"Copernicus_DSM_COG_10_{'N' if lat >= 0 else 'S'}{abs(lat):02d}_00_E{lon:03d}_00_DEM"
    cop = f"{COPERNICUS}{name}/{name}.tif"
    try:
        surface = coarse(cop, lon, lat)
    except rasterio.errors.RasterioIOError:
        return None
    land = np.nan_to_num(surface) > 0.5
    if not land.any():
        return None
    share = int(round(100 * np.isfinite(coarse(dtm, lon, lat)[land]).mean()))
    return {"tile": dtm.split("/")[-4], "gem15_dtm": dtm, "gem15_dsm": dsm, "copernicus": cop, "gem15_land": share,
            "geometry": box(lon, lat, lon + 1, lat + 1)}


jobs = []
for south in range(-20, 10, 10):
    for west in range(90, 150, 10):
        for n in names(f"gem-15_v1.1.0/{'m' if south < 0 else 'p'}{abs(south)}_p{west}/"):
            if n.endswith("dtm/zall/mosaic.tif"):
                lon, lat = n.split("/")[-4][1:].split("s")
                lon, lat = int(lon), int(lat.replace("m", "-"))
                if WEST <= lon < EAST and SOUTH <= lat < NORTH:
                    jobs.append((lon, lat, GEM15 + n, GEM15 + n.replace("/dtm/", "/dsm/")))
print(len(jobs), "GEM-15 squares in the box")

indonesia = None
if len(sys.argv) > 1:                        # optional: a country map, to leave out squares far from Indonesia
    world = gpd.read_file(sys.argv[1], layer="countries")
    column = next(c for c in world.columns if (world[c] == "Indonesia").any())
    indonesia = world[world[column] == "Indonesia"].union_all().buffer(0.2)
    jobs = [j for j in jobs if box(j[0], j[1], j[0] + 1, j[1] + 1).intersects(indonesia)]
    print(len(jobs), "over or near Indonesia")

with ThreadPoolExecutor(16) as pool:
    rows = [r for r in pool.map(square, jobs) if r]
tiles = gpd.GeoDataFrame(rows, crs="EPSG:4326").sort_values("tile", ignore_index=True)
tiles.to_file(HERE / "indonesia_tiles.fgb", driver="FlatGeobuf")
print(len(tiles), "squares saved; land with GEM-15 height:")
print(tiles.gem15_land.describe().round(0).to_string())
print("squares below 80%:", (tiles.gem15_land < 80).sum())

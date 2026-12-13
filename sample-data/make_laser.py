"""Make the laser heights of Chapter 8: ground heights measured from space by NASA's ICESat-2 (product ATL08).

  python sample-data/make_laser.py                 ask the OpenAltimetry service; slow, about half an hour
  python sample-data/make_laser.py answers.json    use answers saved earlier

Writes <area>_laser.fgb for the Taritatu and the Bengawan Solo, one point per 100 m along the track:

  date         day of the pass
  ground_m     ground height above EGM2008. ICESat-2 gives heights above the WGS84 ellipsoid; the EGM2008 geoid height
               (the file us_nga_egm08_25.tif of the PROJ project) is subtracted here
  canopy_m     height of the trees above the ground, as ICESat-2 saw it (empty: no trees found)

Only the three strong beams are kept, for 2019 to 2023. Needs: numpy, pandas, rasterio, geopandas.
"""
import datetime as dt
import json
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

os.environ["GDAL_DISABLE_READDIR_ON_OPEN"] = "EMPTY_DIR"
import geopandas as gpd  # noqa: E402
import pandas as pd  # noqa: E402
import rasterio  # noqa: E402
from make_sample import AREAS, HERE  # noqa: E402

SERVICE = "https://openaltimetry.earthdatacloud.nasa.gov/data/api/icesat2/"
GEOID = "https://cdn.proj.org/us_nga_egm08_25.tif"


def ask(what, area, day, more=""):
    west, south, east, north = AREAS[area][0]
    url = f"{SERVICE}{what}?date={day}&minx={west}&miny={south}&maxx={east}&maxy={north}&outputFormat=json{more}"
    for _ in range(3):
        try:
            return json.load(urllib.request.urlopen(url, timeout=400))
        except OSError as problem:
            print("  again:", day, problem)
    return {}


def collect():
    """ICESat-2 repeats its tracks every 91 days: find them in one cycle, then ask for the same days in every cycle."""
    start, days = dt.date(2021, 1, 1), []
    with ThreadPoolExecutor(5) as pool:
        for area in ("taritatu", "solo"):
            cycle = [start + dt.timedelta(i) for i in range(91)]
            for day, found in zip(cycle, pool.map(lambda d: ask("getTracks", area, d), cycle)):
                for track in found.get("output", {}).get("track", []):
                    days += [(area, str(day + dt.timedelta(91 * k)), track) for k in range(-9, 12)]
        return [[list(j), r] for j, r in zip(days, pool.map(lambda j: ask("atl08", j[0], j[1], f"&trackId={j[2]}"), days))]


answers = json.load(open(sys.argv[1])) if len(sys.argv) > 1 else collect()
rows = [(area, day, *point[:4]) for (area, day, _), answer in answers for beam in answer.get("series") or []
        if beam["isStrongBeam"] for point in beam["lat_lon_elev_canopy"]]
table = pd.DataFrame(rows, columns=["area", "date", "lat", "lon", "ellipsoid", "canopy_m"])
table = table[table.date.between("2019-01-01", "2023-12-31")].sort_values("date")
table = table.drop_duplicates(["lat", "lon", "ellipsoid"])     # a pass around midnight is returned for two days
with rasterio.open(GEOID) as src:
    table["ground_m"] = (table.ellipsoid - [v[0] for v in src.sample(zip(table.lon, table.lat))]).round(2)
table["canopy_m"] = table.canopy_m.where(table.canopy_m < 100).round(1)     # very large numbers mean: no trees found
for area, part in table.groupby("area"):
    points = gpd.GeoDataFrame(part[["date", "ground_m", "canopy_m"]], geometry=gpd.points_from_xy(part.lon, part.lat), crs=4326)
    points.to_crs(AREAS[area][1]).to_file(HERE / f"{area}_laser.fgb", driver="FlatGeobuf")
    print(f"{area}: {len(points)} points from {points.date.nunique()} passes, {points.date.min()} to {points.date.max()}")

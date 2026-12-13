"""Chapter 2, section 4: one village on the Bengawan Solo, three heights. Run from the repository:

  python figures/three_heights.py

Finds the 300 m square with the most buildings in solo_buildings.fgb, and gives the middle height of the buildings there in
three ways: the ground (GEM-15), the surface (Copernicus DEM), and the ground above the ellipsoid, which is what a satellite
or a GPS receiver measures. The geoid height comes from the PROJ project's copy of EGM2008. Prints the numbers of ledger L47.
"""
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio

DATA = Path(__file__).resolve().parent.parent / "sample-data"
houses = gpd.read_file(DATA / "solo_buildings.fgb")
with rasterio.open(DATA / "solo_dtm.tif") as src:
    houses = houses.to_crs(src.crs)
centres = houses.geometry.centroid
cells = (centres.x // 300).astype(int).astype(str) + "_" + (centres.y // 300).astype(int).astype(str)
busiest = cells.value_counts().index[0]
village = centres[cells == busiest]
print(f"{len(village)} buildings in the busiest 300 m square of {len(houses)}")
places = [(p.x, p.y) for p in village]


def sample(name, places, crs=None):
    with rasterio.open(name) as src:
        if crs:
            places = list(zip(*rasterio.warp.transform(crs, src.crs, *zip(*places))))
        v = np.array([x[0] for x in src.sample(places)], dtype="float64")
        return np.where(v == src.nodata, np.nan, v) if src.nodata is not None else v


import rasterio.warp  # noqa: E402

with rasterio.open(DATA / "solo_dtm.tif") as src:
    crs = src.crs
ground = sample(DATA / "solo_dtm.tif", places)
surface = sample(DATA / "solo_copdem.tif", places)
geoid = sample("https://cdn.proj.org/us_nga_egm08_25.tif", places, crs)
lon, lat = rasterio.warp.transform(crs, "EPSG:4326", [village.x.mean()], [village.y.mean()])
print(f"centre: {lon[0]:.4f} E, {-lat[0]:.4f} S")
print(f"ground (GEM-15, above EGM2008):           middle {np.nanmedian(ground):5.1f} m")
print(f"surface (Copernicus, above EGM2008):       middle {np.nanmedian(surface):5.1f} m  "
      f"({np.nanmedian(surface - ground):+.1f} m, roofs and trees)")
print(f"geoid height of EGM2008 there:             middle {np.nanmedian(geoid):5.1f} m")
print(f"ground above the ellipsoid (WGS84):        middle {np.nanmedian(ground + geoid):5.1f} m")

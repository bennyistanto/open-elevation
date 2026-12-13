"""Make the extra files for Chapters 2, 4, 6, 8, 9, 10 and 11. Run make_sample.py first.

  python sample-data/make_more.py                        everything
  python sample-data/make_more.py heights                one part: heights, change, buildings, sadeng or merapi

Writes, next to this script:

  heights    taritatu_dsm.tif           GEM-15 v1.1 surface height (band dsm), on the grid of taritatu_dtm.tif
             <area>_gedtm.tif         GEDTM30 v1.2 ground height, on the 30 m grid of <area>_copdem.tif
             <area>_landcover.tif     ESA WorldCover 2021 classes, on the grid of <area>_dtm.tif
  change     taritatu_change.tif      JRC Global Surface Water v1.4, 1984 to 2021: 1 water at the start and the end,
                                      2 land that became water, 3 water that became land
  buildings  solo_buildings.fgb       one point per building outline in Overture Maps, around Bojonegoro
  sadeng     sadeng_dtm.tif           GEM-15 v1.1 ground height, 30 m, from Giritontro to the beach at Sadeng, UTM zone 49S
             sadeng_valley.fgb        a line along the floor of the dry valley between them
  merapi     merapi_surface.tif       Copernicus DEM GLO-30, 30 m, from Borobudur to Merapi and Merbabu, UTM zone 49S

Each part reads only the window it needs and needs no account. Needs: numpy, rasterio, geopandas, pyarrow for the
buildings, and scipy and scikit-image for the valley line.
"""
import sys

import geopandas as gpd
import numpy as np
import rasterio
import shapely
from make_sample import AREAS, HERE, copernicus_tiles, from_origin, gem15_tiles, read, worldcover_tiles, write
from rasterio.warp import Resampling, transform_bounds

GEDTM = "https://s3.opengeohub.org/global/dtm/v1.2/gedtm_rf_m_30m_s_20060101_20151231_go_epsg.4326.3855_v1.2.tif"
OVERTURE = "2026-11-18.0"                                      # the bucket keeps only the last releases
COPERNICUS = ("Produced using Copernicus WorldDEM-30 (c) DLR e.V. 2010-2014 and (c) Airbus Defence and Space GmbH 2014-2018 "
              "provided under COPERNICUS by the European Union and ESA; all rights reserved. The organisations in charge of the "
              "Copernicus programme by law or by delegation do not incur any liability for any use of the Copernicus WorldDEM-30.")


STUDY = {a: AREAS[a] for a in ("taritatu", "solo")}


def like(name):
    with rasterio.open(HERE / name) as src:
        return src.shape, src.transform, src.crs.to_epsg()


def heights():
    box, epsg, _ = AREAS["taritatu"]
    shape, tr, _ = like("taritatu_dtm.tif")
    dsm = read([u.replace("/dtm/", "/dsm/") for u in gem15_tiles(box)], shape, tr, epsg, Resampling.bilinear, np.nan, "f4")
    write(HERE / "taritatu_dsm.tif", np.round(dsm * 4) / 4, tr, epsg, "GEM-15 v1.1 dsm, metres above EGM2008",
          "This dataset is produced by Google. GEM-15 v1.1, CC BY 4.0. Rounded to 1/4 m.")
    for area, (box, epsg, _) in STUDY.items():
        shape, tr, _ = like(f"{area}_copdem.tif")
        ground = read([GEDTM], shape, tr, epsg, Resampling.bilinear, np.nan, "f4")
        write(HERE / f"{area}_gedtm.tif", ground, tr, epsg, "GEDTM30 v1.2, metres above EGM2008",
              "GEDTM30 v1.2, OpenGeoHub, CC BY 4.0.")
        shape, tr, _ = like(f"{area}_dtm.tif")
        cover = read(worldcover_tiles(box), shape, tr, epsg, Resampling.nearest, 0, "u1")
        with rasterio.open(HERE / f"{area}_landcover.tif", "w", driver="GTiff", width=shape[1], height=shape[0], count=1,
                           dtype="uint8", crs=f"EPSG:{epsg}", transform=tr, nodata=0, tiled=True, compress="deflate",
                           zlevel=9) as dst:
            dst.write(cover, 1)
            dst.set_band_description(1, "ESA WorldCover 2021 class")
            dst.update_tags(CREDIT="(c) ESA WorldCover project 2021. Contains modified Copernicus Sentinel data (2021) processed "
                                   "by ESA WorldCover consortium. CC BY 4.0.")


def change():
    shape, tr, epsg = like("taritatu_dtm.tif")
    raw = read(["https://storage.googleapis.com/global-surface-water/downloads2021/transitions/transitions_130E_0Nv1_4_2021.tif"],
               shape, tr, epsg, Resampling.nearest, 0, "u1")
    out = np.select([raw == 1, np.isin(raw, [2, 7]), np.isin(raw, [3, 8])], [1, 2, 3], 0).astype("u1")      # permanent water
    with rasterio.open(HERE / "taritatu_change.tif", "w", driver="GTiff", width=shape[1], height=shape[0], count=1, dtype="uint8",
                       crs=f"EPSG:{epsg}", transform=tr, nodata=0, tiled=True, compress="deflate", zlevel=9) as dst:
        dst.write(out, 1)
        dst.update_tags(CREDIT="Source: EC JRC/Google. Global Surface Water v1.4, transitions 1984-2021, simplified.")
    for k, words in enumerate(("water at the start and the end", "land that became water", "water that became land"), start=1):
        print(f"  {words}: {(out == k).sum() * 225 / 1e6:.1f} km2")


def buildings():
    import pyarrow.compute as pc
    import pyarrow.dataset as ds
    import pyarrow.fs as fs
    data = ds.dataset(f"overturemaps-us-west-2/release/{OVERTURE}/theme=buildings/type=building/",
                      filesystem=fs.S3FileSystem(anonymous=True, region="us-west-2"))
    _, tr, epsg = like("solo_dtm.tif")
    with rasterio.open(HERE / "solo_dtm.tif") as src:
        west, south = src.bounds.left, src.bounds.bottom
    part = west + 3000, south + 3300, west + 22000, south + 10000                # Bojonegoro and the villages east of it
    lon = transform_bounds(f"EPSG:{epsg}", "EPSG:4326", *part)
    side = ("xmin", "ymin", "xmax", "ymax")
    rule = [(pc.field("bbox", s) > v) if i < 2 else (pc.field("bbox", s) < v) for i, (s, v) in enumerate(zip(side, lon))]
    table = data.to_table(filter=rule[0] & rule[1] & rule[2] & rule[3], columns=["sources", "geometry"])
    source = [s[0]["dataset"] for s in table["sources"].to_pylist()]
    shapes = gpd.GeoSeries(shapely.from_wkb(table["geometry"].to_numpy(zero_copy_only=False)), crs=4326).to_crs(epsg)
    points = gpd.GeoDataFrame({"source": source, "area_m2": shapes.area.round(0).astype("int32")}, geometry=shapes.centroid)
    points = points.cx[part[0]:part[2], part[1]:part[3]]
    print(f"  {len(points)} buildings;", points.source.value_counts().to_dict())
    points[["area_m2", "geometry"]].to_file(HERE / "solo_buildings.fgb", driver="FlatGeobuf", SPATIAL_INDEX="NO")


def sadeng():
    box, epsg = (110.74, -8.24, 110.97, -8.00), 32749
    b = transform_bounds("EPSG:4326", f"EPSG:{epsg}", *box)
    x0, y1 = np.floor(b[0] / 30) * 30, np.ceil(b[3] / 30) * 30
    tr, shape = from_origin(x0, y1, 30, 30), (int((y1 - b[1]) / 30), int((b[2] - x0) / 30))
    ground = read(gem15_tiles(box), shape, tr, epsg, Resampling.average, np.nan, "f4")
    write(HERE / "sadeng_dtm.tif", np.round(ground * 16) / 16, tr, epsg, "GEM-15 v1.1 dtm, metres above EGM2008",
          "This dataset is produced by Google. GEM-15 v1.1, CC BY 4.0. Averaged to 30 m.")

    # A line along the floor of the dry valley: the cheapest way between a few points when low ground costs little
    from scipy.ndimage import percentile_filter
    from skimage.graph import route_through_array
    low = np.nan_to_num(ground, nan=999) - percentile_filter(np.nan_to_num(ground, nan=200), 50, size=61)
    cost = np.exp(np.clip(low + 100, 0, 160) / 18) + 0.2
    stops = [(3, 545), (130, 470), (270, 455), (340, 462), (500, 250), (708, 212)]
    cells = np.array([c for a, b in zip(stops, stops[1:]) for c in route_through_array(cost, a, b, geometric=True)[0]])
    line = shapely.LineString(np.c_[x0 + (cells[:, 1] + 0.5) * 30, y1 - (cells[:, 0] + 0.5) * 30]).simplify(20)
    gpd.GeoDataFrame({"name": ["old valley"]}, geometry=[line], crs=epsg).to_file(HERE / "sadeng_valley.fgb", driver="FlatGeobuf")
    print(f"  valley line: {line.length / 1000:.1f} km")


def merapi():
    box, epsg = (110.17, -7.80, 110.62, -7.38), 32749
    b = transform_bounds("EPSG:4326", f"EPSG:{epsg}", *box)
    x0, y1 = np.floor(b[0] / 30) * 30, np.ceil(b[3] / 30) * 30
    tr, shape = from_origin(x0, y1, 30, 30), (int((y1 - b[1]) / 30), int((b[2] - x0) / 30))
    dem = read(copernicus_tiles(box), shape, tr, epsg, Resampling.bilinear, np.nan, "f4")
    write(HERE / "merapi_surface.tif", np.round(dem), tr, epsg, "Copernicus DEM GLO-30, metres above EGM2008", COPERNICUS)


if __name__ == "__main__":
    for part in sys.argv[1:] or ("heights", "change", "buildings", "sadeng", "merapi"):
        print(part)
        globals()[part]()

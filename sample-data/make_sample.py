"""Make the small files the chapters read: a ground model and a river line for each study area.

  python sample-data/make_sample.py             the Taritatu and the Bengawan Solo
  python sample-data/make_sample.py kapuas      a third area, not used in the chapters: forest like the Taritatu

Writes, next to this script:

  <area>_dtm.tif         GEM-15 v1.1 ground height (band dtm), 15 m, metres above EGM2008, UTM.
                         Rounded to 1/64 m (about 1.6 cm) so the file compresses well.
                         NoData where GEM-15 has none: over water, and in a few gaps on land.
  <area>_copdem.tif      Copernicus DEM GLO-30 surface height (tops of trees and roofs), 30 m, metres above
                         EGM2008, same UTM zone and area. No gaps: rivers and lakes are flat surfaces.
  <area>_satellite.tif   Sentinel-2 true colour, 10 m, one nearly cloud-free day (see SCENES), brightened by half.
  <area>_river.fgb       line down the middle of today's river, drawn from west to east, same UTM zone. The Kapuas
                         has a second, short line where the river leaves the box and comes back.

It reads only the window it needs from five public datasets, so it takes a minute or two and needs no
account: GEM-15 v1.1 (Google, CC BY 4.0), Copernicus DEM GLO-30, Sentinel-2, ESA WorldCover 2021 (CC BY 4.0) and JRC Global Surface Water
v1.4 (EC JRC/Google). Needs: numpy, scipy, rasterio,
geopandas.
"""
import json
import os
import sys
import urllib.request
from pathlib import Path

os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", AWS_NO_SIGN_REQUEST="YES")
import geopandas as gpd  # noqa: E402
import numpy as np  # noqa: E402
import rasterio  # noqa: E402
from rasterio.transform import from_origin  # noqa: E402
from rasterio.warp import Resampling, reproject, transform_bounds  # noqa: E402
from scipy import ndimage as nd  # noqa: E402
from scipy.sparse import coo_matrix  # noqa: E402
from scipy.sparse.csgraph import dijkstra  # noqa: E402
from shapely.geometry import LineString  # noqa: E402

HERE = Path(__file__).resolve().parent
CELL = 15.0
BUCKET = "climate-and-sustainability"
AREAS = {  # west, south, east, north; UTM zone; name of the JRC water tile
    "taritatu": ((139.00, -3.50, 139.34, -3.24), 32754, "130E_0N"),
    "solo": ((111.82, -7.20, 112.08, -7.06), 32749, "110E_0N"),
    "kapuas": ((112.05, 0.60, 112.32, 0.78), 32649, "110E_10N"),
}

# Where the river leaves the box at the east edge and comes back: both places, in km from the bottom of the map
RETURNS = {"kapuas": [(9.75, 7.65)]}
NAMES = {"taritatu": "Taritatu", "solo": "Bengawan Solo", "kapuas": "Kapuas"}
SCENES = {  # Sentinel-2 tiles of one day that together cover the area, picked as the clearest
    "taritatu": ("54/M/TB/2020/9/S2A_54MTB_20200907_0_L2A", "54/M/UB/2020/9/S2A_54MUB_20200907_0_L2A"),
    "kapuas": ("49/N/FA/2023/7/S2A_49NFA_20230717_0_L2A",),
    "solo": ("49/M/EN/2023/7/S2A_49MEN_20230727_0_L2A", "49/M/FN/2023/7/S2A_49MFN_20230727_0_L2A"),
}


def gem15_tiles(box):
    """Addresses of the GEM-15 dtm mosaics that touch the box."""
    def s(v):
        return ("p" if v >= 0 else "m") + str(abs(int(v)))
    folder = f"gem-15_v1.1.0/{s(np.floor(box[1] / 10) * 10)}_{s(np.floor(box[0] / 10) * 10)}/"
    url = f"https://storage.googleapis.com/storage/v1/b/{BUCKET}/o?prefix={folder}&fields=items(name)&maxResults=1000"
    names = [i["name"] for i in json.load(urllib.request.urlopen(url)).get("items", [])]
    strips = {f"w{int(np.floor(x))}s" for x in (box[0] - 1, box[0], box[2])}
    return [f"https://storage.googleapis.com/{BUCKET}/{n}" for n in names
            if n.endswith("dtm/zall/mosaic.tif") and any(t in n for t in strips)]


def worldcover_tiles(box):
    out = set()
    for lat in (box[1], box[3]):
        for lon in (box[0], box[2]):
            la, lo = int(np.floor(lat / 3) * 3), int(np.floor(lon / 3) * 3)
            out.add("https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_"
                    f"{'N' if la >= 0 else 'S'}{abs(la):02d}E{lo:03d}_Map.tif")
    return sorted(out)


def read(urls, shape, tr, epsg, how, fill, dtype):
    """Read every source onto the area's 15 m grid; the first source with data in a cell wins."""
    out = np.full(shape, fill, dtype)
    for u in urls:
        with rasterio.open(u) as src:
            part = np.full(shape, fill, dtype)
            reproject(rasterio.band(src, 1), part, dst_transform=tr, dst_crs=f"EPSG:{epsg}",
                      src_nodata=src.nodata, dst_nodata=fill, resampling=how)
        empty = np.isnan(out) if np.isnan(fill) else out == fill
        out = np.where(empty, part, out)
    return out


def copernicus_tiles(box):
    out = set()
    for lat in (box[1], box[3]):
        for lon in (box[0], box[2]):
            la, lo = int(np.floor(lat)), int(np.floor(lon))
            n = f"Copernicus_DSM_COG_10_{'N' if la >= 0 else 'S'}{abs(la):02d}_00_E{lo:03d}_00_DEM"
            out.add(f"https://copernicus-dem-30m.s3.amazonaws.com/{n}/{n}.tif")
    return sorted(out)


def write(path, values, tr, epsg, name, credit):
    with rasterio.open(path, "w", driver="GTiff", width=values.shape[1], height=values.shape[0], count=1,
                       dtype="float32", crs=f"EPSG:{epsg}", transform=tr, nodata=-9999, tiled=True,
                       compress="deflate", predictor=2, zlevel=9) as dst:
        dst.write(np.where(np.isnan(values), -9999, np.round(values * 64) / 64).astype("f4"), 1)
        dst.set_band_description(1, name)
        dst.update_tags(CREDIT=credit + " Clipped, reprojected to UTM and rounded for this tutorial.")
    print(f"  wrote {path.name}, {path.stat().st_size / 1e6:.1f} MB")


def trace(water, ends=None):
    """Cheapest path through the water, keeping to mid-channel: from the west edge to the east edge, or between
    two given cells (row, column)."""
    h, w = water.shape
    half = nd.distance_transform_edt(water)
    cost = np.full(water.shape, 8.0)
    cost[water] = 1 / half[water] ** 2 + 0.02
    idx = np.arange(h * w).reshape(h, w)
    i, j, c = [], [], []
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        a = (slice(0, h - dy), slice(max(0, -dx), w - max(0, dx)))
        b = (slice(dy, h), slice(max(0, dx), w + min(0, dx)))
        i.append(idx[a].ravel())
        j.append(idx[b].ravel())
        c.append((0.5 * (cost[a] + cost[b]) * np.hypot(dy, dx)).ravel())
    graph = coo_matrix((np.concatenate(c), (np.concatenate(i), np.concatenate(j))), shape=(h * w, h * w)).tocsr()
    if ends:
        start, end = (idx[r, c] for r, c in ends)
    else:
        start, end = idx[half[:, 3].argmax(), 3], idx[half[:, w - 4].argmax(), w - 4]
    _, before = dijkstra(graph, directed=False, indices=start, return_predecessors=True)
    path = [end]
    while path[-1] != start:
        path.append(before[path[-1]])
    path = np.array(path[::-1])
    print(f"  river line outside water: {(~water.ravel()[path]).mean():.1%} of its cells")
    return path // w, path % w


def make(area):
    box, epsg, gsw = AREAS[area]
    print(area)
    b = transform_bounds("EPSG:4326", f"EPSG:{epsg}", *box)
    x0, y1 = np.floor(b[0] / CELL) * CELL, np.ceil(b[3] / CELL) * CELL
    shape = (int((y1 - b[1]) / CELL), int((b[2] - x0) / CELL))
    tr = from_origin(x0, y1, CELL, CELL)

    dtm = read(gem15_tiles(box), shape, tr, epsg, Resampling.bilinear, np.nan, "f4")
    cover = read(worldcover_tiles(box), shape, tr, epsg, Resampling.nearest, 0, "u1")
    change = read([f"https://storage.googleapis.com/global-surface-water/downloads2021/transitions/"
                   f"transitions_{gsw}v1_4_2021.tif"], shape, tr, epsg, Resampling.nearest, 0, "u1")
    # Water: WorldCover class 80, or JRC permanent, new permanent or seasonal-to-permanent water
    wet = (cover == 80) | np.isin(change, [1, 2, 7])
    water = nd.binary_closing(wet, iterations=2) | (cover == 80)

    def smooth(cells):
        row, col = cells
        return (nd.gaussian_filter1d(x0 + (col + 0.5) * CELL, 12, mode="nearest")[::6],
                nd.gaussian_filter1d(y1 - (row + 0.5) * CELL, 12, mode="nearest")[::6])

    x, y = smooth(trace(water))
    lines = [LineString(np.round(np.c_[x, y], 1))]
    for ends in RETURNS.get(area, []):
        bx, by = smooth(trace(water, [(int(shape[0] - km * 1000 / CELL), shape[1] - 4) for km in ends]))
        lines.append(LineString(np.round(np.c_[bx, by], 1)))
        print(f"  the river comes back into the box for {lines[-1].length / 1000:.1f} km")
    length, straight = np.hypot(np.diff(x), np.diff(y)).sum(), np.hypot(x[-1] - x[0], y[-1] - y[0])
    print(f"  river {length / 1000:.1f} km, straight line {straight / 1000:.1f} km, ratio {length / straight:.2f}")
    land = ~nd.binary_dilation(water, iterations=2)
    print(f"  grid {shape[1]} x {shape[0]}; trees {(cover == 10).mean():.1%}; "
          f"GEM-15 gaps away from water {np.isnan(dtm[land]).mean():.1%}")

    river = gpd.GeoDataFrame({"river": [NAMES[area]] * len(lines)},
                             geometry=lines, crs=f"EPSG:{epsg}")
    # FlatGeobuf rather than GeoPackage: it has no fid column, which QGIS would copy to every point made
    # from the line and then refuse as duplicate ids when it saves them.
    river.to_file(HERE / f"{area}_river.fgb", driver="FlatGeobuf")

    write(HERE / f"{area}_dtm.tif", dtm, tr, epsg, "GEM-15 v1.1 dtm, metres above EGM2008",
          "This dataset is produced by Google. GEM-15 v1.1, CC BY 4.0.")
    tr30 = from_origin(x0, y1, 2 * CELL, 2 * CELL)
    cop = read(copernicus_tiles(box), (shape[0] // 2, shape[1] // 2), tr30, epsg, Resampling.bilinear, np.nan, "f4")
    write(HERE / f"{area}_copdem.tif", cop, tr30, epsg, "Copernicus DEM GLO-30, metres above EGM2008",
          "Produced using Copernicus WorldDEM-30 (c) DLR e.V. 2010-2014 and (c) Airbus Defence and Space GmbH "
          "2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved. The "
          "organisations in charge of the Copernicus programme by law or by delegation do not incur any "
          "liability for any use of the Copernicus WorldDEM-30.")
    satellite(area, epsg, x0, y1, shape[1] * CELL, shape[0] * CELL)


def satellite(area, epsg, x0, y1, width, height):
    shape, tr = (int(height // 10), int(width // 10)), from_origin(x0, y1, 10, 10)
    urls = [f"https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/{s}/TCI.tif" for s in SCENES[area]]
    rgb = np.zeros((3, *shape), "u1")
    for url in urls:
        with rasterio.open(url) as src:
            part = np.zeros_like(rgb)
            reproject(rasterio.band(src, [1, 2, 3]), part, dst_transform=tr, dst_crs=f"EPSG:{epsg}",
                      resampling=Resampling.bilinear)
        rgb = np.where(rgb.sum(0) == 0, part, rgb)
    rgb = np.clip(rgb * 1.5, 0, 255).astype("u1")
    path = HERE / f"{area}_satellite.tif"
    with rasterio.open(path, "w", driver="GTiff", width=shape[1], height=shape[0], count=3, dtype="uint8",
                       crs=f"EPSG:{epsg}", transform=tr, tiled=True, compress="jpeg", photometric="ycbcr",
                       jpeg_quality=80) as dst:
        dst.write(rgb)
        dst.update_tags(CREDIT=f"Contains modified Copernicus Sentinel data {SCENES[area][0].split('/')[3]}. Scenes: "
                               + ", ".join(s.split("/")[-1] for s in SCENES[area]))
    print(f"  wrote {path.name}, {path.stat().st_size / 1e6:.1f} MB; empty {(rgb.sum(0) == 0).mean():.2%}")


if __name__ == "__main__":
    for name in sys.argv[1:] or ("taritatu", "solo"):
        make(name)

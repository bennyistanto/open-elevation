"""Make the example tracing of old channels of the Taritatu used in Chapter 6, and test which channel cuts which.

  python sample-data/trace_example.py

Each channel starts from a few points picked by eye on the river map of Chapter 5. Between the points, the
line follows the water or the lowest ground. A channel is put one step before another only if one of its
ends stops within NEAR metres of that other channel, and the map also shows it being cut (see NOT_CUT).

Writes taritatu_example.fgb (UTM 54S). Needs: numpy, scipy, rasterio, geopandas, scikit-image.
"""
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from scipy import ndimage as nd
from scipy.interpolate import CubicSpline
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point
from skimage.graph import route_through_array

HERE = Path(__file__).resolve().parent
NEAR = 600          # metres between an end and the middle of the channel that cuts it; the river is about 400 m wide
CELL = 15.0

# name, certainty, what the line follows, points in km from the lower left corner of the map
CHANNELS = [
    ("A", "clear", "water", [(2.95, 27.1), (3.4, 26.0), (3.7, 25.0), (4.0, 24.3), (4.35, 23.7)]),
    ("B", "clear", "water", [(4.3, 26.6), (5.0, 26.6), (5.6, 27.2), (6.3, 27.8), (7.0, 28.0), (7.8, 27.75)]),
    ("C", "clear", "water", [(5.8, 26.1), (6.4, 26.4), (7.15, 26.0)]),
    ("D", "clear", "water", [(5.1, 21.8), (4.95, 21.0), (5.2, 20.3), (5.9, 20.05), (6.7, 20.8)]),
    ("E", "clear", "water", [(10.8, 20.75), (10.0, 20.5), (9.1, 20.8), (8.9, 21.6), (9.4, 22.6), (9.4, 23.6), (8.7, 24.1),
                             (7.9, 23.5), (7.7, 22.4), (7.9, 21.0), (8.3, 20.0), (8.1, 18.7), (8.7, 18.15), (9.8, 18.3),
                             (10.6, 18.85), (11.5, 19.7)]),
    ("F", "clear", "water", [(9.55, 17.85), (9.1, 17.3), (8.95, 15.8), (8.8, 14.3), (9.2, 13.1), (9.9, 12.9), (10.4, 13.5),
                             (10.15, 14.5), (9.95, 15.8), (10.3, 16.8)]),
    ("G", "clear", "water", [(11.6, 20.8), (12.4, 21.0), (13.3, 20.6), (14.0, 19.7), (14.35, 18.5), (15.0, 18.0), (15.0, 17.4),
                             (14.3, 17.15), (13.4, 17.1), (12.4, 17.5)]),
    ("H", "likely", "low ground", [(11.55, 12.9), (11.65, 12.0), (12.1, 11.5), (13.0, 11.3), (13.8, 11.6), (14.45, 12.25),
                                 (14.75, 12.9)]),
    ("I", "clear", "water", [(12.4, 11.0), (12.35, 10.1), (12.15, 9.0), (12.5, 8.0), (13.3, 7.6), (14.0, 8.0), (14.1, 8.8),
                             (13.75, 9.8), (13.85, 10.8), (14.1, 11.2)]),
    ("J", "clear", "water", [(11.85, 9.3), (11.2, 8.9), (10.9, 7.9), (11.4, 7.1), (12.2, 6.8), (12.9, 7.1)]),
    ("K", "clear", "water", [(16.75, 10.5), (17.2, 11.1), (18.0, 11.4), (19.0, 10.9), (19.5, 10.0), (19.45, 9.1), (19.15, 8.5)]),
    ("L", "clear", "water", [(16.6, 9.85), (17.4, 9.65), (17.7, 8.9), (18.2, 8.45), (19.0, 8.2)]),
    ("M", "clear", "water", [(17.35, 6.75), (17.3, 5.8), (17.7, 5.3), (18.1, 5.7), (17.8, 6.6)]),
    ("N", "clear", "water", [(16.05, 7.3), (16.2, 6.4), (16.5, 5.4), (17.0, 4.85), (17.8, 4.7)]),
    ("O", "clear", "water", [(18.9, 5.1), (19.3, 4.2), (19.5, 3.3), (20.0, 3.0), (20.8, 3.5), (21.5, 4.6)]),
    ("P", "clear", "water", [(21.0, 3.3), (22.0, 3.3), (22.5, 3.7), (22.4, 4.15)]),
    ("Q", "likely", "low ground", [(20.95, 6.55), (21.4, 5.9), (22.3, 5.5), (23.1, 5.85)]),
    ("R", "clear", "water", [(21.85, 9.2), (22.2, 10.1), (23.0, 10.7), (24.3, 11.05), (25.6, 11.25), (26.8, 11.4), (27.35, 10.9),
                             (27.4, 10.0), (27.05, 9.3), (26.8, 8.95)]),
    ("S", "guess", "low ground", [(22.65, 11.05), (23.0, 11.6), (23.8, 12.1), (25.2, 12.1), (26.4, 11.65)]),
    ("T", "likely", "low ground", [(23.5, 5.95), (23.8, 5.1), (24.7, 4.5), (25.8, 4.75), (26.4, 5.6), (26.4, 6.5)]),
    ("U", "clear", "water", [(31.1, 6.3), (31.1, 7.2), (31.7, 8.1), (32.6, 8.55), (33.6, 8.65), (34.2, 8.0), (34.1, 7.2), (33.5, 6.3),
                             (32.6, 5.95), (31.8, 5.6), (31.45, 4.9), (31.35, 4.05)]),
    ("V", "clear", "water", [(31.35, 6.2), (32.0, 6.5), (32.7, 7.0), (33.3, 6.6)]),
    ("W", "clear", "water", [(28.6, 4.75), (28.8, 3.8), (29.1, 3.0), (29.7, 2.5), (30.0, 3.0), (29.9, 3.5)]),
    ("X", "clear", "water", [(30.7, 14.6), (30.9, 15.2), (31.5, 15.5), (32.0, 15.0), (32.15, 14.0), (32.1, 13.5)]),
]

# Drawn as a smooth curve through the points: the floor is wide and flat, so the lowest cells jump from side to side
BY_HAND = {"H"}

# Orders the rule alone cannot give
NOT_CUT = {"P": "stops at O, but the order of O is not known"}

with rasterio.open(HERE / "taritatu_dtm.tif") as src:
    ground, box, crs = src.read(1, masked=True).filled(np.nan).astype("float64"), src.bounds, src.crs
river = list(gpd.read_file(HERE / "taritatu_river.fgb").geometry)
high, wide = ground.shape
x, y = box.left + (np.arange(wide) + 0.5) * CELL, box.top - (np.arange(high) + 0.5) * CELL

# The river map of Chapter 5
points = np.array([part.interpolate(d).coords[0] for part in river for d in np.arange(0, part.length, 250)])
r, c = np.nonzero(np.isfinite(ground))
bank = [np.median(ground[r[i], c[i]]) for i in cKDTree(np.c_[x[c], y[r]]).query_ball_point(points, 400)]
total, weight = np.zeros(ground.shape), np.zeros(ground.shape)
for (px, py), b in zip(points, bank):
    w = np.maximum(np.hypot(x[None] - px, y[:, None] - py), 0.01) ** -3.0
    total, weight = total + w * b, weight + w
rem = ground - total / weight

# Easy to walk: the middle of water, then ground lower than its surroundings. Hard: today's river
water = np.isnan(rem)
flat = nd.gaussian_filter(np.where(water, -4, rem), 2)
lower = flat - nd.gaussian_filter(flat, 40)
cost = np.where(water, 0.15 + 0.6 / np.maximum(nd.distance_transform_edt(water), 1),
                0.4 + np.exp(1.2 * np.clip(lower, -4, 4)))
off_river = np.ones(ground.shape, bool)
for part in river:
    for d in np.arange(0, part.length, 10):
        p = part.interpolate(d)
        off_river[min(high - 1, int((box.top - p.y) / CELL)), min(wide - 1, int((p.x - box.left) / CELL))] = False
blocked = np.where(water & (nd.distance_transform_edt(off_river) * CELL < 270), 40, cost)


def follow(stops, cost):
    cells = [(min(high - 1, int(high - km_y * 1000 / CELL)), min(wide - 1, int(km_x * 1000 / CELL))) for km_x, km_y in stops]
    for i, (row, col) in enumerate(cells[1:-1], start=1):       # move points picked by eye to the lowest cell nearby
        r0, c0 = max(0, row - 12), max(0, col - 12)
        near = cost[r0:row + 13, c0:col + 13]
        dr, dc = np.unravel_index(near.argmin(), near.shape)
        cells[i] = (r0 + dr, c0 + dc)
    path = []
    for a, b in zip(cells, cells[1:]):
        path += route_through_array(cost, a, b, fully_connected=True, geometric=True)[0][bool(path):]
    row, col = np.array(path).T
    return LineString(np.c_[nd.gaussian_filter1d(x[col], 16, mode="nearest"),
                            nd.gaussian_filter1d(y[row], 16, mode="nearest")]).simplify(1)


today = [("Taritatu", part) for part in river]


def curve(stops):
    xy = np.array([(box.left + a * 1000, box.bottom + b * 1000) for a, b in stops])
    along = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]
    return LineString(CubicSpline(along, xy)(np.arange(0, along[-1], 25))).simplify(1)


lines = {name: curve(stops) if name in BY_HAND else follow(stops, blocked) for name, _, _, stops in CHANNELS}


def cut_by(line, others):
    """Names of the channels that an end of this line stops at, with the distance in metres."""
    ends = [Point(line.coords[0]), Point(line.coords[-1])]
    return {n: round(min(o.distance(e) for e in ends)) for n, o in others if min(o.distance(e) for e in ends) < NEAR}


steps, why = {}, {}
for step in (1, 2, 3):                                          # first what today's river cuts, then what those channels cut
    cutters = today if step == 1 else [(n, o) for n, o in lines.items() if steps.get(n) == step - 1]
    for name, line in lines.items():
        hit = {} if name in steps or name in NOT_CUT else cut_by(line, cutters)
        if hit:
            steps[name], why[name] = step, "stops at " + ("today's river" if step == 1 else " and ".join(hit))
            print(f"{name}: {line.length / 1000:4.1f} km, an end is {hit} m away -> at least {step} steps back")
for name, line in lines.items():
    if name not in steps:
        steps[name], why[name] = -1, NOT_CUT.get(name, "touches no other channel")
        print(f"{name}: {line.length / 1000:4.1f} km, {why[name]} -> order not known")

rows = [dict(name=n, steps_back=0, certainty="clear", evidence="water", note="today's river", geometry=g) for n, g in today]
rows += [dict(name=n, steps_back=steps[n], certainty=c, evidence=e, note=why[n], geometry=lines[n]) for n, c, e, _ in CHANNELS]
table = gpd.GeoDataFrame(rows, crs=crs)
table.to_file(HERE / "taritatu_example.fgb", driver="FlatGeobuf")
old = table[table.steps_back != 0]
print(f"{len(old)} old channels, {old.length.sum() / 1000:.1f} km; today's river in the map {table[table.steps_back == 0].length.sum() / 1000:.1f} km")
print(old.assign(km=old.length / 1000).groupby("steps_back").km.agg(["count", "sum"]).round(1))

# How deep is the dry floor of each channel? Compare it with the land around, outside all channels.
from rasterio.features import rasterize  # noqa: E402

if (HERE / "taritatu_river_map.tif").exists():
    with rasterio.open(HERE / "taritatu_river_map.tif") as src:
        rem, grid = src.read(1, masked=True).filled(np.nan), src.transform
    lines = gpd.read_file(HERE / "taritatu_example.fgb")

    def cells(shapes):
        return rasterize(shapes, rem.shape, transform=grid) > 0

    channels = cells(lines.geometry.buffer(250))
    for name, line in zip(lines.name, lines.geometry):
        if len(name) == 1:
            floor, land = np.nanmedian(rem[cells([line.buffer(100)])]), np.nanmedian(rem[cells([line.buffer(700)]) & ~channels])
            print(f"{name}: dry floor {land - floor:.1f} m lower than the land around it")

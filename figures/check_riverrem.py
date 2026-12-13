"""Chapter 5, section 6: test RiverREM on the Taritatu, and draw 05-riverrem.png. Run from the repository:

  python figures/check_riverrem.py <work folder>

Needs the package riverrem (conda-forge), which is not in environment.yml. We tested it in a separate environment:
  conda create -p <folder> -c conda-forge riverrem python=3.12
RiverREM writes its maps into <work folder>. Our river maps come from the same river line: taritatu_river_map.tif for
GEM-15, and the method of Chapter 5, section 4 for Copernicus. Prints the numbers of ledger L44.
"""
import sys
import time
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.colors import LinearSegmentedColormap
from riverrem.REMMaker import REMMaker
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from draw_charts import DATA, ROOT, SOFT, save, say  # noqa: E402

work = Path(sys.argv[1])
work.mkdir(parents=True, exist_ok=True)
line = work / "taritatu_river.shp"                        # RiverREM wants a shapefile
gpd.read_file(DATA / "taritatu_river.fgb").to_file(line)


def ours(raster, spacing=250, radius=400, power=3):
    """The river map of Chapter 5, section 4, on any height file."""
    with rasterio.open(raster) as src:
        ground = src.read(1, masked=True).filled(np.nan).astype("float64")
        box, cell = src.bounds, src.res[0]
    x = box.left + (np.arange(ground.shape[1]) + 0.5) * cell
    y = box.top - (np.arange(ground.shape[0]) + 0.5) * cell
    river = gpd.read_file(line).geometry
    points = np.array([g.interpolate(d).coords[0] for g in river for d in np.arange(0, g.length, spacing)])
    row, col = np.nonzero(np.isfinite(ground))
    inside = cKDTree(np.c_[x[col], y[row]]).query_ball_point(points, radius)
    bank = np.array([np.median(ground[row[i], col[i]]) for i in inside])
    total, weights = np.zeros(ground.shape), np.zeros(ground.shape)
    for (px, py), height in zip(points, bank):
        w = np.maximum(np.hypot(x[None, :] - px, y[:, None] - py), 0.01) ** -float(power)
        total += w * height
        weights += w
    return ground - total / weights


def read(path):
    with rasterio.open(path) as src:
        return src.read(1, masked=True).filled(np.nan).astype("float64"), src.bounds


maps = {}
for name in ("dtm", "copdem"):
    t = time.time()
    maker = REMMaker(dem=str(DATA / f"taritatu_{name}.tif"), centerline_shp=str(line), out_dir=str(work), cache_dir=str(work / "cache"))
    theirs, box = read(maker.make_rem())
    print(f"{name}: RiverREM took {time.time() - t:.0f} s")
    mine = read(DATA / "taritatu_river_map.tif")[0] if name == "dtm" else ours(DATA / f"taritatu_{name}.tif")
    assert theirs.shape == mine.shape, "RiverREM and our map should share the grid of the height file"
    pts = gpd.read_file(work / f"taritatu_{name}_river_pts.shp")
    with rasterio.open(DATA / f"taritatu_{name}.tif") as src:
        z = np.array([v[0] for v in src.sample([(p.x, p.y) for p in pts.geometry])], dtype="float64")
        z[z == src.nodata] = np.nan
    both = np.isfinite(theirs) & np.isfinite(mine)
    d = theirs[both] - mine[both]
    print(f"  river points: {len(pts)}, with a height in the file: {np.isfinite(z).sum()}")
    print(f"  RiverREM minus ours: middle {np.median(d):+.2f} m, 1 in 10 below {np.quantile(d, 0.1):+.2f}, 1 in 10 above {np.quantile(d, 0.9):+.2f}, "
          f"within 1 m at {np.mean(np.abs(d) < 1):.0%} of the cells")
    for label, a in (("RiverREM", theirs[both]), ("ours", mine[both])):
        print(f"  {label:8s}: more than 1 m below {np.mean(a < -1):.0%}, within 1 m {np.mean(np.abs(a) <= 1):.0%}, more than 2 m above {np.mean(a > 2):.0%}")
    maps[name] = theirs, mine, box, pts[np.isfinite(z)]

# The figure: RiverREM on GEM-15, and how far it is from our map
theirs, mine, box, used = maps["dtm"]
STOPS = [(-5, "#10344d"), (-3, "#1f6f8b"), (-1.5, "#63b3a6"), (0, "#f3ecd2"), (1.5, "#e3b778"), (3, "#b9734a"), (6, "#6e3b2e")]
river = LinearSegmentedColormap.from_list("rem", [((v + 5) / 11, c) for v, c in STOPS]).with_extremes(bad="#0a1a2b")
apart = LinearSegmentedColormap.from_list("apart", ["#5b3a7a", "#a98bc4", "#f3ecd2", "#e3b778", "#a9543a"]).with_extremes(bad="#0a1a2b")
km = [0, (box.right - box.left) / 1000, 0, (box.top - box.bottom) / 1000]
fig = plt.figure(figsize=(13, 7.2), layout="none")
fig.text(0.5 / 13, 1 - 0.52 / 7.2, say("RiverREM on a ground model with empty water"), fontsize=19, weight="bold", family=["Georgia", "DejaVu Serif"], va="top")
fig.text(0.5 / 13, 1 - 0.95 / 7.2, say("The Taritatu, with the same river line as our model"), fontsize=10.5, style="italic", color=SOFT,
         family=["Georgia", "DejaVu Serif"], va="top")
for k, (values, cmap, low, high, title, ticks) in enumerate((
        (theirs, river, -5, 6, "a   RiverREM: metres above or below the river", [-5, -3, 0, 3, 6]),
        (theirs - mine, apart, -3, 3, "b   RiverREM minus our river map, in metres", [-3, -1.5, 0, 1.5, 3]))):
    ax = fig.add_axes([0.5 / 13 + k * 0.485, 0.19, 0.44, 0.6])
    image = ax.imshow(values, cmap=cmap, vmin=low, vmax=high, extent=km, interpolation="antialiased")
    ax.plot((used.geometry.x - box.left) / 1000, (used.geometry.y - box.bottom) / 1000, "o", ms=5, mfc="none", mec="#c4553a" if k == 0 else "#2b2320", mew=1.2)
    ax.set_title(say(title), loc="left", fontsize=10.5)
    ax.xaxis.set_major_locator(plt.MultipleLocator(5))
    ax.yaxis.set_major_locator(plt.MultipleLocator(5))
    bar = fig.colorbar(image, cax=fig.add_axes([0.5 / 13 + k * 0.485, 0.115, 0.22, 0.022]), orientation="horizontal")
    bar.set_ticks(ticks)
fig.text(0.5 / 13, 0.42 / 7.2, say(f"Circles: the {len(used)} of 1000 river points where GEM-15 has a height. All others lie on water. Map edges in km. "
                                   "GEM-15 v1.1, this dataset is produced by Google, CC BY 4.0. RiverREM 1.1.2, GPL 3.0. OSGeo Indonesia."),
         fontsize=7.5, color=SOFT, va="bottom")
save(fig, "05-riverrem.png")

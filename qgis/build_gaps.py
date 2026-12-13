"""Run the steps of Chapter 4 on the Taritatu and draw its map. Run with QGIS's Python, from the repository:

  python-qgis qgis/build_gaps.py
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sheet import DATA, HEAD, INK, MARGIN, SOFT, Sheet, add, processing, project, shade  # noqa: E402

import numpy as np  # noqa: E402
from osgeo import gdal  # noqa: E402
from qgis.core import QgsPalettedRasterRenderer, QgsProcessingUtils, QgsRasterLayer  # noqa: E402,F401
from qgis.PyQt.QtGui import QColor  # noqa: E402

gdal.UseExceptions()
temp = Path(tempfile.mkdtemp())
ground, cover = str(DATA / "taritatu_dtm.tif"), str(DATA / "taritatu_landcover.tif")


def read(path):
    data = gdal.Open(str(path))
    band = data.GetRasterBand(1)
    z = band.ReadAsArray().astype("float64")
    return np.where(z == band.GetNoDataValue(), np.nan, z)


def calculate(layers, formula, out):
    return processing.run("native:rastercalc", {"LAYERS": [QgsRasterLayer(str(p), Path(p).stem) for p in layers], "EXPRESSION": formula,
                                                "EXTENT": None, "CELL_SIZE": None, "CRS": None, "OUTPUT": str(temp / out)})["OUTPUT"]


# Section 1: the kinds of gaps
full = processing.run("native:fillnodata", {"INPUT": ground, "BAND": 1, "FILL_VALUE": -100, "OUTPUT": str(temp / "full.tif")})["OUTPUT"]
kinds = calculate([full, cover], '("full@1" = -100) * (1 + ("taritatu_landcover@1" != 80))', "kinds.tif")
k = read(kinds)
for value, words in ((0, "has a height"), (1, "empty, water"), (2, "empty, land")):
    print(f"  {words}: {np.mean(k == value):.1%}")

# Section 3: fill small gaps, then make the water empty again
filled = processing.run("gdal:fillnodata", {"INPUT": ground, "BAND": 1, "DISTANCE": 8, "ITERATIONS": 0, "NO_MASK": False,
                                            "OUTPUT": str(temp / "filled.tif")})["OUTPUT"]
land = calculate([filled, cover], '"filled@1" / ("taritatu_landcover@1" != 80)', "land.tif")
z, c = read(land), read(cover)
print(f"  after filling: water with a height {np.mean(np.isfinite(z[c == 80])):.2%}, land without one {np.mean(~np.isfinite(z[c != 80])):.1%}",
      f"(before {np.mean(~np.isfinite(read(ground)[c != 80])):.1%})")

# How good is the filling? Hide the same pattern of gaps somewhere else, fill it, and compare with the real heights.
real = read(ground)
far = ~np.isfinite(read(ground)) & (c != 80)
results = {"plain": [], "hills": []}
for down, right in ((430, -900), (700, -700), (-500, 600), (250, -1400), (900, -300)):
    hide = np.roll(far, (down, right), (0, 1)) & np.isfinite(real)
    test = np.where(hide | ~np.isfinite(real), -9999, real)
    src = gdal.Open(ground)
    out = gdal.GetDriverByName("GTiff").CreateCopy(str(temp / "hidden.tif"), src)
    out.GetRasterBand(1).WriteArray(test.astype("f4"))
    out = None
    back = processing.run("gdal:fillnodata", {"INPUT": str(temp / "hidden.tif"), "BAND": 1, "DISTANCE": 60, "ITERATIONS": 0,
                                              "NO_MASK": False, "OUTPUT": str(temp / f"back{down}.tif")})["OUTPUT"]
    error = np.abs(read(back) - real)
    for name, where in (("plain", real < 60), ("hills", real > 150)):
        results[name].append(error[hide & where & np.isfinite(error)])
for name, e in results.items():
    e = np.concatenate(e)
    print(f"  hidden and filled, {name}: {len(e)} cells, middle error {np.median(e):.1f} m, one in ten worse than {np.percentile(e, 90):.1f} m")

# The map
KINDS = [(1, "#4f86a6", "water"), (2, "#c4553a", "land without data")]
gaps = add(QgsRasterLayer(kinds, "Gaps"))
gaps.setRenderer(QgsPalettedRasterRenderer(gaps.dataProvider(), 1, [QgsPalettedRasterRenderer.Class(v, QColor(h), w) for v, h, w in KINDS]))
relief = shade(add(QgsRasterLayer(ground, "Relief")), 0.55)
project.setCrs(gaps.crs())
X, Y = gaps.extent().xMinimum(), gaps.extent().yMinimum()


def km(west, south, east, north):
    return X + west * 1000, Y + south * 1000, X + east * 1000, Y + north * 1000


W, gap = 200, 8
small = 58
wide = W - 2 * MARGIN - gap - small
high = wide * 27.8 / 37.4
top = MARGIN + 24
base = top + high + 10
sheet = Sheet(W, base + 13 + MARGIN)
sheet.text("Empty cells in the ground model", MARGIN, MARGIN - 2, 170, 20, HEAD, True, h=10)
sheet.text("Cells of the Taritatu ground model that have no height", MARGIN, MARGIN + 8.5, 170, 10, HEAD, colour=SOFT, italic=True, h=6)
sheet.text("a", MARGIN, top - 6, 5, 10, HEAD, True)
sheet.text("The whole map", MARGIN + 5, top - 5.8, 60, 9)
m = sheet.map([gaps, relief], km(0.2, 0.6, 37.6, 28.4), MARGIN, top, wide, degrees=0.1)
x = MARGIN + wide + gap
each = (high - 10) / 2
for i, (letter, words, box) in enumerate((("b", "Water, with a thin red edge", (13.9, 7.0, 19.9, 7.0 + 6 * each / small)),
                                          ("c", "Missing blocks", (26.5, 23.6, 33.5, 23.6 + 7 * each / small)))):
    y = top + i * (each + 10)
    sheet.text(letter, x, y - 6, 5, 10, HEAD, True)
    sheet.text(words, x + 5, y - 5.8, 55, 9)
    sheet.map([gaps, relief], km(*box), x, y, small)
for i, (_, colour, words) in enumerate(KINDS):
    sheet.box(MARGIN + i * 26, base, 6, 3.2, colour, "solid")
    sheet.text(words, MARGIN + i * 26 + 8, base - 0.3, 40, 7.5)
sheet.north(sheet.scale_bar(m, base, 2.5) - 6, base, 8)
sheet.text("The scale bar belongs to map a. Height: GEM-15 v1.1, this dataset is produced by Google, CC BY 4.0. Water: ESA WorldCover 2021, "
           "CC BY 4.0. OSGeo Indonesia, drawn in QGIS.", MARGIN, base + 8.5, 120, 6.5, colour=SOFT, h=8)
sheet.save("04-gaps.png")

"""Run the steps of Chapter 9 on the Bengawan Solo and draw its map. Run with QGIS's Python, from the repository:

  python-qgis qgis/build_villages.py
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sheet import DATA, HEAD, LANG, MARGIN, SOFT, Sheet, add, processing, project, river_map  # noqa: E402

from qgis.core import QgsMarkerSymbol, QgsRasterLayer, QgsSingleSymbolRenderer, QgsVectorLayer  # noqa: E402

temp = Path(tempfile.mkdtemp())
rem = river_map("solo")
houses = QgsVectorLayer(str(DATA / "solo_buildings.fgb"), "Buildings", "ogr")

# The steps of the chapter
part = processing.run("gdal:cliprasterbyextent", {"INPUT": rem, "PROJWIN": houses.extent(), "OUTPUT": str(temp / "part.tif")})["OUTPUT"]
table = ["", -2, 1, -2, -1, 2, -1, 0, 3, 0, 1, 4, 1, 2, 5, 2, "", 6]
classes = processing.run("native:reclassifybytable", {"INPUT_RASTER": part, "RASTER_BAND": 1, "TABLE": table, "NO_DATA": -9999,
                                                      "RANGE_BOUNDARIES": 1, "NODATA_FOR_MISSING": True, "DATA_TYPE": 5,
                                                      "OUTPUT": str(temp / "classes.tif")})["OUTPUT"]
sampled = processing.run("native:rastersampling", {"INPUT": houses, "RASTERCOPY": classes, "COLUMN_PREFIX": "class_",
                                                   "OUTPUT": str(temp / "sampled.gpkg")})["OUTPUT"]
count = processing.run("native:statisticsbycategories", {"INPUT": sampled, "CATEGORIES_FIELD_NAME": ["class_1"],
                                                         "OUTPUT": "TEMPORARY_OUTPUT"})["OUTPUT"]
area = processing.run("native:rasterlayeruniquevaluesreport", {"INPUT": classes, "BAND": 1, "OUTPUT_TABLE": str(temp / "area.gpkg")})
area = {f["value"]: f["m2"] / 1e6 for f in QgsVectorLayer(area["OUTPUT_TABLE"], "a", "ogr").getFeatures()}
count = {f["class_1"]: f["count"] for f in count.getFeatures() if f["class_1"]}
WORDS = ["more than 2 m below", "1 to 2 m below", "0 to 1 m below", "0 to 1 m above", "1 to 2 m above", "more than 2 m above"]
print(f"  {houses.featureCount()} buildings on {sum(area.values()):.1f} km2")
for k, words in enumerate(WORDS, start=1):
    n = count.get(k, 0)
    print(f"  {words:20s} {n:6d} buildings ({n / sum(count.values()):4.0%}) on {area[k]:5.1f} km2 ({area[k] / sum(area.values()):4.0%}): "
          f"{n / area[k]:5.0f} per km2")

# The map
dots = add(houses)
dots.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple({"name": "circle", "color": "43,35,32,230", "outline_style": "no",
                                                                       "size": "0.28"})))
colour = add(QgsRasterLayer(rem, "River map"), "river_rem.qml")
project.setCrs(colour.crs())
X, Y = colour.extent().xMinimum(), colour.extent().yMinimum()


def km(west, south, east, north):
    return X + west * 1000, Y + south * 1000, X + east * 1000, Y + north * 1000


W, gap = 200, 8
wide = W - 2 * MARGIN
high = wide * 6.5 / 18.8
half = (wide - gap) / 2
low = half * 0.62
top = MARGIN + 24
second = top + high + 18
base = second + low + 10
sheet = Sheet(W, base + 13 + MARGIN)
sheet.text("Buildings and ground height", MARGIN, MARGIN - 2, 170, 20, HEAD, True, h=10)
sheet.text("Every black dot is a building, around Bojonegoro on the Bengawan Solo", MARGIN, MARGIN + 8.5, 170, 10, HEAD, colour=SOFT,
           italic=True, h=6)
sheet.text("a", MARGIN, top - 6, 5, 10, HEAD, True)
sheet.text("The river map with all buildings", MARGIN + 5, top - 5.8, 90, 9)
m = sheet.map([dots, colour], km(3.1, 3.4, 21.9, 9.9), MARGIN, top, wide, degrees=0.05)
for i, (letter, words, west, south) in enumerate((("b", "The town and its old loop", 5.6, 3.95), ("c", "Villages on narrow ridges", 16.5, 6.3))):
    x = MARGIN + i * (half + gap)
    sheet.text(letter, x, second - 6, 5, 10, HEAD, True)
    sheet.text(words, x + 5, second - 5.8, 70, 9)
    sheet.map([dots, colour], km(west, south, west + 4.6, south + 4.6 * low / half) if i == 0 else km(west, south, west + 5.2, south + 5.2 * low / half),
              x, second, half)
for i, (c, words) in enumerate((("#1f6f8b", "lower than the banks"), ("#f3ecd2", "as high"), ("#b9734a", "higher"), ("#0a1a2b", "water"))):
    x = MARGIN + ((0, 34, 55, 89) if LANG == "id" else (0, 41, 62, 82))[i]
    sheet.box(x, base, 6, 3.2, c, "solid")
    sheet.text(words, x + 8, base - 0.3, 34, 7.5)
sheet.north(sheet.scale_bar(m, base, 1) - 6, base, 8)
sheet.text("The scale bar belongs to map a. Buildings: © OpenStreetMap contributors, Overture Maps Foundation, ODbL. Height: GEM-15 v1.1, this "
           "dataset is produced by Google, CC BY 4.0. OSGeo Indonesia, drawn in QGIS.", MARGIN, base + 8.5, 120, 6.5, colour=SOFT, h=8)
sheet.save("09-houses.png")

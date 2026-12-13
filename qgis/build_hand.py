"""Run the HAND steps of Chapter 9 on the Bengawan Solo. Run with QGIS's Python, from the repository:

  python-qgis qgis/build_hand.py [folder]

HAND is the height above the nearest drainage. QGIS has no HAND tool of its own, so the chapter adds one: qgis/hand.py.
GRASS r.watershed gives the drainage directions and the streams. figures/check_hand.py compares the result with
pysheds. The rasters are kept in [folder] (default: a new temporary folder) for that check.
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sheet import DATA, HEAD, MARGIN, SOFT, Sheet, add, processing, project, river_map  # noqa: E402
from hand import HeightAboveDrainage  # noqa: E402

from qgis.core import QgsLineSymbol, QgsRasterLayer, QgsSingleSymbolRenderer, QgsVectorLayer  # noqa: E402

out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp())
out.mkdir(parents=True, exist_ok=True)

# The steps of the chapter
filled = processing.run("gdal:fillnodata", {"INPUT": str(DATA / "solo_dtm.tif"), "BAND": 1, "DISTANCE": 100, "ITERATIONS": 0,
                                            "OUTPUT": str(out / "filled.tif")})["OUTPUT"]
water = processing.run("grass:r.watershed", {"elevation": filled, "threshold": 2000, "convergence": 5, "memory": 300, "-s": True,
                                             "-a": True, "stream": str(out / "streams.tif"), "drainage": str(out / "drainage.tif")})
hand = processing.run(HeightAboveDrainage(), {"GROUND": filled, "DIRECTION": water["drainage"], "STREAMS": water["stream"],
                                             "OUTPUT": str(out / "hand.tif")})["OUTPUT"]
river_map("solo", out / "rem.tif")

# Count the buildings by height, as in section 2, once for each map
houses = QgsVectorLayer(str(DATA / "solo_buildings.fgb"), "Buildings", "ogr")
TABLES = {"hand": ["", 1, 1, 1, 2, 2, 2, 3, 3, 3, 5, 4, 5, "", 5],
          "rem": ["", -2, 1, -2, -1, 2, -1, 0, 3, 0, 1, 4, 1, 2, 5, 2, "", 6]}
for name, table in TABLES.items():
    part = processing.run("gdal:cliprasterbyextent", {"INPUT": str(out / f"{name}.tif"), "PROJWIN": houses.extent(),
                                                      "OUTPUT": str(out / f"{name}_part.tif")})["OUTPUT"]
    classes = processing.run("native:reclassifybytable", {"INPUT_RASTER": part, "RASTER_BAND": 1, "TABLE": table, "NO_DATA": -9999,
                                                          "RANGE_BOUNDARIES": 1, "NODATA_FOR_MISSING": True, "DATA_TYPE": 5,
                                                          "OUTPUT": str(out / f"{name}_classes.tif")})["OUTPUT"]
    sampled = processing.run("native:rastersampling", {"INPUT": houses, "RASTERCOPY": classes, "COLUMN_PREFIX": "class_",
                                                       "OUTPUT": "TEMPORARY_OUTPUT"})["OUTPUT"]
    count = processing.run("native:statisticsbycategories", {"INPUT": sampled, "CATEGORIES_FIELD_NAME": ["class_1"],
                                                             "OUTPUT": "TEMPORARY_OUTPUT"})["OUTPUT"]
    area = processing.run("native:rasterlayeruniquevaluesreport", {"INPUT": classes, "BAND": 1,
                                                                    "OUTPUT_TABLE": str(out / f"{name}_area.gpkg")})
    area = {f["value"]: f["m2"] / 1e6 for f in QgsVectorLayer(area["OUTPUT_TABLE"], "a", "ogr").getFeatures()}
    count = {f["class_1"]: f["count"] for f in count.getFeatures() if f["class_1"]}
    print(name)
    for k in sorted(area):
        n = count.get(k, 0)
        print(f"  class {k}: {n:6d} buildings ({n / sum(count.values()):4.0%}) on {area[k]:5.1f} km2 ({area[k] / sum(area.values()):4.0%})")
print("rasters in", out)

# The map: the river map of Chapter 5 above, HAND below, in the same colours
lines = processing.run("grass:r.to.vect", {"input": water["stream"], "type": 0, "column": "value",
                                           "output": str(out / "streams.gpkg")})["output"]
streams = add(QgsVectorLayer(lines, "Streams", "ogr"))
streams.setRenderer(QgsSingleSymbolRenderer(QgsLineSymbol.createSimple({"color": "#10344d", "width": "0.3", "capstyle": "round"})))
rem = add(QgsRasterLayer(str(out / "rem.tif"), "River map"), "river_rem.qml")
above = add(QgsRasterLayer(str(out / "hand.tif"), "HAND"), "river_rem.qml")
project.setCrs(rem.crs())
X, Y = rem.extent().xMinimum(), rem.extent().yMinimum()
box = (X + 3100, Y + 3400, X + 21900, Y + 9900)              # the box of map a in 09-houses.png
W = 200
wide = W - 2 * MARGIN
high = wide * (box[3] - box[1]) / (box[2] - box[0])
top = MARGIN + 24
second = top + high + 12
base = second + high + 10
sheet = Sheet(W, base + 13 + MARGIN)
sheet.text("River map and HAND", MARGIN, MARGIN - 2, 170, 20, HEAD, True, h=10)
sheet.text("Two kinds of relative height around Bojonegoro, on the Bengawan Solo", MARGIN, MARGIN + 8.5, 170, 10, HEAD, colour=SOFT,
           italic=True, h=6)
for i, (letter, words, layers) in enumerate((("a", "River map: height above the banks of the Bengawan Solo", [rem]),
                                             ("b", "HAND: height above the stream that the water reaches", [streams, above]))):
    y = top if i == 0 else second
    sheet.text(letter, MARGIN, y - 6, 5, 10, HEAD, True)
    sheet.text(words, MARGIN + 5, y - 5.8, 150, 9)
    m = sheet.map(layers, box, MARGIN, y, wide, degrees=0.05 if i == 0 else None)
for i, (c, words) in enumerate((("#1f6f8b", "below zero"), ("#f3ecd2", "at zero"), ("#b9734a", "above zero"))):
    x = MARGIN + i * 30
    sheet.box(x, base, 6, 3.2, c, "solid")
    sheet.text(words, x + 8, base - 0.3, 24, 7.5)
sheet.box(MARGIN + 90, base + 1.3, 6, 0.4, "#10344d")
sheet.text("stream", MARGIN + 98, base - 0.3, 24, 7.5)
sheet.north(sheet.scale_bar(m, base, 1) - 6, base, 8)
sheet.text("The same colours in both maps. Streams drain at least 0.45 km². Height: GEM-15 v1.1, this dataset is produced by Google, CC BY 4.0. "
           "OSGeo Indonesia, made with GRASS and QGIS.", MARGIN, base + 8.5, 125, 6.5, colour=SOFT, h=8)
sheet.save("09-hand.png")

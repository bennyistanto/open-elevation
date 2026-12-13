"""Run the steps of Chapter 10 on the dry valley between Giritontro and Sadeng. Run with QGIS's Python, from the repository:

  python-qgis qgis/build_shapes.py
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sheet import DATA, HEAD, LANG, MARGIN, SOFT, Sheet, add, processing, project, shade  # noqa: E402,F401

from qgis.core import (QgsLineSymbol, QgsPalettedRasterRenderer, QgsRasterLayer, QgsSingleSymbolRenderer,  # noqa: E402
                       QgsVectorLayer)
from qgis.PyQt.QtGui import QColor  # noqa: E402

temp = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp())
ground = str(DATA / "sadeng_dtm.tif")
whole = {"GRASS_REGION_PARAMETER": None, "GRASS_REGION_CELLSIZE_PARAMETER": 0}
filled = processing.run("gdal:fillnodata", {"INPUT": ground, "BAND": 1, "DISTANCE": 5, "ITERATIONS": 0, "NO_MASK": False,
                                            "OUTPUT": str(temp / "filled.tif")})["OUTPUT"]
forms = processing.run("grass:r.geomorphon", {"elevation": filled, "search": 15, "skip": 0, "flat": 2, "dist": 0, "forms": str(temp / "forms.tif"),
                                              "-m": False, "-e": False, **whole})["forms"]
slope = processing.run("grass:r.slope.aspect", {"elevation": filled, "format": 0, "precision": 0, "zscale": 1, "min_slope": 0,
                                                "slope": str(temp / "slope.tif"), **whole})["slope"]
water = processing.run("grass:r.watershed", {"elevation": filled, "threshold": 2000, "convergence": 5, "memory": 300, "-s": True, "-a": True,
                                             "accumulation": str(temp / "flow.tif"), "stream": str(temp / "stream.tif"), **whole})
lines = processing.run("grass:r.to.vect", {"input": water["stream"], "type": 0, "column": "value", "output": str(temp / "stream.gpkg"),
                                           **whole})["output"]

# The map
FORMS = [("flat", "#efe6cf"), ("peak", "#4a211a"), ("ridge", "#93452f"), ("shoulder", "#d98a5a"), ("spur", "#dfae6d"),
         ("slope", "#f3e2b0"), ("hollow", "#a3c4a0"), ("footslope", "#cfe0c4"), ("valley", "#2f7f95"), ("pit", "#10344d")]
shapes = add(QgsRasterLayer(forms, "Shapes"))
shapes.setRenderer(QgsPalettedRasterRenderer(shapes.dataProvider(), 1, [QgsPalettedRasterRenderer.Class(i, QColor(c), w)
                                                                        for i, (w, c) in enumerate(FORMS, start=1)]))
relief = shade(add(QgsRasterLayer(filled, "Relief")), 0.75)
streams = add(QgsVectorLayer(lines, "Streams", "ogr"))
streams.setRenderer(QgsSingleSymbolRenderer(QgsLineSymbol.createSimple({"color": "#2f7f95", "width": "0.45", "capstyle": "round"})))
part = processing.run("native:linesubstring", {"INPUT": str(DATA / "sadeng_valley.fgb"), "START_DISTANCE": 10800, "END_DISTANCE": 99999,
                                               "OUTPUT": str(temp / "valley.gpkg")})["OUTPUT"]       # from the edge of the plain
valley = add(QgsVectorLayer(part, "Valley", "ogr"))
valley.setRenderer(QgsSingleSymbolRenderer(QgsLineSymbol.createSimple({"color": "#c4553a", "width": "0.9", "capstyle": "round", "joinstyle": "round"})))
project.setCrs(shapes.crs())
X, Y = shapes.extent().xMinimum(), shapes.extent().yMinimum()
W, gap = 200, 8
wide = (W - 2 * MARGIN - gap) / 2
box = (X + 300, Y + 2500, X + 25000, Y + 26300)
high = wide * (box[3] - box[1]) / (box[2] - box[0])
top = MARGIN + 24
base = top + high + 11
sheet = Sheet(W, base + 22 + MARGIN)
sheet.text("Landforms and dry valley near Sadeng", MARGIN, MARGIN - 2, 170, 20, HEAD, True, h=10)
sheet.text("From the plain of Giritontro to the beach of Sadeng, on the south coast of Java", MARGIN, MARGIN + 8.5, 170, 10, HEAD, colour=SOFT,
           italic=True, h=6)
for i, (letter, words, layers) in enumerate((("a", "The shape of every place, named by GRASS", [shapes]),
                                             ("b", "Relief, streams by computer, and the old valley", [valley, streams, relief]))):
    x = MARGIN + i * (wide + gap)
    sheet.text(letter, x, top - 6, 5, 10, HEAD, True)
    sheet.text(words, x + 5, top - 5.8, 80, 9)
    m = sheet.map(layers, box, x, top, wide, degrees=0.1 if i == 0 else None)
    m.setBackgroundColor(QColor("#dfe9ea"))                                # the sea
across, step, down = (4, 22, 5) if LANG == "id" else (5, 17.5, 6)          # the Indonesian words are longer
for i, (words, colour) in enumerate(FORMS):
    x, y = MARGIN + i % across * step, base + i // across * down
    sheet.box(x, y, 5, 3.2, colour, "solid")
    sheet.text(words, x + 6, y - 0.3, step - 3.5, 7.5)
x = MARGIN + wide + gap
for i, (colour, words) in enumerate((("#c4553a", "old valley"), ("#2f7f95", "stream"))):
    sheet.box(x, base + i * 6 + 1.1, 6, 1 if i == 0 else 0.5, colour)
    sheet.text(words, x + 8, base + i * 6 - 0.3, 26, 7.5)
sheet.north(sheet.scale_bar(m, base, 2.5) - 6, base, 8)
sheet.text("Height: GEM-15 v1.1, this dataset is produced by Google, CC BY 4.0. Streams drain at least 1.8 km². Real water often disappears into caves "
           "here, and the computer does not know that. OSGeo Indonesia, made with GRASS and QGIS.", MARGIN, base + 15, W - 2 * MARGIN, 6.5, colour=SOFT, h=8)
sheet.save("10-shapes.png")

"""Run the steps of Chapter 12: lower the sea and let the rivers run. Run with QGIS's Python, from the repository:

  python-qgis qgis/build_drowned.py
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sheet import DATA, HEAD, INK, MARGIN, SOFT, Sheet, add, processing, project  # noqa: E402

import numpy as np  # noqa: E402
from osgeo import gdal  # noqa: E402
from qgis.core import (QgsColorRampShader, QgsLineSymbol, QgsProperty, QgsRasterLayer, QgsRasterShader,  # noqa: E402
                       QgsSingleBandPseudoColorRenderer, QgsSingleSymbolRenderer, QgsSymbolLayer, QgsVectorLayer)
from qgis.PyQt.QtGui import QColor  # noqa: E402

gdal.UseExceptions()
SEA = -120
temp = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp())
seabed = str(DATA / "sunda_seabed.tif")
whole = {"GRASS_REGION_PARAMETER": None, "GRASS_REGION_CELLSIZE_PARAMETER": 0}



def calculate(layers, formula, out):
    return processing.run("native:rastercalc", {"LAYERS": [QgsRasterLayer(str(p), n) for n, p in layers.items()], "EXPRESSION": formula,
                                                "EXTENT": None, "CELL_SIZE": None, "CRS": None, "OUTPUT": str(temp / out)})["OUTPUT"]


# Sections 2 and 3: dry or wet, without the small deep holes, and the land that falls dry
high = calculate({"sunda_seabed": seabed}, f'"sunda_seabed@1" > {SEA}', "high.tif")
land = processing.run("gdal:sieve", {"INPUT": high, "THRESHOLD": 1000, "EIGHT_CONNECTEDNESS": False, "NO_MASK": False, "MASK_LAYER": None,
                                     "OUTPUT": str(temp / "land.tif")})["OUTPUT"]
dry = calculate({"sunda_seabed": seabed, "land": land}, f'max("sunda_seabed@1", {SEA + 1}) / ("land@1" = 1)', "dry.tif")
water = processing.run("grass:r.watershed", {"elevation": dry, "threshold": 1500, "convergence": 5, "memory": 300, "-s": True, "-a": True,
                                             "accumulation": str(temp / "flow.tif"), "stream": str(temp / "stream.tif"),
                                             "drainage": str(temp / "drain.tif"), **whole})
lines = processing.run("grass:r.to.vect", {"input": water["stream"], "type": 0, "column": "value", "output": str(temp / "stream.gpkg"),
                                           **whole})["output"]
flow = processing.run("native:zonalstatisticsfb", {"INPUT": processing.run("native:buffer", {"INPUT": lines, "DISTANCE": 0.004, "OUTPUT": "TEMPORARY_OUTPUT"})["OUTPUT"],
                                                   "INPUT_RASTER": water["accumulation"], "RASTER_BAND": 1, "COLUMN_PREFIX": "flow_",
                                                   "STATISTICS": [3], "OUTPUT": str(temp / "size.gpkg")})["OUTPUT"]

data = gdal.Open(seabed)
z, gt = data.ReadAsArray(), data.GetGeoTransform()
lat = np.radians(gt[3] + (np.arange(z.shape[0]) + 0.5) * gt[5])
high = gdal.Open(land).ReadAsArray() == 1
cell = (6371 * np.radians(abs(gt[5]))) ** 2 * np.cos(lat)[:, None] * np.ones(z.shape)
print(f"  land now {cell[z > 0].sum() / 1e6:.2f} million km2, with the sea at {SEA} m {cell[high].sum() / 1e6:.2f} million km2")
coast = processing.run("gdal:contour", {"INPUT": seabed, "BAND": 1, "INTERVAL": 100000, "FIELD_NAME": "h", "OFFSET": 0,
                                        "OUTPUT": str(temp / "coast.gpkg")})["OUTPUT"]


def coloured(path, name, stops):
    layer = add(QgsRasterLayer(path, name))
    ramp = QgsColorRampShader(min(v for v, _ in stops), max(v for v, _ in stops))
    ramp.setColorRampItemList([QgsColorRampShader.ColorRampItem(v, QColor(c)) for v, c in stops])
    shader = QgsRasterShader()
    shader.setRasterShaderFunction(ramp)
    layer.setRenderer(QgsSingleBandPseudoColorRenderer(layer.dataProvider(), 1, shader))
    return layer


back = coloured(seabed, "Sea and land", [(-5000, "#6f9aa9"), (-1500, "#8fb4be"), (-200, "#c3d9d9"), (SEA - 0.5, "#d5e4e1"), (SEA, "#dfc98f"),
                                         (-60, "#e6d5a3"), (-0.5, "#ecdfb8"), (0, "#fbf6e8"), (500, "#f1e7d2"), (3000, "#d9c8ac")])
shore = add(QgsVectorLayer(coast, "Coast today", "ogr"))
shore.setSubsetString('"h" = 0')
shore.setRenderer(QgsSingleSymbolRenderer(QgsLineSymbol.createSimple({"color": INK, "width": "0.22"})))
sized = processing.run("native:joinattributestable", {"INPUT": lines, "FIELD": "cat", "INPUT_2": flow, "FIELD_2": "cat", "FIELDS_TO_COPY": ["flow_median"],
                                                      "METHOD": 1, "PREFIX": "", "OUTPUT": str(temp / "sized.gpkg")})["OUTPUT"]
rivers = add(QgsVectorLayer(sized, "Rivers", "ogr"))
symbol = QgsLineSymbol.createSimple({"color": "#2c6a8f", "capstyle": "round", "joinstyle": "round"})
symbol.symbolLayer(0).setDataDefinedProperty(QgsSymbolLayer.Property.StrokeWidth,
                                             QgsProperty.fromExpression('0.18 + 1.5 * sqrt("flow_median" / 235000)'))
rivers.setRenderer(QgsSingleSymbolRenderer(symbol))
project.setCrs(back.crs())

W = 200
wide = W - 2 * MARGIN
box = (98.2, -8.9, 119.8, 12.0)
tall = wide * (box[3] - box[1]) / (box[2] - box[0])
top = MARGIN + 18
base = top + tall + 10
sheet = Sheet(W, base + 20 + MARGIN)
sheet.text("Submerged rivers of the Sunda Shelf", MARGIN, MARGIN - 2, 170, 20, HEAD, True, h=10)
sheet.text(f"Sundaland with the sea {-SEA} metres lower than today", MARGIN, MARGIN + 8.5, 170, 10, HEAD, colour=SOFT, italic=True, h=6)
m = sheet.map([rivers, shore, back], box, MARGIN, top, wide, degrees=5)
m.grids().grid(0).setAnnotationPrecision(0)


def put(words, lon, lat, size, colour=INK, italic=False, bold=True, w=50, halo=None):
    x, y = MARGIN + wide * (lon - box[0]) / (box[2] - box[0]), top + tall * (box[3] - lat) / (box[3] - box[1])
    sheet.text(words, x - w / 2, y - size * 0.2, w, size, HEAD, bold, colour=colour, italic=italic, align="center", h=size, halo=halo)


for words, lon, lat in (("SUMATRA", 102.3, -1.6), ("BORNEO", 114.0, 0.6), ("JAVA", 110.1, -7.4)):
    put(words, lon, lat, 11, halo="#fbf6e8")
for words, lon, lat in (("Java Sea today", 109.1, -4.5), ("South China Sea\ntoday", 110.4, 4.1), ("Gulf of Thailand\ntoday", 103.4, 10.0)):
    put(words, lon, lat, 9.5, "#6b5220", True, False, halo="#ecdfb8")
put("deep sea", 115.6, 9.0, 9.5, "#3d6675", True, False)
for i, (colour, words) in enumerate((("#fbf6e8", "land today"), ("#e6d5a3", "dry when the sea is low"), ("#c3d9d9", "sea"))):
    x = MARGIN + (0, 30, 80)[i]
    sheet.box(x, base, 6, 3.2, colour, "solid")
    sheet.text(words, x + 8, base - 0.3, 42, 7.5)
for i, (colour, size, words) in enumerate((("#2c6a8f", 1.2, "river by computer; thicker: more land drains to it"), (INK, 0.3, "coast today"))):
    x = MARGIN + (0, 80)[i]
    sheet.box(x, base + 7.6 - size / 2, 6, size, colour)
    sheet.text(words, x + 8, base + 5.9, 70, 7.5)
sheet.north(sheet.scale_bar(m, base, 250) - 6, base, 8)
sheet.text("Seabed and land: GEBCO Compilation Group (2025) GEBCO 2025 Grid, doi:10.5285/37c52e96-24ea-67ce-e063-7086abc05f29, averaged to 1 arc-minute. "
           "The scale is right at the equator. OSGeo Indonesia, made with GRASS and QGIS.", MARGIN, base + 13, wide, 6.5, colour=SOFT, h=8)
sheet.save("12-drowned.png")

"""Build the ready project of Chapter 1 and draw its maps. Run with QGIS's Python, from the repository:

  python-qgis qgis/build_project.py

  sample-data/taritatu_river_map.tif   the finished river map, made by qgis/river_rem.model3
  sample-data/taritatu_stops.fgb       the five stops of the tour
  qgis/first_look.qgz                satellite image, river map and stops, with a bookmark for each stop
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sheet import (DATA, HEAD, HERE, INK, MARGIN, SOFT, Sheet, add, processing, project, river_map, save_project)  # noqa: E402

from qgis.core import (Qgis, QgsBookmark, QgsFeature, QgsField, QgsFields, QgsGeometry, QgsMarkerSymbol,  # noqa: E402
                       QgsPalLayerSettings, QgsPointXY, QgsRasterLayer, QgsRectangle, QgsReferencedRectangle,
                       QgsSingleSymbolRenderer, QgsTextFormat, QgsVectorFileWriter, QgsVectorLayer,
                       QgsVectorLayerSimpleLabeling)
from qgis.PyQt.QtCore import QMetaType  # noqa: E402
from qgis.PyQt.QtGui import QColor, QFont  # noqa: E402

# number, short name, centre in km from the lower left corner of the map
STOPS = [(1, "A long double loop", 9.6, 20.6), (2, "Scroll marks", 14.2, 19.2), (3, "A lake far from the river", 31.6, 14.6),
         (4, "Half water, half land", 25.0, 5.4), (5, "Dry land, still a channel", 24.4, 11.9)]
SIZE = 6.6                                   # km shown around each stop

target = DATA / "taritatu_river_map.tif"
raw = river_map("taritatu")
processing.run("gdal:rastercalculator", {"INPUT_A": raw, "BAND_A": 1, "FORMULA": "numpy.where(numpy.isnan(A), -9999, numpy.round(A*64)/64)", "NO_DATA": -9999,
                                         "RTYPE": 5, "OPTIONS": "COMPRESS=DEFLATE|PREDICTOR=2|ZLEVEL=9|TILED=YES",
                                         "OUTPUT": str(target)})
photo = add(QgsRasterLayer(str(DATA / "taritatu_satellite.tif"), "Satellite, 7 September 2020"))
river = add(QgsRasterLayer(str(target), "River map"), "river_rem.qml")
river.setName("River map")
project.setCrs(river.crs())
X, Y = river.extent().xMinimum(), river.extent().yMinimum()

fields = QgsFields()
fields.append(QgsField("stop", QMetaType.Type.Int))
fields.append(QgsField("name", QMetaType.Type.QString))
options = QgsVectorFileWriter.SaveVectorOptions()
options.driverName = "FlatGeobuf"
writer = QgsVectorFileWriter.create(str(DATA / "taritatu_stops.fgb"), fields, Qgis.WkbType.Point, river.crs(),
                                    project.transformContext(), options)
for n, name, x, y in STOPS:
    f = QgsFeature(fields)
    f.setAttributes([n, name])
    f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(X + x * 1000, Y + y * 1000)))
    writer.addFeature(f)
del writer
stops = add(QgsVectorLayer(str(DATA / "taritatu_stops.fgb"), "Locations", "ogr"))
stops.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple(
    {"name": "circle", "color": "#fffdf6", "outline_color": INK, "outline_width": "0.4", "size": "5.4"})))
s = QgsPalLayerSettings()
s.fieldName = "stop"
s.placement = Qgis.LabelPlacement.OverPoint
t = QgsTextFormat()
t.setFont(QFont(HEAD, weight=QFont.Weight.Bold))
t.setSize(9)
t.setColor(QColor(INK))
s.setFormat(t)
stops.setLabeling(QgsVectorLayerSimpleLabeling(s))
stops.setLabelsEnabled(True)


def around(x, y, size=SIZE):
    half = size * 500
    return X + x * 1000 - half, Y + y * 1000 - half, X + x * 1000 + half, Y + y * 1000 + half


for n, name, x, y in STOPS:
    mark = QgsBookmark()
    mark.setName(f"{n}. {name}")
    mark.setGroup("Five example locations")
    mark.setExtent(QgsReferencedRectangle(QgsRectangle(*around(x, y)), river.crs()))
    project.bookmarkManager().addBookmark(mark)
project.setTitle("Old river channels of the Taritatu")
project.setFilePathStorage(Qgis.FilePathType.Relative)
project.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(river.extent(), river.crs()))
project.layerTreeRoot().findLayer(river.id()).setItemVisibilityChecked(False)      # start with the satellite only
save_project(HERE / "first_look.qgz")

CREDIT = ("Height: GEM-15 v1.1, this dataset is produced by Google, CC BY 4.0. Image: contains modified Copernicus Sentinel "
          "data 2020. OSGeo Indonesia, drawn in QGIS.")


def key(sheet, x, y):
    for i, (c, words, w) in enumerate([("#0a1a2b", "no data, mostly water", 41), ("#1f6f8b", "lower than the banks", 39),
                                       ("#f3ecd2", "as high", 21), ("#b9734a", "higher", 20)]):
        sheet.box(x, y, 6, 3.2, c, "solid")
        sheet.text(words, x + 8, y - 0.3, w, 7.5)
        x += w


# 1. The whole area twice
W = 200
wide = W - 2 * MARGIN
box = (X + 200, Y + 600, X + 37600, Y + 28400)
high = wide * 27.8 / 37.4
top = MARGIN + 24
second = top + high + 11
base = second + high + 10
sheet = Sheet(W, base + 13 + MARGIN)
sheet.text("Satellite image and river map", MARGIN, MARGIN - 2, 200, 22, HEAD, True, h=10)
sheet.text("The Taritatu in the Mamberamo basin, Papua", MARGIN, MARGIN + 9, 150, 10, HEAD, colour=SOFT, italic=True, h=6)
sheet.locator((139.17, -3.37), W - MARGIN - 40, MARGIN - 1, 40)
for yy, letter, title, layers in ((top, "a", "Satellite image", [stops, photo]),
                                  (second, "b", "River map", [stops, river])):
    sheet.text(letter, MARGIN, yy - 6, 5, 10, HEAD, True)
    sheet.text(title, MARGIN + 5, yy - 5.8, 80, 9)
    m = sheet.map(layers, box, MARGIN, yy, wide, degrees=0.05)
key(sheet, MARGIN, base)
sheet.north(sheet.scale_bar(m, base, 2.5) - 6, base, 8)
sheet.text(CREDIT, MARGIN, base + 8.5, 120, 6.5, colour=SOFT, h=8)
sheet.save("01-two-views.png")

# 2. The five stops
W, gap = 200, 4
each = (W - 2 * MARGIN - 4 * gap) / 5
top = MARGIN + 21
base = top + 2 * each + gap + 5
sheet = Sheet(W, base + 13 + MARGIN)
sheet.text("Five example locations", MARGIN, MARGIN - 2, 150, 18, HEAD, True, h=9)
for i, (n, name, x, y) in enumerate(STOPS):
    left = MARGIN + i * (each + gap)
    sheet.text(str(n), left, MARGIN + 11.2, 5, 11, HEAD, True)
    sheet.text(name, left + 5, MARGIN + 11.6, each - 5, 7.5, h=9)
    sheet.map([photo], around(x, y), left, top, each)
    m = sheet.map([river], around(x, y), left, top + each + gap, each)
key(sheet, MARGIN, base)
sheet.north(sheet.scale_bar(m, base, 1) - 6, base, 8)
sheet.text(CREDIT, MARGIN, base + 8.5, 120, 6.5, colour=SOFT, h=8)
sheet.save("01-five-locations.png")

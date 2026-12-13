"""Draw the maps of Chapter 6 in QGIS, from the sample data, the river map model and old_channels.gpkg:

  python-qgis qgis/draw_figures.py
"""
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sheet import BODY, DATA, HEAD, HERE, INK, LANG, MARGIN, OUT, SOFT, Sheet, add, app, project, river_map, shade  # noqa: E402

from qgis.core import (Qgis, QgsFeature, QgsLineSymbol, QgsPalettedRasterRenderer, QgsPalLayerSettings,  # noqa: E402
                       QgsRasterLayer, QgsSingleSymbolRenderer, QgsTextBufferSettings,  # noqa: E402
                       QgsTextFormat, QgsVectorLayer, QgsVectorLayerSimpleLabeling)
from qgis.gui import QgsAttributeForm, QgsGui  # noqa: E402
from qgis.PyQt.QtCore import QRect, QSize, Qt  # noqa: E402
from qgis.PyQt.QtGui import QColor, QFont, QImage, QPainter, QPen  # noqa: E402

rem = river_map("taritatu")
colour = add(QgsRasterLayer(rem, "River map"), "river_rem.qml")
paper = add(QgsRasterLayer(rem, "Paper"), "river_rem_paper.qml")
relief = shade(add(QgsRasterLayer(str(DATA / "taritatu_dtm.tif"), "Relief")))
photo = add(QgsRasterLayer(str(DATA / "taritatu_satellite.tif"), "Satellite"))
example = add(QgsVectorLayer(f"{HERE / 'old_channels.gpkg'}|layername=taritatu_example", "Channels", "ogr"))
project.setCrs(example.crs())
X, Y = colour.extent().xMinimum(), colour.extent().yMinimum()


def km(west, south, east, north):
    return X + west * 1000, Y + south * 1000, X + east * 1000, Y + north * 1000


def label(layer, size, words="if(\"steps_back\" = 0, '', \"name\")"):
    s = QgsPalLayerSettings()
    s.fieldName, s.isExpression = words, True
    s.placement = Qgis.LabelPlacement.Horizontal
    s.placementSettings().setAllowDegradedPlacement(True)
    s.placementSettings().setOverlapHandling(Qgis.LabelOverlapHandling.AllowOverlapIfRequired)
    f = QgsTextFormat()
    f.setFont(QFont(HEAD, weight=QFont.Weight.Bold))
    f.setSize(size)
    f.setColor(QColor(INK))
    b = QgsTextBufferSettings()
    b.setEnabled(True)
    b.setSize(0.8)
    b.setColor(QColor("#fffdf6"))
    f.setBuffer(b)
    s.setFormat(f)
    layer.setLabeling(QgsVectorLayerSimpleLabeling(s))
    layer.setLabelsEnabled(True)


CREDIT = "Height: GEM-15 v1.1, this dataset is produced by Google, CC BY 4.0."
SENTINEL = " Image: contains modified Copernicus Sentinel data 2020."

# 1. The finished map
label(example, 9)
W = 240
wide = W - 2 * MARGIN
box = km(0.2, 0.6, 37.6, 28.4)
high = wide * 27.8 / 37.4
top = MARGIN + 19
base = top + high + 11
s = Sheet(W, base + 30 + MARGIN)
s.text("Old channels of the Taritatu", MARGIN, MARGIN - 2, 200, 25, HEAD, True, h=11)
s.text("Mamberamo basin, Papua. Coloured by the order in which the river left them.", MARGIN, MARGIN + 10, 200, 10,
       HEAD, colour=SOFT, italic=True, h=6)
main = s.map([example, relief, paper], box, MARGIN, top, wide, degrees=0.05)
s.text("Order", MARGIN, base, 60, 9, HEAD, True)
for i, (c, words) in enumerate([("#a9d3dc", "Today's river"), ("#e2a24a", "1 step back, or more"),
                                ("#c4553a", "2 steps back, or more"), ("#6d8f56", "3 steps back, or more"),
                                ("#b9a98a", "Order not known")]):
    x, y = MARGIN + (i // 3) * (53 if LANG == "id" else 49), base + 7 + (i % 3) * 5.5
    s.ribbon(x, y, 10, c)
    s.text(words, x + 12.5, y - 0.3, 39, 8)
x0, each = (MARGIN + 107, 25) if LANG == "id" else (MARGIN + 100, 24)
s.text("How sure", x0, base, 40, 9, HEAD, True)
for i, (edge, words) in enumerate([("solid", "Clear"), ("2.2;1.1", "Likely"), ("0.45;1", "Guess")]):
    s.ribbon(x0 + i * each, base + 7, 9, "#eadcbc", edge)
    s.text(words, x0 + i * each + 11, base + 6.7, 13, 8)
s.text("A channel that stops at another is the older one.", x0, base + 13.2, 75, 8, colour=SOFT, italic=True, font=HEAD)
s.north(s.scale_bar(main, base + 3, 1) - 6, base, 9)
s.locator((139.17, -3.37), W - MARGIN - 38, MARGIN - 1, 38)
s.text(CREDIT + " Pale blue-grey: no data, mostly water. One example tracing, not checked in the field. "
       "OSGeo Indonesia, drawn in QGIS.", MARGIN, base + 25, 150, 6.5, colour=SOFT, h=8)
s.save("06-fisk.png")

# 1b. What the satellites saw between 1984 and 2021
change = add(QgsRasterLayer(str(DATA / "taritatu_change.tif"), "Change"))
CHANGE = [(1, "#4f86a6", "water in both periods"), (2, "#c4553a", "land that became water"), (3, "#e9b84c", "water that became land")]
change.setRenderer(QgsPalettedRasterRenderer(change.dataProvider(), 1, [QgsPalettedRasterRenderer.Class(v, QColor(c), t)
                                                                        for v, c, t in CHANGE]))
label(example, 10, "if(\"name\" IN ('E', 'F', 'G', 'I', 'J', 'K', 'R', 'U'), \"name\", '')")
plain = QgsLineSymbol.createSimple({"color": "0,0,0,0", "width": "0.1"})
coloured = example.renderer().clone()
example.setRenderer(QgsSingleSymbolRenderer(plain))
W = 200
wide = W - 2 * MARGIN
high = wide * 27.8 / 37.4
top = MARGIN + 17
base = top + high + 10
s = Sheet(W, base + 13 + MARGIN)
s.text("Changes of the river channel", MARGIN, MARGIN - 2, 120, 20, HEAD, True, h=10)
s.text("The Taritatu from 1984 to 2021", MARGIN, MARGIN + 8, 150, 9.5, HEAD, colour=SOFT, italic=True, h=6)
m = s.map([example, change, paper], box, MARGIN, top, wide, degrees=0.05)
for i, (_, c, words) in enumerate(CHANGE):
    s.box(MARGIN + i * 44, base, 6, 3.2, c, "solid")
    s.text(words, MARGIN + i * 44 + 8, base - 0.3, 36, 7.5)
s.north(s.scale_bar(m, base, 2) - 6, base, 8)
s.text("Water: EC JRC/Google, Global Surface Water v1.4. " + CREDIT + " OSGeo Indonesia, drawn in QGIS.", MARGIN, base + 8.5, 120, 6.5,
       colour=SOFT, h=8)
s.save("06-change.png")
example.setRenderer(coloured)

# 2. Who cuts whom: the same place three times
label(example, 13, "if(\"name\" IN ('H', 'I', 'J'), \"name\", '')")
W, gap = 200, 6
each = (W - 2 * MARGIN - 2 * gap) / 3
cut = km(9.9, 5.8, 16.1, 13.6)
high = each * 7.8 / 6.2
y = MARGIN + 17 + high + 5
s = Sheet(W, y + 13 + MARGIN)
s.text("Relative age of three channels", MARGIN, MARGIN - 2, 150, 18, HEAD, True, h=9)
for i, (layers, title) in enumerate([([colour], "River map"), ([photo], "Satellite, 7 September 2020"),
                                     ([example, relief, paper], "Traced")]):
    x = MARGIN + i * (each + gap)
    s.text("abc"[i], x, MARGIN + 11, 5, 10, HEAD, True)
    s.text(title, x + 5, MARGIN + 11.2, each, 9)
    m = s.map(layers, cut, x, MARGIN + 17, each)
s.north(s.scale_bar(m, y, 1) - 6, y, 8)
s.text("Dark in (a) is no data, mostly water. " + CREDIT + SENTINEL, MARGIN, y + 8.5, 120, 6.5, colour=SOFT, h=8)
for i, (c, words) in enumerate([("#10344d", "lower than the banks"), ("#f3ecd2", "as high"), ("#b9734a", "higher")]):
    x = MARGIN + (0, 39, 60)[i]
    s.box(x, y, 6, 3.2, c, "solid")
    s.text(words, x + 8, y - 0.3, 32, 7.5)
s.save("06-cut.png")

if LANG != "en":                                             # the form itself is in English in both languages
    shutil.copy(HERE.parent / "en" / "images" / "06-form.png", OUT)
    sys.exit()

# 3. The form, as QGIS builds it from the layer. A copy, so that the file for readers stays as it is.
QgsGui.editorWidgetRegistry().initEditors()
copy = Path(tempfile.mkdtemp()) / "old_channels.gpkg"
shutil.copy(HERE / "old_channels.gpkg", copy)
blank = add(QgsVectorLayer(f"{copy}|layername=taritatu_channels", "taritatu_channels", "ogr"))
blank.startEditing()
feature = QgsFeature(blank.fields())
for field, value in (("name", "I"), ("steps_back", 2), ("certainty", "clear"), ("evidence", "water"),
                     ("note", "The upper ends stop at H")):
    feature[field] = value
form = QgsAttributeForm(blank, feature)
form.resize(QSize(470, 245))
app.processEvents()
zoom, pad, bar = 2, 28, 30
image = QImage((470 + 2 * pad) * zoom, (245 + 2 * pad + bar) * zoom, QImage.Format.Format_RGB32)
image.setDevicePixelRatio(zoom)
image.fill(QColor("#fbf8f0"))
p = QPainter(image)
p.setRenderHint(QPainter.RenderHint.Antialiasing)
frame = QRect(pad, pad, 470, 245 + bar)
p.fillRect(frame, QColor("#e3ddd0"))
p.setPen(QColor(INK))
p.setFont(QFont(BODY, 9))
p.drawText(QRect(pad + 12, pad, 440, bar), Qt.AlignmentFlag.AlignVCenter, "taritatu_channels - Feature Attributes")
p.translate(pad, pad + bar)
form.render(p)
p.resetTransform()
p.setPen(QPen(QColor("#a89c8c"), 1))
p.drawRect(frame)
p.end()
print("06-form.png", image.save(str(OUT / "06-form.png")))
blank.rollBack()

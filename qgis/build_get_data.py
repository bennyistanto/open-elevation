"""Build the ready project of Chapter 3 and draw its maps. Run with QGIS's Python, from the repository, after the
Barito ground height has been clipped as in the chapter:

  python-qgis qgis/build_get_data.py temp/barito_dtm.tif

  qgis/get_data.qgz       OpenStreetMap background and the tile map of Indonesia (sample-data/indonesia_tiles.fgb)
"""
import sys
import tempfile
from pathlib import Path

clipped = str(Path(sys.argv[1]).resolve())
sys.path.insert(0, str(Path(__file__).resolve().parent))
from sheet import (BODY, DATA, HEAD, HERE, INK, MARGIN, SOFT, Sheet, add, processing, project, shade, save_project)  # noqa: E402

from qgis.core import (Qgis, QgsApplication, QgsColorRampShader, QgsCoordinateReferenceSystem, QgsFeature,  # noqa: E402
                       QgsFillSymbol, QgsGeometry, QgsLineSymbol, QgsMarkerLineSymbolLayer, QgsMarkerSymbol, QgsPalLayerSettings,
                       QgsPointXY, QgsProcessingModelAlgorithm, QgsProperty, QgsRasterLayer, QgsRasterShader, QgsRectangle, QgsReferencedRectangle,
                       QgsRuleBasedRenderer, QgsSingleBandPseudoColorRenderer, QgsSingleSymbolRenderer, QgsTextFormat,
                       QgsVectorLayer, QgsVectorLayerSimpleLabeling)
from qgis.PyQt.QtGui import QColor, QFont  # noqa: E402

CLASSES = [("\"gem15_land\" >= 95", "95 to 100%", "#8fbfae"), ("\"gem15_land\" >= 80 AND \"gem15_land\" < 95", "80 to 94%", "#f0e2b6"),
           ("\"gem15_land\" >= 50 AND \"gem15_land\" < 80", "50 to 79%", "#e2a24a"), ("\"gem15_land\" < 50", "below 50%", "#c4553a")]


def paint(layer, alpha):
    root = QgsRuleBasedRenderer.Rule(None)
    for rule, words, colour in CLASSES:
        c = QColor(colour)
        c.setAlpha(alpha)
        symbol = QgsFillSymbol.createSimple({"color": c.name(QColor.NameFormat.HexArgb), "outline_color": "#fbf8f0" if alpha == 255 else "#75695f",
                                             "outline_width": "0.2"})
        symbol.symbolLayer(0).setFillColor(c)
        root.appendChild(QgsRuleBasedRenderer.Rule(symbol, filterExp=rule, label=words))
    layer.setRenderer(QgsRuleBasedRenderer(root))


# The project
project.setCrs(QgsCoordinateReferenceSystem("EPSG:3857"))
base = add(QgsRasterLayer("type=xyz&url=https://tile.openstreetmap.org/{z}/{x}/{y}.png&zmin=0&zmax=19", "OpenStreetMap", "wms"))
tiles = add(QgsVectorLayer(str(DATA / "indonesia_tiles.fgb"), "Height data, 1-degree squares", "ogr"))
paint(tiles, 90)
for field, alias in (("tile", "Square"), ("gem15_dtm", "GEM-15 ground height"), ("gem15_dsm", "GEM-15 surface height"),
                     ("copernicus", "Copernicus surface height"), ("gem15_land", "Land with a GEM-15 height (%)")):
    tiles.setFieldAlias(tiles.fields().indexOf(field), alias)
tiles.setDisplayExpression("\"tile\"")
s = QgsPalLayerSettings()
s.fieldName = "tile"
s.scaleVisibility = True
s.minimumScale = 8000000
t = QgsTextFormat()
t.setFont(QFont(BODY))
t.setSize(8)
t.setColor(QColor(INK))
s.setFormat(t)
tiles.setLabeling(QgsVectorLayerSimpleLabeling(s))
tiles.setLabelsEnabled(True)
project.setTitle("Downloading elevation data")
project.setFilePathStorage(Qgis.FilePathType.Relative)
project.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(
    QgsRectangle(95, -11, 141, 6), QgsCoordinateReferenceSystem("EPSG:4326")))
save_project(HERE / "get_data.qgz")

# 1. Where GEM-15 has data
tiles.setLabelsEnabled(False)
paint(tiles, 255)
world = QgsVectorLayer(f"{QgsApplication.pkgDataPath()}/resources/data/world_map.gpkg|layername=countries", "world", "ogr")
world.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple(
    {"style": "no", "outline_color": INK, "outline_width": "0.25"})))
project.addMapLayer(world, False)
spots = QgsVectorLayer("Point?crs=EPSG:4326&field=name:string", "areas", "memory")
for name, x, y in (("Taritatu", 139.17, -3.37), ("Bengawan Solo", 111.95, -7.13), ("Barito", 114.815, -1.8)):
    f = QgsFeature(spots.fields())
    f["name"] = name
    f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(x, y)))
    spots.dataProvider().addFeature(f)
spots.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple(
    {"name": "circle", "color": "#fffdf6", "outline_color": INK, "outline_width": "0.5", "size": "3"})))
s = QgsPalLayerSettings()
s.fieldName = "name"
s.placement = Qgis.LabelPlacement.OverPoint
s.quadOffset = Qgis.LabelQuadrantPosition.Right
s.xOffset, s.offsetUnits = 2.6, Qgis.RenderUnit.Millimeters
east = s.dataDefinedProperties()                              # near the right edge the name goes to the left of the circle
east.setProperty(QgsPalLayerSettings.Property.OffsetQuad, QgsProperty.fromExpression("if($x > 135, 3, 5)"))
east.setProperty(QgsPalLayerSettings.Property.OffsetXY, QgsProperty.fromExpression("if($x > 135, '-2.6,0', '2.6,0')"))
s.setDataDefinedProperties(east)
t = QgsTextFormat()
t.setFont(QFont(HEAD, weight=QFont.Weight.Bold))
t.setSize(9.5)
t.setColor(QColor(INK))
b = t.buffer()
b.setEnabled(True)
b.setSize(0.9)
b.setColor(QColor("#fffdf6"))
t.setBuffer(b)
s.setFormat(t)
spots.setLabeling(QgsVectorLayerSimpleLabeling(s))
spots.setLabelsEnabled(True)
project.addMapLayer(spots, False)

W = 200
wide = W - 2 * MARGIN
area = (94.5, -11.5, 141.5, 6.5)
high = wide * 18 / 47
top = MARGIN + 19
base_y = top + high + 11
sheet = Sheet(W, base_y + 17 + MARGIN)
sheet.text("Coverage of GEM-15 ground heights", MARGIN, MARGIN - 2, 200, 22, HEAD, True, h=10)
sheet.text("Share of the land in each square that has a ground height", MARGIN, MARGIN + 9, 200, 10, HEAD, colour=SOFT,
           italic=True, h=6)
wgs = QgsCoordinateReferenceSystem("EPSG:4326")
m = sheet.map([spots, world, tiles], area, MARGIN, top, wide, degrees=10, crs=wgs)
m.setBackgroundColor(QColor("#e4ecea"))
m.grids().grid(0).setAnnotationPrecision(0)
for i, (_, words, colour) in enumerate(CLASSES):
    x = MARGIN + i * 33
    sheet.box(x, base_y, 6, 3.2, colour, "solid")
    sheet.text(words, x + 8, base_y - 0.3, 24, 7.5)
sheet.north(W - MARGIN - 4, base_y - 1, 8)
sheet.text("Measured from a coarse copy of the data (about 1 km), December 2026. Lakes and wide rivers count as empty. One square is "
           "1 degree, about 111 km. GEM-15 v1.1, this dataset is produced by Google, CC BY 4.0. Land from Copernicus DEM. "
           "Coastlines: the world map in QGIS. OSGeo Indonesia, drawn in QGIS.", MARGIN, base_y + 8.5, 150, 6.5, colour=SOFT, h=11)
sheet.save("03-tiles.png")

# 2. A river nobody prepared: the Barito at Buntok
ground = add(QgsRasterLayer(clipped, "Ground height"))
ramp = QgsColorRampShader(4, 28, None, Qgis.ShaderInterpolationMethod.Linear)
HEIGHTS = [(4, "#56756a"), (6, "#8fa885"), (8, "#d6d3a6"), (12, "#d9b27c"), (18, "#a8714c"), (28, "#6e4536")]
ramp.setColorRampItemList([QgsColorRampShader.ColorRampItem(v, QColor(c), str(v)) for v, c in HEIGHTS])
shader = QgsRasterShader()
shader.setRasterShaderFunction(ramp)
ground.setRenderer(QgsSingleBandPseudoColorRenderer(ground.dataProvider(), 1, shader))
line = add(QgsVectorLayer(str(DATA / "barito_river.fgb"), "Barito", "ogr"))
symbol = QgsLineSymbol.createSimple({"color": "#c4553a", "width": "0.45"})
dots = QgsMarkerLineSymbolLayer(False)
dots.setPlacements(Qgis.MarkerLinePlacement.Vertex)
dots.setSubSymbol(QgsMarkerSymbol.createSimple({"name": "circle", "size": "1.5", "color": "#fffdf6", "outline_color": "#c4553a",
                                                "outline_width": "0.3"}))
symbol.appendSymbolLayer(dots)
line.setRenderer(QgsSingleSymbolRenderer(symbol))
model = QgsProcessingModelAlgorithm()
model.fromFile(str(HERE / "river_rem.model3"))
rem = processing.run(model.create(), {"dtm": clipped, "river": line, "spacing": 250, "radius": 400, "power": 3,
                                      "rem": str(Path(tempfile.mkdtemp()) / "barito_rem.tif")})["rem"]
river = add(QgsRasterLayer(rem, "River map"), "river_rem.qml")

W, gap = 200, 9
each = (W - 2 * MARGIN - gap) / 2
e = ground.extent()
inner = 100
high = each * (e.height() - 2 * inner) / (e.width() - 2 * inner)
top = MARGIN + 25
base_y = top + high + 11
sheet = Sheet(W, base_y + 13 + MARGIN)
sheet.text("Ground height and river map", MARGIN, MARGIN - 2, 132, 19, HEAD, True, h=10)
sheet.text("The Barito at Buntok, Central Kalimantan", MARGIN, MARGIN + 9, 150, 10, HEAD, colour=SOFT, italic=True, h=6)
sheet.locator((114.815, -1.8), W - MARGIN - 40, MARGIN - 1, 40)
for x, letter, title, layers in ((MARGIN, "a", "Ground height, and the river line you draw", [line, ground]),
                                 (MARGIN + each + gap, "b", "The river map", [river])):
    sheet.text(letter, x, top - 6, 5, 10, HEAD, True)
    sheet.text(title, x + 5, top - 5.8, each, 9)
    m = sheet.map(layers, (e.xMinimum() + inner, e.yMinimum() + inner, e.xMaximum() - inner, e.yMaximum() - inner), x, top, each,
                  degrees=0.05, crs=ground.crs())
    m.setBackgroundColor(QColor("#fffdf6"))
    if letter == "b":
        show = type(m.grids().grid(0)).DisplayMode.HideAll
        m.grids().grid(0).setAnnotationDisplay(show, type(m.grids().grid(0)).BorderSide.Left)
    x0 = x
    if letter == "a":
        for (v, c), w in zip(HEIGHTS[:-1], (15, 15, 15, 16, 16)):
            sheet.box(x0, base_y, 5, 3.2, c, "solid")
            sheet.text(f"{v} m", x0 + 6.5, base_y - 0.3, 12, 7.5)
            x0 += w
    else:
        for c, words, w in (("#1f6f8b", "lower than the banks", 36), ("#f3ecd2", "as high", 20), ("#b9734a", "higher", 18)):
            sheet.box(x0, base_y, 5, 3.2, c, "solid")
            sheet.text(words, x0 + 6.5, base_y - 0.3, w, 7.5)
            x0 += w
sheet.scale_bar(m, base_y + 7, 2)
sheet.text("White in (a) and almost black in (b): no data, mostly water. North is up. GEM-15 v1.1, this dataset is produced by "
           "Google, CC BY 4.0. OSGeo Indonesia, drawn in QGIS.", MARGIN, base_y + 8.5, 120, 6.5, colour=SOFT, h=8)
sheet.save("03-barito.png")

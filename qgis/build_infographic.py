"""Build the free-style infographic of Chapter 14 in QGIS: the project qgis/infographic.qgz with its A3 layout,
a PNG of the layout for the chapter, and an SVG for the finishing in Inkscape.

  python-qgis qgis/build_infographic.py [folder for the SVG]

Everything here can be done by hand in the QGIS window; the chapter gives the same steps. The notes with curved
arrows are added afterwards in Inkscape (see qgis/finish_infographic.py).
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sheet import DATA, HERE, LANG, OUT, add, app, project, save_project, say  # noqa: E402

from qgis.core import (Qgis, QgsCategorizedSymbolRenderer, QgsColorRampShader, QgsCoordinateReferenceSystem,  # noqa: E402
                       QgsDropShadowEffect, QgsEffectStack, QgsExpressionContextUtils, QgsFeature, QgsFillSymbol,
                       QgsGeometry, QgsGradientColorRamp, QgsGradientFillSymbolLayer, QgsGraduatedSymbolRenderer,
                       QgsHillshadeRenderer, QgsLayoutExporter, QgsLayoutItemElevationProfile, QgsLayoutItemLabel,
                       QgsLabelLineSettings, QgsLayoutItemChart, QgsLayoutItemMap, QgsLayoutItemPicture,
                       QgsLayoutItemPolyline, QgsLayoutPoint, QgsLayoutItemScaleBar, QgsLayoutUtils, QgsMargins, QgsMarkerLineSymbolLayer,
                       QgsPlotRenderContext, QgsProperty, QgsRuleBasedLabeling, QgsSymbolLayer, QgsBarChartPlot,
                       QgsLayoutItemShape, QgsLayoutSize, QgsLineSymbol, QgsMarkerSymbol, QgsPalettedRasterRenderer,
                       QgsPalLayerSettings, QgsPointXY, QgsPrintLayout, QgsProfileRequest, QgsRasterLayer, QgsRasterShader,
                       QgsRendererCategory, QgsRendererRange, QgsRectangle, QgsRuleBasedRenderer,
                       QgsShapeburstFillSymbolLayer, QgsSimpleLineSymbolLayer, QgsSingleBandPseudoColorRenderer,
                       QgsSingleSymbolRenderer, QgsTextBufferSettings, QgsTextFormat, QgsUnitTypes, QgsVectorLayer,
                       QgsVectorLayerSimpleLabeling)
from qgis.PyQt.QtCore import QPointF, QRectF, QSizeF, Qt  # noqa: E402
import numpy as np  # noqa: E402
from qgis.PyQt.QtGui import QColor, QFont, QPainter, QPolygonF  # noqa: E402

W, H, M = 420, 297, 14
INK, GREY, PALE, RIVER = "#2e2b28", "#77726b", "#a7a29a", "#2f6d8c"
GOTHIC, SERIF = "Century Gothic", "Georgia"
AGE = {0: "#a9d3dc", 1: "#e2a24a", 2: "#c4553a", 3: "#6d8f56", -1: "#b9a98a"}     # Chapter 6 order colours
MISS = [(-99, -2, "#2c7bb6", "over 2 m lower"), (-2, -1, "#8fbfdc", "1 to 2 m lower"),
        (-1, 1, "#b0aaa0", "within 1 m"), (1, 2, "#f0a868", "1 to 2 m higher"), (2, 99, "#d7601e", "over 2 m higher")]
svg_folder = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp())
STRAIGHT = HERE.parent / "output"                                         # the strip saved by the notebook of Chapter 7
assert (STRAIGHT / "taritatu_straight.tif").exists(), "run en/07-cross-sections.ipynb first: it saves the straight strip"


def num(x, places=0):
    """A number in the words of the page: 4.7 in English, 4,7 in Indonesian."""
    s = f"{x:,.{places}f}"
    return s if LANG == "en" else s.translate(str.maketrans(",.", ".,"))

# ---------------------------------------------------------------- 1. the layers
# Small holes in the river map and the ground (squares the height model left empty) would print as blank squares.
# Fill nodata closes holes up to 50 cells (750 m) across from the cells around; the large empty areas in the hills
# stay empty, because filling them would only invent streaks. The filled copies sit next to the project.
import processing  # noqa: E402
for name, out in (("taritatu_river_map", "infographic_rem.tif"), ("taritatu_dtm", "infographic_ground.tif")):
    processing.run("gdal:fillnodata", {"INPUT": str(DATA / f"{name}.tif"), "BAND": 1, "DISTANCE": 50, "ITERATIONS": 0,
                                       "OPTIONS": "COMPRESS=DEFLATE|PREDICTOR=3", "OUTPUT": str(HERE / out)})
rem = add(QgsRasterLayer(str(HERE / "infographic_rem.tif"), "river map, filled"))
dtm = add(QgsRasterLayer(str(DATA / "taritatu_dtm.tif"), "taritatu_dtm"))
dsm = add(QgsRasterLayer(str(DATA / "taritatu_dsm.tif"), "taritatu_dsm"))
for name in ("gedtm", "copdem", "landcover"):
    add(QgsRasterLayer(str(DATA / f"taritatu_{name}.tif"), f"taritatu_{name}"))
water = add(QgsRasterLayer(str(DATA / "taritatu_landcover.tif"), "water"))
# Relief from the filled ground, with heights above 90 m bent smoothly towards 110 m: the plain is lower, and the
# mountains in the south-west fade to a quiet surface. A hard cut at 90 m would draw a crease along the foot of the
# hills; this curve has the same slope as the ground where it starts, so there is none.
# This is the Raster Calculator with "Create on-the-fly raster" ticked.
from qgis.core import QgsRasterDataProvider  # noqa: E402
v = QgsRasterDataProvider.VirtualRasterParameters()
v.crs, v.extent, v.width, v.height = dtm.crs(), dtm.extent(), dtm.width(), dtm.height()
v.formula = ('("infographic_ground@1" < 90) * "infographic_ground@1" + '
             '("infographic_ground@1" >= 90) * (90 + 20 * ("infographic_ground@1" - 90) / ("infographic_ground@1" - 70))')
source = QgsRasterDataProvider.VirtualRasterInputLayers()
source.name, source.provider, source.uri = "infographic_ground", "gdal", str(HERE / "infographic_ground.tif")
v.rInputLayers = [source]
relief = add(QgsRasterLayer(QgsRasterDataProvider.encodeVirtualRasterProviderUri(v), "relief", "virtualraster"))
channels = add(QgsVectorLayer(f"{HERE / 'old_channels.gpkg'}|layername=taritatu_example", "channels", "ogr"))
project.setCrs(rem.crs())

# The river belt stays clear and the land beyond it fades, so the eye stays on the channels and the small maps stand on
# white. Burn the channels into 50 m cells (Rasterize), measure every cell's distance to them (Proximity), and blur
# that distance so the edge of the belt is round rather than the bumps of a buffer (Gaussian blur). Styled below:
# clear within CLEAR m of a channel, then over the next SOFT m it turns white until only a quarter of the map shows.
CLEAR, SOFT, BLUR = 800, 1500, 48
e = rem.extent()
area = f"{e.xMinimum()},{e.xMaximum()},{e.yMinimum()},{e.yMaximum()} [{rem.crs().authid()}]"
processing.run("gdal:rasterize", {"INPUT": channels, "BURN": 1, "UNITS": 1, "WIDTH": 50, "HEIGHT": 50, "EXTENT": area,
                                  "INIT": 0, "DATA_TYPE": 0, "OUTPUT": str(HERE / "infographic_lines.tif")})
processing.run("gdal:proximity", {"INPUT": str(HERE / "infographic_lines.tif"), "BAND": 1, "VALUES": "1", "UNITS": 0,
                                  "NODATA": -1, "DATA_TYPE": 5, "OUTPUT": str(HERE / "infographic_distance.tif")})
processing.run("native:rastergaussianblur", {"INPUT": str(HERE / "infographic_distance.tif"), "BAND": 1, "RADIUS": BLUR,
                                             "OUTPUT": str(HERE / "infographic_belt.tif")})
belt = add(QgsRasterLayer(str(HERE / "infographic_belt.tif"), "belt fade"))

# The river map in pale paper colours: low ground cool and green-grey, the banks and above warm and light
def pale(layer):
    ramp = QgsColorRampShader(-5, 5, None, QgsColorRampShader.Type.Interpolated)
    ramp.setColorRampItemList([QgsColorRampShader.ColorRampItem(v, QColor(c), str(v)) for v, c in
                               ((-5, "#bfd0cc"), (-2, "#d9e0d6"), (0, "#ece9e0"), (2, "#f0ece4"), (5, "#f3f0ea"))])
    ramp.setClip(False)
    shader = QgsRasterShader()
    shader.setRasterShaderFunction(ramp)
    layer.setRenderer(QgsSingleBandPseudoColorRenderer(layer.dataProvider(), 1, shader))


# Relief: hillshade lit from several directions at once, multiplied over the colours
def hillshade(layer):
    shade = QgsHillshadeRenderer(layer.dataProvider(), 1, 315, 45)
    shade.setMultiDirectional(True)
    shade.setZFactor(14)
    layer.setRenderer(shade)
    layer.setBlendMode(QPainter.CompositionMode.CompositionMode_Multiply)
    layer.setOpacity(0.4)


pale(rem)
hillshade(relief)

# Water from WorldCover (class 80) in pale blue-grey, everything else see-through
WATER = "#c3d6de"
water.setRenderer(QgsPalettedRasterRenderer(water.dataProvider(), 1, [QgsPalettedRasterRenderer.Class(80, QColor(WATER), "water")]))

# The belt fade: white, see-through up to CLEAR m from a channel, then easing to 75% white at CLEAR + SOFT and beyond
ramp = QgsColorRampShader(CLEAR, CLEAR + SOFT, None, QgsColorRampShader.Type.Interpolated)
ramp.setColorRampItemList([QgsColorRampShader.ColorRampItem(CLEAR + t * SOFT, QColor(255, 255, 255, round(191 * t * t * (3 - 2 * t))),
                                                            f"{CLEAR + t * SOFT:.0f} m") for t in (0, 0.25, 0.5, 0.75, 1)])
ramp.setClip(False)
shader = QgsRasterShader()
shader.setRasterShaderFunction(ramp)
belt.setRenderer(QgsSingleBandPseudoColorRenderer(belt.dataProvider(), 1, shader))

# The channels: thin lines in the order colours, lifted off the map by a soft shadow and a white casing
def channel_symbol(colour, width, dashed=False, river=False):
    casing = QgsSimpleLineSymbolLayer(QColor("white"), width + 0.5)
    casing.setPenCapStyle(Qt.PenCapStyle.RoundCap)
    shadow = QgsDropShadowEffect()
    shadow.setColor(QColor(INK))
    shadow.setOffsetDistance(0)
    shadow.setBlurLevel(4)
    shadow.setOpacity(0.35)
    stack = QgsEffectStack()
    stack.appendEffect(shadow)
    from qgis.core import QgsDrawSourceEffect
    stack.appendEffect(QgsDrawSourceEffect())
    casing.setPaintEffect(stack)
    layers = [casing]
    if river:
        bank = QgsSimpleLineSymbolLayer(QColor(RIVER), width + 0.25)
        bank.setPenCapStyle(Qt.PenCapStyle.RoundCap)
        layers.append(bank)
    line = QgsSimpleLineSymbolLayer(QColor(colour), width - (0.2 if river else 0))
    line.setPenCapStyle(Qt.PenCapStyle.RoundCap)
    if dashed:
        line.setUseCustomDashPattern(True)
        line.setCustomDashVector([2.5, 1.6])
    layers.append(line)
    return QgsLineSymbol(layers)


SIZES = {0: 0.85, 1: 0.62, 2: 0.62, 3: 0.62, -1: 0.42}
from qgis.core import QgsFeatureRequest  # noqa: E402


def by_age(scale=1.0):
    categories = [QgsRendererCategory(age, channel_symbol(AGE[age], SIZES[age] * scale, age == -1, age == 0), str(age))
                  for age in (3, 2, 1, -1, 0)]
    cat = QgsCategorizedSymbolRenderer("steps_back", categories)
    cat.setOrderByEnabled(True)
    cat.setOrderBy(QgsFeatureRequest.OrderBy([QgsFeatureRequest.OrderByClause(
        "if(\"steps_back\" = -1, 9, \"steps_back\")", False)]))       # oldest first, today's river last (on top)
    return cat


channels.setRenderer(by_age())

# Channel names in their own colour; today's river carries no letter
labels = QgsPalLayerSettings()
labels.fieldName, labels.isExpression = "name", False
labels.placement = Qgis.LabelPlacement.Horizontal
fmt = QgsTextFormat()
face = QFont(SERIF, weight=QFont.Weight.Bold)
face.setItalic(True)
fmt.setFont(face)
fmt.setSize(8)
fmt.setColor(QColor(GREY))
fmt.dataDefinedProperties()
buffer = QgsTextBufferSettings()
buffer.setEnabled(True)
buffer.setSize(0.9)
buffer.setColor(QColor("white"))
fmt.setBuffer(buffer)
labels.setFormat(fmt)
from qgis.core import QgsPalLayerSettings as P  # noqa: E402
labels.dataDefinedProperties().setProperty(P.Property.Color, QgsProperty.fromExpression(
    "CASE " + " ".join(f"WHEN \"steps_back\" = {k} THEN '{v}'" for k, v in AGE.items() if k > 0) + f" ELSE '{GREY}' END"))
labels.dataDefinedProperties().setProperty(P.Property.Size, QgsProperty.fromExpression(
    "if(\"name\" IN ('J', 'I', 'H', 'R'), 9.5, 7.5)"))
# Today's river carries its name instead, curved along the line, 70.5% of the way along it
river_label = QgsPalLayerSettings()
river_label.fieldName, river_label.isExpression = "'" + say("Taritatu River today") + "'", True
river_label.placement = Qgis.LabelPlacement.Line
river_label.lineSettings().setPlacementFlags(Qgis.LabelLinePlacementFlag.AboveLine | Qgis.LabelLinePlacementFlag.MapOrientation)
river_label.lineSettings().setLineAnchorPercent(0.705)
river_label.lineSettings().setAnchorType(QgsLabelLineSettings.AnchorType.Strict)
river_label.lineSettings().setAnchorTextPoint(QgsLabelLineSettings.AnchorTextPoint.StartOfText)    # the name starts there, on the rising bend
river_label.lineSettings().setAnchorClipping(QgsLabelLineSettings.AnchorClipping.UseEntireLine)    # 70.5% of the whole river
river_label.dist = 1.4
river_label.upsidedownLabels = Qgis.UpsideDownLabelHandling.FlipUpsideDownLabels
rf = QgsTextFormat()
face = QFont(SERIF)
face.setItalic(True)
rf.setFont(face)
rf.setSize(9)
rf.setColor(QColor(RIVER))
rf.setBuffer(buffer)
river_label.setFormat(rf)
rules = QgsRuleBasedLabeling.Rule(None)
for settings, where in ((river_label, '"steps_back" = 0'), (labels, '"steps_back" <> 0')):
    rule = QgsRuleBasedLabeling.Rule(settings)
    rule.setFilterExpression(where)
    rules.appendChild(rule)
channels.setLabeling(QgsRuleBasedLabeling(rules))
channels.setLabelsEnabled(True)

# Laser heights: two new fields with the Field calculator, then coloured by how far the map is from the laser
laser = processing.run("native:fieldcalculator", {
    "INPUT": str(DATA / "taritatu_laser.fgb"), "FIELD_NAME": "miss", "FIELD_TYPE": 0, "FIELD_LENGTH": 20, "FIELD_PRECISION": 6,
    "FORMULA": "raster_value('taritatu_dtm', 1, $geometry) - \"ground_m\"", "OUTPUT": "TEMPORARY_OUTPUT"})["OUTPUT"]
laser = processing.run("native:fieldcalculator", {
    "INPUT": laser, "FIELD_NAME": "dry", "FIELD_TYPE": 1, "FIELD_LENGTH": 1, "FIELD_PRECISION": 0,
    "FORMULA": "raster_value('taritatu_landcover', 1, $geometry) <> 80 AND raster_value('taritatu_dtm', 1, $geometry) < 80 "
               "AND raster_value('taritatu_gedtm', 1, $geometry) IS NOT NULL "
               "AND raster_value('taritatu_copdem', 1, $geometry) IS NOT NULL", "OUTPUT": "TEMPORARY_OUTPUT"})["OUTPUT"]
GPKG = HERE / "infographic.gpkg"
processing.run("native:savefeatures", {"INPUT": laser, "OUTPUT": str(GPKG), "LAYER_NAME": "laser"})
laser = QgsVectorLayer(f"{GPKG}|layername=laser", "laser", "ogr")
laser.setSubsetString("\"dry\" = 1")
add(laser)
ranges = []
for lo, hi, colour, words in MISS:
    dot = QgsMarkerSymbol.createSimple({"name": "circle", "color": colour, "size": "0.5" if lo == -1 else "0.65",
                                        "outline_style": "no"})
    ranges.append(QgsRendererRange(lo, hi, dot, say(words)))
laser.setRenderer(QgsGraduatedSymbolRenderer("miss", ranges))
count = int(laser.featureCount())
close = sum(1 for f in laser.getFeatures() if f["miss"] is not None and abs(f["miss"]) < 1)
print(f"laser points on dry land: {count}, within 1 m: {close / count:.3f}")

# The profile line of Chapter 2 (ledger L13): 14.6 km up from the bottom of the map, 6.4 to 18.2 km from the left
b = rem.extent()
line = QgsVectorLayer(f"LineString?crs={rem.crs().authid()}", "profile line", "memory")
feature = QgsFeature()
profile_geom = QgsGeometry.fromPolylineXY([QgsPointXY(b.xMinimum() + 6400, b.yMinimum() + 14600),
                                           QgsPointXY(b.xMinimum() + 18200, b.yMinimum() + 14600)])
feature.setGeometry(profile_geom)
line.dataProvider().addFeature(feature)
processing.run("native:savefeatures", {"INPUT": line, "OUTPUT": str(GPKG), "LAYER_NAME": "profile_line",
                                       "ACTION_ON_EXISTING_FILE": 1})
line = QgsVectorLayer(f"{GPKG}|layername=profile_line", "profile line", "ogr")
dashes = QgsLineSymbol.createSimple({"color": INK, "width": "0.3", "use_custom_dash": "1", "customdash": "3;2", "capstyle": "flat"})
ticks = QgsMarkerLineSymbolLayer()                                       # a short bar across each end of the line
ticks.setPlacements(Qgis.MarkerLinePlacement.FirstVertex | Qgis.MarkerLinePlacement.LastVertex)
ticks.setSubSymbol(QgsMarkerSymbol.createSimple({"name": "line", "color": INK, "outline_color": INK, "outline_width": "0.3",
                                                 "size": "4"}))
dashes.appendSymbolLayer(ticks)
line.setRenderer(QgsSingleSymbolRenderer(dashes))
add(line)

# ---------------------------------------------------------------- 2. the A3 layout
layout = QgsPrintLayout(project)
layout.initializeDefaults()
layout.setName("Old River Channels")
layout.pageCollection().page(0).setPageSize(QgsLayoutSize(W, H))
project.layoutManager().addLayout(layout)


def place(item, x, y, w, h):
    item.attemptSetSceneRect(QRectF(x, y, w, h))
    layout.addLayoutItem(item)
    return item


def text(words, x, y, w, size, font=GOTHIC, bold=False, colour=INK, align="left", italic=False, h=None, halo=False,
         as_is=False, html=False):
    item = QgsLayoutItemLabel(layout)
    item.setText(words if as_is or "[%" in words or words[:1].isdigit() else say(words))   # numbers, names, expressions
    face = QFont(font, weight=QFont.Weight.Bold if bold else QFont.Weight.Normal)
    face.setItalic(italic)
    f = QgsTextFormat()
    f.setFont(face)
    f.setSize(size)
    f.setColor(QColor(colour))
    f.setAllowHtmlFormatting(html)                                         # for a word in another colour
    if halo:
        f.setBuffer(buffer)
    item.setTextFormat(f)
    item.setMarginX(0)
    item.setMarginY(0)
    item.setHAlign({"left": Qt.AlignmentFlag.AlignLeft, "right": Qt.AlignmentFlag.AlignRight,
                    "center": Qt.AlignmentFlag.AlignHCenter}[align])
    return place(item, x, y, w, h or size * 0.5)


# The map fills the page; its extent keeps the full width and trims the top and bottom
main = QgsLayoutItemMap(layout)
cut = (b.height() - b.width() * H / W) / 2
place(main, 0, 0, W, H)
main.setLayers([line, channels, belt, laser, water, relief, rem])
main.setKeepLayerSet(True)
main.zoomToExtent(QgsRectangle(b.xMinimum(), b.yMinimum() + cut, b.xMaximum(), b.yMaximum() - cut))
main.setFrameEnabled(False)
main.setBackgroundColor(QColor("#f3f0ea"))                                # empty areas look like high ground
KM = W / (b.width() / 1000)

# A white fade on every edge: a shapeburst fill, white at the edge and see-through 30 mm inside
fade = QgsLayoutItemShape(layout)
fade.setShapeType(QgsLayoutItemShape.Shape.Rectangle)
burst = QgsShapeburstFillSymbolLayer(QColor(255, 255, 255, 255), QColor(255, 255, 255, 0))
burst.setUseWholeShape(False)
burst.setMaxDistance(30)
burst.setDistanceUnit(Qgis.RenderUnit.Millimeters)
burst.setBlurRadius(10)
fade.setSymbol(QgsFillSymbol([burst]))
place(fade, 0, 0, W, H)


def glow(x, y, w, h, strength=0.82):
    """A soft white cloud under a group of text, so that it reads without a box."""
    item = QgsLayoutItemShape(layout)
    item.setShapeType(QgsLayoutItemShape.Shape.Ellipse)
    fill = QgsGradientFillSymbolLayer(QColor(255, 255, 255, int(255 * strength)), QColor(255, 255, 255, 0),
                                      Qgis.GradientColorSource.SimpleTwoColor, Qgis.GradientType.Radial)
    fill.setReferencePoint1IsCentroid(True)
    fill.setReferencePoint2(QPointF(1, 0.5))
    item.setSymbol(QgsFillSymbol([fill]))
    return place(item, x, y, w, h)


glow(220, -40, 230, 170)                      # under the title
glow(-60, 205, 270, 125)                      # under the profile
glow(190, 66, 250, 80, 0.85)                  # under the straight plain

# Title cluster, right-aligned on one guide
COL, XR = 42, W - M - 42 - 7
text("Taritatu River, Papua", XR - 160, M + 1, 160, 15, bold=True, colour="#4a4640", align="right")
text("Old River Channels", XR - 200, M + 7.5, 200.6, 40, bold=True, align="right", h=18)
text("Read from open elevation data and checked from space", XR - 200, M + 25.5, 200, 11, bold=True, colour=PALE,
     align="right")
words = say("laser heights from ICESat-2:") + " "
text(f"[% format_number(aggregate('laser', 'count', \"miss\"), 0, '{LANG}') %] " + words +
     "[% round(100 * aggregate('laser', 'count', \"miss\", filter:=abs(\"miss\") < 1) / aggregate('laser', 'count', \"miss\")) %]% "
     + say("agree with the map within 1 m"), XR - 200, M + 31.5, 200, 8.5, colour=GREY, align="right")


def stroke(points, symbol):
    item = QgsLayoutItemPolyline(QPolygonF([QPointF(*p) for p in points]), layout)
    item.setSymbol(symbol)
    layout.addLayoutItem(item)
    return item


# Legend: one row of the map's own symbols
LY = M + 44
import math  # noqa: E402
text("three steps back", XR - 40, LY - 2, 40, 8.5, colour=GREY, align="right")
for i, age in enumerate((3, 2, 1, 0)):
    cx, cy = XR - 33 - 6 - i * 13, LY + (1.6 if i % 2 else -1.6)
    arc = [(cx - 5 + 10 * t / 20, cy - 2.2 * math.sin(math.pi * t / 20)) for t in range(21)]
    stroke(arc, channel_symbol(AGE[age], SIZES[age], river=age == 0))
text("Today", XR - 33 - 6 - 3 * 13 - 30, LY - 2, 22, 8.5, colour=GREY, align="right")
stroke([(XR - 47, LY + 8), (XR - 39, LY + 8)], channel_symbol(AGE[-1], SIZES[-1], dashed=True))
text("order unknown", XR - 37, LY + 6.3, 30, 7.5, colour=GREY)
ring = QgsLayoutItemShape(layout)                                         # the ring that marks an end, as on the map
ring.setShapeType(QgsLayoutItemShape.Shape.Ellipse)
ring.setSymbol(QgsFillSymbol.createSimple({"style": "no", "outline_color": INK, "outline_width": "0.28"}))
place(ring, XR - 67.15, LY + 6.85, 2.3, 2.3)
text("end", XR - 63.5, LY + 6.3, 14, 7.5, colour=GREY)
# What the letters on the map are: three of them in their own colours, then the words, right-aligned before "end"
names = text(say("the {0} old channels, A to X").format(channels.featureCount() - 1), 0, LY + 6.3, 60, 7.5, colour=GREY,
             as_is=True)
names.adjustSizeToText()
names_wide = names.sizeWithUnits().width()
names.attemptMove(QgsLayoutPoint(XR - 72 - names_wide, LY + 6.3))
for i, (letter, age) in enumerate((("A", 1), ("F", 2), ("J", 3))):
    text(letter, XR - 72 - names_wide - 11.4 + i * 3.6, LY + 5.9, 4, 8.5, SERIF, bold=True, italic=True,
         colour=AGE[age], as_is=True)

HY, HH, HW = LY + 24, 9, 64
bins = {}
for f in laser.getFeatures():
    if f["miss"] is not None and abs(f["miss"]) < 5:
        bins[np.floor(f["miss"] * 2) / 2] = bins.get(np.floor(f["miss"] * 2) / 2, 0) + 1
chart = QgsLayoutItemChart(layout)
place(chart, XR - HW, HY - HH, HW, HH)
chart.setSourceLayer(laser)
series = QgsLayoutItemChart.SeriesDetails("laser")
series.setXExpression('to_string(floor("miss" * 2) / 2)')
series.setYExpression("1")                                                # one per point: each bar counts its points
series.setFilterExpression('abs("miss") < 5')
chart.setSeriesList([series])
chart.setSortFeatures(True)
chart.setSortExpression('"miss"')
chart.setSortAscending(True)
bar_chart = QgsBarChartPlot()
bars = QgsFillSymbol.createSimple({"color": "#b0aaa0", "outline_style": "no"})
bars.symbolLayer(0).setDataDefinedProperty(QgsSymbolLayer.Property.FillColor, QgsProperty.fromExpression(
    "CASE " + " ".join(f"WHEN to_real(@chart_category) < {hi} THEN '{colour}'" for lo, hi, colour, w in MISS[:-1])
    + f" ELSE '{MISS[-1][2]}' END"))
bar_chart.setFillSymbolAt(0, bars)
bar_chart.xAxis().setType(Qgis.PlotAxisType.Categorical)
bar_chart.setYMinimum(0)
bar_chart.setYMaximum(max(bins.values()))
hidden = QgsTextFormat()
hidden.setOpacity(0)
hidden.setSize(0.01)
for axis in (bar_chart.xAxis(), bar_chart.yAxis()):                       # no axes: the words under the bars say it
    axis.setTextFormat(hidden)
    axis.setGridMajorSymbol(QgsLineSymbol.createSimple({"color": "#00000000", "width": "0"}))
    axis.setGridMinorSymbol(QgsLineSymbol.createSimple({"color": "#00000000", "width": "0"}))
bar_chart.yAxis().setGridIntervalMajor(10000)
bar_chart.yAxis().setGridIntervalMinor(10000)
bar_chart.yAxis().setLabelInterval(10000)
bar_chart.setMargins(QgsMargins(0, 0, 0, 0))
bar_chart.setChartBorderSymbol(QgsFillSymbol.createSimple({"color": "#00000000", "outline_style": "no"}))
bar_chart.setChartBackgroundSymbol(QgsFillSymbol.createSimple({"color": "#00000000", "outline_style": "no"}))
chart.setPlot(bar_chart)
bar_chart.setSize(QSizeF(HW, HH))
bars_area = bar_chart.interiorPlotArea(QgsLayoutUtils.createRenderContextForLayout(layout, None, 25.4), QgsPlotRenderContext())
BL, BR = XR - HW + bars_area.left(), XR - HW + bars_area.right()         # the bars fill this span, zero in its middle
stroke([(BL, HY), (BR, HY)], QgsLineSymbol.createSimple({"color": PALE, "width": "0.18"}))
text("map lower", BL, HY + 1.2, 25, 6.5, colour=MISS[0][2])
text("0", (BL + BR) / 2 - 5, HY + 1.2, 10, 6.5, colour=GREY, align="center")
text("map higher", BR - 25, HY + 1.2, 25, 6.5, colour=MISS[-1][2], align="right")
text("Laser heights, the dots on the map:\nmap minus laser, -5 to +5 m", XR - HW - 73, HY - HH + 0.5, 70, 7.5, colour=GREY,
     align="right", h=8)
print(f"laser chart: {sum(bins.values())} points in {len(bins)} bars, the tallest {max(bins.values())}")

# The plain pulled straight (Chapter 7): the strip in a map of its own, styled like the main map
# The strip is 44 km long and is shown HALF m either side of the middle, in a panel SH mm high under the legend, well
# clear of channel X below it. At one scale it would not fit, so it is squeezed across: the y of every layer is
# multiplied by SQUASH (Affine transform for the vectors; for the raster, Translate with new corner coordinates).
SX0, SX1, SY0, SH, HALF = 222, W - M, LY + 40, 26, 6000
plain = QgsRasterLayer(str(STRAIGHT / "taritatu_straight.tif"), "straight, as saved")
length = plain.extent().width() / 1000
SQUASH = (SH / (2 * HALF)) / ((SX1 - SX0) / (length * 1000))
e = plain.extent()
processing.run("gdal:translate", {"INPUT": plain.source(), "EXTRA": f"-a_ullr {e.xMinimum()} {e.yMaximum() * SQUASH} "
                                  f"{e.xMaximum()} {e.yMinimum() * SQUASH}", "OUTPUT": str(HERE / "infographic_straight.tif")})
squeezed = HERE / "infographic_straight.gpkg"
squeezed.unlink(missing_ok=True)
for part in ("water", "belt", "channels"):
    processing.run("native:affinetransform", {"INPUT": f"{STRAIGHT / 'taritatu_straight.gpkg'}|layername={part}",
                                              "SCALE_X": 1, "SCALE_Y": SQUASH, "SCALE_Z": 1, "SCALE_M": 1,
                                              "OUTPUT": f"ogr:dbname='{squeezed}' table=\"{part}\" (geom)"})
s_rem = add(QgsRasterLayer(str(HERE / "infographic_straight.tif"), "straight river map"))
s_relief = add(QgsRasterLayer(str(HERE / "infographic_straight.tif"), "straight relief"))
s_water = add(QgsVectorLayer(f"{squeezed}|layername=water", "straight water", "ogr"))
s_belt = add(QgsVectorLayer(f"{squeezed}|layername=belt", "straight belt", "ogr"))
s_channels = add(QgsVectorLayer(f"{squeezed}|layername=channels", "straight channels", "ogr"))
assert s_channels.isValid() and s_rem.isValid(), "the squeezed strip was not written"
# Soft edges: the strip itself fades out, rather than white being painted over it. One rectangle the size of the strip
# (Create layer from extent), filled with a shapeburst from see-through at its edge to solid 4 mm inside, drawn on top
# with the blend mode Mask Below (Destination In): every layer under it in the strip keeps only as much of itself as
# the rectangle is solid there.
processing.run("native:extenttolayer", {"INPUT": f"0,{length * 1000:.0f},{-HALF * SQUASH:.0f},{HALF * SQUASH:.0f} "
                                                 f"[{rem.crs().authid()}]",
                                        "OUTPUT": f"ogr:dbname='{squeezed}' table=\"fade\" (geom)"})
s_fade = add(QgsVectorLayer(f"{squeezed}|layername=fade", "strip fade", "ogr"))
mask = QgsShapeburstFillSymbolLayer(QColor(0, 0, 0, 0), QColor(0, 0, 0, 255))
mask.setUseWholeShape(False)
mask.setMaxDistance(4)
mask.setDistanceUnit(Qgis.RenderUnit.Millimeters)
mask.setBlurRadius(3)
s_fade.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol([mask])))
s_fade.setBlendMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
pale(s_rem)
hillshade(s_relief)
s_relief.setOpacity(0.3)                                                   # squeezed across, its slopes are steeper
s_water.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({"color": WATER, "outline_style": "no"})))
s_belt.setRenderer(QgsSingleSymbolRenderer(QgsLineSymbol.createSimple(
    {"color": "46,43,40,190", "width": "0.25", "use_custom_dash": "1", "customdash": "2.4;1.6", "capstyle": "flat"})))
s_channels.setRenderer(by_age(0.6))
band = max(f["km"] for f in s_belt.getFeatures())
strip = QgsLayoutItemMap(layout)
place(strip, SX0, SY0, SX1 - SX0, SH)
strip.setCrs(rem.crs())
strip.setLayers([s_fade, s_belt, s_channels, s_water, s_relief, s_rem])
strip.setKeepLayerSet(True)
half = HALF
strip.zoomToExtent(QgsRectangle(0, -HALF * SQUASH, length * 1000, HALF * SQUASH))
strip.setFrameEnabled(False)
strip.setBackgroundEnabled(False)
text("The plain pulled straight", SX0, SY0 - 9, 120, 9, bold=True)
text(say("{0} km of the river belt laid flat, west on the left. Dashed: 9 in 10 points of the old channels lie within "
         "{1} km of the middle.").format(f"{length:.0f}", num(band, 1)), SX0, SY0 - 4.6, SX1 - SX0, 7.2, SERIF, colour=GREY)
text("north", SX1 - 20, SY0 + 0.8, 20, 6.2, colour=GREY, align="right", halo=True)
text("south", SX1 - 20, SY0 + SH - 3.8, 20, 6.2, colour=GREY, align="right", halo=True)
text(say("0 to {0} km along the middle, west to east; {1} km either side").format(f"{length:.0f}", num(half / 1000)),
     SX0, SY0 + SH + 0.8, SX1 - SX0, 6.2, colour=GREY)
print(f"strip: {length:.1f} km long, belt lines at {band:.2f} km, {HALF / 1000:.0f} km shown either side, "
      f"squeezed across by {SQUASH:.3f}")

# Right column: locator, logo, credits
CX = W - M - COL
world = QgsVectorLayer(f"{app.pkgDataPath()}/resources/data/world_map.gpkg|layername=countries", "world", "ogr")
rules = QgsRuleBasedRenderer(QgsFillSymbol.createSimple({"color": "#d3cfc8", "outline_style": "no"}))
root = rules.rootRule()
idn = root.children()[0].clone()
idn.setFilterExpression("\"ISO_A3\" = 'IDN'")
idn.symbol().setColor(QColor("#9c978f"))
root.children()[0].setFilterExpression("\"ISO_A3\" <> 'IDN'")
root.appendChild(idn)
world.setRenderer(rules)
project.addMapLayer(world, False)
locator = QgsLayoutItemMap(layout)
place(locator, CX, M, COL, 24)
locator.setCrs(QgsCoordinateReferenceSystem("EPSG:4326"))
locator.setLayers([world])
locator.setKeepLayerSet(True)
locator.zoomToExtent(QgsRectangle(130.5, -11, 151, -0.3))
locator.setFrameEnabled(False)
locator.setBackgroundEnabled(False)
area = QgsLayoutItemShape(layout)
area.setShapeType(QgsLayoutItemShape.Shape.Rectangle)
area.setSymbol(QgsFillSymbol.createSimple({"color": "white", "outline_color": INK, "outline_width": "0.2"}))
seen = locator.extent()                                                   # wider than asked: it keeps the item's shape


def on_locator(lon, lat):
    return (CX + COL * (lon - seen.xMinimum()) / seen.width(), M + 24 * (seen.yMaximum() - lat) / seen.height())


lon_x, lat_y = on_locator(139.17, -3.37)
place(area, lon_x - 0.9, lat_y - 0.9, 1.8, 1.8)
text("area shown", lon_x - 10, lat_y - 6.3, 20, 6, align="center")
for words, lon, lat in (("Papua New Guinea", 146.5, -8.6), ("Indonesia", 134.5, -9.8)):
    x, y = on_locator(lon, lat)
    text(words, x - 12, y - 1, 24, 5, colour=GREY, align="center")
logo = QgsLayoutItemPicture(layout)
logo.setPicturePath(str(HERE.parent / "assets" / "brand" / "osgeoid-logo-color.png"))
logo.setResizeMode(QgsLayoutItemPicture.ResizeMode.Zoom)
place(logo, CX, M + 29, COL, 11.7)
text("Open Elevation Data, Part V\nosgeo.id/open-elevation\nDecember 2026", CX, M + 43, COL, 6,
     colour=GREY, h=9)
made = say("Made with {0} by Benny Istanto\nfor OSGeo Indonesia")              # who made it, with a red heart
text(made.format('<span style="color:#d62f2f">\u2665</span>').replace("\n", "<br>"), CX, M + 53, COL, 6, colour=GREY,
     h=6, as_is=True, html=True)

# Lower left: the profile of the dashed line, made by QGIS's elevation profile item
for layer, colour in ((dsm, "#9dbb7f"), (dtm, "#c9a27e")):
    e = layer.elevationProperties()
    e.setEnabled(True)
    e.setMode(Qgis.RasterElevationMode.RepresentsElevationSurface)
    e.setProfileSymbology(Qgis.ProfileSurfaceSymbology.FillBelow)
    e.setProfileFillSymbol(QgsFillSymbol.createSimple({"color": colour, "outline_style": "no"}))
    e.setProfileLineSymbol(QgsLineSymbol.createSimple({"color": "#6f8f52" if layer is dsm else "#9b7652", "width": "0.15"}))
text("Forest top and ground along the dashed line", M, 225, 150, 9, bold=True)
text("The map uses the ground: channels a metre or two deep hide under the trees.", M, 229.5, 150, 7.5, SERIF,
     colour=GREY)
profile = QgsLayoutItemElevationProfile(layout)
place(profile, M, 236, 150, 30)
profile.setCrs(rem.crs())
profile.setProfileCurve(profile_geom.constGet().clone())
profile.setTolerance(10)
profile.setLayers([dsm, dtm])
plot = profile.plot()
profile.setDistanceUnit(Qgis.DistanceUnit.Kilometers)
plot.setXMinimum(0)
plot.setXMaximum(11.8)
plot.setYMinimum(40)
plot.setYMaximum(85)
for axis in (plot.xAxis(), plot.yAxis()):
    f = QgsTextFormat()
    f.setFont(QFont(GOTHIC))
    f.setSize(6.5)
    f.setColor(QColor(GREY))
    axis.setTextFormat(f)
    axis.setGridMajorSymbol(QgsLineSymbol.createSimple({"color": "#d9d5ce", "width": "0.1"}))
    axis.setGridMinorSymbol(QgsLineSymbol.createSimple({"color": "#00000000", "width": "0"}))
plot.xAxis().setGridIntervalMajor(2)
plot.xAxis().setLabelInterval(2)
plot.yAxis().setGridIntervalMajor(10)
plot.yAxis().setLabelInterval(10)
plot.setChartBorderSymbol(QgsFillSymbol.createSimple({"color": "#00000000", "outline_style": "no"}))
plot.setChartBackgroundSymbol(QgsFillSymbol.createSimple({"color": "#00000000", "outline_style": "no"}))
text("km along the dashed line, west to east, and m above sea", M, 267.5, 150, 6.5, colour=GREY)

# Words in the profile, placed on its inner plot area: what the colours are, the tallest forest, and the water
plot.setSize(QSizeF(150, 30))
inner = plot.interiorPlotArea(QgsLayoutUtils.createRenderContextForLayout(layout, None, 25.4), QgsPlotRenderContext())
PX, PY = M + inner.x(), 236 + inner.y()


def on_profile(km, z):
    return PX + km / 11.8 * inner.width(), PY + (85 - z) / 45 * inner.height()


start = profile_geom.asPolyline()[0]
along = np.arange(0, 11800, 15)
tops, lows = ([layer.dataProvider().sample(QgsPointXY(start.x() + d, start.y()), 1) for d in along] for layer in (dsm, dtm))
top_ = np.array([v if ok else np.nan for v, ok in tops])
low_ = np.array([v if ok else np.nan for v, ok in lows])
k = int(np.nanargmax(top_ - low_))
x, y_top = on_profile(along[k] / 1000 + 0.25, top_[k])
_, y_low = on_profile(along[k] / 1000 + 0.25, low_[k])
bracket = QgsLineSymbol.createSimple({"color": INK, "width": "0.2"})
stroke([(x - 0.7, y_top), (x + 0.7, y_top)], bracket)
stroke([(x, y_top), (x, y_low)], bracket)
stroke([(x - 0.7, y_low), (x + 0.7, y_low)], bracket)
text(f"{top_[k] - low_[k]:.0f} m", x + 1.2, (y_top + y_low) / 2 - 1.6, 12, 7.5, SERIF, bold=True, halo=True)
gap = np.isnan(low_)
edges_ = np.flatnonzero(np.diff(np.r_[0, gap.astype(int), 0]))
for a_, b_ in zip(edges_[::2], edges_[1::2]):                            # water: a blue bar along the floor of the chart
    stroke([on_profile(along[a_] / 1000, 41.2), on_profile(along[b_ - 1] / 1000, 41.2)],
           QgsLineSymbol.createSimple({"color": RIVER, "width": "0.8", "capstyle": "flat"}))
x0, y0 = on_profile(0.2, 74)
text("forest top", x0, y0 - 3, 30, 7, bold=True, colour="#56743e", halo=True)
x0, y0 = on_profile(0.2, 44)
text("ground", x0, y0 - 3, 30, 7, bold=True, colour="#7b5634", halo=True)
print(f"profile: forest {top_[k] - low_[k]:.1f} m above the ground at {along[k] / 1000:.2f} km; "
      f"{len(edges_) // 2} stretches of water; plot area {inner.width():.1f} x {inner.height():.1f} mm")

# Scale bar and north arrow near the foot, and one credit line
bar = QgsLayoutItemScaleBar(layout)
bar.setLinkedMap(main)
bar.setStyle("Line Ticks Up")
bar.setUnits(Qgis.DistanceUnit.Kilometers)
bar.setUnitLabel(" km")
bar.setNumberOfSegmentsLeft(0)
bar.setNumberOfSegments(5)
bar.setUnitsPerSegment(1)
f = QgsTextFormat()
f.setFont(QFont(GOTHIC))
f.setSize(6.5)
f.setColor(QColor(GREY))
bar.setTextFormat(f)
bar.lineSymbol().setColor(QColor(GREY))
bar.lineSymbol().setWidth(0.2)
layout.addLayoutItem(bar)
bar.attemptSetSceneRect(QRectF(M, 276, 70, 8))
north = QgsLayoutItemPicture(layout)
north.setPicturePath(":/images/north_arrows/layout_default_north_arrow.svg")
north.setLinkedMap(main)
place(north, M + 5 * KM + 10, 275, 6, 8)
text(f"About 1:{round(1e6 / KM, -3):,.0f} on A3\nUTM zone 54S (WGS 84)", M + 5 * KM + 19, 277, 50, 6, colour=GREY, h=6)
text("Height: GEM-15 v1.1, this dataset is produced by Google, CC BY 4.0  |  Laser: NASA ICESat-2 ATL08 through "
     "OpenAltimetry  |  Water: ESA WorldCover 2021  |  Channels: one example reading, traced in Chapter 6, not "
     "checked in the field  |  Small gaps in the height data are filled from the cells around them, for display only",
     M, H - 8, 392, 6, colour=GREY)

# ---------------------------------------------------------------- 3. save and export
save_project(HERE / "infographic.qgz")
layout.refresh()
profile.invalidateCache()
profile.refresh()
exporter = QgsLayoutExporter(layout)
png = QgsLayoutExporter.ImageExportSettings()
png.dpi = 110
print("png", exporter.exportToImage(str(OUT / "14-qgis-layout.png"), png))
svg = QgsLayoutExporter.SvgExportSettings()
svg.dpi = 200
svg.exportAsLayers = False
svg.forceVectorOutput = False
svg_path = svg_folder / "old_river_channels.svg"
print("svg", exporter.exportToSvg(str(svg_path), svg), svg_path)

"""Helpers for the figures: start QGIS, make the river map, and lay maps out on a sheet with even margins.

Used by draw_figures.py and build_project.py; run those with QGIS's Python, not this file.
"""
import os
import re
import sys
import tempfile
import zipfile
from pathlib import Path

from qgis.core import (Qgis, QgsApplication, QgsBasicNumericFormat, QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsFillSymbol,
                       QgsHillshadeRenderer, QgsLayoutExporter, QgsLayoutItemLabel, QgsLayoutItemMap,
                       QgsLayoutItemMapGrid, QgsLayoutItemPicture, QgsLayoutItemPolyline, QgsLayoutItemScaleBar,
                       QgsLayoutItemShape, QgsLayoutMeasurement, QgsLayoutSize, QgsLineSymbol, QgsPrintLayout,
                       QgsProcessingModelAlgorithm, QgsProject, QgsRectangle, QgsSingleSymbolRenderer, QgsTextBufferSettings,
                       QgsTextFormat,                       QgsVectorLayer)
from qgis.PyQt.QtCore import QPointF, QRectF, Qt
from qgis.PyQt.QtGui import QColor, QFont, QPainter, QPolygonF

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "figures"))
from say import LANG, OUT, say  # noqa: E402

DATA = HERE.parent / "sample-data"
PAGE, INK, SOFT = "#fbf8f0", "#2b2320", "#75695f"          # page, text and frame, quiet text
HEAD, BODY = "Georgia", "Segoe UI"
MARGIN = 14                                                  # mm, the same on all four sides

# The QGIS window knows where GRASS is, but python-qgis does not: tell it
for grass in sorted(Path(os.environ.get("OSGEO4W_ROOT", "."), "apps", "grass").glob("grass8*")):
    if grass.is_dir():
        os.environ.setdefault("GISBASE", str(grass))

app = QgsApplication([], True)
app.initQgis()
app.styleHints().setColorScheme(Qt.ColorScheme.Light)
app.setStyle("Fusion")
sys.path.append(str(Path(QgsApplication.pkgDataPath()) / "python" / "plugins"))
import processing  # noqa: E402
from processing.core.Processing import Processing  # noqa: E402

Processing.initialize()
project = QgsProject.instance()


def add(layer, style=None):
    assert layer.isValid(), layer.source()
    if style:
        layer.loadNamedStyle(str(HERE / style))
    project.addMapLayer(layer)
    return layer


def river_map(area, to=None):
    """Run the one-button model of Chapter 5."""
    model = QgsProcessingModelAlgorithm()
    assert model.fromFile(str(HERE / "river_rem.model3"))
    to = to or Path(tempfile.mkdtemp()) / f"{area}_rem.tif"
    return processing.run(model.create(), {"dtm": str(DATA / f"{area}_dtm.tif"), "river": str(DATA / f"{area}_river.fgb"),
                                           "spacing": 250, "radius": 400, "power": 3, "rem": str(to)})["rem"]


def shade(layer, strength=0.2):
    """Turn a height layer into soft relief that darkens whatever lies below it."""
    r = QgsHillshadeRenderer(layer.dataProvider(), 1, 315, 40)
    r.setZFactor(6)
    r.setMultiDirectional(True)
    layer.setRenderer(r)
    layer.setBlendMode(QPainter.CompositionMode.CompositionMode_Multiply)
    layer.setOpacity(strength)
    return layer


class Sheet:
    """A page in millimetres, with helpers that place things by their left and top edge."""

    def __init__(self, width, height):
        self.w, self.h = width, height
        self.layout = QgsPrintLayout(project)
        self.layout.initializeDefaults()
        page = self.layout.pageCollection().page(0)
        page.setPageSize(QgsLayoutSize(width, height))
        self.layout.pageCollection().setPageStyleSymbol(
            QgsFillSymbol.createSimple({"color": PAGE, "outline_style": "no"}))

    def text(self, words, x, y, w, size=8, font=BODY, bold=False, colour=INK, h=None, align="left", italic=False, halo=None):
        item = QgsLayoutItemLabel(self.layout)
        item.setText(say(words))
        face = QFont(font, weight=QFont.Weight.Bold if bold else QFont.Weight.Normal)
        face.setItalic(italic)
        f = QgsTextFormat()
        f.setFont(face)
        f.setSize(size)
        f.setColor(QColor(colour))
        f.setLineHeight(1.12)
        if halo:
            around = QgsTextBufferSettings()
            around.setEnabled(True)
            around.setSize(1)
            around.setColor(QColor(halo))
            f.setBuffer(around)
        item.setTextFormat(f)
        item.setMarginX(0)
        item.setMarginY(0)
        item.setHAlign({"left": Qt.AlignmentFlag.AlignLeft, "right": Qt.AlignmentFlag.AlignRight,
                        "center": Qt.AlignmentFlag.AlignHCenter}[align])
        item.attemptSetSceneRect(QRectF(x, y, w, h or size * 0.62))
        self.layout.addLayoutItem(item)
        return item

    def map(self, layers, box, x, y, w, degrees=None, crs=None):
        """A framed map. box: west, south, east, north in map units; the height follows from it. Returns the map."""
        west, south, east, north = box
        h = w * (north - south) / (east - west)
        m = QgsLayoutItemMap(self.layout)
        m.attemptSetSceneRect(QRectF(x, y, w, h))
        if crs:
            m.setCrs(crs)
        m.setLayers(layers)
        m.setKeepLayerSet(True)
        m.zoomToExtent(QgsRectangle(west, south, east, north))
        m.setFrameEnabled(True)
        m.setFrameStrokeColor(QColor(INK))
        m.setFrameStrokeWidth(QgsLayoutMeasurement(0.35))
        self.layout.addLayoutItem(m)
        if degrees:
            g = QgsLayoutItemMapGrid("degrees", m)
            g.setCrs(QgsCoordinateReferenceSystem("EPSG:4326"))
            g.setIntervalX(degrees)
            g.setIntervalY(degrees)
            g.setStyle(Qgis.MapGridStyle.FrameAndAnnotationsOnly) if hasattr(Qgis, "MapGridStyle") else \
                g.setStyle(QgsLayoutItemMapGrid.GridStyle.FrameAnnotationsOnly)
            g.setFrameStyle(QgsLayoutItemMapGrid.FrameStyle.ExteriorTicks)
            g.setFrameWidth(1.3)
            g.setFramePenSize(0.25)
            g.setFramePenColor(QColor(INK))
            g.setAnnotationEnabled(True)
            g.setAnnotationFormat(QgsLayoutItemMapGrid.AnnotationFormat.DecimalWithSuffix)
            g.setAnnotationPrecision(2)
            if LANG == "id":                                 # decimal comma, and BT, LS, LU instead of E, S, N
                g.setAnnotationFormat(QgsLayoutItemMapGrid.AnnotationFormat.CustomFormat)
                g.setAnnotationExpression(f"replace(format_number(abs(@grid_number), {0 if degrees >= 1 else 2}, 'en'), '.', ',') || '°' || "
                                          "if(@grid_axis = 'x', 'BT', if(abs(@grid_number) < 0.001, '', if(@grid_number < 0, 'LS', 'LU')))")
            f = QgsTextFormat()
            f.setFont(QFont(BODY))
            f.setSize(6.5)
            f.setColor(QColor(SOFT))
            g.setAnnotationTextFormat(f)
            g.setAnnotationFrameDistance(0.8)
            side, show, hide = QgsLayoutItemMapGrid.BorderSide, QgsLayoutItemMapGrid.DisplayMode, None
            hide = show.HideAll
            g.setAnnotationDisplay(show.LongitudeOnly, side.Bottom)
            g.setAnnotationDisplay(show.LatitudeOnly, side.Left)
            g.setAnnotationDisplay(hide, side.Top)
            g.setAnnotationDisplay(hide, side.Right)
            g.setAnnotationDirection(QgsLayoutItemMapGrid.AnnotationDirection.Vertical, side.Left)
            m.grids().addGrid(g)
            m.updateBoundingRect()
        return m

    def scale_bar(self, m, y, step, segments=2):
        """A scale bar that ends at the right margin. Returns its left edge."""
        bar = QgsLayoutItemScaleBar(self.layout)
        bar.setLinkedMap(m)
        bar.setStyle("Single Box")
        bar.setUnits(Qgis.DistanceUnit.Kilometers)
        bar.setUnitLabel(" km")
        bar.setNumberOfSegmentsLeft(0)
        bar.setNumberOfSegments(segments)
        bar.setUnitsPerSegment(step)
        bar.setHeight(1.3)
        bar.setBoxContentSpace(0)
        bar.setLabelBarSpace(0.9)
        f = QgsTextFormat()
        f.setFont(QFont(BODY))
        f.setSize(7)
        f.setColor(QColor(INK))
        bar.setTextFormat(f)
        if LANG == "id":
            comma = QgsBasicNumericFormat()
            comma.setShowTrailingZeros(False)
            comma.setDecimalSeparator(",")
            bar.setNumericFormat(comma)
        for symbol in (bar.fillSymbol(), bar.alternateFillSymbol()):
            symbol.symbolLayer(0).setStrokeColor(QColor(INK))
            symbol.symbolLayer(0).setStrokeWidth(0.2)
        fill, other = bar.fillSymbol().clone(), bar.alternateFillSymbol().clone()
        fill.setColor(QColor(INK))
        other.setColor(QColor(PAGE))
        bar.setFillSymbol(fill)
        bar.setAlternateFillSymbol(other)
        bar.update()
        self.layout.addLayoutItem(bar)
        x = self.w - MARGIN - bar.rect().width() + 5         # QGIS leaves about 5 mm empty after the last label
        bar.attemptSetSceneRect(QRectF(x, y, bar.rect().width(), bar.rect().height()))
        return x

    def north(self, x, y, size=8):
        """A plain arrow with an N, drawn upwards from (x, y + size)."""
        for points in ([(x, y + size), (x, y + 2.6)],):
            line = QgsLayoutItemPolyline(QPolygonF([QPointF(*p) for p in points]), self.layout)
            line.setSymbol(QgsLineSymbol.createSimple({"color": INK, "width": "0.3"}))
            line.setEndMarker(QgsLayoutItemPolyline.MarkerMode.ArrowHead)
            line.setArrowHeadWidth(2)
            line.setArrowHeadFillColor(QColor(INK))
            line.setArrowHeadStrokeColor(QColor(INK))
            self.layout.addLayoutItem(line)
        self.text("N", x - 3, y - 1.6, 6, 7.5, HEAD, True, align="center")

    def box(self, x, y, w, h, colour, outline="no"):
        item = QgsLayoutItemShape(self.layout)
        item.setShapeType(QgsLayoutItemShape.Shape.Rectangle)
        item.setSymbol(QgsFillSymbol.createSimple({"color": colour, "outline_style": outline, "outline_color": INK,
                                                   "outline_width": "0.2"}))
        item.attemptSetSceneRect(QRectF(x, y, w, h))
        self.layout.addLayoutItem(item)
        return item

    def ribbon(self, x, y, w, colour, edge="solid", height=3.2):
        """A short piece of ribbon for a legend, with the same outlines as on the map."""
        self.box(x, y, w, height, colour)
        for yy in (y, y + height):
            line = QgsLayoutItemPolyline(QPolygonF([QPointF(x, yy), QPointF(x + w, yy)]), self.layout)
            line.setSymbol(QgsLineSymbol.createSimple({"color": "#3b2f2a", "width": "0.45", "capstyle": "flat", **(
                {} if edge == "solid" else {"use_custom_dash": "1", "customdash": edge})}))
            self.layout.addLayoutItem(line)

    def locator(self, centre, x, y, w, box=(94, -11, 142, 8)):
        """Where in Indonesia. centre: longitude, latitude."""
        world = QgsVectorLayer(f"{QgsApplication.pkgDataPath()}/resources/data/world_map.gpkg|layername=countries",
                               "world", "ogr")
        world.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple(
            {"color": "#d8ccb0", "outline_color": "#fbf8f0", "outline_width": "0.1"})))
        project.addMapLayer(world, False)
        m = self.map([world], box, x, y, w, crs=QgsCoordinateReferenceSystem("EPSG:4326"))
        m.setBackgroundColor(QColor("#e4ecea"))
        m.setFrameStrokeWidth(QgsLayoutMeasurement(0.2))
        h = w * (box[3] - box[1]) / (box[2] - box[0])
        px, py = x + w * (centre[0] - box[0]) / (box[2] - box[0]), y + h * (box[3] - centre[1]) / (box[3] - box[1])
        self.box(px - 0.9, py - 0.9, 1.8, 1.8, "#c4553a", "solid")
        return h

    def save(self, name, dpi=240):
        settings = QgsLayoutExporter.ImageExportSettings()
        settings.dpi = dpi
        settings.generateWorldFile = False
        result = QgsLayoutExporter(self.layout).exportToImage(str(OUT / name), settings)
        print(name, "ok" if result == QgsLayoutExporter.ExportResult.Success else result)


def to_map(crs, lon, lat):
    p = QgsCoordinateTransform(QgsCoordinateReferenceSystem("EPSG:4326"), crs, project).transform(lon, lat)
    return p.x(), p.y()


def save_project(path):
    """Save the project, then take out the name of the person whose computer made it."""
    if LANG != "en":                                             # readers of both languages share one project
        return
    assert project.write(str(path))
    with zipfile.ZipFile(path) as z:
        parts = {n: z.read(n) for n in z.namelist()}
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in parts.items():
            if name.endswith(".qgs"):
                data = re.sub(rb' saveUser(Full)?="[^"]*"', b"", data)
                data = re.sub(rb"<author>[^<]*</author>", b"<author></author>", data)
            z.writestr(name, data)
    print("project saved:", path.name)

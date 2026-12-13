"""Build the files of Chapter 6 with QGIS's Python:

  python-qgis qgis/build_channels.py

  qgis/old_channels.gpkg     three layers, each with its form and colours stored inside:
                               taritatu_channels   today's river only; readers draw the old channels
                               solo_channels     the same for the Bengawan Solo
                               taritatu_example    one finished tracing (sample-data/trace_example.py)
  qgis/old_channels.qml      the same form and colours, for any other layer with these fields
  qgis/river_rem_paper.qml   quiet paper colours for the river map, to draw on
"""
import sys
from pathlib import Path

from qgis.core import (Qgis, QgsApplication, QgsCategorizedSymbolRenderer, QgsColorRampShader, QgsDefaultValue,
                       QgsEditorWidgetSetup, QgsFeature, QgsField, QgsFieldConstraints, QgsFields, QgsLineSymbol,
                       QgsProject, QgsProperty, QgsRasterLayer, QgsRasterShader, QgsRendererCategory,
                       QgsSimpleLineSymbolLayer, QgsSingleBandPseudoColorRenderer, QgsSymbol, QgsSymbolLayer, QgsVectorFileWriter,
                       QgsVectorLayer)
from qgis.PyQt.QtCore import QMetaType, Qt
from qgis.PyQt.QtGui import QColor

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "sample-data"

# steps back, colour, text in the form and the legend; drawn from the last row up, so today's river is on top
STEPS = [(0, "#a9d3dc", "Today's river"),
         (1, "#e2a24a", "1 step back, or more"),
         (2, "#c4553a", "2 steps back, or more"),
         (3, "#6d8f56", "3 steps back, or more"),
         (-1, "#b9a98a", "Order not known")]
CERTAINTY = {"Clear": "clear", "Likely": "likely", "Guess": "guess"}
EVIDENCE = {"Still holds water": "water", "Low ground only": "low ground"}
WIDTH, EDGE = 300, 50          # ribbon and outline in metres on the ground
EDGE_COLOUR = "#3b2f2a"
PAPER = [(-5, "#c3ccb0"), (-2, "#dbdcc2"), (0, "#f3ecd8"), (2, "#eadcbc"), (6, "#d3bb92")]

app = QgsApplication([], False)
app.initQgis()


def fields():
    out = QgsFields()
    for name, kind in (("name", QMetaType.Type.QString), ("steps_back", QMetaType.Type.Int),
                       ("certainty", QMetaType.Type.QString), ("evidence", QMetaType.Type.QString),
                       ("note", QMetaType.Type.QString)):
        out.append(QgsField(name, kind))
    return out


def ribbon(colour):
    """A ribbon with an outline: unbroken when clear, dashed when likely, dotted when a guess (as on geological maps)."""
    symbol = QgsLineSymbol()
    symbol.deleteSymbolLayer(0)
    for width, c in ((WIDTH + 2 * EDGE, EDGE_COLOUR), (WIDTH, colour)):
        line = QgsSimpleLineSymbolLayer(QColor(c), width)
        line.setWidthUnit(Qgis.RenderUnit.MapUnits)
        line.setPenJoinStyle(Qt.PenJoinStyle.RoundJoin)
        line.setPenCapStyle(Qt.PenCapStyle.FlatCap)
        if c == EDGE_COLOUR:
            line.setUseCustomDashPattern(True)
            line.setCustomDashPatternUnit(Qgis.RenderUnit.MapUnits)
            line.setCustomDashVector([1000000, 1])
            line.setDataDefinedProperty(QgsSymbolLayer.Property.CustomDash, QgsProperty.fromExpression(
                "CASE WHEN \"certainty\" = 'guess' THEN '50;110' WHEN \"certainty\" = 'likely' THEN '260;130' "
                "ELSE '1000000;1' END"))
        symbol.appendSymbolLayer(line)
    symbol.setDataDefinedProperty(QgsSymbol.Property.Opacity, QgsProperty.fromExpression(
        "CASE WHEN \"certainty\" = 'guess' THEN 70 ELSE 100 END"))
    return symbol


def dress(layer):
    """Colours and form."""
    categories = []
    for order, (value, colour, text) in enumerate(reversed(STEPS)):
        symbol = ribbon(colour)
        for i in range(symbol.symbolLayerCount()):
            symbol.symbolLayer(i).setRenderingPass(order)
        categories.insert(0, QgsRendererCategory(value, symbol, text))
    renderer = QgsCategorizedSymbolRenderer("steps_back", categories)
    renderer.setUsingSymbolLevels(True)
    layer.setRenderer(renderer)

    def setup(name, alias, kind=None, config=None, default=None):
        i = layer.fields().indexOf(name)
        layer.setFieldAlias(i, alias)
        if kind:
            layer.setEditorWidgetSetup(i, QgsEditorWidgetSetup(kind, config))
        if default is not None:
            layer.setDefaultValueDefinition(i, QgsDefaultValue(default))
        return i

    hidden = layer.fields().indexOf("fid")
    if hidden >= 0:
        layer.setEditorWidgetSetup(hidden, QgsEditorWidgetSetup("Hidden", {}))
    setup("name", "Name or letter")
    i = setup("steps_back", "How many steps back?", "ValueMap", {"map": [{t: str(v)} for v, _, t in STEPS]}, "-1")
    layer.setFieldConstraint(i, QgsFieldConstraints.Constraint.ConstraintNotNull)
    setup("certainty", "How sure are you?", "ValueMap", {"map": [{k: v} for k, v in CERTAINTY.items()]}, "'likely'")
    setup("evidence", "What do you see?", "ValueMap", {"map": [{k: v} for k, v in EVIDENCE.items()]}, "'low ground'")
    setup("note", "Why this order?", "TextEdit", {"IsMultiline": True, "UseHtml": False})


target = HERE / "old_channels.gpkg"
target.unlink(missing_ok=True)
example = QgsVectorLayer(str(DATA / "taritatu_example.fgb"), "example", "ogr")
solo = QgsVectorLayer(str(DATA / "solo_river.fgb"), "solo", "ogr")
assert example.isValid() and solo.isValid()


def copy(source, only_today):
    for f in source.getFeatures():
        if only_today and source.fields().indexOf("steps_back") >= 0 and f["steps_back"] != 0:
            continue
        new = QgsFeature(fields())
        g = f.geometry()
        g.convertToSingleType()
        new.setGeometry(g)
        new.setAttributes([f["name"], f["steps_back"], f["certainty"], f["evidence"], f["note"]]
                          if source.fields().indexOf("steps_back") >= 0
                          else ["Bengawan Solo", 0, "clear", "water", "today's river"])
        yield new


for name, source, only_today in (("taritatu_channels", example, True), ("solo_channels", solo, True),
                                 ("taritatu_example", example, False)):
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName, options.layerName = "GPKG", name
    options.actionOnExistingFile = (QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteLayer if target.exists()
                                    else QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteFile)
    writer = QgsVectorFileWriter.create(str(target), fields(), Qgis.WkbType.LineString, source.crs(),
                                        QgsProject.instance().transformContext(), options)
    for feature in copy(source, only_today):
        writer.addFeature(feature)
    del writer
    layer = QgsVectorLayer(f"{target}|layername={name}", name, "ogr")
    dress(layer)
    problem = layer.saveStyleToDatabase(name, "Old channels, Chapter 6", True, "")
    print(name, layer.featureCount(), "lines;", problem or "style stored")
    if name == "taritatu_example":
        print(layer.saveNamedStyle(str(HERE / "old_channels.qml"))[1])
    del layer

raster = QgsRasterLayer(str(DATA / "taritatu_dtm.tif"), "REM")
ramp = QgsColorRampShader(PAPER[0][0], PAPER[-1][0])
ramp.setColorRampType(QgsColorRampShader.Type.Interpolated)
ramp.setColorRampItemList([QgsColorRampShader.ColorRampItem(v, QColor(c), f"{v:+d} m") for v, c in PAPER])
shader = QgsRasterShader()
shader.setRasterShaderFunction(ramp)
renderer = QgsSingleBandPseudoColorRenderer(raster.dataProvider(), 1, shader)
renderer.setClassificationMin(PAPER[0][0])
renderer.setClassificationMax(PAPER[-1][0])
renderer.setNodataColor(QColor("#bccdc9"))
raster.setRenderer(renderer)
print(raster.saveNamedStyle(str(HERE / "river_rem_paper.qml"))[1])
sys.stdout.flush()

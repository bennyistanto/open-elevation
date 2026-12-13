"""Build qgis/river_rem.model3, the one-button model of the REM chapter, from its list of steps.

Readers do not need this: they open the .model3 file in QGIS. Run it only to change the model, with the
Python that comes with QGIS (on Windows, python-qgis.bat in the bin folder of QGIS or OSGeo4W):

  python-qgis qgis/build_model.py
"""
import sys
from pathlib import Path

from qgis.core import (QgsApplication, QgsProcessing, QgsProcessingModelAlgorithm,
                       QgsProcessingModelChildAlgorithm as Child, QgsProcessingModelChildParameterSource as Src,
                       QgsProcessingModelOutput, QgsProcessingModelParameter, QgsProcessingParameterDistance,
                       QgsProcessingParameterNumber, QgsProcessingParameterRasterDestination,
                       QgsProcessingParameterRasterLayer, QgsProcessingParameterVectorLayer)
from qgis.PyQt.QtCore import QPointF, QSizeF, Qt

app = QgsApplication([], False)
app.initQgis()
sys.path.append(str(Path(QgsApplication.pkgDataPath()) / "python" / "plugins"))
from processing.core.Processing import Processing  # noqa: E402

Processing.initialize()

model = QgsProcessingModelAlgorithm("River REM (height compared with the riverbanks)", "Open elevation", "river_rem")
model.setHelpContent({
    "ALG_DESC": "Subtracts the height of the riverbanks from a ground model. Values near 0 are as high as the "
                "banks nearby, negative values are lower (old channels, swamps), positive values are higher. "
                "The ground model must have no data over the river itself, as GEM-15 does.",
    "dtm": "Ground height in metres, in a projected coordinate system such as UTM.",
    "river": "A line down the middle of today's river.",
    "spacing": "Distance between the points where the bank height is read.",
    "radius": "Size of the circle around each point. It must reach past both banks.",
    "power": "How quickly a bank point loses influence with distance.",
})


# Layout in the Model Designer (display only): the steps in one column, each input beside the step that first uses it.
COLUMN, LEFT, TOP, ROW = 520, 150, 40, 90                                # centre x of steps and inputs, first row, row step


def add_input(param, x, y):
    comp = QgsProcessingModelParameter(param.name())
    comp.setPosition(QPointF(x, y))
    comp.setSize(QSizeF(230, 40))
    comp.setLinksCollapsed(Qt.Edge.BottomEdge, True)                      # a tidy box in the Model Designer
    model.addModelParameter(param, comp)


add_input(QgsProcessingParameterRasterLayer("dtm", "Ground model (DTM)"), LEFT, TOP)
add_input(QgsProcessingParameterVectorLayer("river", "River line", [QgsProcessing.TypeVectorLine]), COLUMN, TOP)
add_input(QgsProcessingParameterDistance("spacing", "Distance between points", 250, "dtm", minValue=1), LEFT,
          TOP + 2 * ROW)
add_input(QgsProcessingParameterDistance("radius", "Circle radius", 400, "dtm", minValue=1), LEFT, TOP + 4 * ROW)
add_input(QgsProcessingParameterNumber("power", "Interpolation power", QgsProcessingParameterNumber.Double, 3,
                                       minValue=1, maxValue=6), LEFT, TOP + 7 * ROW)

STEPS = []


def step(cid, alg, text, params):
    c = Child(alg)
    c.setChildId(cid)
    c.setDescription(text)
    c.setPosition(QPointF(COLUMN, TOP + ROW * (len(STEPS) + 1)))
    c.setSize(QSizeF(330, 50))                                            # wide enough for each name on one line
    c.setLinksCollapsed(Qt.Edge.TopEdge, True)                            # inputs and outputs folded away, so the
    c.setLinksCollapsed(Qt.Edge.BottomEdge, True)                         # steps read as one column in the designer
    for name, value in params.items():
        c.addParameterSources(name, value if isinstance(value, list) else [value])
    if STEPS:
        from qgis.core import QgsProcessingModelChildDependency as Dep
        c.setDependencies([Dep(STEPS[-1])])
    model.addChildAlgorithm(c)
    STEPS.append(cid)
    return c


given, out, val, expr = Src.fromModelParameter, Src.fromChildOutput, Src.fromStaticValue, Src.fromExpression

step("line", "native:reprojectlayer", "1. River line in the DTM's coordinate system",
     {"INPUT": given("river"), "TARGET_CRS": given("dtm")})
step("points", "native:pointsalonglines", "2. Points along the river",
     {"INPUT": out("line", "OUTPUT"), "DISTANCE": given("spacing")})
# A river line from a GeoPackage has an fid column; every point would carry the same one and be refused later
step("clean", "native:retainfields", "   Keep only the distance along the river",
     {"INPUT": out("points", "OUTPUT"), "FIELDS": val(["distance"])})
step("circles", "native:buffer", "3. A circle around each point",
     {"INPUT": out("clean", "OUTPUT"), "DISTANCE": given("radius"), "SEGMENTS": val(16), "DISSOLVE": val(False)})
step("banks", "native:zonalstatisticsfb", "4. Middle height of the ground in each circle",
     {"INPUT": out("circles", "OUTPUT"), "INPUT_RASTER": given("dtm"), "RASTER_BAND": val(1),
      "COLUMN_PREFIX": val("bank_"), "STATISTICS": val([3])})
step("centres", "native:centroids", "5. Circles back to points",
     {"INPUT": out("banks", "OUTPUT"), "ALL_PARTS": val(False)})
step("surface", "gdal:gridinversedistance", "6. Spread the bank height over the plain",
     {"INPUT": out("centres", "OUTPUT"), "Z_FIELD": val("bank_median"), "POWER": given("power"), "SMOOTHING": val(0),
      "RADIUS_1": val(0), "RADIUS_2": val(0), "NODATA": val(-9999), "DATA_TYPE": val(5),
      "EXTRA": expr("'-txe ' || @dtm_minx || ' ' || @dtm_maxx || ' -tye ' || @dtm_maxy || ' ' || @dtm_miny"
                    " || ' -outsize ' || round((@dtm_maxx - @dtm_minx) / 30) || ' ' || round((@dtm_maxy - @dtm_miny) / 30)")})
last = step("rem", "native:modelerrastercalc", "7. Ground minus bank height",
            {"LAYERS": [given("dtm"), out("surface", "OUTPUT")], "EXPRESSION": val('"A@1" - "B@1"'),
             "EXTENT": given("dtm"), "CRS": given("dtm")})
result = QgsProcessingModelOutput("rem", "REM")
result.setChildId("rem")
result.setChildOutputName("OUTPUT")
result.setPosition(QPointF(COLUMN, TOP + ROW * (len(STEPS) + 1)))   # set before it is copied into the step
result.setSize(QSizeF(230, 40))
last.setModelOutputs({"rem": result})
model.setChildAlgorithm(last)
model.updateDestinationParameters()

ok, problems = model.validate()
print("valid:", ok, problems)
dest = Path(__file__).resolve().with_name("river_rem.model3")
print("wrote", dest.name, model.toFile(str(dest)))
app.exitQgis()

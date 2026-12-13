"""Write qgis/river_rem.qml, the QGIS colours for a REM. Edit STOPS and run it with QGIS's Python:

  python-qgis qgis/build_style.py
"""
from pathlib import Path

from qgis.core import (QgsApplication, QgsColorRampShader, QgsRasterLayer, QgsRasterShader,
                       QgsSingleBandPseudoColorRenderer)
from qgis.PyQt.QtGui import QColor

# metres compared with the riverbanks, colour, legend text
STOPS = [(-5, "#10344d", "5 m lower"), (-3, "#1f6f8b", "3 m lower"), (-1.5, "#63b3a6", "1.5 m lower"),
         (0, "#f3ecd2", "as high as the banks"), (1.5, "#e3b778", "1.5 m higher"), (3, "#b9734a", "3 m higher"),
         (6, "#6e3b2e", "6 m higher or more")]
NO_DATA = "#0a1a2b"          # no data: mostly water

here = Path(__file__).resolve().parent
app = QgsApplication([], False)
app.initQgis()
layer = QgsRasterLayer(str(here.parent / "sample-data" / "taritatu_dtm.tif"), "REM")
ramp = QgsColorRampShader(STOPS[0][0], STOPS[-1][0])
ramp.setColorRampType(QgsColorRampShader.Type.Interpolated)
ramp.setColorRampItemList([QgsColorRampShader.ColorRampItem(v, QColor(c), t) for v, c, t in STOPS])
shader = QgsRasterShader()
shader.setRasterShaderFunction(ramp)
renderer = QgsSingleBandPseudoColorRenderer(layer.dataProvider(), 1, shader)
renderer.setClassificationMin(STOPS[0][0])
renderer.setClassificationMax(STOPS[-1][0])
renderer.setNodataColor(QColor(NO_DATA))
layer.setRenderer(renderer)
print(layer.saveNamedStyle(str(here / "river_rem.qml")))
app.exitQgis()

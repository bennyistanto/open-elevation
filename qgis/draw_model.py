"""Draw qgis/river_rem.model3 as QGIS shows it in the Model Designer, for Chapter 5.

Uses the same drawing as the Model Designer's Model > Export > Export as Image, without its buttons, and writes
en/images/05-model.png and id/images/05-model.png (the model's names are QGIS's own, in English, in both editions).
Run with the Python that comes with QGIS: python-qgis qgis/draw_model.py
"""
import shutil
import sys
from pathlib import Path

from qgis.core import QgsApplication, QgsProcessingContext, QgsProcessingModelAlgorithm
from qgis.gui import QgsModelGraphicsScene
from qgis.PyQt.QtCore import QRectF, Qt
from qgis.PyQt.QtGui import QColor, QImage, QPainter

HERE = Path(__file__).resolve().parent.parent
app = QgsApplication([], True)                                     # with the GUI, for fonts; no window opens
app.initQgis()
sys.path.append(str(Path(QgsApplication.pkgDataPath()) / "python" / "plugins"))
from processing.core.Processing import Processing  # noqa: E402

Processing.initialize()

model = QgsProcessingModelAlgorithm()
assert model.fromFile(str(HERE / "qgis" / "river_rem.model3")), "could not read the model"
scene = QgsModelGraphicsScene()
scene.setFlag(QgsModelGraphicsScene.Flag.FlagHideControls)         # no edit and delete buttons, as in an export
scene.setModel(model)
scene.createItems(model, QgsProcessingContext())

SCALE, PAD = 2.5, 20                                               # 2.5 x the designer's size, 20 px of margin
box = scene.itemsBoundingRect().adjusted(-PAD, -PAD, PAD, PAD)
image = QImage(int(box.width() * SCALE), int(box.height() * SCALE), QImage.Format.Format_ARGB32_Premultiplied)
image.fill(QColor("white"))
painter = QPainter(image)
painter.setRenderHint(QPainter.RenderHint.Antialiasing)
painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
scene.render(painter, QRectF(0, 0, image.width(), image.height()), box, Qt.AspectRatioMode.KeepAspectRatio)
painter.end()

out = HERE / "en" / "images" / "05-model.png"
assert image.save(str(out)), "could not save the image"
shutil.copy2(out, HERE / "id" / "images" / "05-model.png")
steps = [model.childAlgorithm(c).description() for c in model.childAlgorithms()]
print(f"{image.width()} x {image.height()} px, {len(steps)} steps: {', '.join(steps)}")
app.exitQgis()

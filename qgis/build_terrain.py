"""Run the steps of Chapter 10, sections 4 and 5: more measures of the land at Sadeng, and filling on the flat Taritatu plain.
Run with QGIS's Python, from the repository:

  python-qgis qgis/build_terrain.py [folder]

Draws 10-measures.png (slope, roughness, curvature and wetness near Sadeng) and 10-filling.png (how deep filling floods the
Taritatu plain). Prints the numbers of ledger L42 and L43. The rasters are kept in [folder] (default: a new temporary folder).
"""
import sys
import tempfile
from pathlib import Path

import numpy as np
from osgeo import gdal
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sheet import DATA, HEAD, LANG, MARGIN, SOFT, Sheet, add, processing, project, say, shade  # noqa: E402

from qgis.core import (QgsColorRampShader, QgsLineSymbol, QgsRasterLayer, QgsRasterShader,  # noqa: E402
                       QgsSingleBandPseudoColorRenderer, QgsSingleSymbolRenderer, QgsVectorLayer)
from qgis.PyQt.QtGui import QColor  # noqa: E402

out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp())
out.mkdir(parents=True, exist_ok=True)


def read(path):
    data = gdal.Open(str(path))
    band = data.GetRasterBand(1)
    a = band.ReadAsArray().astype("float64")
    if band.GetNoDataValue() is not None:
        a[a == band.GetNoDataValue()] = np.nan
    return a


def colours(layer, stops):
    """Colour a raster smoothly through (value, colour) stops."""
    ramp = QgsColorRampShader(stops[0][0], stops[-1][0])
    ramp.setColorRampType(QgsColorRampShader.Type.Interpolated)
    ramp.setClip(False)
    ramp.setColorRampItemList([QgsColorRampShader.ColorRampItem(v, QColor(c) if c else QColor(255, 255, 255, 0)) for v, c in stops])
    shader = QgsRasterShader()
    shader.setRasterShaderFunction(ramp)
    layer.setRenderer(QgsSingleBandPseudoColorRenderer(layer.dataProvider(), 1, shader))
    return layer


# Section 4: four measures of the land near Sadeng, from the filled height file of section 1
filled = processing.run("gdal:fillnodata", {"INPUT": str(DATA / "sadeng_dtm.tif"), "BAND": 1, "DISTANCE": 5, "ITERATIONS": 0,
                                            "OUTPUT": str(out / "filled.tif")})["OUTPUT"]
shape = processing.run("grass:r.slope.aspect", {"elevation": filled, "format": 0, "precision": 0, "zscale": 1, "min_slope": 0,
                                                "slope": str(out / "slope.tif"), "pcurvature": str(out / "curvature.tif")})
rough = processing.run("gdal:roughness", {"INPUT": filled, "BAND": 1, "COMPUTE_EDGES": True, "OUTPUT": str(out / "roughness.tif")})["OUTPUT"]
wet = processing.run("grass:r.watershed", {"elevation": filled, "threshold": 2000, "convergence": 5, "memory": 300, "-a": True,
                                           "tci": str(out / "wetness.tif")})["tci"]

# How each measure looks on the floor of the old valley, against the whole map
part = processing.run("native:linesubstring", {"INPUT": str(DATA / "sadeng_valley.fgb"), "START_DISTANCE": 10800, "END_DISTANCE": 99999,
                                               "OUTPUT": str(out / "valley.gpkg")})["OUTPUT"]
line = processing.run("gdal:rasterize", {"INPUT": part, "BURN": 1, "UNITS": 1, "WIDTH": 30, "HEIGHT": 30, "EXTENT": QgsRasterLayer(filled).extent(),
                                         "DATA_TYPE": 0, "INIT": 0, "OUTPUT": str(out / "valley.tif")})["OUTPUT"]
floor = read(line) == 1
assert floor.shape == read(filled).shape, "the valley line must lie on the same grid as the heights"
MEASURES = {"slope": shape["slope"], "roughness": rough, "curvature": shape["pcurvature"], "wetness": wet}
values = {name: read(path) for name, path in MEASURES.items()}
for name, a in values.items():
    print(f"{name:10s} middle on the valley floor {np.nanmedian(a[floor]):8.4f}, on the whole map {np.nanmedian(a):8.4f}")
wetness = values["wetness"]
print(f"wetness: the wettest tenth of the map starts at {np.nanquantile(wetness, 0.9):.1f}; "
      f"{np.nanmean(wetness[floor] >= np.nanquantile(wetness, 0.9)):.0%} of the valley floor is in it")

# Section 5: fill the Taritatu plain, and see how deep the filling floods it
plain = processing.run("gdal:fillnodata", {"INPUT": str(DATA / "taritatu_dtm.tif"), "BAND": 1, "DISTANCE": 100, "ITERATIONS": 0,
                                           "OUTPUT": str(out / "taritatu_filled_gaps.tif")})["OUTPUT"]
level = processing.run("grass:r.fill.dir", {"input": plain, "format": 0, "output": str(out / "taritatu_level.tif"),
                                            "direction": str(out / "taritatu_direction.tif"),
                                            "areas": str(out / "taritatu_areas.tif")})["output"]
depth = processing.run("gdal:rastercalculator", {"INPUT_A": level, "BAND_A": 1, "INPUT_B": plain, "BAND_B": 1, "FORMULA": "A - B",
                                                 "RTYPE": 5, "NO_DATA": -9999, "OUTPUT": str(out / "taritatu_depth.tif")})["OUTPUT"]
d = read(depth)
river = read(DATA / "taritatu_river_map.tif")
land = np.isfinite(read(DATA / "taritatu_dtm.tif")) & np.isfinite(d)
low = land & (river < -1)
print(f"filling raises {np.mean(d[land] > 0.05):.1%} of the land by more than 5 cm, {np.mean(d[land] > 0.5):.1%} by more than 50 cm, {np.mean(d[land] > 1):.2%} by more than 1 m; "
      f"deepest {np.nanmax(d[land]):.1f} m")
print(f"of the land more than 1 m below the banks in the river map ({low.sum() * 225 / 1e6:.0f} km2): "
      f"{np.mean(d[low] > 0.05):.0%} raised by more than 5 cm, {np.mean(d[low] > 0.5):.1%} by more than 50 cm, middle {np.median(d[low]):.1f} m")
patches, count = ndimage.label(d > 0.05)
largest = np.bincount(patches.ravel())[1:].max() * 225 / 1e6
print(f"filled hollows (connected patches raised by more than 5 cm): {count}, the largest {largest:.2f} km2")
print("rasters in", out)

# Figure 10-measures.png: four maps of the same box as 10-shapes.png
relief = shade(add(QgsRasterLayer(filled, "Relief")), 0.55)
valley = add(QgsVectorLayer(part, "Valley", "ogr"))
valley.setRenderer(QgsSingleSymbolRenderer(QgsLineSymbol.createSimple({"color": "#c4553a", "width": "0.6", "capstyle": "round",
                                                                        "joinstyle": "round", "line_style": "dash"})))
STYLE = {"slope": [(0, "#f3ecd2"), (10, "#e0a866"), (25, "#a9543a"), (45, "#4a211a")],
         "roughness": [(0, "#f3ecd2"), (10, "#e0a866"), (30, "#a9543a"), (60, "#4a211a")],
         "curvature": [(-0.01, "#2f7f95"), (0, "#f3ecd2"), (0.01, "#a9543a")],           # GRASS: concave below zero, convex above
         "wetness": [(2, "#f3ecd2"), (6, "#a3c4a0"), (10, "#2f7f95"), (14, "#10344d")]}
layers = {name: colours(add(QgsRasterLayer(path, name)), STYLE[name]) for name, path in MEASURES.items()}
project.setCrs(relief.crs())
X, Y = relief.extent().xMinimum(), relief.extent().yMinimum()
box = (X + 300, Y + 2500, X + 25000, Y + 26300)
W, gap = 200, 8
wide = (W - 2 * MARGIN - gap) / 2
high = wide * (box[3] - box[1]) / (box[2] - box[0])
top = MARGIN + 24
row = high + 20
sheet = Sheet(W, top + 2 * row + 12 + MARGIN)
sheet.text("Four measures of the land near Sadeng", MARGIN, MARGIN - 2, 170, 20, HEAD, True, h=10)
sheet.text("The same box as the landform map, with the old valley as a dashed line", MARGIN, MARGIN + 8.5, 170, 10, HEAD, colour=SOFT,
           italic=True, h=6)
PANELS = [("a", "Slope", "slope", ["0°", "10°", "25°", "45°"]),
          ("b", "Roughness", "roughness", ["0 m", "10 m", "30 m", "60 m"]),
          ("c", "Profile curvature", "curvature", ["hollow", "straight", "rounded"]),
          ("d", "Wetness index", "wetness", ["2, dry", "6", "10", "14, wet"])]
for i, (letter, words, name, labels) in enumerate(PANELS):
    x, y = MARGIN + i % 2 * (wide + gap), top + i // 2 * row
    sheet.text(letter, x, y - 6, 5, 10, HEAD, True)
    sheet.text(words, x + 5, y - 5.8, 80, 9)
    m = sheet.map([valley, relief, layers[name]], box, x, y, wide, degrees=0.1 if i == 2 else None)
    m.setBackgroundColor(QColor("#dfe9ea"))                                # the sea
    key = y + high + (9 if i == 2 else 3)
    step = (wide - 10) / len(labels)
    for k, (label, (_, colour)) in enumerate(zip(labels, STYLE[name])):
        sheet.box(x + k * step, key, 5, 3.2, colour, "solid")
        sheet.text(label, x + k * step + 6, key - 0.3, step - 6, 7)
base = top + 2 * row - 1
sheet.north(sheet.scale_bar(m, base, 2.5) - 6, base, 8)
sheet.text("Slope and curvature: GRASS r.slope.aspect. Roughness: GDAL, the largest height difference between a cell and its neighbours. Wetness: GRASS "
           "r.watershed. Height: GEM-15 v1.1, this dataset is produced by Google, CC BY 4.0. OSGeo Indonesia, made with GRASS and QGIS.",
           MARGIN, base - 1, 125, 6.5, colour=SOFT, h=12)
sheet.save("10-measures.png")

# Figure 10-filling.png: how deep filling floods the Taritatu plain
for layer in list(project.mapLayers().values()):
    project.removeMapLayer(layer)
ground = shade(add(QgsRasterLayer(str(DATA / "taritatu_dtm.tif"), "Relief")), 0.5)   # water stays empty
land = colours(add(QgsRasterLayer(str(DATA / "taritatu_dtm.tif"), "Land")), [(-500, "#f3ecd2"), (5000, "#f3ecd2")])
flood = add(QgsRasterLayer(depth, "Filled"))
colours(flood, [(0, None), (0.049, None), (0.05, "#f2d39b"), (1, "#d98a5a"), (3, "#8c3b2a"), (6, "#4a211a")])
rem = add(QgsRasterLayer(str(DATA / "taritatu_river_map.tif"), "River map"), "river_rem.qml")
project.setCrs(rem.crs())
X, Y = rem.extent().xMinimum(), rem.extent().yMinimum()
box = (X + 6000, Y + 4000, X + 30000, Y + 18000)
wide = W - 2 * MARGIN
high = (wide - gap) / 2 * (box[3] - box[1]) / (box[2] - box[0])
half = (wide - gap) / 2
sheet = Sheet(W, top + high + 35 + MARGIN)
sheet.text("Filling the Taritatu plain", MARGIN, MARGIN - 2, 170, 20, HEAD, True, h=10)
sheet.text("Before and after GRASS r.fill.dir, on the same part of the plain", MARGIN, MARGIN + 8.5, 170, 10, HEAD, colour=SOFT, italic=True, h=6)
for i, (letter, words, layers_) in enumerate((("a", "River map, from Chapter 5", [rem]), ("b", "Depth added by filling", [flood, ground, land]))):
    x = MARGIN + i * (half + gap)
    sheet.text(letter, x, top - 6, 5, 10, HEAD, True)
    sheet.text(words, x + 5, top - 5.8, 80, 9)
    m = sheet.map(layers_, box, x, top, half, degrees=0.05 if i == 0 else None)
    m.setBackgroundColor(QColor("#0a1a2b"))                               # water: no height, as in map a
key = top + high + 9
for k, (colour, words) in enumerate((("#1f6f8b", "below the banks"), ("#f3ecd2", "at the banks"), ("#b9734a", "above the banks"))):
    sheet.box(MARGIN + k * 30, key, 5, 3.2, colour, "solid")
    sheet.text(words, MARGIN + k * 30 + 6, key - 0.3, 24, 7)
for k, (colour, words) in enumerate((("#f2d39b", "up to 1 m"), ("#d98a5a", "1 to 3 m"), ("#8c3b2a", "more than 3 m"))):
    sheet.box(MARGIN + half + gap + k * 26, key, 5, 3.2, colour, "solid")
    sheet.text(words, MARGIN + half + gap + k * 26 + 6, key - 0.3, 20, 7)
sheet.box(MARGIN, key + 5.5, 5, 3.2, "#0a1a2b", "solid")
sheet.text("water", MARGIN + 6, key + 5.2, 24, 7)
sheet.north(sheet.scale_bar(m, key + 12, 2) - 6, key + 12, 8)
sheet.text("Filling raises every closed hollow to the height of its lowest outlet. Here most low ground already drains to the river, so only small hollows fill. "
           "Height: GEM-15 v1.1, this dataset is produced by Google, CC BY 4.0. OSGeo Indonesia, made with GRASS and QGIS.",
           MARGIN, key + 11, 125, 6.5, colour=SOFT, h=10)
sheet.save("10-filling.png")

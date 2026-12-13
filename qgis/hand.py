"""HAND, height above the nearest drainage, as a tool for the QGIS Processing Toolbox (Chapter 9).

Add it once with Processing > Toolbox > Scripts (the Python icon) > Add Script to Toolbox, and pick this file. It then appears
under Scripts > Open elevation > Height above nearest drainage (HAND).

From every cell it follows the flow directions downhill, cell by cell, until it reaches a stream cell. HAND is the height of the
cell minus the height of that stream cell. Cells whose water leaves the map before it reaches a stream get no value.

Flow directions as written by GRASS r.watershed (drainage): 1 = north-east, 2 = north, and so on against the clock to 8 = east.
Use the streams of the same run, so that every path meets its stream. Zero and negative values end the path.
"""
import numpy as np
from osgeo import gdal
from qgis.core import (QgsProcessingAlgorithm, QgsProcessingException, QgsProcessingParameterRasterDestination,
                       QgsProcessingParameterRasterLayer)

STEPS = {1: (-1, 1), 2: (-1, 0), 3: (-1, -1), 4: (0, -1), 5: (1, -1), 6: (1, 0), 7: (1, 1), 8: (0, 1)}   # row and column change
NODATA = -9999.0


def read(layer):
    data = gdal.Open(layer.source())
    band = data.GetRasterBand(1)
    values = band.ReadAsArray().astype(float)
    if band.GetNoDataValue() is not None:
        values[values == band.GetNoDataValue()] = np.nan
    return data, values


def height_above_drainage(ground, direction, streams):
    """Return HAND for three arrays of the same shape. Streams: any value above 0 is a stream cell."""
    rows, cols = ground.shape
    here = np.arange(ground.size).reshape(ground.shape)
    after = np.full(ground.shape, -1)                         # the next cell downhill, or -1 where the path ends
    for code, (dr, dc) in STEPS.items():
        r, c = np.nonzero(direction == code)
        r2, c2 = r + dr, c + dc
        inside = (r2 >= 0) & (r2 < rows) & (c2 >= 0) & (c2 < cols)
        after[r[inside], c[inside]] = here[r2[inside], c2[inside]]
    is_stream = np.nan_to_num(streams) > 0
    after[is_stream] = here[is_stream]                        # a stream cell is its own end
    after = after.ravel()
    for _ in range(64):                                       # each round doubles the length of path covered
        longer = np.where(after >= 0, after[np.maximum(after, 0)], -1)
        if np.array_equal(longer, after):
            break
        after = longer
    end = after.reshape(ground.shape)
    reached = (end >= 0) & is_stream.ravel()[np.maximum(end, 0)]
    hand = np.full(ground.shape, np.nan)
    hand[reached] = ground[reached] - ground.ravel()[end[reached]]
    return hand


class HeightAboveDrainage(QgsProcessingAlgorithm):
    def name(self):
        return "hand"

    def displayName(self):
        return "Height above nearest drainage (HAND)"

    def group(self):
        return "Open elevation"

    def groupId(self):
        return "openelevation"

    def shortHelpString(self):
        return ("Follows the flow directions from every cell to the first stream cell and gives the height above it. "
                "Drainage directions and streams from one run of GRASS r.watershed, on the same grid as the ground.")

    def createInstance(self):
        return HeightAboveDrainage()

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterRasterLayer("GROUND", "Ground height"))
        self.addParameter(QgsProcessingParameterRasterLayer("DIRECTION", "Drainage directions from r.watershed"))
        self.addParameter(QgsProcessingParameterRasterLayer("STREAMS", "Streams"))
        self.addParameter(QgsProcessingParameterRasterDestination("OUTPUT", "HAND"))

    def processAlgorithm(self, parameters, context, feedback):
        layers = [self.parameterAsRasterLayer(parameters, key, context) for key in ("GROUND", "DIRECTION", "STREAMS")]
        (data, ground), (_, direction), (_, streams) = [read(layer) for layer in layers]
        if not ground.shape == direction.shape == streams.shape:
            raise QgsProcessingException("The three layers must have the same number of rows and columns.")
        hand = height_above_drainage(ground, direction, streams)
        feedback.pushInfo(f"HAND for {np.isfinite(hand).mean():.0%} of the cells")
        path = self.parameterAsOutputLayer(parameters, "OUTPUT", context)
        out = gdal.GetDriverByName("GTiff").Create(path, data.RasterXSize, data.RasterYSize, 1, gdal.GDT_Float32, ["COMPRESS=DEFLATE"])
        out.SetGeoTransform(data.GetGeoTransform())
        out.SetProjection(data.GetProjection())
        out.GetRasterBand(1).SetNoDataValue(NODATA)
        out.GetRasterBand(1).WriteArray(np.where(np.isfinite(hand), hand, NODATA))
        out = None
        return {"OUTPUT": path}

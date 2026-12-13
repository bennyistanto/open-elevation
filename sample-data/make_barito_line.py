"""Make the example river line of Chapter 3, for the Barito at Buntok, from the map the reader clips there.

  python sample-data/make_barito_line.py temp/barito_dtm.tif

Follows the empty (water) cells of GEM-15 from the top of the map to the bottom, then thins the line to a few points, like
a line drawn by hand. Writes barito_river.fgb, next to this script. Needs: numpy, scipy, rasterio, geopandas.
"""
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from make_sample import trace
from scipy import ndimage as nd
from shapely.geometry import LineString

HERE = Path(__file__).resolve().parent
with rasterio.open(sys.argv[1]) as src:
    empty, tr, crs = src.read(1, masked=True).mask, src.transform, src.crs
labels, _ = nd.label(nd.binary_closing(empty, iterations=2))
river = labels == np.bincount(labels.ravel())[1:].argmax() + 1
half = nd.distance_transform_edt(river)
h = len(river)
row, col = trace(river, [(3, half[3].argmax()), (h - 4, half[h - 4].argmax())])
line = LineString(np.c_[tr.c + (nd.gaussian_filter1d(col * 1.0, 12, mode="nearest") + 0.5) * tr.a,
                        tr.f + (nd.gaussian_filter1d(row * 1.0, 12, mode="nearest") + 0.5) * tr.e]).simplify(50)
gpd.GeoDataFrame({"river": ["Barito"]}, geometry=[line], crs=crs).to_file(HERE / "barito_river.fgb", driver="FlatGeobuf")
print(f"{line.length / 1000:.1f} km, {len(line.coords)} points")

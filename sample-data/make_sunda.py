"""Make the land and seabed height of Chapter 12. Run with QGIS's Python, which can read JPEG 2000:

  python-qgis sample-data/make_sunda.py

Writes sunda_seabed.tif: GEBCO 2025, 1 arc-minute (about 1.8 km), whole metres above sea level, from 98 to 120 degrees
east and 9 degrees south to 14 degrees north. Source: the version that the GMT project distributes, two files of 2 MB.
"""
import tempfile
import urllib.request
from pathlib import Path

from osgeo import gdal

gdal.UseExceptions()
HERE = Path(__file__).resolve().parent
URL = "https://oceania.generic-mapping-tools.org/server/earth/earth_gebco/earth_gebco_01m_g/{0}.earth_gebco_01m_g.jp2"
half = 0.5 / 60                                                # heights sit on whole minutes, so cells start half a minute before

folder = Path(tempfile.mkdtemp())
parts = []
for name in ("S30E090", "N00E090"):
    urllib.request.urlretrieve(URL.format(name), folder / f"{name}.jp2")
    parts.append(str(folder / f"{name}.jp2"))
joined = gdal.BuildVRT("", parts)
out = gdal.Translate(str(HERE / "sunda_seabed.tif"), joined, projWin=[98 - half, 14 + half, 120 + half, -9 - half],
                     outputSRS="EPSG:4326", creationOptions=["COMPRESS=DEFLATE", "PREDICTOR=2", "ZLEVEL=9", "TILED=YES"])
out.SetMetadataItem("CREDIT", "GEBCO Compilation Group (2025), GEBCO 2025 Grid, doi:10.5285/37c52e96-24ea-67ce-e063-7086abc05f29. "
                              "1 arc-minute version distributed by the GMT project.")
out.GetRasterBand(1).SetDescription("Metres above sea level")
print(out.RasterXSize, out.RasterYSize, out.GetRasterBand(1).ComputeRasterMinMax())
out = None
print(round((HERE / "sunda_seabed.tif").stat().st_size / 1e6, 1), "MB")

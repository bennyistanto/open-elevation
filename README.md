# Open Elevation Data: River and Landform Mapping

<!-- working-repo -->
> This is the working repository. The published version is rendered at <https://osgeo.id/open-elevation/en/> from the
> source at <https://github.com/osgeoid/open-elevation>, where issues and pull requests go.
<!-- /working-repo -->

A tutorial by [OSGeo Indonesia](https://osgeo.id/) on finding old river channels in Indonesia with open elevation data
and free software, mostly in QGIS. It follows the **Taritatu** in Papua (138.999 to 139.340 E, 3.500 to 3.240 S, a box
of about 38 by 29 km) and the **Bengawan Solo** in East Java from a height file to a map of where the river ran
before, then uses the same data for a dry valley, two volcanoes and the bottom of the Java Sea, and ends with one
printed page. Bahasa Indonesia: [README.id.md](README.id.md).

**Read it at [osgeo.id/open-elevation](https://osgeo.id/open-elevation/)**, in English or Bahasa Indonesia.

![The Taritatu pulled straight: 36 km of the river map along the middle line of its meander belt, upstream on the right. Blue is ground lower than the riverbanks, brown is higher.](assets/hero/hero.webp)

| | Chapter | Bab |
|---|---|---|
| 1 | [Introduction to old river channels](en/01-introduction.qmd) | [Pengenalan alur sungai lama](id/01-introduction.qmd) |
| 2 | [Elevation models and height reference](en/02-elevation-models.qmd) | [Model elevasi dan acuan ketinggian](id/02-elevation-models.qmd) |
| 3 | [Downloading elevation data](en/03-download-data.ipynb) | [Mengunduh data elevasi](id/03-download-data.ipynb) |
| 4 | [Preparing elevation data](en/04-prepare-data.qmd) | [Menyiapkan data elevasi](id/04-prepare-data.qmd) |
| 5 | [Relative elevation model (REM)](en/05-relative-elevation-model.ipynb) | [Model elevasi relatif (REM)](id/05-relative-elevation-model.ipynb) |
| 6 | [Mapping old river channels](en/06-mapping-old-channels.qmd) | [Pemetaan alur sungai lama](id/06-mapping-old-channels.qmd) |
| 7 | [Cross sections and straightened river map](en/07-cross-sections.ipynb) | [Penampang melintang dan peta sungai yang diluruskan](id/07-cross-sections.ipynb) |
| 8 | [Accuracy assessment with ICESat-2](en/08-accuracy-assessment.ipynb) | [Uji akurasi dengan ICESat-2](id/08-accuracy-assessment.ipynb) |
| 9 | [Settlements and floodplain elevation](en/09-settlements.qmd) | [Permukiman dan elevasi dataran banjir](id/09-settlements.qmd) |
| 10 | [Landform classification](en/10-landforms.qmd) | [Klasifikasi bentuk lahan](id/10-landforms.qmd) |
| 11 | [Horizon and sunrise calculation](en/11-horizon-and-sunrise.ipynb) | [Perhitungan cakrawala dan matahari terbit](id/11-horizon-and-sunrise.ipynb) |
| 12 | [Submerged rivers of the Sunda Shelf](en/12-sunda-shelf-rivers.qmd) | [Sungai yang terendam di Paparan Sunda](id/12-sunda-shelf-rivers.qmd) |
| 13 | [Planning the infographic](en/13-planning-the-infographic.qmd) | [Merencanakan infografis](id/13-planning-the-infographic.qmd) |
| 14 | [Free-style infographic in QGIS and Inkscape](en/14-free-style-infographic.qmd) | [Infografis gaya bebas dengan QGIS dan Inkscape](id/14-free-style-infographic.qmd) |
| 15 | [Academic infographic in Python](en/15-academic-infographic-python.ipynb) | [Infografis akademik dengan Python](id/15-academic-infographic-python.ipynb) |

## Who it is for

Anyone who has opened a map in QGIS, or wants to. Most chapters need no programming: Chapters 3 and 5 offer Python as
an option, Chapters 7, 8 and 11 do part of their work in it, and Chapter 15 draws a whole page with it. Chapter 1
starts from a finished map, so readers new to maps can begin there.

## What it is, and is not

- **A tutorial, not a geological survey.** It is about reading open elevation data with free software.
- **The old channels are read from heights, not checked in the field.** The traced channels are one example reading;
  which one is older comes from where one channel stops at another, not from dating.
- **Height under forest is a model.** GEM-15 removes the trees, but under dense forest the ground can still be a few
  metres off. Along the Taritatu, half of the ICESat-2 laser points are within about 1 m of it, and one in ten is more
  than 3 m off (Chapter 8).
- **Not a flood map.** Chapter 9 measures how high buildings stand above the river; it knows nothing of dikes, pumps
  and gates, or of how high the water comes.

## Running the chapters

1. **Install [QGIS](https://qgis.org/).** The chapters were tested with QGIS 4.4.0 on Windows 11. Its usual installer
   brings the GRASS tools that Chapters 9 to 12 use (GRASS 8.5.0 was tested). Chapter 14 also uses
   [Inkscape](https://inkscape.org/) (1.3.2 was tested).
2. **Download this repository.** The data for every chapter is in `sample-data/` (about 36 MB), so no account or
   large download is needed. Chapter 3 shows how to cut the same data for any river in Indonesia.
3. **Open the chapter pages** and follow them in QGIS. The projects they open are in `qgis/`.
4. **For the Python parts**, create the environment: `conda env create -f environment.yml`, then
   `conda activate open-elevation`, and open the notebooks in `en/` or `id/` with that environment's kernel. They were
   run with Python 3.14 and GDAL 3.12. Each notebook ends with a checkpoint that stops with an error if its results are
   not what the chapter expects.

The notebooks are stored with the outputs of the author's run; running them replaces those outputs with yours.

## Data

| Data | Where it comes from | In the repository? | Chapter |
|---|---|---|---|
| GEM-15 v1.1, ground and surface heights, 15 m | Google, CC BY 4.0; QGIS reads it online without an account (Chapter 3), and it is in Earth Engine | clips in `sample-data/` | 1 to 15 |
| Copernicus DEM GLO-30 | ESA and Airbus, through the Planetary Computer STAC catalogue (Chapter 3) | clips | 2, 3, 5, 8, 11, 14, 15 |
| GEDTM30 v1.2 | OpenGeoHub, CC BY 4.0 | clips | 8, 14 |
| ICESat-2 ATL08 laser heights | NASA, through OpenAltimetry | points along the Taritatu and the Solo | 8, 9, 14, 15 |
| ESA WorldCover 2021 | ESA, CC BY 4.0 | clips | 4, 7, 8, 14, 15 |
| Global Surface Water v1.4 | EC JRC and Google | `taritatu_change.tif` | 6 |
| Sentinel-2 true colour | Copernicus | clips of 2020 and 2023 | 2, 4, 6 |
| Buildings | Overture Maps release 2026-11-18.0 (OpenStreetMap, Google, Microsoft), ODbL | `solo_buildings.fgb` | 9 |
| Seabed | GEBCO 2025 Grid | `sunda_seabed.tif`, 1 arc-minute | 12 |

The scripts that cut these clips are next to them in `sample-data/` (`make_sample.py`, `make_more.py` and the others).

## Where the numbers come from

Every number in the chapters comes from a cell output in the same chapter or from a row of [`ledger.md`](ledger.md),
published as the sources page of the website. Each row says how a fact was measured, with which script and when, or
where and when it was read.

## Repository layout

| Path | What it holds |
|---|---|
| `en/`, `id/` | the chapters (QGIS chapters as pages, Python chapters as executed notebooks) and the home pages, in English and Bahasa Indonesia |
| `tutorial.yml` | chapter titles, summaries and order in both languages; menus and chapter tables are built from it |
| `ledger.md` | the source ledger |
| `sample-data/` | small clips of the data and the scripts that made them |
| `qgis/` | the QGIS projects, styles, the river map model (`river_rem.model3`), the traced channels (`old_channels.gpkg`), and the `build_*.py` scripts that make the projects and the Part V page |
| `figures/` | the scripts that draw and check the figures of the chapters, `hero.py` for the image above, and `words_id.json`, the Indonesian words in the figures |
| `tools/` | the site tools (`site.py`, `prepare.py`, `check_site.py`, `check_size.py`) and `translations.py`, which says whether each translation is up to date |
| `environment.yml` | the conda environment for the Python parts |
| `.github/workflows/` | `publish.yml`, which renders the chapters and publishes the site |
| `_quarto.yml`, `index.qmd`, `assets/` | the website, in the structure and style of [osgeo.id](https://osgeo.id/) |

The website is built by GitHub Actions with [Quarto](https://quarto.org/): the notebooks already hold their outputs,
so publishing runs no chapter. To build it yourself: `python tools/site.py render` (Quarto 1.11 or later; add
`--outside <folder>` when the repository sits in a cloud-synced folder), or `python tools/site.py preview` while
writing.

## Contributing

Corrections, new chapters and translations are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md). Questions and
corrections: [issues](https://github.com/osgeoid/open-elevation/issues).

## Licence and citation

Code under the [Mozilla Public License 2.0](LICENSE); text and figures under [CC BY 4.0](LICENSE-CONTENT.md). The data keep their own
terms, listed on the home page and the sources page. To cite the tutorial, use [CITATION.cff](CITATION.cff) ("Cite
this repository" on GitHub).

GEM-15: this dataset is produced by Google. Contains modified Copernicus Sentinel data 2020, 2021 and 2023. Buildings
© OpenStreetMap contributors, Overture Maps Foundation.

Maintained by Benny Istanto for OSGeo Indonesia.

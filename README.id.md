# Data Elevasi Terbuka: Pemetaan Sungai dan Bentuk Lahan

<!-- working-repo -->
> Ini adalah repositori kerja. Versi terbitnya dirender di <https://osgeo.id/open-elevation/id/> dari sumber di
> <https://github.com/osgeoid/open-elevation>, tempat issue dan pull request diajukan.
<!-- /working-repo -->

Tutorial dari [OSGeo Indonesia](https://osgeo.id/) tentang menemukan alur sungai lama di Indonesia dengan data elevasi
terbuka dan perangkat lunak bebas, sebagian besar di QGIS. Tutorial ini mengikuti **Sungai Taritatu** di Papua
(138,999 sampai 139,340 BT, 3,500 sampai 3,240 LS, kotak berukuran sekitar 38 kali 29 km) dan **Bengawan Solo** di Jawa
Timur, dari sebuah file ketinggian sampai peta tempat sungai pernah mengalir, lalu memakai data yang sama untuk lembah
kering, dua gunung api, dan dasar Laut Jawa, dan diakhiri dengan satu halaman cetak. English: [README.md](README.md).

**Baca di [osgeo.id/open-elevation](https://osgeo.id/open-elevation/)**, dalam bahasa Indonesia atau bahasa Inggris.

![Sungai Taritatu diluruskan: 36 km peta sungai di sepanjang garis tengah sabuk kelokannya, hulu di kanan. Biru adalah tanah yang lebih rendah dari tebing sungai, cokelat lebih tinggi.](assets/hero/hero.webp)

| | Bab | Chapter |
|---|---|---|
| 1 | [Pengenalan alur sungai lama](id/01-introduction.qmd) | [Introduction to old river channels](en/01-introduction.qmd) |
| 2 | [Model elevasi dan acuan ketinggian](id/02-elevation-models.qmd) | [Elevation models and height reference](en/02-elevation-models.qmd) |
| 3 | [Mengunduh data elevasi](id/03-download-data.ipynb) | [Downloading elevation data](en/03-download-data.ipynb) |
| 4 | [Menyiapkan data elevasi](id/04-prepare-data.qmd) | [Preparing elevation data](en/04-prepare-data.qmd) |
| 5 | [Model elevasi relatif (REM)](id/05-relative-elevation-model.ipynb) | [Relative elevation model (REM)](en/05-relative-elevation-model.ipynb) |
| 6 | [Pemetaan alur sungai lama](id/06-mapping-old-channels.qmd) | [Mapping old river channels](en/06-mapping-old-channels.qmd) |
| 7 | [Penampang melintang dan peta sungai yang diluruskan](id/07-cross-sections.ipynb) | [Cross sections and straightened river map](en/07-cross-sections.ipynb) |
| 8 | [Uji akurasi dengan ICESat-2](id/08-accuracy-assessment.ipynb) | [Accuracy assessment with ICESat-2](en/08-accuracy-assessment.ipynb) |
| 9 | [Permukiman dan elevasi dataran banjir](id/09-settlements.qmd) | [Settlements and floodplain elevation](en/09-settlements.qmd) |
| 10 | [Klasifikasi bentuk lahan](id/10-landforms.qmd) | [Landform classification](en/10-landforms.qmd) |
| 11 | [Perhitungan cakrawala dan matahari terbit](id/11-horizon-and-sunrise.ipynb) | [Horizon and sunrise calculation](en/11-horizon-and-sunrise.ipynb) |
| 12 | [Sungai yang terendam di Paparan Sunda](id/12-sunda-shelf-rivers.qmd) | [Submerged rivers of the Sunda Shelf](en/12-sunda-shelf-rivers.qmd) |
| 13 | [Merencanakan infografis](id/13-planning-the-infographic.qmd) | [Planning the infographic](en/13-planning-the-infographic.qmd) |
| 14 | [Infografis gaya bebas dengan QGIS dan Inkscape](id/14-free-style-infographic.qmd) | [Free-style infographic in QGIS and Inkscape](en/14-free-style-infographic.qmd) |
| 15 | [Infografis akademik dengan Python](id/15-academic-infographic-python.ipynb) | [Academic infographic in Python](en/15-academic-infographic-python.ipynb) |

## Untuk siapa

Siapa saja yang pernah membuka peta di QGIS, atau ingin mencobanya. Sebagian besar bab tidak memerlukan pemrograman:
Bab 3 dan 5 menawarkan Python sebagai pilihan, Bab 7, 8, dan 11 mengerjakan sebagian pekerjaannya dengan Python, dan
Bab 15 menggambar satu halaman penuh dengan Python. Bab 1 dimulai dari peta yang sudah jadi, sehingga pembaca yang baru
mengenal peta bisa mulai dari sana.

## Cakupan dan batasan

- **Tutorial, bukan survei geologi.** Isinya tentang membaca data elevasi terbuka dengan perangkat lunak bebas.
- **Alur lama dibaca dari ketinggian, tidak diperiksa di lapangan.** Alur yang ditelusuri adalah satu contoh
  tafsiran; mana yang lebih tua ditentukan dari tempat satu alur berhenti di alur lain, bukan dari penanggalan.
- **Ketinggian di bawah hutan adalah model.** GEM-15 membuang pohon-pohonnya, tetapi di bawah hutan lebat ketinggian
  tanah masih bisa meleset beberapa meter. Di sepanjang Sungai Taritatu, separuh titik laser ICESat-2 cocok dalam
  sekitar 1 m, dan satu dari sepuluh meleset lebih dari 3 m (Bab 8).
- **Bukan peta banjir.** Bab 9 mengukur seberapa tinggi bangunan berdiri di atas sungai; bab itu tidak tahu apa-apa
  tentang tanggul, pompa, dan pintu air, atau seberapa tinggi air datang.

## Menjalankan bab-bab

1. **Pasang [QGIS](https://qgis.org/).** Bab-bab diuji dengan QGIS 4.4.0 di Windows 11. Pemasang biasanya sudah
   menyertakan alat-alat GRASS yang dipakai Bab 9 sampai 12 (yang diuji GRASS 8.5.0). Bab 14 juga memakai
   [Inkscape](https://inkscape.org/) (yang diuji 1.3.2).
2. **Unduh repositori ini.** Data untuk setiap bab ada di `sample-data/` (sekitar 36 MB), sehingga tidak perlu akun
   atau unduhan besar. Bab 3 menunjukkan cara memotong data yang sama untuk sungai mana pun di Indonesia.
3. **Buka halaman bab** dan ikuti di QGIS. Proyek yang dibukanya ada di `qgis/`.
4. **Untuk bagian Python**, buat environment: `conda env create -f environment.yml`, lalu
   `conda activate open-elevation`, dan buka notebook di `id/` atau `en/` dengan kernel environment tersebut. Notebook
   dijalankan dengan Python 3.14 dan GDAL 3.12. Setiap notebook diakhiri dengan checkpoint yang berhenti dengan galat
   bila hasilnya tidak sesuai dengan yang diharapkan bab tersebut.

Notebook disimpan bersama keluaran dari eksekusi penulis; menjalankannya akan mengganti keluaran itu dengan
keluaran Anda.

## Data

| Data | Asalnya | Ada di repositori? | Bab |
|---|---|---|---|
| GEM-15 v1.1, ketinggian tanah dan permukaan, 15 m | Google, CC BY 4.0; QGIS membacanya secara daring tanpa akun (Bab 3), dan tersedia di Earth Engine | potongan di `sample-data/` | 1 sampai 15 |
| Copernicus DEM GLO-30 | ESA dan Airbus, melalui katalog STAC Planetary Computer (Bab 3) | potongan | 2, 3, 5, 8, 11, 14, 15 |
| GEDTM30 v1.2 | OpenGeoHub, CC BY 4.0 | potongan | 8, 14 |
| Ketinggian laser ICESat-2 ATL08 | NASA, melalui OpenAltimetry | titik-titik di sepanjang Taritatu dan Solo | 8, 9, 14, 15 |
| ESA WorldCover 2021 | ESA, CC BY 4.0 | potongan | 4, 7, 8, 14, 15 |
| Global Surface Water v1.4 | EC JRC dan Google | `taritatu_change.tif` | 6 |
| Sentinel-2 warna alami | Copernicus | potongan tahun 2020 dan 2023 | 2, 4, 6 |
| Bangunan | Overture Maps rilis 2026-11-18.0 (OpenStreetMap, Google, Microsoft), ODbL | `solo_buildings.fgb` | 9 |
| Dasar laut | GEBCO 2025 Grid | `sunda_seabed.tif`, 1 menit busur | 12 |

Skrip yang memotong data ini ada di sampingnya di `sample-data/` (`make_sample.py`, `make_more.py`, dan lainnya).

## Asal angka-angka

Setiap angka dalam bab berasal dari keluaran sel di bab yang sama atau dari satu baris di [`ledger.md`](ledger.md),
yang diterbitkan sebagai halaman sumber di situs web. Setiap baris menjelaskan bagaimana sebuah fakta diukur, dengan
skrip apa dan kapan, atau di mana dan kapan dibaca.

## Susunan repositori

| Path | Isinya |
|---|---|
| `en/`, `id/` | bab-bab (bab QGIS sebagai halaman, bab Python sebagai notebook yang sudah dijalankan) dan halaman beranda, dalam bahasa Inggris dan bahasa Indonesia |
| `tutorial.yml` | judul, ringkasan, dan urutan bab dalam kedua bahasa; menu dan tabel bab dibuat darinya |
| `ledger.md` | ledger sumber |
| `sample-data/` | potongan kecil data dan skrip yang membuatnya |
| `qgis/` | proyek QGIS, style, model peta sungai (`river_rem.model3`), alur yang ditelusuri (`old_channels.gpkg`), dan skrip `build_*.py` yang membuat proyek dan halaman Bagian V |
| `figures/` | skrip yang menggambar dan memeriksa gambar di bab-bab, `hero.py` untuk gambar di atas, dan `words_id.json`, kata-kata bahasa Indonesia di dalam gambar |
| `tools/` | alat situs (`site.py`, `prepare.py`, `check_site.py`, `check_size.py`) dan `translations.py`, yang menunjukkan apakah setiap terjemahan sudah mutakhir |
| `environment.yml` | environment conda untuk bagian Python |
| `.github/workflows/` | `publish.yml`, yang merender bab-bab dan menerbitkan situs |
| `_quarto.yml`, `index.qmd`, `assets/` | situs web, dengan susunan dan gaya [osgeo.id](https://osgeo.id/) |

Situs web dibangun oleh GitHub Actions dengan [Quarto](https://quarto.org/): notebook sudah berisi keluarannya,
sehingga penerbitan tidak menjalankan bab apa pun. Untuk membangunnya sendiri: `python tools/site.py render` (Quarto
1.11 atau lebih baru; tambahkan `--outside <folder>` bila repositori berada di folder yang disinkronkan ke cloud), atau
`python tools/site.py preview` selama menulis.

## Berkontribusi

Koreksi, bab baru, dan terjemahan sangat diterima: lihat [CONTRIBUTING.id.md](CONTRIBUTING.id.md). Pertanyaan dan
koreksi: [issues](https://github.com/osgeoid/open-elevation/issues).

## Lisensi dan sitasi

Kode berlisensi [Mozilla Public License 2.0](LICENSE); teks dan gambar berlisensi [CC BY 4.0](LICENSE-CONTENT.md). Data mengikuti
ketentuannya masing-masing, yang tercantum di halaman beranda dan halaman sumber. Untuk mengutip tutorial ini, gunakan
[CITATION.cff](CITATION.cff) ("Cite this repository" di GitHub).

GEM-15: this dataset is produced by Google. Berisi data Copernicus Sentinel 2020, 2021, dan 2023 yang telah
dimodifikasi. Bangunan © kontributor OpenStreetMap, Overture Maps Foundation.

Dikelola oleh Benny Istanto untuk OSGeo Indonesia.

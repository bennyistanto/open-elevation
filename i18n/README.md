# Translation files

The Bahasa Indonesia edition of every chapter as plain text, for review. One file per chapter:

- `id/chNN.yml`: the translation. **Edit this one.**
- `en/chNN.yml`: the English it translates, generated, never edited. Entry `n` here is entry `n` there, so the two
  files can be opened side by side and read block by block.

A block is a markdown or raw cell of a notebook (`n` is the cell's position), or, for a `.qmd` chapter, the front matter
(`n` = 0) and each section that starts with a heading. `code` lists the code lines that carry words: comments, docstrings,
figure descriptions (`#| fig-alt:`), and the words a chart or a page shows. English on the left, Indonesian on the right,
matched as whole lines. The rest of the code is never translated.

Unlike some tutorials, the Indonesian notebooks run in Indonesian, so their charts carry Indonesian words. Their outputs
are their own: the numbers in them are measured again, and must agree with the English ones.

## Reviewing

1. Open `en/chNN.yml` and `id/chNN.yml` next to each other.
2. Change the Indonesian under `id:` (or the right-hand side of a `code` line). Keep the indentation of the block.
3. Keep `ledger Lnn` as it is (the site turns it into a link), and keep code in backticks, file names, QGIS menu and
   tool names (**Fill NoData**, **Raster Calculator**), and table values.
4. Keep the bold openings **Tujuan pembelajaran.**, **Lihat dulu sebelum lanjut.** and **Sebelum menjalankan**: the site
   turns them into boxes.
5. Keep the credit `this dataset is produced by Google` in English: it is the wording GEM-15 asks for (ledger L1).
6. Rebuild the chapter, then look at the site:

```
python tools/i18n.py build NN
python tools/site.py render
```

If build says that code cells changed (a `code` line was edited), run the notebook again before rendering:

```
python tools/i18n.py run NN
```

Numbers in the text use a decimal comma and a thousands dot (28,1 mm; 5.620 titik; 1:90.000). Numbers in code and in
printed outputs stay as Python prints them; the words on a page or chart follow the text, through `num()` in Chapter 15
and `figures/words_id.json` for the figures. Agreed terms and conventions: [glossary.md](glossary.md).

## When the English changes

Each entry stores `en`, a short hash of the English block it translates. `python tools/i18n.py build NN` stops and names
the entries whose English has changed: compare them in `en/chNN.yml` (refreshed by `python tools/i18n.py en NN`),
translate again, and copy the new hash from `en/chNN.yml` into `id/chNN.yml`. A `code` line that no longer exists in the
English code also stops the build.

`python tools/i18n.py check` builds every chapter in memory and reports whether it matches the files in `id/`.

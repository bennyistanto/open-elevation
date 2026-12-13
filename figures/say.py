"""The language of the maps and charts. Used by qgis/sheet.py and figures/draw_charts.py; do not run this file.

Set the environment variable FIGURE_LANG to id to draw a figure in Bahasa Indonesia. It is then saved in id/images/
instead of en/images/. The translations are in figures/words_id.json. A text that is missing there stops the script,
so that no figure comes out half translated.
"""
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LANG = os.environ.get("FIGURE_LANG", "en")
OUT = ROOT / LANG / "images"
WORDS = {} if LANG == "en" else json.loads((ROOT / "figures" / f"words_{LANG}.json").read_text(encoding="utf-8"))


def say(words):
    """The text in the language of the figure. Numbers, single small letters and names of channels stay as they are."""
    if LANG == "en" or re.fullmatch(r"[a-z]|[\d\s.,%<+-]*m?", words):
        return words
    if words not in WORDS:
        raise SystemExit(f"figures/words_{LANG}.json has no translation for: {words!r}")
    return WORDS[words]

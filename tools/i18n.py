"""Translation files for review: the Bahasa Indonesia text of every chapter as plain YAML, next to its English.

Usage (repo root):
  python tools/i18n.py export [N ...]   write i18n/id/chNN.yml from the current id/ chapter (once; --force to redo)
  python tools/i18n.py build [N ...]    write id/ chapters from i18n/id/chNN.yml and the English chapter
  python tools/i18n.py run [N ...]      run the id/ notebooks again (with id/ as working folder) and save their outputs
  python tools/i18n.py check [N ...]    build in memory and report any difference from the id/ files on disk
  python tools/i18n.py en [N ...]       only refresh i18n/en/chNN.yml
No N means every chapter of tutorial.yml.

Files
  i18n/id/chNN.yml   the translation, edited by reviewers: one entry per text block, plus the translated code lines.
                     Each entry stores `en`, the first 12 hex digits of the sha1 of the English block it
                     translates; when that English changes, build stops and names the entry to retranslate.
  i18n/en/chNN.yml   generated, never edited: the English of every entry in the same order and numbering, so the
                     two files can be read side by side or diffed.

A block is a markdown or raw cell of a notebook (n = the cell's index in the notebook), or, for a .qmd chapter,
the front matter (n = 0) and each section that starts with a heading. The front matter is stored without its
`translated-from:` line: build stamps the fingerprint of the English chapter it was built from.

Code is never translated as a whole. Build copies the English code and replaces the lines listed under `code`
(English line -> Indonesian line, matched as whole lines): comments, docstrings, `#| fig-alt:` lines, and in this
tutorial also the words that a chart or a page shows, which are in the code. A cell whose lines cannot be paired one
by one is stored as one entry (the whole English cell -> the whole Indonesian cell).

Unlike the English notebooks, the Indonesian ones are run in Indonesian: their charts carry Indonesian words. So
build keeps the outputs of the id/ notebook for every code cell whose code is unchanged, and leaves the others
empty; `run` fills them.
"""
import argparse
import copy
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, fingerprint, write_notebook  # noqa: E402

import yaml  # noqa: E402

I18N = ROOT / "i18n"


def sha(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def chapter_files() -> dict[int, tuple[Path, Path]]:
    """Chapter number -> (English file, Indonesian file), from the order of tutorial.yml."""
    tut = yaml.safe_load((ROOT / "tutorial.yml").read_text(encoding="utf-8"))
    out = {}
    for n, ch in enumerate(tut["chapters"], start=1):
        n = int(ch["slug"][:2]) if ch["slug"][:2].isdigit() else n
        en = next((p for p in (ROOT / "en" / f"{ch['slug']}{e}" for e in (".ipynb", ".qmd")) if p.exists()), None)
        if en is None:
            sys.exit(f"tutorial.yml: no English file for {ch['slug']}")
        out[n] = (en, ROOT / "id" / en.name)
    return out


# ---- blocks ---------------------------------------------------------------------------------------------------

def src(cell: dict) -> str:
    s = cell["source"]
    return "".join(s) if isinstance(s, list) else s


def drop_stamp(text: str) -> str:
    return re.sub(r"^translated-from:.*\n", "", text, count=1, flags=re.M)


def qmd_blocks(text: str) -> list[str]:
    """Front matter, then one block per section (a heading line outside code fences starts a block)."""
    m = re.match(r"^---\n.*?\n---\n\n*", text, re.S)
    blocks, rest = [m.group(0)], text[m.end():]
    cur, fence = [], False
    for line in rest.split("\n"):
        if line.lstrip().startswith("```"):
            fence = not fence
        if not fence and re.match(r"^#{1,6} ", line) and any(l.strip() for l in cur):
            blocks.append("\n".join(cur) + "\n")
            cur = []
        cur.append(line)
    blocks.append("\n".join(cur))
    return blocks


def blocks_of(path: Path) -> list[tuple[int, str]]:
    """(n, text) of every translatable block."""
    if path.suffix == ".qmd":
        return list(enumerate(qmd_blocks(path.read_text(encoding="utf-8"))))
    cells = json.loads(path.read_text(encoding="utf-8"))["cells"]
    return [(k, src(c)) for k, c in enumerate(cells) if c["cell_type"] in ("markdown", "raw")]


# ---- YAML writing (literal blocks, so reviewers see the text as it is) ------------------------------------------

def literal(text: str, indent: str = "      ") -> list[str]:
    """A YAML literal block. `|` keeps one final newline, `|-` none, `|+` several; leading blank lines need an
    explicit indentation indicator."""
    body = text.rstrip("\n")
    trailing = len(text) - len(body)
    assert body and not body[0].isspace(), f"a block starts with whitespace: {body[:40]!r}"
    chomp = "-" if trailing == 0 else ("" if trailing == 1 else "+")
    lines = ["|" + chomp] + [(indent + l) if l else "" for l in body.split("\n")]
    return lines + [""] * max(0, trailing - 1)


def entry(n: int, h: str, key: str, text: str) -> list[str]:
    head = literal(text)
    return [f"  - n: {n}", f'    en: "{h}"', f"    {key}: {head[0]}"] + head[1:]


def write_en(n: int, en: Path, code: list[str]) -> Path:
    lines = [f"# Chapter {n}, English source text, generated by tools/i18n.py from {en.relative_to(ROOT).as_posix()}.",
             f"# Do not edit. Entry n matches entry n of i18n/id/ch{n:02d}.yml; code lines are listed in its order.",
             f"chapter: {n}"]
    lines += (["code:"] + [f"  - {json.dumps(c, ensure_ascii=False)}" for c in code]) if code else ["code: []"]
    lines.append("cells:")
    for k, text in blocks_of(en):
        text = drop_stamp(text)
        lines += entry(k, sha(text), "text", text)
    out = I18N / "en" / f"ch{n:02d}.yml"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def write_id(n: int, en: Path, code: dict[str, str], cells: list[tuple[int, str, str]]) -> Path:
    lines = [f"# Bab {n}, edisi Bahasa Indonesia. Build: python tools/i18n.py build {n}",
             f"# Review: edit the `id` text; the English of each entry is in i18n/en/ch{n:02d}.yml under the same n.",
             "# `en` is the sha1[:12] of the English block; build stops when it no longer matches.",
             f"chapter: {n}",
             f"source: {en.relative_to(ROOT).as_posix()}"]
    if code:
        lines.append("code:")
        lines += [f"  {json.dumps(a, ensure_ascii=False)}: {json.dumps(b, ensure_ascii=False)}" for a, b in code.items()]
    else:
        lines.append("code: {}")
    lines.append("cells:")
    for k, h, text in cells:
        lines += entry(k, h, "id", text)
    out = I18N / "id" / f"ch{n:02d}.yml"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


# ---- export: current id/ chapter -> YAML ------------------------------------------------------------------------

def code_pairs(en: Path, tr: Path) -> dict[str, str]:
    """English -> Indonesian code that differs between the two notebooks: whole lines, or whole cells where the
    lines cannot be paired one by one."""
    if en.suffix != ".ipynb":
        return {}
    a = json.loads(en.read_text(encoding="utf-8"))["cells"]
    b = json.loads(tr.read_text(encoding="utf-8"))["cells"]
    assert [c["cell_type"] for c in a] == [c["cell_type"] for c in b], f"{tr.name}: cells differ from {en.name}"
    pairs: dict[str, str] = {}
    for ca, cb in zip(a, b):
        if ca["cell_type"] != "code" or src(ca) == src(cb):
            continue
        la, lb = src(ca).split("\n"), src(cb).split("\n")
        lines = {x: y for x, y in zip(la, lb) if x != y} if len(la) == len(lb) else None
        if lines is not None and all(pairs.get(x, y) == y for x, y in lines.items()):
            pairs.update(lines)
        else:
            pairs[src(ca)] = src(cb)
    return pairs


def export(n: int, en: Path, tr: Path, force: bool) -> None:
    out = I18N / "id" / f"ch{n:02d}.yml"
    if out.exists() and not force:
        print(f"{out.relative_to(ROOT).as_posix()} exists: left as it is (--force to overwrite)")
        return
    if not tr.exists():
        sys.exit(f"{tr.relative_to(ROOT).as_posix()} does not exist: nothing to export")
    eb, ib = blocks_of(en), blocks_of(tr)
    assert [k for k, _ in eb] == [k for k, _ in ib], f"{tr.name}: blocks do not line up with {en.name}"
    cells = [(k, sha(drop_stamp(e)), drop_stamp(t)) for (k, e), (_, t) in zip(eb, ib)]
    code = code_pairs(en, tr)
    p = write_id(n, en, code, cells)
    write_en(n, en, list(code))
    print(f"wrote {p.relative_to(ROOT).as_posix()}: {len(cells)} blocks, {len(code)} code lines")


# ---- build: YAML + English chapter -> id/ chapter -----------------------------------------------------------------

def load_id(n: int) -> dict:
    p = I18N / "id" / f"ch{n:02d}.yml"
    if not p.exists():
        sys.exit(f"{p.relative_to(ROOT).as_posix()} does not exist: write it, or run export first")
    return yaml.safe_load(p.read_text(encoding="utf-8"))


def stamp(front: str, fp: str) -> str:
    m = re.match(r"^(\s*---\n)(.*?)(\n---\s*)$", front, re.S)
    assert m, "the first block must be the front matter"
    return m.group(1) + m.group(2).rstrip("\n") + f"\ntranslated-from: {fp}" + m.group(3)


def translate_code(s: str, code: dict[str, str], used: set) -> str:
    if s in code:                                                  # a whole cell
        used.add(s)
        return code[s]
    out = []
    for line in s.split("\n"):
        if line in code:
            used.add(line)
            line = code[line]
        out.append(line)
    return "\n".join(out)


def render(n: int, en: Path, tr: Path) -> tuple[str | dict, list[int]]:
    """The Indonesian chapter as text (.qmd) or a notebook dict, built from the YAML and the English file, and the
    code cells that need to be run because their code changed."""
    data = load_id(n)
    entries = {c["n"]: c for c in data["cells"]}
    eb = blocks_of(en)
    stale = [k for k, t in eb if k not in entries or entries[k]["en"] != sha(drop_stamp(t))]
    missing = [k for k in entries if k not in dict(eb)]
    if stale or missing:
        sys.exit(f"i18n/id/ch{n:02d}.yml: English changed in entries {stale}; entries without English block {missing}. "
                 f"Compare with i18n/en/ch{n:02d}.yml (python tools/i18n.py en {n}), retranslate, update `en`.")
    fp = fingerprint(en)
    text_of = {k: (stamp(entries[k]["id"], fp) if k == 0 else entries[k]["id"]) for k, _ in eb}
    if en.suffix == ".qmd":
        return "".join(text_of[k] for k, _ in eb), []
    nb = json.loads(en.read_text(encoding="utf-8"))
    old = json.loads(tr.read_text(encoding="utf-8")) if tr.exists() else None
    if old and len(old["cells"]) != len(nb["cells"]):
        old = None
    out = copy.deepcopy(nb)
    if old:
        out["metadata"] = old["metadata"]
    code = data.get("code") or {}
    used, to_run = set(), []
    for k, cell in enumerate(out["cells"]):
        if old and "id" in old["cells"][k]:
            cell["id"] = old["cells"][k]["id"]                    # keep the cell ids of the Indonesian notebook
        if cell["cell_type"] in ("markdown", "raw"):
            cell["source"] = text_of[k]
        elif cell["cell_type"] == "code":
            s = translate_code(src(cell), code, used)
            cell["source"] = s
            before = old["cells"][k] if old else None
            if before and before["cell_type"] == "code" and src(before) == s:
                cell["outputs"], cell["execution_count"] = before.get("outputs", []), before.get("execution_count")
                cell["metadata"] = before.get("metadata", {})     # with the run times of the Indonesian run
            else:
                cell["outputs"], cell["execution_count"] = [], None
                cell["metadata"].pop("execution", None)
                to_run.append(k)
    unused = [a for a in code if a not in used]
    if unused:
        sys.exit(f"i18n/id/ch{n:02d}.yml: code no longer in the English notebook: {unused}")
    return out, to_run


def as_text(obj) -> str:
    if isinstance(obj, str):
        return obj
    nb = copy.deepcopy(obj)
    for cell in nb["cells"]:
        if isinstance(cell["source"], str):
            cell["source"] = cell["source"].splitlines(keepends=True)
    return json.dumps(nb, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def build(n: int, en: Path, tr: Path) -> None:
    write_en(n, en, list((load_id(n).get("code") or {})))
    obj, to_run = render(n, en, tr)
    if isinstance(obj, str):
        tr.write_text(obj, encoding="utf-8")
    else:
        write_notebook(tr, obj)
    note = f"; code changed in cells {to_run}: python tools/i18n.py run {n}" if to_run else ""
    print(f"built {tr.relative_to(ROOT).as_posix()} from i18n/id/ch{n:02d}.yml{note}")


def run(n: int, en: Path, tr: Path) -> None:
    if tr.suffix != ".ipynb":
        print(f"ch{n:02d}: not a notebook, nothing to run")
        return
    import nbformat
    from nbclient import NotebookClient
    nb = nbformat.read(tr, as_version=4)
    NotebookClient(nb, timeout=1800, kernel_name="python3", resources={"metadata": {"path": str(tr.parent)}}).execute()
    write_notebook(tr, json.loads(nbformat.writes(nb)))
    print(f"ran {tr.relative_to(ROOT).as_posix()}")


def check(n: int, en: Path, tr: Path) -> bool:
    obj, to_run = render(n, en, tr)
    want = as_text(obj)
    have = tr.read_text(encoding="utf-8") if tr.exists() else ""
    if en.suffix == ".ipynb" and have:
        have = as_text(json.loads(have))
    ok = want == have and not to_run
    extra = f" (cells to run: {to_run})" if to_run else ""
    print(f"ch{n:02d}: {'same as' if ok else 'DIFFERENT from'} {tr.relative_to(ROOT).as_posix()}{extra}")
    return ok


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=("export", "build", "run", "check", "en"))
    ap.add_argument("chapters", nargs="*", type=int)
    ap.add_argument("--force", action="store_true", help="export: overwrite an existing i18n/id file")
    args = ap.parse_args()
    files = chapter_files()
    todo = args.chapters or sorted(files)
    ok = True
    for n in todo:
        en, tr = files[n]
        if args.action == "export":
            export(n, en, tr, args.force)
        elif args.action == "build":
            build(n, en, tr)
        elif args.action == "run":
            run(n, en, tr)
        elif args.action == "en":
            print("wrote", write_en(n, en, list((load_id(n).get("code") or {}))).relative_to(ROOT).as_posix())
        else:
            ok &= check(n, en, tr)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()

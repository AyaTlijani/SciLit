"""
SciLit - corpus/tables.py
Results tables from the PDFs. The parser (parse_pdf.py) drops tables, so a result reported only in a
table was invisible to SciLit. This step extracts them as citable rows.

  1 where      only pages with a caption "Table N:" / "Table N." (fast: most pages are skipped)
  2 detect     PyMuPDF find_tables() gives each table's area
  3 read       the words inside that area (page.get_text("words")), grouped into lines by their vertical
               position and into cells by horizontal gaps. Reading the words rather than the detected
               cells keeps numbers whole ("24.4", not "244" + ".")
  4 caption    the "Table N" caption closest to the table on the same page
  5 rows       the first line is the header; every other line becomes one citable row with an ID
               t<N>r<i> and the text "Table N (caption): cell | cell | ...". Its context is the header,
               so "24.4" is read with its column names

Output data/parsed/tables.jsonl: {"paper_id", "tables": [{"id", "number", "page", "caption", "header",
"rows": [{"id", "text"}]}]}. The reader adds the rows most related to the question to a paper's
evidence when SCILIT_TABLES=1 (reader.py), and the verifier checks claims against them like sentences.

Usage: python -m scilit.corpus.tables [--limit N]   -> data/parsed/tables.jsonl + reports/tables_report.md
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

PDFS, OUT = Path("data/pdfs"), Path("data/parsed/tables.jsonl")
DOCUMENTS = Path("data/parsed/documents.jsonl")
CAPTION = re.compile(r"^\s*Table\s+(\d+)\s*[:.]\s*(.*)", re.S)
LINE_TOL, CELL_GAP, MAX_CAPTION = 3.0, 7.0, 160


def lines_in(words: list, bbox) -> list[list]:
    """Words inside bbox, grouped into lines (same baseline within LINE_TOL), left to right."""
    x0, y0, x1, y1 = bbox
    inside = sorted((w for w in words if w[0] >= x0 - 1 and w[2] <= x1 + 1 and w[1] >= y0 - 1 and w[3] <= y1 + 1),
                    key=lambda w: (round(w[3]), w[0]))
    lines: list[list] = []
    for w in inside:
        if lines and abs(lines[-1][-1][3] - w[3]) <= LINE_TOL:
            lines[-1].append(w)
        else:
            lines.append([w])
    return [sorted(line, key=lambda w: w[0]) for line in lines]


def cells(line: list) -> list[str]:
    out, cur = [], [line[0][4]]
    for a, b in zip(line, line[1:]):
        if b[0] - a[2] > CELL_GAP:
            out.append(" ".join(cur))
            cur = []
        cur.append(b[4])
    return out + [" ".join(cur)]


def page_tables(page) -> list[dict]:
    caps = []
    for b in page.get_text("blocks"):
        m = CAPTION.match(b[4])
        if m:
            caps.append((int(m.group(1)), " ".join(m.group(2).split())[:MAX_CAPTION], b[:4]))
    if not caps:
        return []
    words = page.get_text("words")
    out = []
    for t in page.find_tables().tables:
        ls = [cells(line) for line in lines_in(words, t.bbox)]
        ls = [line for line in ls if any(c.strip() for c in line)]
        if len(ls) < 2 or max(len(line) for line in ls) < 2:
            continue                                            # not a grid: a figure or a text box
        mid = (t.bbox[1] + t.bbox[3]) / 2
        num, cap, _ = min(caps, key=lambda c: abs((c[2][1] + c[2][3]) / 2 - mid))
        out.append({"number": num, "page": page.number + 1, "caption": cap, "header": " | ".join(ls[0]),
                    "lines": [" | ".join(line) for line in ls[1:]]})
    return out


def extract(pdf: Path) -> list[dict]:
    import pymupdf
    tables, seen = [], set()
    with pymupdf.open(pdf) as doc:
        for page in doc:
            for t in page_tables(page):
                if t["number"] in seen:                         # one table per number (continued tables merged)
                    prev = next(x for x in tables if x["number"] == t["number"])
                    prev["lines"] += t["lines"]
                    continue
                seen.add(t["number"])
                tables.append(t)
    out = []
    for t in tables:
        tid = f"t{t['number']}"
        short = re.split(r"(?<=[a-z0-9)])\.\s", t["caption"])[0][:90]           # first sentence of the caption
        out.append({"id": tid, "number": t["number"], "page": t["page"], "caption": t["caption"], "header": t["header"],
                    "rows": [{"id": f"{tid}r{i}", "text": f"Table {t['number']} ({short}): {line}"}
                             for i, line in enumerate(t["lines"], 1)]})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="first N papers only (a quick check)")
    a = ap.parse_args()
    ids = [json.loads(line)["id"] for line in DOCUMENTS.open(encoding="utf-8")][: a.limit]
    n_tab = n_row = with_tab = errors = 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8") as f:
        for i, pid in enumerate(ids, 1):
            pdf = PDFS / f"{pid}.pdf"
            try:
                tabs = extract(pdf) if pdf.exists() else []
            except Exception as e:                              # a broken page must not stop the corpus
                errors += 1
                print(f"  {pid}: {e}")
                tabs = []
            f.write(json.dumps({"paper_id": pid, "tables": tabs}, ensure_ascii=False) + "\n")
            n_tab, n_row, with_tab = n_tab + len(tabs), n_row + sum(len(t["rows"]) for t in tabs), with_tab + bool(tabs)
            if i % 50 == 0:
                print(f"{i}/{len(ids)} papers, {n_tab} tables, {n_row} rows", flush=True)
    rep = ["# Table extraction", "", f"`python -m scilit.corpus.tables` -> `{OUT.as_posix()}`", "",
           "| Papers | With at least one table | Tables | Rows | Errors |", "| --- | --- | --- | --- | --- |",
           f"| {len(ids)} | {with_tab} | {n_tab} | {n_row} | {errors} |"]
    Path("reports").mkdir(exist_ok=True)
    Path("reports/tables_report.md").write_text("\n".join(rep) + "\n", encoding="utf-8")
    print("\n".join(rep))


if __name__ == "__main__":
    main()

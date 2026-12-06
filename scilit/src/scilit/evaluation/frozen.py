"""
SciLit - evaluation/frozen.py
Proof that the evaluation files did not change after they were frozen.

configs/frozen.json lists each frozen file with its role (test / dev / labels), the date it was frozen and
its SHA-256. `check` recomputes every hash: a file whose hash differs was edited after its freeze, so the
numbers measured on it can no longer be trusted. The test suite runs the same check.

Usage
  python -m scilit.evaluation.frozen check                      # every file: unchanged / CHANGED / missing
                                                                # (exit code 1 only if a file CHANGED)
  python -m scilit.evaluation.frozen add labels/x.tsv --role test   # freeze a new file (today's date)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

MANIFEST = Path("configs/frozen.json")


def sha256(path: Path) -> str:
    """Hash of the file's content with line endings normalised (\\r\\n -> \\n), so a Windows checkout
    and a Linux checkout of the same commit give the same hash."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def load() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {"files": []}


def check(quiet: bool = False) -> list[dict]:
    out = []
    for f in load()["files"]:
        p = Path(f["file"])
        now = sha256(p) if p.exists() else None
        out.append({**f, "ok": now == f["sha256"], "missing": now is None})
        if not quiet:
            state = "missing" if now is None else "unchanged" if now == f["sha256"] else "CHANGED"
            print(f"{state:9} {f['role']:6} {f['date']}  {f['file']}")
    return out


def add(file: str, role: str, when: str | None = None) -> None:
    m = load()
    m["files"] = [f for f in m["files"] if f["file"] != file]
    m["files"].append({"file": file, "role": role, "date": when or str(date.today()), "sha256": sha256(Path(file))})
    MANIFEST.write_text(json.dumps(m, indent=1), encoding="utf-8")
    print(f"frozen {file} ({role})")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    a = sub.add_parser("add")
    a.add_argument("file")
    a.add_argument("--role", choices=["test", "dev", "labels"], required=True)
    a.add_argument("--date", help="freeze date if the file was frozen earlier (YYYY-MM-DD)")
    args = ap.parse_args()
    if args.cmd == "check":
        rows = check()
        changed = [f["file"] for f in rows if not f["ok"] and not f["missing"]]
        if any(f["missing"] for f in rows):
            print("missing files are not in this checkout (data/ is not in Git): nothing to compare")
        sys.exit(1 if changed else 0)
    add(args.file, args.role, args.date)


if __name__ == "__main__":
    main()

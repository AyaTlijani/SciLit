"""
SciLit - api/library.py
"Mon espace": the researcher's own space, kept in one local SQLite file (single user, no login).

  history    every review is saved automatically with its full result, so it can be reopened instantly
  searches   the last searches (question + paper IDs)
  library    saved papers: link, status (to read / reading / read), favourite, tags, personal note
  notes      free notes, optionally tied to a review and/or a paper, with a quoted verified sentence

  GET    /api/overview                  counters + what to continue
  GET    /api/history?q=                saved reviews (without the heavy result)
  GET    /api/history/{id}              one saved review, full result
  PATCH  /api/history/{id}              {starred, tags}
  DELETE /api/history/{id}
  GET    /api/searches                  recent searches
  GET    /api/library?q=&status=&tag=&starred=
  GET    /api/library/ids               IDs of saved papers (the main page marks them)
  POST   /api/library                   {paper_id, source}  (saving twice keeps the first save)
  PATCH  /api/library/{paper_id}        {status, starred, tags, note}
  DELETE /api/library/{paper_id}
  GET    /api/notes?q=&review_id=&paper_id=
  POST   /api/notes                     {body, quote, review_id, paper_id, tags}
  PATCH  /api/notes/{id}                {body, tags}
  DELETE /api/notes/{id}
  GET    /api/export/notes.md           all notes as Markdown
  GET    /api/export/backup.json        the whole space as JSON

The file is data/user/scilit_user.db (SCILIT_USER_DB to change it). It is created on first use.
"""
from __future__ import annotations

import json
import os
import sqlite3
import time
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

router = APIRouter(prefix="/api", tags=["Mon espace"])
STATUSES = ("to_read", "reading", "read")

SCHEMA = """
CREATE TABLE IF NOT EXISTS reviews (
  id INTEGER PRIMARY KEY, question TEXT NOT NULL, mode TEXT, created REAL, n_sentences INTEGER,
  n_verified INTEGER, n_papers INTEGER, starred INTEGER DEFAULT 0, tags TEXT DEFAULT '', data TEXT);
CREATE TABLE IF NOT EXISTS searches (
  id INTEGER PRIMARY KEY, question TEXT NOT NULL, created REAL, paper_ids TEXT);
CREATE TABLE IF NOT EXISTS papers (
  paper_id TEXT PRIMARY KEY, title TEXT, authors TEXT, year INTEGER, venue TEXT, url TEXT,
  status TEXT DEFAULT 'to_read', starred INTEGER DEFAULT 0, tags TEXT DEFAULT '', note TEXT DEFAULT '',
  source TEXT DEFAULT '', added REAL, updated REAL);
CREATE TABLE IF NOT EXISTS notes (
  id INTEGER PRIMARY KEY, body TEXT DEFAULT '', quote TEXT DEFAULT '', review_id INTEGER, paper_id TEXT,
  tags TEXT DEFAULT '', created REAL, updated REAL);
"""


def db_path() -> Path:
    return Path(os.environ.get("SCILIT_USER_DB", "data/user/scilit_user.db"))


@contextmanager
def db():
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    try:
        yield con
        con.commit()
    finally:
        con.close()


def rows(cur) -> list[dict]:
    return [dict(r) for r in cur.fetchall()]


def clean_tags(tags: str | list | None) -> str:
    """'LoRA, thèse ,lora' -> 'lora,thèse' (lower case, no duplicates, order kept)."""
    items = tags if isinstance(tags, list) else (tags or "").split(",")
    out = []
    for t in (x.strip().lower() for x in items):
        if t and t not in out:
            out.append(t)
    return ",".join(out)


@lru_cache(maxsize=1)
def _articles() -> dict:
    from scilit.generation.table import articles
    return articles()


def paper_meta(paper_id: str) -> dict:
    a = _articles().get(paper_id)
    if not a:
        raise HTTPException(404, f"Article inconnu : {paper_id}")
    if a.get("arxiv_id"):
        url = f"https://arxiv.org/abs/{a['arxiv_id']}"
    elif a.get("doi"):
        url = f"https://doi.org/{a['doi']}"
    else:
        url = a.get("oa_url") or ""
    return {"title": a["title"], "authors": ", ".join(a.get("authors") or []), "year": a.get("arxiv_year") or a.get("year"),
            "venue": a.get("venue") or "", "url": url}


# ---------- called by main.py ----------

def save_review(question: str, mode: str, result: dict) -> int | None:
    """Store a finished review. Never breaks the review itself: a storage error only loses the history entry."""
    try:
        sents = result.get("sentences") or []
        with db() as con:
            cur = con.execute(
                "INSERT INTO reviews (question, mode, created, n_sentences, n_verified, n_papers, data) VALUES (?,?,?,?,?,?,?)",
                (question.strip(), mode, time.time(), len(sents), sum(s.get("status") == "supported" for s in sents),
                 len(result.get("cards") or []), json.dumps(result, ensure_ascii=False)))
            return cur.lastrowid
    except (sqlite3.Error, OSError, TypeError, ValueError):
        return None


def save_search(question: str, paper_ids: list[str]) -> None:
    try:
        with db() as con:
            con.execute("DELETE FROM searches WHERE question = ?", (question.strip(),))   # keep only the latest one
            con.execute("INSERT INTO searches (question, created, paper_ids) VALUES (?,?,?)",
                        (question.strip(), time.time(), json.dumps(paper_ids)))
            con.execute("DELETE FROM searches WHERE id NOT IN (SELECT id FROM searches ORDER BY created DESC LIMIT 50)")
    except (sqlite3.Error, OSError):
        pass


# ---------- overview ----------

@router.get("/overview")
def overview():
    with db() as con:
        count = lambda sql, *a: con.execute(sql, a).fetchone()[0]
        return {
            "reviews": count("SELECT COUNT(*) FROM reviews"),
            "papers": count("SELECT COUNT(*) FROM papers"),
            "to_read": count("SELECT COUNT(*) FROM papers WHERE status='to_read'"),
            "reading": count("SELECT COUNT(*) FROM papers WHERE status='reading'"),
            "read": count("SELECT COUNT(*) FROM papers WHERE status='read'"),
            "notes": count("SELECT COUNT(*) FROM notes"),
            "continue": rows(con.execute("SELECT paper_id, title, year, url, status FROM papers WHERE status != 'read' "
                                         "ORDER BY (status='reading') DESC, updated DESC LIMIT 5")),
            "recent_reviews": rows(con.execute("SELECT id, question, created, n_verified, n_sentences FROM reviews "
                                               "ORDER BY created DESC LIMIT 5")),
            "tags": sorted({t for (s,) in con.execute("SELECT tags FROM papers UNION ALL SELECT tags FROM notes "
                                                      "UNION ALL SELECT tags FROM reviews") for t in (s or "").split(",") if t}),
        }


# ---------- history ----------

class ReviewPatch(BaseModel):
    starred: bool | None = None
    tags: str | None = None


@router.get("/history")
def history(q: str = ""):
    with db() as con:
        return rows(con.execute(
            "SELECT id, question, mode, created, n_sentences, n_verified, n_papers, starred, tags, "
            "(SELECT COUNT(*) FROM notes WHERE notes.review_id = reviews.id) AS n_notes FROM reviews "
            "WHERE question LIKE ? OR tags LIKE ? ORDER BY starred DESC, created DESC", (f"%{q}%", f"%{q}%")))


@router.get("/history/{rid}")
def history_one(rid: int):
    with db() as con:
        r = con.execute("SELECT * FROM reviews WHERE id = ?", (rid,)).fetchone()
    if not r:
        raise HTTPException(404, "Revue introuvable.")
    out = dict(r)
    out["data"] = json.loads(out["data"])
    return out


@router.patch("/history/{rid}")
def history_patch(rid: int, p: ReviewPatch):
    with db() as con:
        if p.starred is not None:
            con.execute("UPDATE reviews SET starred = ? WHERE id = ?", (int(p.starred), rid))
        if p.tags is not None:
            con.execute("UPDATE reviews SET tags = ? WHERE id = ?", (clean_tags(p.tags), rid))
    return {"ok": True}


@router.delete("/history/{rid}")
def history_delete(rid: int):
    with db() as con:
        con.execute("DELETE FROM reviews WHERE id = ?", (rid,))
        con.execute("UPDATE notes SET review_id = NULL WHERE review_id = ?", (rid,))   # notes are kept
    return {"ok": True}


@router.get("/searches")
def searches():
    with db() as con:
        out = rows(con.execute("SELECT id, question, created, paper_ids FROM searches ORDER BY created DESC LIMIT 15"))
    for s in out:
        s["paper_ids"] = json.loads(s["paper_ids"] or "[]")
    return out


# ---------- library ----------

class PaperIn(BaseModel):
    paper_id: str
    source: str = ""


class PaperPatch(BaseModel):
    status: str | None = None
    starred: bool | None = None
    tags: str | None = None
    note: str | None = None


@router.get("/library")
def library(q: str = "", status: str = "", tag: str = "", starred: bool = False):
    sql, args = "SELECT * FROM papers WHERE (title LIKE ? OR authors LIKE ? OR note LIKE ?)", [f"%{q}%"] * 3
    if status:
        sql += " AND status = ?"
        args.append(status)
    if tag:
        sql += " AND (',' || tags || ',') LIKE ?"
        args.append(f"%,{tag.lower()},%")
    if starred:
        sql += " AND starred = 1"
    with db() as con:
        return rows(con.execute(sql + " ORDER BY starred DESC, updated DESC", args))


@router.get("/library/ids")
def library_ids():
    with db() as con:
        return [r[0] for r in con.execute("SELECT paper_id FROM papers")]


@router.post("/library")
def library_add(p: PaperIn):
    m, now = paper_meta(p.paper_id), time.time()
    with db() as con:
        con.execute("INSERT OR IGNORE INTO papers (paper_id, title, authors, year, venue, url, source, added, updated) "
                    "VALUES (?,?,?,?,?,?,?,?,?)",
                    (p.paper_id, m["title"], m["authors"], m["year"], m["venue"], m["url"], p.source.strip(), now, now))
        return dict(con.execute("SELECT * FROM papers WHERE paper_id = ?", (p.paper_id,)).fetchone())


@router.patch("/library/{paper_id}")
def library_patch(paper_id: str, p: PaperPatch):
    if p.status is not None and p.status not in STATUSES:
        raise HTTPException(422, f"status doit être l'un de {STATUSES}.")
    sets = {"status": p.status, "starred": None if p.starred is None else int(p.starred),
            "tags": None if p.tags is None else clean_tags(p.tags), "note": p.note}
    sets = {k: v for k, v in sets.items() if v is not None}
    with db() as con:
        if sets:
            con.execute(f"UPDATE papers SET {', '.join(k + ' = ?' for k in sets)}, updated = ? WHERE paper_id = ?",
                        [*sets.values(), time.time(), paper_id])
        r = con.execute("SELECT * FROM papers WHERE paper_id = ?", (paper_id,)).fetchone()
    if not r:
        raise HTTPException(404, "Article non sauvegardé.")
    return dict(r)


@router.delete("/library/{paper_id}")
def library_delete(paper_id: str):
    with db() as con:
        con.execute("DELETE FROM papers WHERE paper_id = ?", (paper_id,))
    return {"ok": True}


# ---------- notes ----------

class NoteIn(BaseModel):
    body: str = ""
    quote: str = ""
    review_id: int | None = None
    paper_id: str | None = None
    tags: str = ""


class NotePatch(BaseModel):
    body: str | None = None
    tags: str | None = None


NOTE_SELECT = ("SELECT notes.*, reviews.question AS review_question, papers.title AS paper_title FROM notes "
               "LEFT JOIN reviews ON reviews.id = notes.review_id LEFT JOIN papers ON papers.paper_id = notes.paper_id ")


@router.get("/notes")
def notes(q: str = "", review_id: int | None = None, paper_id: str = ""):
    sql, args = NOTE_SELECT + "WHERE (notes.body LIKE ? OR notes.quote LIKE ? OR notes.tags LIKE ?)", [f"%{q}%"] * 3
    if review_id is not None:
        sql += " AND notes.review_id = ?"
        args.append(review_id)
    if paper_id:
        sql += " AND notes.paper_id = ?"
        args.append(paper_id)
    with db() as con:
        return rows(con.execute(sql + " ORDER BY notes.updated DESC", args))


@router.post("/notes")
def note_add(n: NoteIn):
    if not n.body.strip() and not n.quote.strip():
        raise HTTPException(422, "La note est vide.")
    now = time.time()
    with db() as con:
        cur = con.execute("INSERT INTO notes (body, quote, review_id, paper_id, tags, created, updated) VALUES (?,?,?,?,?,?,?)",
                          (n.body, n.quote, n.review_id, n.paper_id, clean_tags(n.tags), now, now))
        return dict(con.execute(NOTE_SELECT + "WHERE notes.id = ?", (cur.lastrowid,)).fetchone())


@router.patch("/notes/{nid}")
def note_patch(nid: int, p: NotePatch):
    with db() as con:
        if p.body is not None:
            con.execute("UPDATE notes SET body = ?, updated = ? WHERE id = ?", (p.body, time.time(), nid))
        if p.tags is not None:
            con.execute("UPDATE notes SET tags = ?, updated = ? WHERE id = ?", (clean_tags(p.tags), time.time(), nid))
        r = con.execute(NOTE_SELECT + "WHERE notes.id = ?", (nid,)).fetchone()
    if not r:
        raise HTTPException(404, "Note introuvable.")
    return dict(r)


@router.delete("/notes/{nid}")
def note_delete(nid: int):
    with db() as con:
        con.execute("DELETE FROM notes WHERE id = ?", (nid,))
    return {"ok": True}


# ---------- exports ----------

@router.get("/export/notes.md", response_class=PlainTextResponse)
def export_notes():
    day = lambda t: time.strftime("%Y-%m-%d", time.localtime(t))
    out = ["# Mes notes SciLit", ""]
    for n in notes():
        out.append(f"## {day(n['created'])}" + (f" · {n['review_question']}" if n["review_question"] else ""))
        if n["paper_title"]:
            out.append(f"*Article : {n['paper_title']}*")
        if n["quote"]:
            out.append("> " + n["quote"].replace("\n", "\n> "))
        if n["body"]:
            out.append(n["body"])
        if n["tags"]:
            out.append("Étiquettes : " + ", ".join(n["tags"].split(",")))
        out.append("")
    return PlainTextResponse("\n".join(out), headers={"Content-Disposition": 'attachment; filename="notes_scilit.md"'})


@router.get("/export/backup.json")
def export_backup():
    with db() as con:
        data = {t: rows(con.execute(f"SELECT * FROM {t}")) for t in ("reviews", "searches", "papers", "notes")}
    for r in data["reviews"]:
        r["data"] = json.loads(r["data"] or "null")
    return data

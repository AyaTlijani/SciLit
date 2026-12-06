"""
SciLit - api/main.py
Part 13: FastAPI app over the pipeline (the same code that produced the evaluation numbers).

  GET  /              web page (style of the original SciLit UI)
  GET  /search?q=     hybrid search -> papers + best passage
  POST /review        {query, mode: full|bronze} -> answer + verification + table
                      bronze = classical components only (BM25, rules, templates), with every step traced
  GET  /bibtex?ids=   BibTeX for paper IDs (comma-separated)
  GET  /espace        "Mon espace": history, saved papers, notes (routes in api/library.py, under /api)
  GET  /ready         true once the search models are loaded (they load in the background at startup)
  GET  /docs          automatic API documentation

Usage: uvicorn scilit.api.main:app --port 8000   then open http://127.0.0.1:8000
"""
from __future__ import annotations

import re
import threading
import time
from pathlib import Path

import requests
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse
from pydantic import BaseModel

from scilit.api import library as LIB
from scilit.corpus.arxiv_meta import surname
from scilit.generation import review as R
from scilit.generation.table import articles
from scilit.retrieval.search import Searcher
from scilit.extraction import extract as _rules_table      # noqa: F401  loaded at startup: the first Bronze
from scilit.extraction import roles as _rules               # noqa: F401  request should not pay the import time

app = FastAPI(title="SciLit", description="Verified literature-review assistant")
searcher = Searcher()
app.include_router(LIB.router)
READY = threading.Event()


def _warm_up():
    """Load the search models once in the background at startup, so the first search does not pay for it.
    Requests wait for this (the models are not loaded twice); an error is left to the first real search."""
    try:
        searcher.search("low-resource fine-tuning", k=1)
    except Exception:
        pass
    finally:
        READY.set()


threading.Thread(target=_warm_up, daemon=True).start()


class ReviewRequest(BaseModel):
    query: str
    generator: str = "llm"
    mode: str = "full"


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def ui():
    return (Path(__file__).parent / "ui.html").read_text(encoding="utf-8")


@app.get("/shell.js", include_in_schema=False)
def shell():
    return FileResponse(Path(__file__).parent / "shell.js", media_type="text/javascript")


@app.get("/ready")
def ready():
    """True once the search models are loaded (the side bar shows it)."""
    return {"ready": READY.is_set()}


@app.get("/espace", response_class=HTMLResponse, include_in_schema=False)
def espace():
    return (Path(__file__).parent / "espace.html").read_text(encoding="utf-8")


@app.get("/search")
def search(q: str, k: int = 10):
    READY.wait()
    t = time.time()
    res = searcher.search(q, k=k)
    LIB.save_search(q, list(dict.fromkeys(r["paper_id"] for r in res)))
    return {"query": q, "results": res, "latency_s": round(time.time() - t, 2)}


@app.post("/review")
def review(req: ReviewRequest):
    """Same function as the command line: evidence passages -> plan -> sentences -> verification.
    Errors are returned with a message the page shows as is (French: the interface language)."""
    if not req.query.strip():
        raise HTTPException(422, "La question est vide.")
    if req.mode not in ("full", "bronze"):
        raise HTTPException(422, "mode doit être 'full' ou 'bronze'.")
    READY.wait()
    try:
        result = R.run_review(req.query, searcher, req.generator, bronze=req.mode == "bronze")
        result["history_id"] = LIB.save_review(req.query, req.mode, result)     # saved in "Mon espace"
        return result
    except requests.ConnectionError:
        raise HTTPException(503, "Ollama ne répond pas : lancez « ollama serve » (mode complet uniquement ; "
                                 "le mode Bronze n'en a pas besoin).")
    except requests.HTTPError as e:
        raise HTTPException(503, f"Erreur d'Ollama ({e}). Le modèle est-il installé ? « ollama pull qwen2.5:7b »")
    except FileNotFoundError as e:
        raise HTTPException(500, f"Fichier manquant : {e.filename}. Voir le README, section Données.")


@app.get("/bibtex", response_class=PlainTextResponse)
def bibtex(ids: str = Query(..., description="comma-separated paper IDs")):
    out = []
    for pid in ids.split(","):
        a = articles().get(pid.strip())
        if not a:
            continue
        year = a.get("arxiv_year") or a["year"]
        word = next((w for w in re.findall(r"[A-Za-z]+", a["title"]) if w.lower() not in {"a", "an", "the", "on", "of"}), "x")
        key = f"{surname(a['authors'][0]) if a['authors'] else 'anon'}{year}{word.lower()}"
        fields = {"title": "{" + a["title"] + "}", "author": " and ".join(a["authors"]), "year": str(year)}
        if a.get("arxiv_id"):
            fields.update(eprint=a["arxiv_id"], archivePrefix="arXiv", url=f"https://arxiv.org/abs/{a['arxiv_id']}")
        if a.get("doi") and not a["doi"].startswith("10.48550"):
            fields["doi"] = a["doi"]
        out.append(f"@article{{{key},\n" + ",\n".join(f"  {k} = {{{v}}}" for k, v in fields.items()) + "\n}")
    return "\n\n".join(out)


@app.get("/stats")
def stats():
    """Evaluation results produced by the pipeline (Part 12), read from reports/."""
    import json
    rep = Path("reports")
    read = lambda f: json.loads((rep / f).read_text(encoding="utf-8")) if (rep / f).exists() else None
    retrieval = []
    if (rep / "retrieval_eval.md").exists():
        text = (rep / "retrieval_eval.md").read_text(encoding="utf-8").split("## Condensed")[0]   # standard table
        for line in text.splitlines():
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) == 4 and re.match(r"\d", cells[1]):
                retrieval.append({"system": cells[0], "recall10": cells[1], "mrr": cells[2], "ndcg10": cells[3]})
    return {"papers": sum(1 for _ in Path("data/parsed/records.jsonl").open(encoding="utf-8")),
            "chunks": len(searcher.chunks), "retrieval": retrieval,
            "roles": read("roles_results.json"), "citfunc": read("citfunc_results.json")}

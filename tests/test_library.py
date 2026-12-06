"""Mon espace (api/library.py): history, saved papers and notes in a temporary SQLite file."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from scilit.api import library as LIB

PAPER = {"id": "p1", "title": "LoRA: Low-Rank Adaptation", "authors": ["Edward Hu", "Yelong Shen"], "year": 2021,
         "arxiv_id": "2106.09685", "venue": "ICLR"}
REVIEW = {"sentences": [{"text": "a", "status": "supported"}, {"text": "b", "status": "insufficient"}], "cards": [{}, {}]}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SCILIT_USER_DB", str(tmp_path / "user.db"))
    monkeypatch.setattr(LIB, "_articles", lambda: {"p1": PAPER})
    app = FastAPI()
    app.include_router(LIB.router)
    return TestClient(app)


def test_review_is_saved_and_reopened(client):
    rid = LIB.save_review("LoRA vs full fine-tuning", "full", REVIEW)
    h = client.get("/api/history").json()
    assert h[0]["id"] == rid and h[0]["n_verified"] == 1 and h[0]["n_sentences"] == 2 and h[0]["n_papers"] == 2
    assert client.get(f"/api/history/{rid}").json()["data"] == REVIEW
    client.patch(f"/api/history/{rid}", json={"starred": True, "tags": "Thèse, thèse, LoRA"})
    assert client.get("/api/history").json()[0]["tags"] == "thèse,lora"


def test_save_paper_status_and_note(client):
    p = client.post("/api/library", json={"paper_id": "p1", "source": "LoRA?"}).json()
    assert p["status"] == "to_read" and p["url"] == "https://arxiv.org/abs/2106.09685"
    client.post("/api/library", json={"paper_id": "p1", "source": "other"})            # saving twice keeps the first
    assert len(client.get("/api/library").json()) == 1
    client.patch("/api/library/p1", json={"status": "read", "note": "good baseline", "tags": "lora"})
    assert client.get("/api/library?status=read&tag=lora").json()[0]["note"] == "good baseline"
    assert client.patch("/api/library/p1", json={"status": "done"}).status_code == 422
    assert client.post("/api/library", json={"paper_id": "nope"}).status_code == 404


def test_notes_keep_their_links_and_export(client):
    rid = LIB.save_review("q", "full", REVIEW)
    client.post("/api/library", json={"paper_id": "p1"})
    n = client.post("/api/notes", json={"quote": "LoRA matches fine-tuning (Hu et al. 2021)", "review_id": rid,
                                        "paper_id": "p1", "body": "to cite"}).json()
    assert n["review_question"] == "q" and n["paper_title"] == PAPER["title"]
    assert client.post("/api/notes", json={"body": "  "}).status_code == 422
    client.delete(f"/api/history/{rid}")                                                   # the note survives
    assert client.get("/api/notes").json()[0]["review_id"] is None
    md = client.get("/api/export/notes.md").text
    assert "> LoRA matches fine-tuning" in md and "to cite" in md
    o = client.get("/api/overview").json()
    assert (o["reviews"], o["papers"], o["notes"], o["to_read"]) == (0, 1, 1, 1)

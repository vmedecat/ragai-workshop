import json

import app.main as main

# Faux résultats de recherche : on remplace search() pour ne PAS dépendre
# d'une base PostgreSQL dans ces tests d'API (le moteur LLM est déjà en mode fake).
FAKE_CHUNKS = [
    {"path": "app/db.py", "content": "Ouvre une connexion PostgreSQL."},
    {"path": "README.md", "content": "Atelier RAG : FastAPI + Ollama + pgvector."},
]


def test_healthz_reports_fake_backend(client):
    body = client.get("/healthz").json()
    assert body["status"] == "ok"
    assert body["backend"] == "fake"


def test_ask_returns_answer_and_sources(client, monkeypatch):
    monkeypatch.setattr(main, "search", lambda repo, q, k: FAKE_CHUNKS)
    resp = client.post("/ask", json={"repo": "demo", "question": "À quoi sert db.py ?"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["sources"] == ["README.md", "app/db.py"]
    assert isinstance(body["answer"], str) and body["answer"]


def test_ask_404_when_no_context(client, monkeypatch):
    monkeypatch.setattr(main, "search", lambda repo, q, k: [])
    resp = client.post("/ask", json={"repo": "vide", "question": "?"})
    assert resp.status_code == 404


def test_ask_validation_error_on_missing_field(client):
    resp = client.post("/ask", json={"question": "sans repo"})
    assert resp.status_code == 422  # FastAPI/pydantic valide le corps


def test_ask_stream_emits_sources_then_tokens_then_done(client, monkeypatch):
    monkeypatch.setattr(main, "search", lambda repo, q, k: FAKE_CHUNKS)
    with client.stream(
        "POST", "/ask/stream", json={"repo": "demo", "question": "Explique le projet"}
    ) as resp:
        assert resp.status_code == 200
        records = [json.loads(line) for line in resp.iter_lines() if line.strip()]

    assert "sources" in records[0]
    assert records[0]["sources"] == ["README.md", "app/db.py"]
    assert any("token" in r for r in records)
    assert records[-1].get("done") is True
    streamed = "".join(r["token"] for r in records if "token" in r)
    assert streamed.strip()

# app/main.py
import json
import os
from pathlib import Path

import requests
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field  # pour valider/typer le corps des requêtes

from app.db import get_connection
from app.search import search
from app.ollama_client import chat, chat_stream, CHAT_MODEL, EMBED_MODEL

# Consignes données au modèle pour cadrer ses réponses.
SYSTEM_PROMPT = (
    "Tu es un assistant qui répond aux questions sur une base de code locale.\n"
    "Réponds en français, de façon claire et professionnelle.\n"
    "Cite les chemins de fichiers pertinents.\n"
    "Si l'information n'est pas présente dans le contexte fourni, dis-le sans inventer."
)

app = FastAPI(title="Atelier RAG")

WEB_DIR = Path(__file__).parent / "web"
BACKEND = "fake" if os.environ.get("RAG_BACKEND", "ollama").strip().lower() == "fake" else "ollama"


class AskRequest(BaseModel):
    """Schéma du corps de la requête. FastAPI valide automatiquement les champs."""
    repo: str                         # nom du dépôt indexé
    question: str                     # la question de l'utilisateur
    # Nombre de morceaux de contexte, borné : top_k <= 0 provoquerait une erreur
    # SQL (LIMIT négatif) ou un 404 trompeur, et une valeur énorme un prompt géant.
    top_k: int = Field(default=5, ge=1, le=50)


def _build_messages(chunks: list[dict], question: str) -> list[dict]:
    """Construit les messages (règles + contexte, puis question) pour le LLM."""
    contexte = "\n\n---\n\n".join(f"### {c['path']}\n{c['content']}" for c in chunks)
    return [
        {"role": "system", "content": f"{SYSTEM_PROMPT}\n\n# Contexte :\n{contexte}"},
        {"role": "user", "content": question},
    ]


@app.post("/ask")
def ask(req: AskRequest):
    # 1) Récupérer les morceaux les plus proches de la question.
    chunks = search(req.repo, req.question, req.top_k)
    if not chunks:
        # Aucun morceau : soit le dépôt n'est pas indexé, soit rien ne correspond.
        raise HTTPException(status_code=404, detail=f"Aucun contexte pour « {req.repo} ».")

    # 2) Préparer les messages (règles + contexte, puis la question).
    messages = _build_messages(chunks, req.question)

    # 3) Demander la réponse au LLM et la renvoyer en JSON.
    #    Une erreur réseau/HTTP côté Ollama devient un 502 explicite plutôt
    #    qu'un 500 « Internal Server Error » brut.
    try:
        answer = chat(messages)
    except requests.RequestException as exc:
        raise HTTPException(
            status_code=502,
            detail=(
                "Le moteur de génération est indisponible "
                f"({exc.__class__.__name__}). Vérifiez qu'Ollama tourne "
                "(ollama serve) et que le modèle de chat est téléchargé."
            ),
        ) from exc
    return {
        "answer": answer,
        "sources": sorted({c["path"] for c in chunks}),   # chemins utilisés, sans doublon
    }


@app.post("/ask/stream")
def ask_stream(req: AskRequest):
    """
    Variante « streaming » (bonus) : renvoie un flux NDJSON.

    - 1re ligne : {"sources": [...]}  (les chemins utilisés, pour les afficher tout de suite)
    - puis      : {"token": "..."}    (la réponse, morceau par morceau — effet machine à écrire)
    - fin       : {"done": true}
    """
    chunks = search(req.repo, req.question, req.top_k)
    if not chunks:
        raise HTTPException(status_code=404, detail=f"Aucun contexte pour « {req.repo} ».")

    messages = _build_messages(chunks, req.question)
    sources = sorted({c["path"] for c in chunks})

    def generate():
        yield json.dumps({"sources": sources}, ensure_ascii=False) + "\n"
        # Une fois le flux entamé, le statut HTTP (200) est déjà parti : en cas
        # d'erreur en cours de génération, on émet une ligne {"error": ...}
        # puis on termine proprement le protocole avec {"done": true}.
        try:
            for piece in chat_stream(messages):
                yield json.dumps({"token": piece}, ensure_ascii=False) + "\n"
        except Exception as exc:  # noqa: BLE001 — le flux doit TOUJOURS se terminer proprement
            yield json.dumps(
                {"error": f"Génération interrompue : moteur indisponible ({exc.__class__.__name__})."},
                ensure_ascii=False,
            ) + "\n"
        yield json.dumps({"done": True}) + "\n"

    return StreamingResponse(generate(), media_type="application/x-ndjson")


@app.get("/repos")
def list_repos():
    """Liste les dépôts indexés (pour alimenter le sélecteur de l'interface web)."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT name, indexed_at FROM repo ORDER BY name"
        ).fetchall()
    return [
        {"name": name, "indexed_at": indexed_at.isoformat() if indexed_at else None}
        for name, indexed_at in rows
    ]


@app.get("/healthz")
def healthz():
    """Sonde de santé + indique quel moteur est actif (Ollama ou mode démo)."""
    return {
        "status": "ok",
        "backend": BACKEND,
        "chat_model": CHAT_MODEL,
        "embed_model": EMBED_MODEL,
    }


# --- Interface web statique (bonus) : un petit front pour tester sans curl. ---
@app.get("/")
def index():
    return FileResponse(WEB_DIR / "index.html")

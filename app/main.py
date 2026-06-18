# app/main.py
from fastapi import FastAPI, HTTPException

from app.models import AskRequest, AskResponse
from app.search import search
from app.ollama_client import chat

# Consignes données au modèle pour cadrer ses réponses.
SYSTEM_PROMPT = (
    "Tu es un assistant qui répond aux questions sur une base de code locale.\n"
    "Réponds en français, de façon claire et professionnelle.\n"
    "Cite les chemins de fichiers pertinents.\n"
    "Si l'information n'est pas présente dans le contexte fourni, dis-le sans inventer."
)

app = FastAPI(title="Atelier RAG")


@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest) -> AskResponse:
    # 1) Récupérer les morceaux les plus proches de la question.
    chunks = search(req.repo, req.question, req.top_k)
    if not chunks:
        # Aucun morceau : soit le dépôt n'est pas indexé, soit rien ne correspond.
        raise HTTPException(status_code=404, detail=f"Aucun contexte pour « {req.repo} ».")

    # 2) Construire le bloc de contexte injecté dans le prompt.
    contexte = "\n\n---\n\n".join(f"### {c.path}\n{c.content}" for c in chunks)

    # 3) Préparer les messages : règles + contexte, puis la question.
    messages = [
        {"role": "system", "content": f"{SYSTEM_PROMPT}\n\n# Contexte :\n{contexte}"},
        {"role": "user", "content": req.question},
    ]

    # 4) Demander la réponse au LLM et la renvoyer (FastAPI sérialise le modèle Pydantic).
    answer = chat(messages)
    return AskResponse(
        answer=answer,
        sources=sorted({c.path for c in chunks}),   # chemins utilisés, sans doublon
    )

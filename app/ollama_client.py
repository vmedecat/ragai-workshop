# app/ollama_client.py
import os

import requests

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")  # serveur Ollama local
EMBED_MODEL = os.environ.get("EMBED_MODEL", "nomic-embed-text")      # texte -> vecteur
CHAT_MODEL = os.environ.get("CHAT_MODEL", "qwen2.5:3b")             # rédige les réponses

# Mode hors-ligne / démo : si RAG_BACKEND=fake, on remplace les appels à Ollama
# par des doublures locales déterministes (aucun téléchargement, aucun réseau).
# Voir app/fake_backend.py. Par défaut (RAG_BACKEND non défini), on utilise Ollama.
_FAKE = os.environ.get("RAG_BACKEND", "ollama").strip().lower() == "fake"


def embed(text: str) -> list[float]:
    """Transforme un texte en vecteur (liste de 768 nombres) via Ollama."""
    if _FAKE:
        from app.fake_backend import fake_embed
        return fake_embed(text)
    resp = requests.post(
        f"{OLLAMA_URL}/api/embeddings",
        json={"model": EMBED_MODEL, "prompt": text},
        timeout=120,                    # l'embedding peut être lent sur CPU
    )
    resp.raise_for_status()             # lève une erreur si le statut HTTP n'est pas 2xx
    return resp.json()["embedding"]     # le tableau de nombres renvoyé par Ollama


def chat(messages: list[dict]) -> str:
    """Génère une réponse à partir d'une liste de messages (rôle + contenu)."""
    if _FAKE:
        from app.fake_backend import fake_chat
        return fake_chat(messages)
    resp = requests.post(
        f"{OLLAMA_URL}/api/chat",
        json={
            "model": CHAT_MODEL,
            "messages": messages,
            "stream": False,            # on veut la réponse complète d'un coup
        },
        timeout=300,                    # la génération peut être longue sur CPU
    )
    resp.raise_for_status()
    return resp.json()["message"]["content"]   # le texte rédigé par le modèle


def chat_stream(messages: list[dict]):
    """
    Variante « streaming » : produit la réponse morceau par morceau (générateur).

    - En mode normal, on lit le flux ligne par ligne renvoyé par Ollama
      (stream=True) et on émet le contenu au fur et à mesure.
    - En mode démo (fake), on simule un effet « machine à écrire » en émettant
      la réponse mot par mot.

    Utilisé par la route POST /ask/stream (bonus) pour l'effet de frappe en direct.
    """
    if _FAKE:
        import time

        from app.fake_backend import fake_chat

        # Délai optionnel entre les mots, pour rendre l'effet « machine à écrire »
        # visible à l'écran (utile pour la vidéo de démo). 0 par défaut (CI rapide).
        delay = float(os.environ.get("RAG_FAKE_STREAM_DELAY", "0"))
        text = fake_chat(messages)
        for word in text.split(" "):
            if delay:
                time.sleep(delay)
            yield word + " "
        return

    import json

    with requests.post(
        f"{OLLAMA_URL}/api/chat",
        json={"model": CHAT_MODEL, "messages": messages, "stream": True},
        stream=True,
        timeout=300,
    ) as resp:
        resp.raise_for_status()
        for line in resp.iter_lines():
            if not line:
                continue
            data = json.loads(line)
            piece = data.get("message", {}).get("content", "")
            if piece:
                yield piece
            if data.get("done"):
                break

# app/ollama_client.py
import requests

OLLAMA_URL = "http://localhost:11434"   # serveur Ollama local
EMBED_MODEL = "nomic-embed-text"        # modèle qui transforme du texte en vecteur
CHAT_MODEL = "qwen2.5-coder:7b"         # modèle qui rédige les réponses


def embed(text: str) -> list[float]:
    """Transforme un texte en vecteur (liste de 768 nombres) via Ollama."""
    resp = requests.post(
        f"{OLLAMA_URL}/api/embeddings",
        json={"model": EMBED_MODEL, "prompt": text},
        timeout=120,                    # l'embedding peut être lent sur CPU
    )
    resp.raise_for_status()             # lève une erreur si le statut HTTP n'est pas 2xx
    return resp.json()["embedding"]     # le tableau de nombres renvoyé par Ollama


def chat(messages: list[dict]) -> str:
    """Génère une réponse à partir d'une liste de messages (rôle + contenu)."""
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

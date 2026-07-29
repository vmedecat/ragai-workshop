# app/fake_backend.py
"""
Mode hors-ligne déterministe — des doublures locales pour Ollama.

Activé par la variable d'environnement `RAG_BACKEND=fake`. Il permet de faire
tourner toute la chaîne (indexation → recherche → réponse) SANS Ollama, sans
téléchargement de modèle et sans réseau. On l'utilise pour :

  - l'intégration continue (CI) — les tests tournent partout, sans GPU ni modèle ;
  - l'enregistrement de la vidéo de démonstration sur une machine sans Ollama.

⚠️ Ce n'est PAS un vrai LLM :
  - `fake_embed` produit un vecteur déterministe de 768 dimensions par « sac de
    mots haché » (hashing trick). Deux textes qui partagent du vocabulaire
    obtiennent des vecteurs proches → la recherche par similarité reste
    plausible (les morceaux contenant les mots de la question remontent).
  - `fake_chat` rédige une réponse gabarit à partir du contexte fourni.

Le mode par défaut reste le vrai Ollama (voir app/ollama_client.py).
"""
from __future__ import annotations

import hashlib
import math
import re

# Même dimension que le modèle nomic-embed-text, pour rester compatible avec
# la colonne `vector(768)` du schéma.
EMBEDDING_DIM = 768

_TOKEN_RE = re.compile(r"[\wàâäéèêëîïôöùûüç]+", re.UNICODE)


def _tokens(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def fake_embed(text: str) -> list[float]:
    """Vecteur déterministe de 768 nombres (sac de mots haché, normalisé L2)."""
    vec = [0.0] * EMBEDDING_DIM
    for token in _tokens(text):
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        index = int.from_bytes(digest[:4], "big") % EMBEDDING_DIM
        sign = 1.0 if (digest[4] & 1) else -1.0
        vec[index] += sign
    norm = math.sqrt(sum(value * value for value in vec))
    if norm == 0.0:
        # Texte vide / sans token : on évite le vecteur nul (distance cosinus
        # indéfinie) avec un vecteur unitaire stable.
        vec[0] = 1.0
        return vec
    return [value / norm for value in vec]


def _extract_context(messages: list[dict]) -> tuple[list[str], str]:
    """Récupère (chemins de fichiers, premier extrait) depuis le message système.

    Le contexte est construit par app/main.py sous la forme :
        # Contexte :
        ### chemin/fichier
        contenu…
        \n\n---\n\n
        ### autre/fichier
        …
    On découpe donc sur le séparateur exact « --- » entre sections : seule la
    PREMIÈRE ligne de chaque section est un chemin. Un titre Markdown
    (« ### 6.2 Démarrer… ») à l'intérieur du contenu d'un chunk n'est ainsi
    jamais confondu avec un chemin de fichier.
    """
    system = next((m["content"] for m in messages if m.get("role") == "system"), "")
    _, _, contexte = system.partition("# Contexte :")
    paths: list[str] = []
    snippet = ""
    for section in contexte.split("\n\n---\n\n"):
        section = section.strip()
        if not section.startswith("### "):
            continue
        header, _, body = section.partition("\n")
        paths.append(header[4:].strip())
        if not snippet:
            lines = [line.strip() for line in body.strip().splitlines() if line.strip()]
            snippet = " ".join(lines[:3])
    return paths, snippet[:280]


def fake_chat(messages: list[dict]) -> str:
    """Réponse gabarit, déterministe, fondée sur le contexte injecté."""
    question = next(
        (m["content"] for m in reversed(messages) if m.get("role") == "user"), ""
    ).strip()
    paths, snippet = _extract_context(messages)

    if not paths:
        return (
            "Je n'ai trouvé aucun passage pertinent dans le dépôt indexé pour "
            "répondre à cette question. Essayez de reformuler, ou vérifiez que "
            "le dépôt a bien été indexé."
        )

    files_md = ", ".join(f"`{p}`" for p in dict.fromkeys(paths))
    lead = f"D'après le code indexé, voici ce que je peux dire au sujet de « {question} » :\n\n" if question else ""
    body = (
        f"Les passages les plus pertinents proviennent de {files_md}. "
        f"On y lit notamment : « {snippet} »\n\n"
        if snippet
        else f"Les passages les plus pertinents proviennent de {files_md}.\n\n"
    )
    note = (
        "_(Réponse générée en mode démonstration hors-ligne : doublure "
        "déterministe, sans LLM. En mode normal, Ollama rédige ici une réponse "
        "complète à partir de ces mêmes passages.)_"
    )
    return lead + body + note

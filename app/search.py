# app/search.py
from pgvector import Vector            # type Python <-> type `vector` de pgvector

from app.db import get_connection
from app.models import Chunk
from app.ollama_client import embed


def search(repo_name: str, question: str, top_k: int = 5) -> list[Chunk]:
    """
    Renvoie les `top_k` morceaux les plus proches de la question, sous forme
    de modèles Pydantic `Chunk` (champs `path` et `content`).
    """
    # 1) Transformer la question en vecteur (même modèle que pour l'indexation).
    #    On l'enveloppe dans `Vector` pour que PostgreSQL le reçoive bien comme
    #    un `vector` (et non un tableau de réels), afin que l'opérateur `<=>` fonctionne.
    q_vector = Vector(embed(question))

    with get_connection() as conn:
        # 2) Demander à PostgreSQL les morceaux les plus proches.
        #    `embedding <=> %s` = distance cosinus entre le vecteur stocké et la question.
        #    ORDER BY ... LIMIT k = on garde les k plus proches (distance la plus faible).
        rows = conn.execute(
            """
            SELECT c.path, c.content
            FROM chunk c
            JOIN repo r ON r.id = c.repo_id
            WHERE r.name = %s
            ORDER BY c.embedding <=> %s        -- tri par proximité
            LIMIT %s
            """,
            (repo_name, q_vector, top_k),
        ).fetchall()

    # 3) Mettre en forme le résultat sous forme de modèles Pydantic.
    return [Chunk(path=path, content=content) for path, content in rows]

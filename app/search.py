# app/search.py
from app.db import get_connection
from app.ollama_client import embed


def search(repo_name: str, question: str, top_k: int = 5) -> list[dict]:
    """
    Renvoie les `top_k` morceaux les plus proches de la question, sous forme
    de dictionnaires {path, content}.
    """
    # 1) Transformer la question en vecteur (même modèle que pour l'indexation).
    q_vector = embed(question)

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
            ORDER BY c.embedding <=> %s::vector   -- tri par proximité (distance cosinus)
            LIMIT %s
            """,
            # NB : on transmet la question sous forme de liste Python ; le cast
            # explicite `::vector` garantit que pgvector l'interprète comme un
            # vecteur (et non comme un tableau float8[]) pour l'opérateur <=>.
            (repo_name, q_vector, top_k),
        ).fetchall()

    # 3) Mettre en forme le résultat.
    return [{"path": path, "content": content} for path, content in rows]

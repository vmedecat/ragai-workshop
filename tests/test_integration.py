"""
Test d'intégration bout-en-bout : indexation réelle dans PostgreSQL + pgvector,
puis recherche par similarité. Tourne en mode `RAG_BACKEND=fake` (pas d'Ollama),
mais a besoin d'une base PostgreSQL avec l'extension pgvector.

➡️ Ignoré automatiquement si aucune base n'est joignable (DATABASE_URL),
   de sorte que la suite unitaire reste verte sans base de données.
"""
import os

import pytest


def _db_available() -> bool:
    try:
        import psycopg

        with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=2) as conn:
            conn.execute("SELECT 1")
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(
    not _db_available(), reason="PostgreSQL/pgvector indisponible (DATABASE_URL)"
)


def test_index_and_search_roundtrip(tmp_path):
    from app.db import get_connection
    from app.schema import init_schema
    from app.search import search
    from index_repo import index_repo

    # Mini-dépôt jetable : deux fichiers au vocabulaire bien distinct.
    (tmp_path / "chunking.md").write_text(
        "Le découpage en morceaux (chunking) coupe le texte en fenêtres "
        "glissantes qui se chevauchent.",
        encoding="utf-8",
    )
    (tmp_path / "search.md").write_text(
        "La recherche par similarité s'appuie sur la distance cosinus calculée "
        "par pgvector avec l'opérateur de plus proche voisin.",
        encoding="utf-8",
    )

    init_schema()
    try:
        index_repo(str(tmp_path), name="itest-roundtrip")

        hits = search("itest-roundtrip", "Comment fonctionne le découpage en morceaux ?", top_k=1)
        assert hits, "la recherche doit renvoyer au moins un morceau"
        assert hits[0]["path"] == "chunking.md"  # le bon fichier remonte en tête

        other = search("itest-roundtrip", "Comment la similarité est-elle calculée ?", top_k=1)
        assert other and other[0]["path"] == "search.md"
    finally:
        # Nettoyage : le test ne doit rien laisser dans la base partagée
        # (ON DELETE CASCADE supprime aussi les chunks associés).
        with get_connection() as conn:
            conn.execute("DELETE FROM repo WHERE name = %s", ("itest-roundtrip",))

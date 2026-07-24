# app/schema.py
from app.db import get_connection

# Dimension des vecteurs produits par le modèle nomic-embed-text.
EMBEDDING_DIM = 768

SCHEMA_SQL = f"""
-- Active l'extension (sans effet si déjà activée).
CREATE EXTENSION IF NOT EXISTS vector;

-- Un dépôt indexé.
CREATE TABLE IF NOT EXISTS repo (
    id          SERIAL PRIMARY KEY,
    name        TEXT UNIQUE NOT NULL,
    indexed_at  TIMESTAMPTZ
);

-- Un morceau de fichier + son embedding.
CREATE TABLE IF NOT EXISTS chunk (
    id           SERIAL PRIMARY KEY,
    repo_id      INTEGER NOT NULL REFERENCES repo(id) ON DELETE CASCADE,
    path         TEXT NOT NULL,           -- chemin du fichier d'origine
    chunk_index  INTEGER NOT NULL,        -- n° du morceau dans le fichier
    content      TEXT NOT NULL,           -- le texte du morceau
    embedding    vector({EMBEDDING_DIM}) NOT NULL  -- le vecteur (768 dimensions)
);

-- Accélère les requêtes filtrées par dépôt.
CREATE INDEX IF NOT EXISTS chunk_repo_idx ON chunk(repo_id);
"""


def init_schema() -> None:
    """Crée les tables si elles n'existent pas encore."""
    with get_connection() as conn:      # `with` valide (commit) et ferme la connexion à la fin
        conn.execute(SCHEMA_SQL)
    print("✓ Schéma initialisé.")


# Permet de lancer directement : `python -m app.schema`
if __name__ == "__main__":
    init_schema()

# app/db.py
import os
import psycopg                       # pilote PostgreSQL (psycopg 3)
from pgvector.psycopg import register_vector

# URL de connexion lue depuis l'environnement (définie à l'étape 1).
DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://localhost:5432/atelier_rag")


def get_connection() -> psycopg.Connection:
    """Ouvre une connexion PostgreSQL et active le support du type `vector`."""
    conn = psycopg.connect(DATABASE_URL)
    # `register_vector` apprend à psycopg à convertir automatiquement
    # une liste Python <-> le type `vector` de pgvector (dans les deux sens).
    register_vector(conn)
    return conn

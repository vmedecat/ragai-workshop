#!/usr/bin/env bash
# Démarrage de l'API en conteneur :
#   1) attend que PostgreSQL réponde,
#   2) crée le schéma,
#   3) indexe le dépôt cible si la base est vide,
#   4) lance Uvicorn.
set -euo pipefail

echo "⏳ Attente de PostgreSQL…"
until pg_isready -d "$DATABASE_URL" >/dev/null 2>&1; do
  sleep 1
done
echo "✓ PostgreSQL prêt."

python -m app.schema

# Si le moteur d'embeddings a changé depuis le dernier démarrage (fake <-> ollama),
# les vecteurs stockés ne sont plus comparables entre eux : on purge les chunks
# pour forcer une ré-indexation cohérente avec le moteur actif.
python - "${RAG_BACKEND:-ollama}" <<'PY'
import sys

import app.db as d

backend = sys.argv[1].strip().lower()
conn = d.get_connection()
conn.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
row = conn.execute("SELECT value FROM meta WHERE key = 'rag_backend'").fetchone()
if row and row[0] != backend:
    print(f"! Moteur d'embeddings changé ({row[0]} -> {backend}) : purge des chunks pour ré-indexation.")
    conn.execute("DELETE FROM chunk")
conn.execute(
    "INSERT INTO meta (key, value) VALUES ('rag_backend', %s) "
    "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value",
    (backend,),
)
conn.commit()
conn.close()
PY

COUNT=$(python -c "import app.db as d; c=d.get_connection(); n=c.execute('SELECT count(*) FROM chunk').fetchone()[0]; c.close(); print(n)")
if [ "$COUNT" = "0" ]; then
  echo "📚 Indexation de ${INDEX_PATH:-/app} (mode ${RAG_BACKEND:-ollama})…"
  python index_repo.py "${INDEX_PATH:-/app}" --name "${REPO_NAME:-ragai-workshop}"
else
  echo "✓ Base déjà indexée ($COUNT morceaux)."
fi

exec uvicorn app.main:app --host 0.0.0.0 --port 8000

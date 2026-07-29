#!/usr/bin/env bash
# Enregistre la vidéo de démo de l'interface web :
#   1) crée le schéma + indexe le dépôt (si besoin),
#   2) démarre l'API (mode démo hors-ligne par défaut),
#   3) lance Playwright qui pilote l'UI et enregistre une vidéo (WebM),
#   4) convertit en mp4 + gif (ffmpeg) dans demo/media/.
#
# Surcharges utiles :
#   PY=.venv/bin/python UVICORN=.venv/bin/uvicorn \
#   DATABASE_URL=postgresql://127.0.0.1:5433/atelier_rag ./demo/record.sh
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
cd "$ROOT"

PY="${PY:-poetry run python}"
UVICORN="${UVICORN:-poetry run uvicorn}"
PORT="${PORT:-8000}"
export RAG_BACKEND="${RAG_BACKEND:-fake}"
export DATABASE_URL="${DATABASE_URL:-postgresql://localhost:5432/atelier_rag}"
export RAG_FAKE_STREAM_DELAY="${RAG_FAKE_STREAM_DELAY:-0.035}"
export PLAYWRIGHT_BASE_URL="http://127.0.0.1:${PORT}"
INDEX_PATH="${INDEX_PATH:-.}"
REPO_NAME="${REPO_NAME:-ragai-workshop}"

echo "▶ Schéma + indexation (si nécessaire)…"
$PY -m app.schema
# On vérifie que LE dépôt de la démo est indexé (pas juste « des chunks
# existent ») : une base partagée peut contenir d'autres dépôts (tests, essais).
CNT=$($PY -c "import app.db as d;c=d.get_connection();n=c.execute('SELECT count(*) FROM chunk ch JOIN repo r ON r.id=ch.repo_id WHERE r.name=%s',('$REPO_NAME',)).fetchone()[0];c.close();print(n)")
if [ "$CNT" = "0" ]; then
  $PY index_repo.py "$INDEX_PATH" --name "$REPO_NAME"
fi

echo "▶ Démarrage de l'API (mode ${RAG_BACKEND}) sur le port ${PORT}…"
$UVICORN app.main:app --host 127.0.0.1 --port "$PORT" --log-level warning &
SERVER_PID=$!
trap 'kill "$SERVER_PID" 2>/dev/null || true' EXIT

READY=0
for _ in $(seq 1 60); do
  if curl -sf "$PLAYWRIGHT_BASE_URL/healthz" >/dev/null 2>&1; then READY=1; break; fi
  sleep 0.5
done
if [ "$READY" != "1" ]; then
  echo "✗ L'API n'a pas répondu sur $PLAYWRIGHT_BASE_URL/healthz après 30 s." >&2
  exit 1
fi
echo "▶ API prête."

cd "$HERE"
[ -d node_modules ] || npm install
npx playwright install chromium >/dev/null 2>&1 || true

echo "▶ Enregistrement Playwright…"
E2E_HUMAN="${E2E_HUMAN:-1}" npx playwright test --project=user-stories

WEBM="$(ls -t test-results/**/*.webm test-results/*.webm 2>/dev/null | head -1 || true)"
if [ -z "${WEBM:-}" ]; then
  echo "✗ Aucune vidéo générée." >&2
  exit 1
fi
echo "▶ Vidéo brute : $WEBM"

mkdir -p media
PALETTE_DIR="$(mktemp -d)"
trap 'kill "$SERVER_PID" 2>/dev/null || true; rm -rf "$PALETTE_DIR"' EXIT
echo "▶ Conversion mp4 + gif (ffmpeg)…"
ffmpeg -y -i "$WEBM" -movflags +faststart -pix_fmt yuv420p -vf "scale=1280:-2" media/atelier-rag-demo.mp4 >/dev/null 2>&1 \
  || { echo "✗ ffmpeg a échoué sur l'export mp4 (relancez sans redirection pour voir l'erreur)." >&2; exit 1; }
ffmpeg -y -i "$WEBM" -vf "fps=12,scale=960:-1:flags=lanczos,palettegen" "$PALETTE_DIR/palette.png" >/dev/null 2>&1 \
  || { echo "✗ ffmpeg a échoué sur la palette gif." >&2; exit 1; }
ffmpeg -y -i "$WEBM" -i "$PALETTE_DIR/palette.png" -lavfi "fps=12,scale=960:-1:flags=lanczos[x];[x][1:v]paletteuse" media/atelier-rag-demo.gif >/dev/null 2>&1 \
  || { echo "✗ ffmpeg a échoué sur l'export gif." >&2; exit 1; }

echo "✓ Exports : demo/media/atelier-rag-demo.mp4 et demo/media/atelier-rag-demo.gif"

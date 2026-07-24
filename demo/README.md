# Démo vidéo — Atelier RAG

Une démo **filmée** de l'interface web, pilotée par **Playwright**. Elle ouvre
l'UI, pose deux questions et montre les réponses se rédiger en direct avec leurs
sources. La vidéo est enregistrée nativement par Playwright (WebM), puis
convertie en `mp4` + `gif`.

> La démo tourne en **mode hors-ligne** (`RAG_BACKEND=fake`) : aucune dépendance
> à Ollama, donc rejouable partout (CI, machine de démo, poste sans GPU).

## Lancer l'enregistrement

Depuis la racine du dépôt :

```bash
# Chemin Poetry (par défaut)
make demo-record

# ou directement, en pointant vers un venv et une base précise :
PY=.venv/bin/python UVICORN=.venv/bin/uvicorn \
DATABASE_URL=postgresql://127.0.0.1:5432/atelier_rag \
./demo/record.sh
```

Le script `record.sh` :
1. crée le schéma et indexe le dépôt si la base est vide ;
2. démarre l'API (`uvicorn`) en mode démo ;
3. lance Playwright (`demo/tests/demo.spec.ts`) qui filme l'UI ;
4. exporte `demo/media/atelier-rag-demo.mp4` et `….gif` via **ffmpeg**.

Variables utiles : `PORT`, `RAG_FAKE_STREAM_DELAY` (rythme de la frappe),
`E2E_HUMAN=1` (cadence lente), `PLAYWRIGHT_BASE_URL`.

> Les exports (`demo/media/`) sont générés localement et ne sont pas committés,
> pour garder l'historique git du dépôt léger.

## Pré-requis

- Node 20+ (Playwright installe Chromium au premier lancement).
- `ffmpeg` pour la conversion mp4/gif.
- L'API et sa base (voir le README racine, ou `docker compose up`).

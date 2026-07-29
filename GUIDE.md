# Guide d'accompagnement : implémentation de référence de l'atelier RAG

Document destiné à Victor (`vmedecat`), en accompagnement de la PR vers `vmedecat/ragai-workshop`.

## 1. Objet

Cette PR fournit une implémentation de référence complète et fonctionnelle de l'atelier décrit dans le README : API FastAPI de questions/réponses sur un dépôt local, avec Ollama pour les embeddings et la génération, et PostgreSQL + pgvector pour la recherche par similarité. Tout tourne en local, sans clé API ni cloud.

Le README de l'atelier n'est pas modifié : l'implémentation est strictement additive, et chaque point de contrôle du déroulé (étapes 1 à 6) passe tel quel avec ce code. Le code des étapes est repris quasiment à l'identique des snippets du README, avec deux catégories d'écarts assumés :

- des corrections nécessaires au fonctionnement (voir la section 7, "Note sur le README") ;
- des bonus listés dans la section "Pour aller plus loin" du README (streaming, interface web, multi-dépôts, filtre par sous-dossier), plus une infrastructure de test et de démo.

## 2. Contenu

```
app/
  db.py             Connexion PostgreSQL + register_vector (identique au README)
  schema.py         Schéma repo/chunk, colonne vector(768) (identique au README)
  chunking.py       Découpage en fenêtres glissantes avec chevauchement (identique au README)
  ollama_client.py  embed() / chat() / chat_stream(), modèles et URL configurables par env
  fake_backend.py   Doublure hors-ligne déterministe (voir section 6)
  search.py         Recherche par similarité pgvector, avec le cast ::vector (voir section 7)
  main.py           Routes POST /ask, POST /ask/stream, GET /repos, GET /healthz, GET /
  web/index.html    Interface web statique : question, réponse en streaming, sources, badge moteur
index_repo.py       Script CLI d'indexation (+ --path-prefix, garde-fou fichiers > 1 Mo)
tests/              pytest : chunking, doublure hors-ligne, API, intégration DB
demo/               Démo filmée Playwright + script d'enregistrement + exports mp4/gif
.github/workflows/ci.yml   CI GitHub Actions (pytest + service pgvector)
Makefile            Raccourcis : schema, index, serve, serve-demo, test, ask, demo-record
docker-compose.yml  Pile complète DB + API en une commande
Dockerfile, docker/entrypoint.sh   Image de l'API (attente DB, schéma, auto-indexation)
pyproject.toml      Projet Poetry (package-mode = false), conforme au déroulé de l'atelier
requirements.txt    Chemin alternatif sans Poetry (pip)
.env.example        Variables d'environnement documentées
```

Les routes `/repos` et `/healthz` servent l'interface web (liste des dépôts indexés, moteur actif) ; `/healthz` sert aussi de sonde dans les scripts.

## 3. Lancer l'application

### 3.1 Avec Poetry (chemin du README)

```bash
poetry install
poetry run python -m app.schema
poetry run python index_repo.py /chemin/vers/un-repo --name mon-repo
poetry run uvicorn app.main:app --reload
```

Prérequis : PostgreSQL avec l'extension pgvector (`CREATE EXTENSION vector;` dans la base), `DATABASE_URL` si différent de `postgresql://localhost:5432/atelier_rag`, et Ollama avec `nomic-embed-text` + `qwen2.5:3b` pour le mode normal.

### 3.2 Avec un venv classique (sans Poetry)

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt pytest httpx
.venv/bin/python -m app.schema
.venv/bin/python index_repo.py . --name ragai-workshop
.venv/bin/uvicorn app.main:app --reload
```

Le Makefile accepte les deux chemins : `make test PY=".venv/bin/python" PYTEST=".venv/bin/pytest"`.

### 3.3 Sans Ollama : mode démo hors-ligne

`RAG_BACKEND=fake` remplace les appels à Ollama par une doublure locale déterministe (aucun réseau, aucun modèle à télécharger). PostgreSQL + pgvector restent nécessaires, toute la chaîne indexation - recherche - réponse est réellement exercée.

```bash
RAG_BACKEND=fake python index_repo.py . --name ragai-workshop
RAG_BACKEND=fake uvicorn app.main:app --reload    # ou : make serve-demo
```

L'interface web affiche alors un badge "Mode démo (hors-ligne)" et la réponse se termine par une mention explicite indiquant qu'elle est générée sans LLM. Le mode par défaut reste Ollama : sans `RAG_BACKEND`, rien ne change par rapport au README.

### 3.4 En Docker (pile complète)

```bash
docker compose up --build    # ou : make compose-up
```

Démarre `pgvector/pgvector:pg16` + l'API. Par défaut en mode démo (aucune dépendance à Ollama) ; le conteneur crée le schéma et indexe le dépôt lui-même au premier démarrage. Pour brancher l'Ollama de l'hôte : `RAG_BACKEND=ollama docker compose up`.

## 4. Tests

```bash
make test          # équivaut à : RAG_BACKEND=fake pytest
```

- `test_chunking.py` : découpage (bornes, chevauchement, CRLF, protection anti-boucle infinie).
- `test_fake_backend.py` : la doublure (dimension 768, déterminisme, normalisation L2, textes proches plus similaires que textes sans rapport, citation des sources).
- `test_api.py` : les routes FastAPI via `TestClient`, avec `search()` monkeypatché : aucun besoin de base de données.
- `test_integration.py` : aller-retour réel indexation + recherche dans PostgreSQL/pgvector ; ignoré automatiquement (skip) si aucune base n'est joignable via `DATABASE_URL`, pour que la suite reste verte partout.

La CI (`.github/workflows/ci.yml`) lance la même suite sur Ubuntu avec un service `pgvector/pgvector:pg16`, donc tests unitaires ET intégration, le tout en mode hors-ligne.

## 5. Démo filmée

`demo/` contient une démo narrée de l'interface web, pilotée par Playwright, qui pose deux questions et montre les réponses se rédiger en direct avec leurs sources. Les exports (`demo/media/atelier-rag-demo.mp4` et `.gif`) sont générés localement par la commande ci-dessous : ils ne sont pas commités, pour ne pas alourdir l'historique du dépôt.

Pour ré-enregistrer (Node 20+ et ffmpeg requis) :

```bash
make demo-record
# ou, avec un venv et une base spécifiques :
PY=.venv/bin/python UVICORN=.venv/bin/uvicorn \
DATABASE_URL=postgresql://127.0.0.1:5432/atelier_rag ./demo/record.sh
```

Le script crée le schéma, indexe le dépôt si la base est vide, démarre l'API en mode démo, filme via l'enregistrement vidéo natif de Playwright (WebM) puis convertit en mp4/gif. Variables utiles : `RAG_FAKE_STREAM_DELAY` (rythme de frappe), `E2E_HUMAN=1` (cadence lente), `PORT`. Les exports (`demo/media/`) restent locaux : ils sont gitignorés pour ne pas alourdir l'historique du dépôt.

## 6. Décisions de design

- **README intouché, code additif.** L'implémentation suit le déroulé pas à pas ; un participant peut comparer son code à celui-ci étape par étape.
- **Mode hors-ligne (`RAG_BACKEND=fake`).** Objectif : CI reproductible et démo enregistrable sans GPU ni téléchargement de modèles. `fake_embed` produit un vecteur 768 déterministe par sac de mots haché (hashing trick), normalisé L2 : deux textes qui partagent du vocabulaire obtiennent des vecteurs proches, donc la recherche pgvector renvoie des passages réellement pertinents. `fake_chat` rédige une réponse gabarit qui cite les fichiers du contexte et s'identifie comme doublure. Le choix du moteur est un simple branchement dans `ollama_client.py` : le code de l'atelier reste le chemin principal.
- **Streaming (`POST /ask/stream`).** Flux NDJSON : une première ligne `{"sources": [...]}` pour afficher les sources immédiatement, puis des lignes `{"token": "..."}`, puis `{"done": true}`. Côté Ollama, `stream: true` ; côté doublure, émission mot à mot. C'est le bonus "streaming" du README, la route `/ask` d'origine reste inchangée.
- **Pas d'index vectoriel par défaut.** Le schéma reste celui du README (parcours exact) : sur les volumes d'un atelier, c'est rapide et cela évite les paramètres d'index à expliquer. L'ajout d'un index `hnsw`/`ivfflat` reste l'exercice bonus prévu par le README ("Pour aller plus loin").
- **Configuration par environnement.** `DATABASE_URL`, `RAG_BACKEND`, `OLLAMA_URL`, `EMBED_MODEL`, `CHAT_MODEL` : mêmes valeurs par défaut que le README, donc aucun réglage requis pour suivre l'atelier. Voir `.env.example`.
- **Indexation durcie à la marge.** `index_repo.py` ajoute `--path-prefix` (bonus du README) et ignore les fichiers de plus de 1 Mo (souvent générés/minifiés), sans changer le comportement nominal.

## 7. Note sur le README : le snippet de recherche (étape 5) échoue tel quel

Le snippet `app/search.py` du README exécute :

```python
ORDER BY c.embedding <=> %s
```

en passant `q_vector` sous forme de liste Python. Avec les versions testées, cette requête échoue :

```
psycopg.errors.UndefinedFunction: operator does not exist: vector <=> double precision[]
```

Cause : `register_vector(conn)` enregistre la conversion pour le type `Vector` (et les tableaux NumPy), mais une liste Python "nue" est adaptée par psycopg en tableau SQL `double precision[]` (`float8[]`). L'INSERT de l'étape 4 fonctionne malgré tout, car pgvector fournit un cast d'assignation `double precision[] -> vector`, appliqué automatiquement lors d'une insertion dans une colonne `vector`. En revanche, dans une expression, il n'existe pas d'opérateur `vector <=> double precision[]` ni de cast implicite : la comparaison de l'étape 5 est donc la première à casser.

Correctif appliqué dans cette PR (une ligne) :

```python
ORDER BY c.embedding <=> %s::vector
```

Le cast explicite est sans effet de bord et fonctionne aussi si le paramètre est déjà un `Vector`. Alternative équivalente : envelopper la liste avec `pgvector.Vector(q_vector)` côté Python ; le cast SQL a été préféré car il rend le contrat visible dans la requête elle-même.

Versions avec lesquelles le comportement a été reproduit puis corrigé :

- extension pgvector 0.8.3 (Homebrew), PostgreSQL 17 (également vérifié via l'image `pgvector/pgvector:pg16` en CI) ;
- psycopg 3.3.4 (`psycopg[binary]`) + adaptateur Python `pgvector` 0.4.2 ;
- Python 3.12.13.

Suggestion pour le README : ajouter `::vector` dans le snippet de l'étape 5 (et, si utile, une ligne dans le tableau de dépannage pour l'erreur `operator does not exist: vector <=> double precision[]`). Je peux pousser ce correctif de README dans une PR séparée si tu préfères le garder distinct de l'implémentation.

## 8. Hors périmètre, volontairement

- Toute modification du README de l'atelier (voir suggestion ci-dessus, à traiter séparément).
- Index vectoriel HNSW/ivfflat par défaut, mémoire de conversation, ré-indexation incrémentale : ce sont les exercices "Pour aller plus loin" du README, laissés aux participants.
- Authentification, rate limiting, durcissement production : hors sujet pour un atelier local.

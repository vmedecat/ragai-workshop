# Atelier — Créer une API FastAPI de questions/réponses sur un dépôt local (RAG + Ollama + pgvector)

> **Objectif de l'atelier (3 h)**
> Construire **de zéro**, en Python avec **FastAPI**, une API très simple qui :
> 1. **Pré-traite un dépôt local** (un seul repo) via un **script en ligne de commande** (`python index_repo.py …`),
> 2. **expose un point d'API** qui reçoit une question et y répond en s'appuyant **uniquement** sur le contenu du dépôt indexé,
> 3. **fonctionne 100 % en local** (aucune clé API, aucun cloud) grâce à **Ollama** et **PostgreSQL + pgvector**.

C'est une version simplifiée, en pur Python, d'un projet existant (Next.js + PostgreSQL/pgvector). On reprend la **même base de données vectorielle** (PostgreSQL avec l'extension **pgvector**), mais côté API on utilise FastAPI plutôt que Next.js.

---

## 🧠 Comment ça marche ? (RAG en une image)

On applique le patron **RAG** (*Retrieval-Augmented Generation* / génération augmentée par la recherche) :

```mermaid
flowchart TD
    subgraph Indexation["1 . Indexation (script CLI, une fois)"]
        A[Fichiers du dépôt local] --> B[Découpage en morceaux<br/>chunks]
        B --> C[Embeddings via Ollama<br/>nomic-embed-text]
        C --> D[(PostgreSQL + pgvector<br/>texte + vecteur)]
    end

    subgraph Requete["2 . Requête (à chaque question via l'API)"]
        Q[Question de l'utilisateur] --> E[Embedding de la question]
        E --> F[Recherche de similarité<br/>cosinus dans pgvector]
        D --> F
        F --> G[Top-K morceaux<br/>les plus proches]
        G --> H[Prompt = règles + contexte + question]
        H --> I[LLM via Ollama<br/>ex. qwen2.5]
        I --> R[Réponse JSON]
    end
```

**Idée clé :** on ne « ré-entraîne » jamais le modèle. On retrouve les passages pertinents du dépôt par similarité de vecteurs (calculée directement par PostgreSQL grâce à pgvector), on les injecte dans le prompt, et le LLM rédige une réponse fondée sur ce contexte.

---

## ✅ Prérequis

À installer **avant** l'atelier (prévoir ~20 min et une bonne connexion pour télécharger les modèles).

| Outil | Version conseillée | Vérification |
|---|---|---|
| **Python** | **3.11 ou 3.12** | `python3 --version` |
| **Poetry** | **2.x** (gestion des dépendances + venv) | `poetry --version` |
| **PostgreSQL** | **15 ou 16** | `psql --version` |
| **pgvector** | extension PostgreSQL | (installée à l'étape 1) |
| **Ollama** | dernière version | `ollama --version` |
| **curl** (ou HTTPie) | déjà présent sur macOS/Linux | `curl --version` |
| **Git** | optionnel (pour cloner un repo à indexer) | `git --version` |

> **Installer Poetry** (si absent) : `curl -sSL https://install.python-poetry.org | python3 -` puis redémarrer le terminal. Docs : <https://python-poetry.org/docs/#installation>.

**Matériel :** 8 Go de RAM minimum (16 Go recommandés). Les modèles tournent sur le CPU si pas de GPU, c'est plus lent mais suffisant pour l'atelier.

### Installer Ollama et les modèles

1. Installer Ollama : <https://ollama.com/download> (sur macOS : `brew install ollama`).
2. Démarrer le serveur Ollama (à laisser tourner pendant tout l'atelier) :
   ```bash
   ollama serve
   ```
   > Sur macOS avec l'app Ollama, le serveur démarre tout seul. Pour vérifier : `curl http://localhost:11434/api/tags`.
3. Télécharger les deux modèles (dans un autre terminal) :
   ```bash
   ollama pull nomic-embed-text   # modèle d'embeddings (vecteurs) — 768 dimensions
   ollama pull qwen2.5:3b         # modèle de chat (léger, ~2 Go)
   ```
   > Alternatives de chat plus légères/lourdes selon la machine : `llama3.2:3b`, `qwen2.5:7b`, `mistral`.

### Préparer un dépôt à indexer

Choisissez **un petit dépôt** de code ou de documentation (le vôtre, ou un projet cloné). On l'indexera à l'étape 4. Évitez les très gros repos pour l'atelier (l'indexation appelle Ollama pour chaque morceau).

---

## 🗺️ Déroulé de l'atelier (6 × 30 min)

| Étape | Durée | Objectif |
|---|---|---|
| **1** | 0 h 00 → 0 h 30 | Installation : environnement Poetry, PostgreSQL + pgvector, Ollama |
| **2** | 0 h 30 → 1 h 00 | Connexion à la base + création du schéma (tables pgvector) |
| **3** | 1 h 00 → 1 h 30 | Client Ollama + découpage en morceaux (chunks) |
| **4** | 1 h 30 → 2 h 00 | Script d'indexation du dépôt (`index_repo.py`) |
| **5** | 2 h 00 → 2 h 30 | Recherche par similarité vectorielle (pgvector) |
| **6** | 2 h 30 → 3 h 00 | Exposer le point d'API FastAPI et le tester avec `curl` |

> 💡 Chaque étape se termine par un **point de contrôle** (« ✅ »). Si tout le monde le valide, on passe à la suivante.

---

## Étape 1 — Mise en place de l'environnement (30 min)

**But :** un environnement Python isolé géré par Poetry, une base PostgreSQL avec l'extension pgvector, et Ollama qui répond.

### 1.1 — Le projet Python et ses dépendances

```bash
# 1. Créer le dossier de travail
mkdir atelier-rag && cd atelier-rag

# 2. Initialiser Poetry (génère pyproject.toml, sans poser de questions)
poetry init --no-interaction --python "^3.11"

# 3. Cibler Python 3.11/3.12 si besoin (Poetry crée le venv automatiquement)
poetry env use python3.12

# 4. Ajouter les dépendances
#    - fastapi        : le framework d'API
#    - uvicorn        : le serveur ASGI qui exécute FastAPI
#    - psycopg[binary]: le pilote PostgreSQL pour Python (version 3)
#    - pgvector       : adaptateur Python <-> type "vector" de pgvector
#    - requests       : pour appeler l'API HTTP d'Ollama
poetry add fastapi "uvicorn[standard]" "psycopg[binary]" pgvector requests
```

Pour lancer les commandes ensuite, deux options :

```bash
# Option A : activer le shell de l'environnement (Poetry 2.x)
poetry env activate          # affiche/ouvre le shell du venv

# Option B (recommandée) : préfixer chaque commande par `poetry run`
poetry run python --version
```

> 💡 Dans la suite du README, préfixez les commandes Python par `poetry run` (ex. `poetry run python index_repo.py …`), ou activez le shell une fois pour toutes.

### 1.2 — PostgreSQL + l'extension pgvector

Sur **macOS (Homebrew)** :

```bash
# Installer PostgreSQL et pgvector
brew install postgresql@16 pgvector

# Démarrer le service PostgreSQL (à laisser tourner pendant l'atelier)
brew services start postgresql@16

# Créer la base de données de l'atelier
createdb atelier_rag

# Activer l'extension pgvector DANS cette base (indispensable pour le type "vector")
psql atelier_rag -c "CREATE EXTENSION IF NOT EXISTS vector;"
```

> Sous Linux : `sudo apt install postgresql postgresql-16-pgvector` (selon la distribution), puis les mêmes commandes `createdb` / `CREATE EXTENSION`.

On définit l'URL de connexion dans une variable d'environnement (réutilisée par tout le code) :

```bash
# Adaptez l'utilisateur/mot de passe si votre PostgreSQL en exige.
# Format : postgresql://UTILISATEUR:MOTDEPASSE@HOTE:PORT/BASE
export DATABASE_URL="postgresql://localhost:5432/atelier_rag"
```

### 1.3 — Vérifier qu'Ollama répond

```bash
curl http://localhost:11434/api/embeddings \
  -d '{"model": "nomic-embed-text", "prompt": "bonjour"}'
```

Vous devez voir un long tableau de nombres (`"embedding": [...]`).

> ✅ **Point de contrôle :** `poetry run python -c "import fastapi, psycopg, pgvector; print('deps OK')"` s'affiche sans erreur, `psql atelier_rag -c "SELECT extname FROM pg_extension;"` liste `vector`, et la commande `curl` ci-dessus renvoie un vecteur.

---

## Étape 2 — Connexion à la base et création du schéma (30 min)

**But :** se connecter à PostgreSQL depuis Python et créer les deux tables (`repo` et `chunk`), la colonne `embedding` étant de type `vector(768)`.

On crée un dossier `app/` qui contiendra tout le code :

```bash
mkdir app
touch app/__init__.py
```

### 2.1 — La connexion à la base

```python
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
```

### 2.2 — Le schéma de la base

```python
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
```

Créer les tables :

```bash
poetry run python -m app.schema
```

> ✅ **Point de contrôle :** la commande affiche `✓ Schéma initialisé.`, et `psql atelier_rag -c "\dt"` liste les tables `repo` et `chunk`.

---

## Étape 3 — Client Ollama et découpage en morceaux (30 min)

**But :** deux briques réutilisables — un client pour parler à Ollama (embeddings + chat), et une fonction qui découpe un texte en morceaux.

### 3.1 — Le client Ollama

```python
# app/ollama_client.py
import requests

OLLAMA_URL = "http://localhost:11434"   # serveur Ollama local
EMBED_MODEL = "nomic-embed-text"        # modèle qui transforme du texte en vecteur
CHAT_MODEL = "qwen2.5:3b"               # modèle qui rédige les réponses


def embed(text: str) -> list[float]:
    """Transforme un texte en vecteur (liste de 768 nombres) via Ollama."""
    resp = requests.post(
        f"{OLLAMA_URL}/api/embeddings",
        json={"model": EMBED_MODEL, "prompt": text},
        timeout=120,                    # l'embedding peut être lent sur CPU
    )
    resp.raise_for_status()             # lève une erreur si le statut HTTP n'est pas 2xx
    return resp.json()["embedding"]     # le tableau de nombres renvoyé par Ollama


def chat(messages: list[dict]) -> str:
    """Génère une réponse à partir d'une liste de messages (rôle + contenu)."""
    resp = requests.post(
        f"{OLLAMA_URL}/api/chat",
        json={
            "model": CHAT_MODEL,
            "messages": messages,
            "stream": False,            # on veut la réponse complète d'un coup
        },
        timeout=300,                    # la génération peut être longue sur CPU
    )
    resp.raise_for_status()
    return resp.json()["message"]["content"]   # le texte rédigé par le modèle
```

### 3.2 — Le découpage en morceaux (chunks)

```python
# app/chunking.py
def chunk_text(text: str, max_chars: int = 1400, overlap: int = 200) -> list[str]:
    """
    Découpe un texte en morceaux qui se chevauchent (fenêtre glissante).

    - max_chars : taille maximale d'un morceau.
    - overlap   : nombre de caractères répétés entre deux morceaux consécutifs.
                  Ce chevauchement évite de couper une idée en deux : une phrase
                  « à la couture » reste entière dans au moins un morceau, donc
                  reste retrouvable par la recherche vectorielle.
    """
    text = text.replace("\r\n", "\n").strip()   # normalise les fins de ligne
    if not text:
        return []
    step = max(1, max_chars - overlap)          # de combien on avance à chaque tour
    chunks, i = [], 0
    while i < len(text):
        piece = text[i:i + max_chars].strip()   # le morceau courant
        if piece:
            chunks.append(piece)
        if i + max_chars >= len(text):          # on a atteint la fin du texte
            break
        i += step                               # on avance (en gardant le chevauchement)
    return chunks
```

> ✅ **Point de contrôle :** dans un shell, `poetry run python -c "from app.ollama_client import embed; print(len(embed('test')))"` affiche `768`, et `from app.chunking import chunk_text` est importable sans erreur.

---

## Étape 4 — Indexer le dépôt en ligne de commande (30 min)

**But :** un script `index_repo.py` qui lit les fichiers d'un dépôt, les découpe, génère les embeddings via Ollama, et les insère dans PostgreSQL. C'est le **pré-traitement** réalisé une seule fois en amont.

Créer le fichier `index_repo.py` **à la racine** du projet :

```python
# index_repo.py
import argparse                        # pour lire les arguments de la ligne de commande
from datetime import datetime, timezone
from pathlib import Path

from app.db import get_connection
from app.ollama_client import embed
from app.chunking import chunk_text

# Extensions de fichiers que l'on indexe (on ignore le binaire, les images, etc.).
EXTENSIONS = {".py", ".md", ".txt", ".js", ".ts", ".tsx", ".json", ".html", ".css", ".yml", ".yaml"}
# Dossiers à ignorer (dépendances, artefacts de build…).
IGNORE = {".git", "node_modules", "__pycache__", ".venv", "dist", "build", ".next"}


def index_repo(path: str, name: str | None) -> None:
    root = Path(path).resolve()        # chemin absolu du dépôt
    if not root.is_dir():
        print(f"Dossier introuvable : {root}")
        return

    repo_name = name or root.name      # par défaut : nom du dossier

    with get_connection() as conn:
        # 1) Créer (ou récupérer) la ligne du dépôt, et obtenir son id.
        #    ON CONFLICT : si le dépôt existe déjà, on ne crée pas de doublon.
        repo_id = conn.execute(
            """
            INSERT INTO repo (name) VALUES (%s)
            ON CONFLICT (name) DO UPDATE SET name = EXCLUDED.name
            RETURNING id
            """,
            (repo_name,),
        ).fetchone()[0]

        # 2) Réindexation propre : on supprime les anciens morceaux de ce dépôt.
        conn.execute("DELETE FROM chunk WHERE repo_id = %s", (repo_id,))

        # 3) Parcourir tous les fichiers du dépôt.
        count = 0
        for file in root.rglob("*"):                       # rglob = parcours récursif
            if not file.is_file() or file.suffix not in EXTENSIONS:
                continue
            if any(part in IGNORE for part in file.parts): # un dossier ignoré dans le chemin ?
                continue

            text = file.read_text(encoding="utf-8", errors="ignore")
            relative = str(file.relative_to(root))         # chemin relatif (plus lisible)

            # 4) Découper le fichier, calculer l'embedding de chaque morceau,
            #    puis l'insérer dans PostgreSQL.
            for idx, piece in enumerate(chunk_text(text)):
                vector = embed(piece)                      # appel à Ollama
                conn.execute(
                    """
                    INSERT INTO chunk (repo_id, path, chunk_index, content, embedding)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (repo_id, relative, idx, piece, vector),  # pgvector convertit la liste
                )
                count += 1
                print(f"  • {relative} #{idx}")

        # 5) Mémoriser la date d'indexation.
        conn.execute(
            "UPDATE repo SET indexed_at = %s WHERE id = %s",
            (datetime.now(timezone.utc), repo_id),
        )

    print(f"\n✓ {count} morceaux indexés pour « {repo_name} ».")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Indexe un dépôt local dans pgvector.")
    parser.add_argument("path", help="Chemin du dépôt à indexer")
    parser.add_argument("--name", default=None, help="Nom du dépôt (défaut : nom du dossier)")
    args = parser.parse_args()
    index_repo(args.path, args.name)
```

Lancer l'indexation sur votre dépôt :

```bash
poetry run python index_repo.py /chemin/vers/mon-repo --name mon-repo
```

> ✅ **Point de contrôle :** le script affiche la liste des fichiers puis `✓ N morceaux indexés`. Vérifiez en base :
> `psql atelier_rag -c "SELECT count(*) FROM chunk;"`.

---

## Étape 5 — La recherche par similarité vectorielle (30 min)

**But :** étant donnée une question, trouver les morceaux les plus proches grâce à pgvector. La similarité est calculée **directement par PostgreSQL** avec l'opérateur `<=>` (distance cosinus).

### 5.1 — Les modèles de données (Pydantic)

On centralise dans `app/models.py` les **modèles Pydantic** qui décrivent les données échangées : un morceau retrouvé (`Chunk`), le corps de la requête (`AskRequest`) et la réponse de l'API (`AskResponse`). Pydantic **valide** et **type** automatiquement ces données, et FastAPI s'en sert pour la doc interactive et la sérialisation JSON.

```python
# app/models.py
from pydantic import BaseModel        # base des modèles validés/typés par Pydantic


class Chunk(BaseModel):
    """Un morceau de fichier retrouvé par la recherche vectorielle."""
    path: str                         # chemin du fichier d'origine
    content: str                      # le texte du morceau


class AskRequest(BaseModel):
    """Schéma du corps de la requête. FastAPI valide automatiquement les champs."""
    repo: str                         # nom du dépôt indexé
    question: str                     # la question de l'utilisateur
    top_k: int = 5                    # nombre de morceaux de contexte (valeur par défaut)


class AskResponse(BaseModel):
    """Schéma de la réponse renvoyée par l'API."""
    answer: str                       # le texte rédigé par le LLM
    sources: list[str]                # chemins des fichiers utilisés (sans doublon)
```

### 5.2 — La recherche vectorielle

```python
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
```

> 🔎 **Note pédagogique :** ici c'est **PostgreSQL** qui fait tout le travail de recherche, exactement comme le projet d'origine. Sur de gros volumes, on ajouterait un **index** vectoriel (`ivfflat` ou `hnsw`) pour accélérer encore la requête.

Tester rapidement la recherche :

```bash
poetry run python -c "from app.search import search; [print(c.path) for c in search('mon-repo', 'À quoi sert ce projet ?')]"
```

> ✅ **Point de contrôle :** la commande affiche quelques chemins de fichiers pertinents de votre dépôt.

---

## Étape 6 — Exposer le point d'API avec FastAPI (30 min)

**But :** une route `POST /ask` qui reçoit `{"repo": "...", "question": "..."}`, fait la recherche, interroge le LLM et renvoie la réponse en JSON.

### 6.1 — L'application FastAPI

Les modèles `AskRequest` et `AskResponse` viennent de `app/models.py` (étape 5.1). On les déclare dans le décorateur via `response_model=AskResponse` : FastAPI **valide** la sortie et la documente automatiquement.

```python
# app/main.py
from fastapi import FastAPI, HTTPException

from app.models import AskRequest, AskResponse
from app.search import search
from app.ollama_client import chat

# Consignes données au modèle pour cadrer ses réponses.
SYSTEM_PROMPT = (
    "Tu es un assistant qui répond aux questions sur une base de code locale.\n"
    "Réponds en français, de façon claire et professionnelle.\n"
    "Cite les chemins de fichiers pertinents.\n"
    "Si l'information n'est pas présente dans le contexte fourni, dis-le sans inventer."
)

app = FastAPI(title="Atelier RAG")


@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest) -> AskResponse:
    # 1) Récupérer les morceaux les plus proches de la question.
    chunks = search(req.repo, req.question, req.top_k)
    if not chunks:
        # Aucun morceau : soit le dépôt n'est pas indexé, soit rien ne correspond.
        raise HTTPException(status_code=404, detail=f"Aucun contexte pour « {req.repo} ».")

    # 2) Construire le bloc de contexte injecté dans le prompt.
    contexte = "\n\n---\n\n".join(f"### {c.path}\n{c.content}" for c in chunks)

    # 3) Préparer les messages : règles + contexte, puis la question.
    messages = [
        {"role": "system", "content": f"{SYSTEM_PROMPT}\n\n# Contexte :\n{contexte}"},
        {"role": "user", "content": req.question},
    ]

    # 4) Demander la réponse au LLM et la renvoyer (FastAPI sérialise le modèle Pydantic).
    answer = chat(messages)
    return AskResponse(
        answer=answer,
        sources=sorted({c.path for c in chunks}),   # chemins utilisés, sans doublon
    )
```

### 6.2 — Démarrer et tester

Lancer le serveur FastAPI (via uvicorn) :

```bash
# `app.main:app` = fichier app/main.py, variable `app`. --reload recharge à chaque modif.
poetry run uvicorn app.main:app --reload
```

> FastAPI fournit une **documentation interactive** automatique sur <http://localhost:8000/docs> — pratique pour tester sans `curl`.

Dans un autre terminal :

```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"repo": "mon-repo", "question": "À quoi sert ce projet et quels sont les fichiers principaux ?"}'
```

Réponse attendue :

```json
{
  "answer": "Ce projet ... (réponse rédigée par le LLM)",
  "sources": ["README.md", "src/main.py"]
}
```

> ✅ **Point de contrôle final :** la requête `curl` renvoie un objet JSON avec un champ `answer` pertinent et une liste `sources`. 🎉 **L'API est opérationnelle !**

---

## 🧪 Récapitulatif des commandes

```bash
# (une fois) Créer le schéma de la base
poetry run python -m app.schema

# Indexer un dépôt (pré-traitement, à refaire si le code change)
poetry run python index_repo.py /chemin/vers/mon-repo --name mon-repo

# Lancer l'API
poetry run uvicorn app.main:app --reload

# Poser une question
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"repo": "mon-repo", "question": "Ta question ici"}'
```

---

## 🚀 Pour aller plus loin (si le temps le permet ou en bonus)

- **Index vectoriel** : ajouter un index `hnsw` ou `ivfflat` sur la colonne `embedding` pour accélérer la recherche sur de gros dépôts.
- **Streaming** de la réponse (token par token) avec une `StreamingResponse` FastAPI et `stream: True` côté Ollama.
- **Filtrer par dossier** (`--path-prefix`) ou par type de fichier à l'indexation.
- **Mémoire de conversation** : accepter un historique `messages[]` au lieu d'une seule question.
- **Petite interface web** (un `<textarea>` + `fetch`) pour tester sans `curl`.
- **Plusieurs dépôts** : l'API gère déjà le champ `repo`, il suffit d'indexer plusieurs dossiers.

---

## 🆘 Dépannage rapide

| Symptôme | Cause probable | Solution |
|---|---|---|
| `Connection refused` sur le port 11434 | Ollama non démarré | Lancer `ollama serve` (ou ouvrir l'app Ollama) |
| `model 'nomic-embed-text' not found` | Modèle non téléchargé | `ollama pull nomic-embed-text` |
| `could not connect to server` (PostgreSQL) | Service non démarré | `brew services start postgresql@16` |
| `type "vector" does not exist` | Extension non activée | `psql atelier_rag -c "CREATE EXTENSION vector;"` |
| `password authentication failed` | Identifiants manquants dans l'URL | Corriger `DATABASE_URL` (utilisateur/mot de passe) |
| Indexation très lente | Beaucoup de fichiers / pas de GPU | Indexer un dépôt plus petit, réduire les `EXTENSIONS` |
| Réponses hors-sujet | Peu de morceaux ou dépôt mal indexé | Augmenter `top_k`, vérifier `SELECT count(*) FROM chunk;` |
| `expected 768 dimensions` | Modèle d'embedding changé après indexation | Ré-indexer avec `index_repo.py` après tout changement de modèle |

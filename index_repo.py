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
# Garde-fou : on ignore les fichiers trop volumineux (souvent générés/minifiés).
MAX_FILE_BYTES = 1_000_000


def index_repo(path: str, name: str | None, path_prefix: str | None = None) -> None:
    root = Path(path).resolve()        # chemin absolu du dépôt
    if not root.is_dir():
        print(f"Dossier introuvable : {root}")
        return

    repo_name = name or root.name      # par défaut : nom du dossier
    # --path-prefix comparé segment par segment (src ne matche pas src2/).
    prefix_parts = Path(path_prefix).parts if path_prefix else ()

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

            relative_path = file.relative_to(root)         # chemin relatif au dépôt
            # Dossier ignoré ? On teste le chemin RELATIF au dépôt : un dépôt
            # rangé sous un dossier parent nommé « build » ou « dist » ne doit
            # pas être ignoré en entier.
            if any(part in IGNORE for part in relative_path.parts):
                continue

            relative = str(relative_path)                  # chemin relatif (plus lisible)
            # Filtre optionnel : n'indexer qu'un sous-dossier (--path-prefix).
            if prefix_parts and relative_path.parts[: len(prefix_parts)] != prefix_parts:
                continue
            # Garde-fou taille : on saute les fichiers trop gros.
            if file.stat().st_size > MAX_FILE_BYTES:
                print(f"  … {relative} ignoré (trop volumineux)")
                continue

            text = file.read_text(encoding="utf-8", errors="ignore")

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
    parser.add_argument(
        "--path-prefix",
        default=None,
        help="N'indexer que les fichiers sous ce sous-chemin (ex. src/).",
    )
    args = parser.parse_args()
    index_repo(args.path, args.name, args.path_prefix)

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

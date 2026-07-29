import os

# Les tests tournent en mode hors-ligne déterministe : aucun Ollama requis.
# (Doit être positionné AVANT le premier import de app.*, car le choix du
#  moteur est lu à l'import dans app/ollama_client.py et app/main.py.)
os.environ.setdefault("RAG_BACKEND", "fake")
os.environ.setdefault("DATABASE_URL", "postgresql://localhost:5432/atelier_rag")

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture()
def client() -> TestClient:
    return TestClient(app)

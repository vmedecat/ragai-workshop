# Makefile — raccourcis pour l'atelier RAG.
# Par défaut les commandes passent par Poetry (comme dans le README).
# Vous pouvez pointer vers un autre interpréteur :  make test PY=.venv/bin/python

PY      ?= poetry run python
UVICORN ?= poetry run uvicorn
PYTEST  ?= poetry run pytest

REPO ?= .
NAME ?= mon-repo

.DEFAULT_GOAL := help

help: ## Affiche cette aide
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

install: ## Installe les dépendances (Poetry)
	poetry install

schema: ## Crée le schéma de la base (tables pgvector)
	$(PY) -m app.schema

index: ## Indexe un dépôt :  make index REPO=/chemin NAME=mon-repo
	$(PY) index_repo.py $(REPO) --name $(NAME)

serve: ## Lance l'API (Ollama)
	$(UVICORN) app.main:app --reload

serve-demo: ## Lance l'API en mode démo hors-ligne (sans Ollama)
	RAG_BACKEND=fake $(UVICORN) app.main:app --reload

test: ## Lance la suite de tests (mode hors-ligne)
	RAG_BACKEND=fake $(PYTEST)

ask: ## Exemple de requête :  make ask Q="Ta question" NAME=mon-repo
	curl -s -X POST http://localhost:8000/ask \
		-H "Content-Type: application/json" \
		-d '{"repo": "$(NAME)", "question": "$(Q)"}' | python3 -m json.tool

compose-up: ## Démarre la pile complète en Docker (DB + API, mode démo)
	docker compose up --build

compose-down: ## Arrête et nettoie la pile Docker
	docker compose down -v

demo-record: ## Enregistre la vidéo de démo (API démo + Playwright)
	./demo/record.sh

clean: ## Supprime les artefacts locaux
	rm -rf .pytest_cache demo/test-results demo/raw demo/media
	find . -type d -name '__pycache__' -not -path './.venv/*' -not -path './demo/node_modules/*' -prune -exec rm -rf {} +

.PHONY: help install schema index serve serve-demo test ask compose-up compose-down demo-record clean

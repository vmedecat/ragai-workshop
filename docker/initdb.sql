-- Exécuté automatiquement par l'image postgres à la création du cluster
-- (docker-entrypoint-initdb.d) : active pgvector AVANT le premier démarrage
-- de l'API. Sans cela, register_vector() côté Python échoue sur une base
-- fraîche avant que le schéma (qui contient CREATE EXTENSION) ne s'exécute.
CREATE EXTENSION IF NOT EXISTS vector;

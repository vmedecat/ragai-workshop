import math

from app.fake_backend import EMBEDDING_DIM, fake_chat, fake_embed


def _cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb)


def test_embedding_has_correct_dimension():
    assert len(fake_embed("bonjour le monde")) == EMBEDDING_DIM


def test_embedding_is_deterministic():
    assert fake_embed("même texte") == fake_embed("même texte")


def test_embedding_is_l2_normalised():
    vec = fake_embed("un texte de test avec plusieurs mots")
    assert math.isclose(math.sqrt(sum(v * v for v in vec)), 1.0, rel_tol=1e-9)


def test_empty_text_is_not_zero_vector():
    vec = fake_embed("")
    assert any(v != 0.0 for v in vec)  # vecteur nul interdit (cosinus indéfini)


def test_similar_texts_are_closer_than_unrelated():
    base = fake_embed("indexation des fichiers du dépôt avec pgvector")
    similar = fake_embed("indexation des fichiers du dépôt")
    unrelated = fake_embed("cuisine recette gâteau au chocolat")
    assert _cosine(base, similar) > _cosine(base, unrelated)


def test_fake_chat_cites_context_paths():
    messages = [
        {"role": "system", "content": "Règles\n\n# Contexte :\n### app/db.py\nconnexion à la base"},
        {"role": "user", "content": "Comment se connecter ?"},
    ]
    answer = fake_chat(messages)
    assert "app/db.py" in answer
    assert isinstance(answer, str) and len(answer) > 0


def test_fake_chat_without_context_says_so():
    messages = [
        {"role": "system", "content": "Règles sans contexte"},
        {"role": "user", "content": "Une question"},
    ]
    answer = fake_chat(messages)
    assert "aucun passage" in answer.lower()

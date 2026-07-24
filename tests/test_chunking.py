from app.chunking import chunk_text


def test_empty_text_returns_no_chunks():
    assert chunk_text("") == []
    assert chunk_text("   \n  ") == []


def test_short_text_is_single_chunk():
    chunks = chunk_text("Bonjour le monde", max_chars=1400)
    assert chunks == ["Bonjour le monde"]


def test_respects_max_chars():
    text = "a" * 5000
    chunks = chunk_text(text, max_chars=1000, overlap=100)
    assert all(len(c) <= 1000 for c in chunks)
    assert len(chunks) > 1


def test_overlap_creates_shared_content():
    # Chaîne sans espace : les .strip() internes ne modifient pas les tranches,
    # ce qui rend l'assertion sur le chevauchement déterministe.
    text = "0123456789" * 100  # 1000 caractères
    max_chars, overlap = 400, 120
    chunks = chunk_text(text, max_chars=max_chars, overlap=overlap)
    step = max_chars - overlap
    shared = text[step:max_chars]                 # zone censée être commune
    assert chunks[0].endswith(shared)
    assert chunks[1].startswith(shared)


def test_crlf_is_normalised():
    chunks = chunk_text("ligne1\r\nligne2")
    assert "\r" not in chunks[0]
    assert "ligne1\nligne2" == chunks[0]


def test_covers_whole_text_without_infinite_loop():
    text = "x" * 3000
    chunks = chunk_text(text, max_chars=400, overlap=50)
    # Le dernier caractère doit apparaître dans le dernier morceau (couverture complète).
    assert chunks[-1].endswith("x")
    # Pas de boucle infinie : nombre de morceaux borné raisonnablement.
    assert len(chunks) < 20


def test_overlap_larger_than_maxchars_does_not_hang():
    # step = max(1, max_chars - overlap) protège contre une avancée nulle.
    chunks = chunk_text("y" * 50, max_chars=10, overlap=999)
    assert len(chunks) >= 1

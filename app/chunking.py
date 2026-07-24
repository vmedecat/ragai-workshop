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

"""
Chunking sémantique FROM SCRATCH.

Au lieu de couper bêtement tous les 100 mots (fenêtre fixe), on découpe le texte
en PHRASES, puis on REGROUPE les phrases en chunks jusqu'à une taille cible, avec
un chevauchement d'une phrase. Les frontières tombent ainsi sur des limites de
phrase -> chunks plus cohérents sémantiquement.
"""
import re
from typing import List, Dict

# Abréviations courantes pour éviter de couper après "e.g.", "Fig.", "et al.", etc.
_ABBREV = {
    "e.g", "i.e", "et al", "fig", "eq", "ref", "cf", "vs", "etc",
    "dr", "prof", "mr", "mrs", "ms", "no", "vol", "pp", "approx",
}


def split_sentences(text: str) -> List[str]:
    """Découpe un texte en phrases (heuristique regex, sans dépendance externe)."""
    if not text:
        return []
    text = re.sub(r"\s+", " ", text).strip()

    # Coupe candidate après . ! ? suivis d'un espace et d'une majuscule/chiffre.
    candidates = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", text)

    sentences: List[str] = []
    buffer = ""
    for part in candidates:
        token_before_dot = part.strip().rstrip(".").split()[-1].lower() if part.strip() else ""
        buffer = (buffer + " " + part).strip() if buffer else part
        # Si la "phrase" se termine par une abréviation connue, on fusionne avec la suivante.
        if token_before_dot in _ABBREV:
            continue
        sentences.append(buffer)
        buffer = ""
    if buffer:
        sentences.append(buffer)

    return [s.strip() for s in sentences if s.strip()]


class SemanticChunker:
    """Regroupe des phrases en chunks de taille bornée, avec chevauchement."""

    def __init__(self, max_chars: int = 600, overlap_sentences: int = 1, min_chars: int = 80):
        self.max_chars = max_chars
        self.overlap_sentences = max(0, overlap_sentences)
        self.min_chars = min_chars

    def chunk_text(self, text: str, doc_id: str) -> List[Dict]:
        """Découpe `text` en chunks {id, text, doc_id, chunk_index}."""
        if not text:
            return []

        sentences = split_sentences(text)
        if not sentences:
            return []

        chunks: List[Dict] = []
        current: List[str] = []
        current_len = 0
        idx = 0

        def flush():
            nonlocal current, current_len, idx
            if not current:
                return
            chunk_text = " ".join(current).strip()
            if chunk_text:
                chunks.append({
                    "id": f"{doc_id}_chunk_{idx}",
                    "text": chunk_text,
                    "doc_id": doc_id,
                    "chunk_index": idx,
                })
                idx += 1

        for sent in sentences:
            # Si ajouter la phrase dépasse la cible ET qu'on a déjà du contenu -> on ferme.
            if current and current_len + len(sent) > self.max_chars:
                flush()
                # chevauchement : on repart avec les N dernières phrases
                current = current[-self.overlap_sentences:] if self.overlap_sentences else []
                current_len = sum(len(s) for s in current)
            current.append(sent)
            current_len += len(sent)

        flush()

        # Fusionne un dernier chunk trop court avec le précédent (évite les miettes).
        if len(chunks) >= 2 and len(chunks[-1]["text"]) < self.min_chars:
            chunks[-2]["text"] += " " + chunks[-1]["text"]
            chunks.pop()

        return chunks

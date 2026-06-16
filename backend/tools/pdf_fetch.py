"""
Récupération du TEXTE INTÉGRAL des PDF arXiv (au lieu du seul abstract).

- Télécharge le PDF, extrait le texte avec pypdf (déjà dans requirements).
- Cache disque (.fulltext_cache) pour ne télécharger qu'une fois.
- Bornes de sécurité : timeout, nombre de pages max, nombre de caractères max.
- Dégradation gracieuse : en cas d'échec -> renvoie "" (on retombe sur l'abstract).
"""
import os
import re
import hashlib
from pathlib import Path
from typing import Optional

import requests

CACHE_DIR = Path(os.getenv("FULLTEXT_CACHE_DIR", ".fulltext_cache"))
MAX_PAGES = int(os.getenv("RAG_FULLTEXT_MAX_PAGES", "12"))
MAX_CHARS = int(os.getenv("RAG_FULLTEXT_MAX_CHARS", "40000"))
TIMEOUT = int(os.getenv("RAG_FULLTEXT_TIMEOUT", "20"))


def _cache_path(key: str) -> Path:
    h = hashlib.sha256(key.encode()).hexdigest()[:16]
    return CACHE_DIR / f"{h}.txt"


def _clean(text: str) -> str:
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def fetch_fulltext(pdf_url: str, entry_id: str = "") -> str:
    """
    Retourne le texte intégral d'un PDF (tronqué à MAX_CHARS), ou "" si échec.
    Utilise un cache disque keyé sur l'identifiant de l'article.
    """
    if not pdf_url:
        return ""
    key = entry_id or pdf_url
    cache = _cache_path(key)

    # 1) Cache
    if cache.exists():
        try:
            return cache.read_text(encoding="utf-8")
        except Exception:
            pass

    # 2) Téléchargement
    try:
        CACHE_DIR.mkdir(exist_ok=True)
        resp = requests.get(pdf_url, timeout=TIMEOUT,
                            headers={"User-Agent": "BIST-ScientificWatch/1.0"})
        if resp.status_code != 200 or not resp.content:
            print(f"   [PDF] {pdf_url} → HTTP {resp.status_code}, ignoré.")
            return ""
        raw = resp.content
    except Exception as e:
        print(f"   [PDF] Échec téléchargement {pdf_url} : {e}")
        return ""

    # 3) Extraction
    try:
        from io import BytesIO
        try:
            from pypdf import PdfReader            # pypdf récent
        except ImportError:
            from PyPDF2 import PdfReader            # fallback ancien nom

        reader = PdfReader(BytesIO(raw))
        parts = []
        for i, page in enumerate(reader.pages):
            if i >= MAX_PAGES:
                break
            try:
                parts.append(page.extract_text() or "")
            except Exception:
                continue
        text = _clean("\n".join(parts))[:MAX_CHARS]
    except Exception as e:
        print(f"   [PDF] Échec extraction {pdf_url} : {e}")
        return ""

    # 4) Cache
    try:
        cache.write_text(text, encoding="utf-8")
    except Exception:
        pass

    print(f"   [PDF] {entry_id or pdf_url} → {len(text)} caractères extraits.")
    return text

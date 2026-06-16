"""
Outil pour récupérer les articles depuis arXiv (appel direct à l'API).

Robustesse :
- Client arxiv configuré avec délai 5s entre requêtes et 5 tentatives
  (les défauts de la lib — 3s/3 tentatives — ne suffisent pas quand l'IP
  a été temporairement bannie par arXiv).
- Cache disque (TTL 1 h) pour ne pas re-cogner arXiv sur la même requête.
"""
import arxiv
import hashlib
import pickle
import time
from pathlib import Path
from typing import List, Dict

CACHE_DIR = Path(".arxiv_cache")
CACHE_TTL_SECONDS = 3600  # 1 heure


_client = arxiv.Client(
    page_size=100,
    delay_seconds=5.0,
    num_retries=5,
)


def search_arxiv(keyword: str, max_results: int = 10) -> List[Dict]:
    """
    Recherche des articles scientifiques sur arXiv.

    Stratégie :
    1. Query enrichie ciblée sur le titre/abstract + filtre catégories
       (cs.*, stat.ML, eess.*) → trié par pertinence.
    2. Fallback : si la query enrichie renvoie peu de résultats,
       on complète avec une recherche simple sur le mot-clé brut.
    """
    max_results = min(max_results, 50)
    cache_key = f"{keyword}|{max_results}"

    cached = _cache_get(cache_key)
    if cached is not None:
        print(f"   💾 Cache arXiv hit pour '{keyword}'")
        return cached

    enriched_query = (
        f'(ti:"{keyword}" OR abs:"{keyword}") '
        f'AND (cat:cs.* OR cat:stat.ML OR cat:eess.*)'
    )

    try:
        articles = _run_search(enriched_query, max_results)

        if len(articles) < max_results // 2:
            existing_ids = {a['entry_id'] for a in articles}
            for r in _run_search(keyword, max_results, raw=True):
                if r['entry_id'] not in existing_ids:
                    articles.append(r)
                    if len(articles) >= max_results:
                        break

        articles = articles[:max_results]
        _cache_set(cache_key, articles)
        return articles

    except Exception as e:
        print(f"Erreur lors de la recherche arXiv : {e}")
        return []


def _run_search(query: str, max_results: int, raw: bool = False) -> List[Dict]:
    search = arxiv.Search(
        query=query,
        max_results=max_results,
        sort_by=arxiv.SortCriterion.Relevance,
        sort_order=arxiv.SortOrder.Descending,
    )
    return [_format_result(r) for r in _client.results(search)]


def _format_result(r) -> Dict:
    return {
        'title': r.title,
        'authors': [a.name for a in r.authors],
        'summary': r.summary,
        'published': r.published.strftime('%Y-%m-%d'),
        'pdf_url': r.pdf_url,
        'entry_id': r.entry_id,
        'categories': r.categories,
        'primary_category': r.primary_category,
    }


def _cache_path(key: str) -> Path:
    h = hashlib.sha256(key.encode()).hexdigest()[:16]
    return CACHE_DIR / f"{h}.pkl"


def _cache_get(key: str):
    p = _cache_path(key)
    if not p.exists():
        return None
    if time.time() - p.stat().st_mtime > CACHE_TTL_SECONDS:
        return None
    try:
        with p.open("rb") as f:
            return pickle.load(f)
    except Exception:
        return None


def _cache_set(key: str, value) -> None:
    try:
        CACHE_DIR.mkdir(exist_ok=True)
        with _cache_path(key).open("wb") as f:
            pickle.dump(value, f)
    except Exception as e:
        print(f"   ⚠️  Échec écriture cache arXiv : {e}")

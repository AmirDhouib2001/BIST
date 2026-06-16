"""
Service Dashboard : ingestion Semantic Scholar -> agrégation -> PostgreSQL.

Le dashboard du front LIT les snapshots stockés en base (table `dashboard_trends`),
il n'appelle plus Semantic Scholar à chaque chargement. Ce module contient :
  - la liste des domaines suivis,
  - l'agrégation d'articles bruts vers la forme attendue par le front,
  - la récupération + agrégation pour un domaine (appel API),
  - le rafraîchissement de tous les snapshots (appelé par le cron).
"""
import time
import datetime
from typing import List, Dict, Optional

from tools.semantic_scholar import SemanticScholarClient
from tools.database import DatabaseManager

# Fenêtre temporelle des graphiques (doit rester alignée avec semantic.js)
THIS_YEAR = datetime.date.today().year
SPAN = 12
MIN_YEAR = THIS_YEAR - SPAN + 1

# Domaines scientifiques suivis (= chips du dashboard côté front)
DASHBOARD_DOMAINS = [
    "Computer Science", "Mathematics", "Statistics", "Physics", "Astronomy",
    "Chemistry", "Materials Science", "Engineering", "Biology", "Neuroscience",
    "Medicine", "Environmental Science", "Geology", "Psychology", "Economics",
    "Agricultural and Food Sciences",
]

# Champs demandés à l'API Semantic Scholar
_S2_FIELDS = (
    "paperId,title,year,citationCount,fieldsOfStudy,authors,"
    "externalIds,url,publicationDate,abstract,influentialCitationCount,venue"
)


def aggregate_trends(raw_papers: List[dict]) -> dict:
    """
    Agrège des articles bruts Semantic Scholar vers la forme du dashboard :
    { kpis, yearly, fields, top, live }.  (Réplique server-side de semantic.js)
    """
    valid = [p for p in raw_papers if p.get("year") and p["year"] >= 1990 and p.get("title")]

    by_year = {y: 0 for y in range(MIN_YEAR, THIS_YEAR + 1)}
    for p in valid:
        y = p["year"]
        if y >= MIN_YEAR:
            by_year[y] = by_year.get(y, 0) + 1
    yearly = [{"year": y, "count": c} for y, c in sorted(by_year.items())]

    field_counts: dict = {}
    for p in valid:
        for f in (p.get("fieldsOfStudy") or []):
            if f:
                field_counts[f] = field_counts.get(f, 0) + 1
    fields = sorted(
        [{"name": k, "count": v} for k, v in field_counts.items()],
        key=lambda x: x["count"], reverse=True,
    )[:6]
    field_names = {f["name"] for f in fields}

    top_sorted = sorted(valid, key=lambda p: p.get("citationCount", 0) or 0, reverse=True)[:24]
    top = []
    for p in top_sorted:
        fos = p.get("fieldsOfStudy") or []
        primary = next((f for f in fos if f in field_names), (fos[0] if fos else "Other"))
        authors = p.get("authors") or []
        authors_str = ", ".join(a.get("name", "") for a in authors[:2])
        if len(authors) > 2:
            authors_str += " et al."
        ext = p.get("externalIds") or {}
        url = p.get("url")
        if not url and ext.get("ArXiv"):
            url = f"https://arxiv.org/abs/{ext['ArXiv']}"
        elif not url and ext.get("DOI"):
            url = f"https://doi.org/{ext['DOI']}"
        top.append({
            "title": p.get("title", ""),
            "year": p.get("year"),
            "field": primary,
            "citations": p.get("citationCount", 0) or 0,
            "authors": authors_str,
            "url": url,
        })

    total_citations = sum(p.get("citationCount", 0) or 0 for p in valid)
    last2 = yearly[-3:-1]
    yoy = 0
    if len(last2) == 2 and last2[0]["count"]:
        yoy = round((last2[1]["count"] - last2[0]["count"]) / last2[0]["count"] * 100)
    peak = max(yearly, key=lambda d: d["count"]) if yearly else {"year": THIS_YEAR}

    return {
        "kpis": {
            "papers": len(valid),
            "citations": total_citations,
            "avgCitations": round(total_citations / len(valid)) if valid else 0,
            "peakYear": peak["year"],
            "yoy": yoy,
        },
        "yearly": yearly,
        "fields": fields,
        "top": top,
        "live": True,
    }


def fetch_and_aggregate(topic: str, archive: bool = True, patient: bool = True) -> Optional[dict]:
    """
    Appelle Semantic Scholar pour un domaine, agrège, et (option) archive les
    articles bruts dans `semantic_scholar_papers`. Retourne l'agrégat ou None
    si trop peu de données live.

    Args:
        patient: True  -> attend en cas de rate-limit (seeding/refresh en fond).
                 False -> échoue vite (appel interactif), pour basculer sur la démo.
    """
    t0 = time.time()
    # interactif: 1 essai, ~2s max d'attente ; fond: 3 essais, 60s max
    retries, max_wait = (3, 60) if patient else (1, 2)
    print(f"   [Dashboard] Fetch S2 '{topic}' (patient={patient})...")

    client = SemanticScholarClient()
    data = client._get("/paper/search",
                       {"query": topic, "fields": _S2_FIELDS, "limit": 100},
                       retries=retries, max_wait=max_wait)
    raw = (data or {}).get("data", []) if data else []
    if len(raw) < 8:
        print(f"   [Dashboard] '{topic}' → {len(raw)} articles (< 8), insuffisant ({time.time()-t0:.1f}s)")
        return None

    agg = aggregate_trends(raw)

    if archive:
        try:
            papers = [client._parse_paper(p) for p in raw]
            stats = DatabaseManager().upsert_semantic_papers([p for p in papers if p])
            print(f"   [Dashboard] '{topic}' archivage brut : {stats}")
        except Exception as e:
            print(f"   ⚠️ [Dashboard] Archivage articles bruts ignoré : {e}")

    print(f"   [Dashboard] '{topic}' → {agg['kpis']['papers']} articles agrégés ({time.time()-t0:.1f}s)")
    return agg


def refresh_topic(topic: str, db: Optional[DatabaseManager] = None, patient: bool = True) -> bool:
    """Rafraîchit le snapshot d'un domaine : API -> agrégation -> PostgreSQL."""
    db = db or DatabaseManager()
    agg = fetch_and_aggregate(topic, patient=patient)
    if not agg:
        print(f"  [Dashboard] {topic} → snapshot NON modifié (données insuffisantes).")
        return False
    ok = db.save_trends_snapshot(topic, agg, is_live=True)
    print(f"  [Dashboard] {topic} → snapshot {'sauvé' if ok else 'NON sauvé (BDD?)'}.")
    return ok


def refresh_all_trends(delay: float = 1.2, skip_existing: bool = False) -> Dict:
    """
    (Re)génère les snapshots de tous les domaines. Respecte le rate-limit S2.

    Args:
        skip_existing: si True, ne refait pas les domaines déjà présents en base
                       (utilisé au pré-chargement du démarrage).
    """
    db = DatabaseManager()
    done = skipped = failed = 0
    total = len(DASHBOARD_DOMAINS)
    print(f"[Dashboard] === Ingestion de {total} domaines (skip_existing={skip_existing}) ===")
    for i, topic in enumerate(DASHBOARD_DOMAINS, 1):
        try:
            if skip_existing and db.get_trends_snapshot(topic):
                skipped += 1
                print(f"[Dashboard] ({i}/{total}) {topic} → déjà en cache, skip.")
                continue
            print(f"[Dashboard] ({i}/{total}) {topic} → ingestion...")
            if refresh_topic(topic, db, patient=True):
                done += 1
            else:
                failed += 1
        except Exception as e:
            failed += 1
            print(f"[Dashboard] ({i}/{total}) {topic} → ERREUR : {e}")
        time.sleep(delay)  # respect du rate-limit S2
    print(f"[Dashboard] === Terminé : {done} OK · {skipped} déjà en cache · {failed} échec(s) ===")
    return {"domains": total, "updated": done, "skipped": skipped, "failed": failed}


def seed_all_trends() -> Dict:
    """Pré-charge les domaines manquants au démarrage (n'écrase pas l'existant)."""
    return refresh_all_trends(skip_existing=True)

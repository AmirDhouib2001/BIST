"""
API Backend FastAPI pour B.I.S.T (Be Informed · Science Trends)
================================================================
Reprend TOUTE la logique du backend "veille-scientifique-automatisee" :
  - Agents CrewAI (Bedrock)            -> agents.py
  - RAG from scratch (BM25 + cosinus)  -> tools/custom_rag.py
  - Collecte arXiv + scoring           -> tools/arxiv_tool.py + relevance_scorer.py
  - Archivage PostgreSQL               -> tools/database.py
  - Dashboard Semantic Scholar         -> tools/semantic_scholar.py

Les réponses sont adaptées aux formes de données attendues par le
front "Claude Design" (papers : arxivId / tldr / relevance / category, etc.).
"""
import os
import re
import time
import uuid
import threading
from typing import Optional, List

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from dotenv import load_dotenv

import sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from agents import VeilleScientifiqueCrew
from tools.database import DatabaseManager
from tools.semantic_scholar import SemanticScholarClient
from dashboard_service import (
    fetch_and_aggregate,
    refresh_all_trends,
    seed_all_trends,
    DASHBOARD_DOMAINS,
)

load_dotenv()

# Pré-chargement des snapshots du dashboard au démarrage (configurable).
SEED_ON_STARTUP = os.getenv("SEED_DASHBOARD_ON_STARTUP", "true").lower() == "true"

app = FastAPI(
    title="B.I.S.T API",
    description="Recherche, RAG et synthèse d'articles scientifiques + dashboard Semantic Scholar",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def _startup_seed_dashboard():
    """
    Pré-charge tous les domaines du dashboard en base au démarrage, dans un
    thread séparé (ne bloque PAS le démarrage du serveur). Une fois la base
    remplie, chaque chargement du dashboard est une simple lecture rapide.
    """
    if not SEED_ON_STARTUP:
        print("🌱 [Startup] Seeding dashboard désactivé (SEED_DASHBOARD_ON_STARTUP=false).")
        return

    def _seed():
        print("🌱 [Startup] Pré-chargement des tendances en arrière-plan...")
        time.sleep(3)  # laisse le temps à PostgreSQL d'être prêt
        try:
            stats = seed_all_trends()
            print(f"🌱 [Startup] Pré-chargement terminé : {stats}")
        except Exception as e:
            print(f"🌱 [Startup] Pré-chargement échoué : {e}")

    threading.Thread(target=_seed, name="dashboard-seed", daemon=True).start()
    print("🚀 [Startup] Serveur prêt — seeding lancé en tâche de fond.")


# ============================================================================
# Helpers de mapping  (article backend -> paper attendu par le front BIST)
# ============================================================================

def _extract_arxiv_id(entry_id: str) -> str:
    """http://arxiv.org/abs/2405.14732v1 -> 2405.14732"""
    if not entry_id:
        return ""
    m = re.search(r"abs/([0-9]+\.[0-9]+)", entry_id)
    if m:
        return m.group(1)
    m = re.search(r"([0-9]{4}\.[0-9]{4,5})", entry_id)
    return m.group(1) if m else entry_id


def _to_bist_paper(article: dict, tldr: str) -> dict:
    """
    Convertit un article arXiv (+ résumé LLM) vers la forme attendue par les
    cartes du front : { arxivId, title, authors[], date, category, abstract,
    tldr, keywords[], relevance, pdf_url }.
    """
    categories = article.get("categories") or []
    category = article.get("primary_category") or (categories[0] if categories else "cs.LG")
    score = float(article.get("relevance_score", 0) or 0)
    relevance = max(0.4, min(0.99, score / 100.0))
    return {
        "arxivId": _extract_arxiv_id(article.get("entry_id", "")),
        "title": article.get("title", ""),
        "authors": article.get("authors", []) or [],
        "date": article.get("published", ""),
        "category": category,
        "abstract": article.get("summary", ""),
        "tldr": tldr,
        "keywords": categories,
        "relevance": round(relevance, 3),
        "pdf_url": article.get("pdf_url", ""),
        "entry_id": article.get("entry_id", ""),
    }


# ============================================================================
# Modèles Pydantic
# ============================================================================

class SearchRequest(BaseModel):
    keyword: str
    count: int = 8


class PaperIn(BaseModel):
    title: str = ""
    tldr: str = ""
    summary: str = ""
    abstract: str = ""


class SynthesizeRequest(BaseModel):
    keyword: str
    papers: List[dict] = []
    angle: Optional[str] = None


class ReplaceRequest(BaseModel):
    keyword: str
    count: int = 8
    excluded: List[str] = []   # arxivIds OU pdf_urls déjà affichés


class ReportRequest(BaseModel):
    """Génération du rapport PDF à partir des résultats AFFICHÉS (donc déjà à jour
    si l'utilisateur a remplacé des articles via 👎)."""
    keyword: str
    papers: List[dict] = []
    global_synthesis: str = ""


class FeedbackRequest(BaseModel):
    email: str
    keyword_searched: Optional[str] = ""
    overall_rating: int
    relevance_rating: int
    summary_quality_rating: int
    would_recommend: bool
    comment: Optional[str] = ""


# ============================================================================
# Endpoints de base
# ============================================================================

@app.get("/")
async def root():
    return {"message": "B.I.S.T API", "version": "2.0.0", "status": "running"}


@app.get("/health")
async def health():
    return {"status": "healthy"}


@app.get("/api/config")
async def get_config():
    return {
        "llm_configured": bool(os.getenv("AWS_ACCESS_KEY_ID")),
        "llm_model": os.getenv("OPENAI_MODEL", "N/A"),
        "default_count": int(os.getenv("MAX_ARTICLES_DEFAULT", "8")),
    }


# ============================================================================
# Recherche : collecte arXiv + scoring + RAG + résumés LLM (tl;dr fidèles)
# ============================================================================

# NB: endpoint SYNCHRONE (def) -> FastAPI l'exécute dans un threadpool, ce qui
#     évite de bloquer la boucle d'événements pendant les appels LLM/arXiv longs.
@app.post("/api/search")
def search(request: SearchRequest):
    """
    Pipeline complet (comme le backend d'origine) :
      arXiv -> scoring de pertinence -> indexation RAG from scratch
      -> résumé LLM (RAG + Bedrock) de chaque article.
    Retourne la liste des papers au format du front.
    """
    keyword = (request.keyword or "").strip()
    if not keyword:
        raise HTTPException(status_code=400, detail="Le mot-clé ne peut pas être vide")
    count = max(1, min(request.count, 20))
    t0 = time.time()
    print(f"🔎 [Search] '{keyword}' (count={count}) — démarrage du pipeline...")

    try:
        crew = VeilleScientifiqueCrew(keyword=keyword, max_articles=count)

        # 1. Collecte + scoring + archivage PostgreSQL + indexation RAG
        articles = crew.execute_collection()
        if not articles:
            print(f"🔎 [Search] '{keyword}' — aucun article trouvé ({time.time()-t0:.1f}s)")
            return {"keyword": keyword, "papers": []}
        print(f"🔎 [Search] '{keyword}' — {len(articles)} articles retenus, résumés LLM en cours...")

        # 2. Résumés LLM par article (RAG BM25 + cosinus + Bedrock)
        crew.execute_summarization()

        # 3. Mapping vers la forme attendue par le front
        papers = []
        for article, summ in zip(crew.articles, crew.article_summaries):
            papers.append(_to_bist_paper(article, summ.get("summary", "")))

        print(f"✅ [Search] '{keyword}' — {len(papers)} papers prêts ({time.time()-t0:.1f}s)")
        return {"keyword": keyword, "papers": papers}

    except Exception as e:
        print(f"❌ [Search] '{keyword}' — erreur : {e}")
        raise HTTPException(status_code=500, detail=f"Erreur recherche : {e}")


@app.get("/api/papers/preview")
def papers_preview(q: str, n: int = 3):
    """
    Aperçu RAPIDE de quelques articles (arXiv + scoring de pertinence uniquement).
    PAS de RAG ni de résumé LLM -> réponse quasi instantanée (cache arXiv).
    Utilisé par la modale "Trending now" du dashboard. (def -> threadpool)
    """
    q = (q or "").strip()
    if not q:
        return {"papers": []}
    n = max(1, min(n, 10))
    t0 = time.time()
    print(f"👁️ [Preview] '{q}' (n={n})...")
    try:
        from tools.arxiv_tool import search_arxiv
        from tools.relevance_scorer import RelevanceScorer

        candidates = search_arxiv(q, min(max(n * 3, 10), 30))
        if not candidates:
            print(f"👁️ [Preview] '{q}' — 0 candidat arXiv ({time.time()-t0:.1f}s)")
            return {"papers": []}
        ranked = RelevanceScorer(q).rank_articles(candidates, top_n=n)
        # tl;dr = début de l'abstract (aucun appel LLM)
        papers = [_to_bist_paper(a, (a.get("summary", "") or "")[:280]) for a in ranked]
        print(f"👁️ [Preview] '{q}' — {len(papers)} papers ({time.time()-t0:.1f}s)")
        return {"papers": papers}
    except Exception as e:
        print(f"⚠️ [Preview] '{q}' erreur : {e}")
        return {"papers": []}


# ============================================================================
# Synthèse globale (agent Synthétiseur) + régénération sous 👎 (angle)
# ============================================================================

@app.post("/api/synthesize")
def synthesize(request: SynthesizeRequest):
    """
    Génère la synthèse globale à partir des résumés des papers fournis.
    `angle` (optionnel) permet de régénérer une version différente (bouton 👎).
    (def -> threadpool)
    """
    keyword = (request.keyword or "").strip()
    if not keyword:
        raise HTTPException(status_code=400, detail="keyword requis")
    if not request.papers:
        return {"text": "Aucun article à synthétiser.", "live": False}

    # On reconstruit les résumés au format attendu par le crew
    summaries = []
    for p in request.papers:
        summary = p.get("tldr") or p.get("summary") or p.get("abstract") or ""
        summaries.append({"title": p.get("title", ""), "summary": summary})

    t0 = time.time()
    print(f"🧠 [Synthesize] '{keyword}' — {len(summaries)} résumés"
          f"{' (regen)' if request.angle else ''}...")
    try:
        crew = VeilleScientifiqueCrew(keyword=keyword, max_articles=len(summaries))
        text = crew.synthesize_from_summaries(summaries, angle=request.angle)
        print(f"✅ [Synthesize] '{keyword}' — OK ({time.time()-t0:.1f}s)")
        return {"text": text, "live": True}
    except Exception as e:
        print(f"❌ [Synthesize] '{keyword}' — fallback local : {e}")
        return {"text": _local_synthesis(keyword, summaries), "live": False}


def _local_synthesis(keyword: str, summaries: List[dict]) -> str:
    """Fallback déterministe si le LLM est indisponible."""
    n = len(summaries)
    leads = ", ".join(s["title"].split(":")[0] for s in summaries[:3] if s.get("title"))
    return (
        f"À travers {n} article(s) récupéré(s) sur « {keyword} », la littérature "
        f"converge autour de plusieurs axes communs. Des travaux comme {leads} "
        f"illustrent les tendances actuelles du domaine. L'ensemble suggère une "
        f"consolidation des méthodes tout en explorant activement leurs limites."
    )


# ============================================================================
# Remplacement d'un article (bouton 👎 sur une carte)
# ============================================================================

@app.post("/api/replace-article")
def replace_article(request: ReplaceRequest):
    """Récupère + score + résume un article alternatif non encore affiché. (def -> threadpool)"""
    keyword = (request.keyword or "").strip()
    if not keyword:
        raise HTTPException(status_code=400, detail="keyword requis")
    print(f"🔁 [Replace] '{keyword}' — exclusions={len(request.excluded or [])}")

    try:
        crew = VeilleScientifiqueCrew(keyword=keyword, max_articles=request.count)
        # fetch_replacement_article exclut par pdf_url -> on récupère un pool
        # et on filtre aussi par arxivId pour couvrir les deux formes d'exclusion.
        from tools.arxiv_tool import search_arxiv
        from tools.relevance_scorer import RelevanceScorer

        pool_size = min(max(request.count * 3, 30), 50)
        candidates = search_arxiv(keyword, pool_size)
        if not candidates:
            return {"paper": None}

        excluded = set(request.excluded or [])

        def is_excluded(a: dict) -> bool:
            return (
                a.get("pdf_url") in excluded
                or _extract_arxiv_id(a.get("entry_id", "")) in excluded
            )

        available = [a for a in candidates if not is_excluded(a)]
        if not available:
            return {"paper": None}

        ranked = RelevanceScorer(keyword).rank_articles(available, top_n=1)
        if not ranked:
            return {"paper": None}
        new_article = ranked[0]

        # Résumé LLM du nouvel article
        crew.articles = [new_article]
        crew.custom_rag.index_articles([new_article])
        crew.execute_summarization()
        tldr = crew.article_summaries[0]["summary"] if crew.article_summaries else new_article.get("summary", "")

        return {"paper": _to_bist_paper(new_article, tldr)}

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur remplacement : {e}")


# ============================================================================
# Rapport PDF (résumés des articles + liens + synthèse globale)
# ============================================================================

@app.post("/api/report")
def generate_report(request: ReportRequest):
    """
    Génère le PDF de veille (synthèse globale + résumé et lien de chaque article)
    à partir des papers ACTUELLEMENT affichés. Si l'utilisateur a remplacé un
    article (👎), la liste `papers` contient déjà le nouvel article -> le PDF aussi.
    """
    keyword = (request.keyword or "").strip() or "veille"
    if not request.papers:
        raise HTTPException(status_code=400, detail="Aucun article à inclure dans le rapport")

    # Mapping front -> format attendu par le générateur PDF
    article_summaries = []
    for p in request.papers:
        pdf_url = p.get("pdf_url") or (
            f"https://arxiv.org/abs/{p['arxivId']}" if p.get("arxivId") else ""
        )
        article_summaries.append({
            "title": p.get("title", ""),
            "authors": p.get("authors", []) or [],
            "published": p.get("date") or p.get("published", ""),
            "pdf_url": pdf_url,
            "summary": p.get("tldr") or p.get("summary") or p.get("abstract", ""),
        })

    try:
        from tools.pdf_generator import generate_pdf_report
        print(f"📄 [Report] '{keyword}' — {len(article_summaries)} articles, génération PDF...")
        path = generate_pdf_report(
            keyword=keyword,
            global_summary=request.global_synthesis or "Synthèse non disponible.",
            article_summaries=article_summaries,
            output_dir="reports",
        )
        if not path or not os.path.exists(path):
            raise HTTPException(status_code=500, detail="Échec de la génération du PDF")
        print(f"📄 [Report] PDF généré : {path}")
        return FileResponse(path, media_type="application/pdf", filename=os.path.basename(path))
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ [Report] Erreur : {e}")
        raise HTTPException(status_code=500, detail=f"Erreur génération PDF : {e}")


# ============================================================================
# Feedback utilisateur -> PostgreSQL
# ============================================================================

@app.post("/api/feedback")
def submit_feedback(feedback: FeedbackRequest):
    for field, val in [
        ("overall_rating", feedback.overall_rating),
        ("relevance_rating", feedback.relevance_rating),
        ("summary_quality_rating", feedback.summary_quality_rating),
    ]:
        if not 1 <= val <= 5:
            raise HTTPException(status_code=400, detail=f"{field} doit être entre 1 et 5")
    if not feedback.email or "@" not in feedback.email:
        raise HTTPException(status_code=400, detail="Email invalide")
    try:
        db = DatabaseManager()
        if db.insert_feedback(feedback.model_dump()):
            return {"success": True, "message": "Merci pour votre feedback !"}
        raise HTTPException(status_code=500, detail="Erreur lors de l'enregistrement")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# Dashboard Semantic Scholar
# ============================================================================

@app.get("/api/dashboard/trends")
def dashboard_trends(topic: str = "Computer Science", refresh: bool = False):
    """
    Tendances d'un domaine — LUES depuis PostgreSQL (table dashboard_trends).

    - Chemin nominal : on renvoie le snapshot stocké (lecture rapide, 0 appel S2).
    - Lazy-fill : si aucun snapshot n'existe, on tente UNE récupération live en
      mode FAIL-FAST (n'attend pas le rate-limit) ; sinon on renvoie insufficient
      pour que le front affiche la démo en attendant que le seeding remplisse la base.
    - `refresh=true` force une récupération live (patiente) + mise à jour.
    (def -> threadpool : ne bloque pas la boucle d'événements)
    """
    topic = (topic or "").strip() or "Computer Science"
    db = DatabaseManager()

    # 1) Lecture du snapshot en base (chemin nominal)
    if not refresh:
        snap = db.get_trends_snapshot(topic)
        if snap and snap.get("data"):
            print(f"📊 [Trends] '{topic}' → servi depuis la BDD (maj: {snap.get('updated_at')})")
            data = dict(snap["data"])
            data["source"] = "db"
            data["updated_at"] = snap.get("updated_at")
            return data
        print(f"📊 [Trends] '{topic}' → pas en cache, lazy-fill (fail-fast)...")

    # 2) Miss (ou refresh forcé) -> récupération live, stockage, renvoi.
    #    refresh=True => patient ; lazy-fill interactif => fail-fast.
    try:
        agg = fetch_and_aggregate(topic, patient=bool(refresh))
        if agg:
            db.save_trends_snapshot(topic, agg, is_live=True)
            agg["source"] = "live"
            print(f"📊 [Trends] '{topic}' → live + sauvé en BDD.")
            return agg
    except Exception as e:
        print(f"⚠️ [Trends] '{topic}' erreur : {e}")

    # 3) Rien d'exploitable -> le front affiche sa démo (le seeding finira par remplir)
    print(f"📊 [Trends] '{topic}' → insufficient (le front affichera la démo).")
    return {"live": False, "insufficient": True}


@app.post("/api/dashboard/refresh")
def dashboard_refresh():
    """
    Rafraîchit TOUS les snapshots de domaines (Semantic Scholar -> PostgreSQL),
    dans un thread dédié. Renvoie immédiatement un job_id.
    """
    job_id = str(uuid.uuid4())[:8]
    _sync_jobs[job_id] = {"status": "running", "kind": "trends-refresh"}
    print(f"🔄 [Refresh] Job {job_id} — ingestion de tous les domaines lancée.")

    def _task():
        try:
            stats = refresh_all_trends()
            _sync_jobs[job_id] = {"status": "done", "kind": "trends-refresh", **stats}
        except Exception as e:
            _sync_jobs[job_id] = {"status": "error", "kind": "trends-refresh", "detail": str(e)}

    threading.Thread(target=_task, name=f"refresh-{job_id}", daemon=True).start()
    return {"job_id": job_id, "status": "started", "domains": len(DASHBOARD_DOMAINS)}


@app.get("/api/dashboard/cache")
def dashboard_cache():
    """Liste des domaines en cache + date de dernière mise à jour."""
    return {"snapshots": DatabaseManager().list_trends_snapshots()}


# --- Endpoints "archivage" historiques (servis depuis PostgreSQL) -----------

_sync_jobs: dict = {}


def _run_sync_task(job_id: str, limit_per_query: int):
    try:
        client = SemanticScholarClient()
        papers = client.sync_all(limit_per_query=limit_per_query)
        stats = DatabaseManager().upsert_semantic_papers(papers)
        _sync_jobs[job_id] = {"status": "done", "fetched": len(papers), **stats}
    except Exception as e:
        _sync_jobs[job_id] = {"status": "error", "detail": str(e)}


@app.post("/api/dashboard/sync")
async def dashboard_sync(background_tasks: BackgroundTasks, limit: int = 20):
    job_id = str(uuid.uuid4())[:8]
    _sync_jobs[job_id] = {"status": "running"}
    background_tasks.add_task(_run_sync_task, job_id, limit)
    return {"job_id": job_id, "status": "started"}


@app.get("/api/dashboard/sync/status/{job_id}")
async def dashboard_sync_status(job_id: str):
    job = _sync_jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {job_id} introuvable")
    return job


@app.get("/api/dashboard/stats")
def dashboard_stats():
    try:
        db = DatabaseManager()
        return {"stats": db.get_dashboard_stats(), "fields": db.get_fields_distribution()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/dashboard/top-cited")
def dashboard_top_cited(limit: int = 20):
    try:
        return {"papers": DatabaseManager().get_top_cited_papers(limit=limit)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/dashboard/latest")
def dashboard_latest(limit: int = 20):
    try:
        return {"papers": DatabaseManager().get_latest_papers(limit=limit)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")

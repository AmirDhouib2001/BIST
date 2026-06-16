# B.I.S.T — Be Informed · Science Trends

Front "Claude Design" (SPA React) branché sur le **backend Python** repris de
`veille-scientifique-automatisee` : agents CrewAI (Bedrock), **RAG hybride from
scratch**, collecte arXiv + scoring de pertinence, archivage PostgreSQL et
dashboard Semantic Scholar.

## RAG hybride (from scratch)

Pipeline de récupération (tout codé à la main ; seuls les *modèles* d'embeddings/
reranking viennent de `sentence-transformers`, en local et gratuit) :

1. **Query expansion** (`tools/query_expansion.py`) — variantes/synonymes via LLM + lexique.
2. **Lexical** (`tools/custom_rag.py`) — BM25 Okapi from scratch.
3. **Dense** (`tools/embeddings.py` + `tools/vector_store.py`) — embeddings
   sentence-transformers + **base vectorielle persistante** (NumPy) avec **ANN
   k-means/IVF** maison ; la connaissance **s'accumule entre les recherches**.
4. **Fusion RRF** (Reciprocal Rank Fusion) des classements lexical + dense.
5. **Reranking** (`tools/reranker.py`) — cross-encoder sur les meilleurs candidats.

Chunking **sémantique** par phrases (`tools/semantic_chunker.py`) et indexation
optionnelle du **texte intégral des PDF** (`tools/pdf_fetch.py`). Tout **dégrade
gracieusement vers BM25 seul** si un modèle n'est pas disponible.

Flags (`.env`) : `RAG_USE_DENSE`, `RAG_USE_RERANK`, `RAG_QUERY_EXPANSION`,
`RAG_INDEX_FULLTEXT` (off par défaut, plus lent). Modèles téléchargés une seule
fois (volume `hf_cache`).

## Architecture

```
test BIST/
├── index.html, *.jsx, styles.css      # Front statique (React + Babel via CDN)
├── config.js                          # window.API_BASE (URL du backend)
├── engine.js                          # appels API recherche / synthèse / swap
├── semantic.js                        # dashboard -> /api/dashboard/trends
├── backend/                           # API FastAPI (logique reprise du projet d'origine)
│   ├── api.py                         # endpoints adaptés au front BIST
│   ├── dashboard_service.py           # ingestion S2 -> agrégation -> PostgreSQL
│   ├── refresh_dashboard.py           # script cron (rafraîchit les snapshots)
│   ├── agents.py                      # VeilleScientifiqueCrew (Bedrock)
│   ├── config.py
│   └── tools/                         # custom_rag, arxiv_tool, relevance_scorer,
│   │                                  #   database, semantic_scholar, pdf_generator
│   ├── requirements.txt
│   └── Dockerfile
├── Dockerfile.frontend + nginx.conf   # front servi par nginx
├── docker-compose.yml                 # backend + frontend + postgres
└── .env                               # mêmes variables que le projet d'origine
```

## Endpoints backend

| Méthode | Route | Rôle |
|--------|-------|------|
| POST | `/api/search` | arXiv → scoring → RAG → résumés LLM ; renvoie les papers |
| POST | `/api/synthesize` | synthèse globale (agent Synthétiseur), `angle` pour 👎 |
| POST | `/api/replace-article` | article de remplacement (swap 👎 sur une carte) |
| POST | `/api/feedback` | feedback utilisateur → PostgreSQL |
| GET | `/api/dashboard/trends?topic=` | tendances **lues depuis PostgreSQL** (snapshot par domaine) |
| POST | `/api/dashboard/refresh` | réingère tous les domaines (Semantic Scholar → PostgreSQL) — appelé par le cron |
| GET | `/api/dashboard/cache` | liste des domaines en cache + date de mise à jour |
| POST | `/api/dashboard/sync` | sync multi-requêtes Semantic Scholar → PostgreSQL (archivage brut) |
| GET | `/api/dashboard/stats` \| `/top-cited` \| `/latest` | KPIs/listes depuis PostgreSQL |

### Dashboard : données servies depuis la base

Le dashboard **ne fait aucun appel à Semantic Scholar au chargement**. Le flux :

```
[cron / refresh]  Semantic Scholar  ──►  agrégation  ──►  PostgreSQL (table dashboard_trends, 1 snapshot/domaine)
[dashboard front] GET /api/dashboard/trends?topic=Physics  ──►  lit le snapshot en base  ──►  affichage
```

- **Ingestion** : `backend/dashboard_service.py` récupère chaque domaine, agrège
  (`kpis/yearly/fields/top`) et stocke le snapshot. Les articles bruts sont aussi
  archivés dans `semantic_scholar_papers`.
- **Mise à jour** : déclenchable via `POST /api/dashboard/refresh` (réingère tous
  les domaines) ou `GET /api/dashboard/trends?...&refresh=true` (un seul domaine).
  La logique d'ingestion est dans `refresh_all_trends()` / `refresh_dashboard.py` —
  à brancher sur un scheduler côté serveur (la planification sera ajoutée plus tard).
- **Pré-chargement au démarrage** : au lancement du backend, un thread de fond
  ingère tous les domaines manquants en base (`SEED_DASHBOARD_ON_STARTUP=true`).
  Une fois rempli, chaque chargement du dashboard est une lecture BDD instantanée.
- **Lazy-fill (fail-fast)** : si un domaine n'est pas encore en base, le chargement
  tente une récupération live *sans attendre le rate-limit* ; sinon il renvoie la
  démo en attendant que le seeding remplisse la base.
- **Fallback** : si rien d'exploitable, le back renvoie `{live:false}` et le front
  affiche ses données de démonstration (`● sample data`).

> ⚠️ **Rate-limit Semantic Scholar** : sans clé API, l'API renvoie souvent des
> HTTP 429 → données de démo et ingestion lente. **Mets une clé gratuite dans
> `SEMANTIC_SCHOLAR_API_KEY`** (.env) pour un débit normal :
> https://www.semanticscholar.org/product/api#api-key

### Non-blocage & logs

- Les endpoints lourds (`/api/search`, `/api/synthesize`, `/api/papers/preview`,
  `/api/dashboard/trends`, …) sont **synchrones** → FastAPI les exécute dans un
  threadpool. Un appel lent (LLM, rate-limit) **ne gèle plus** les autres requêtes.
- Logs détaillés visibles dans `docker compose logs -f backend` : `🔎 [Search]`,
  `🧠 [Synthesize]`, `👁️ [Preview]`, `📊 [Trends]`, `[S2]`, `🌱 [Startup]`,
  `🔄 [Refresh]` — avec durées.

#### Planifier le rafraîchissement (à faire côté serveur)
La planification n'est pas incluse — à brancher plus tard côté code, par exemple :
- un scheduler in-app (APScheduler, `asyncio` task au démarrage de FastAPI) appelant `refresh_all_trends()` ;
- ou un cron système / cron cloud invoquant `python refresh_dashboard.py` ou `POST /api/dashboard/refresh`.

## Lancement (Docker)

```bash
# Renseigner les credentials AWS Bedrock dans .env (voir .env.example)
docker compose up --build
```

- Front : http://localhost:8080
- API   : http://localhost:8000  (doc interactive : http://localhost:8000/docs)
- DB    : PostgreSQL sur le port 5433

## Lancement local (sans Docker)

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export $(grep -v '^#' ../.env | xargs)   # charge les variables d'env
uvicorn api:app --reload --port 8000

# Front (autre terminal) — n'importe quel serveur statique
cd ..
python -m http.server 8080
# puis ouvrir http://localhost:8080
```

> Le LLM utilise **AWS Bedrock** (`OPENAI_MODEL=bedrock/amazon.nova-micro-v1:0`)
> via les variables `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` / `AWS_DEFAULT_REGION`.
> PostgreSQL est optionnel pour la recherche (archivage best-effort) mais requis
> pour le feedback et les endpoints d'archivage du dashboard.

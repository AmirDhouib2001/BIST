"""
Gestion de la base de données PostgreSQL (Stockage pur)
Pour architecture AWS RDS. 
(Le RAG vectoriel est géré en mémoire par custom_rag.py)
"""
import os
import psycopg2
from psycopg2.extras import RealDictCursor
from typing import List, Dict, Optional
import json


class DatabaseManager:
    """Gestionnaire de la base de données PostgreSQL pour l'archivage"""

    # Le schéma (CREATE TABLE ...) ne doit être créé qu'UNE fois par process,
    # pas à chaque requête HTTP -> évite une latence inutile sur chaque appel.
    _schema_ready = False

    def __init__(self):
        """Initialise la connexion à la base de données"""
        self.connection_params = {
            'host': os.getenv('DB_HOST', 'localhost'),
            'port': os.getenv('DB_PORT', '5433'),
            'database': os.getenv('DB_NAME', 'veille_scientifique'),
            'user': os.getenv('DB_USER', 'veille_user'),
            'password': os.getenv('DB_PASSWORD', 'veille_password')
        }
        if not DatabaseManager._schema_ready:
            self._init_database()
    
    def _get_connection(self):
        """Crée une nouvelle connexion à la base de données"""
        return psycopg2.connect(**self.connection_params)
    
    def _init_database(self):
        """Initialise la structure de la base de données sans pgvector"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            # Création de la table des articles (Stockage froid uniquement)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS articles (
                    id SERIAL PRIMARY KEY,
                    entry_id VARCHAR(255) UNIQUE NOT NULL,
                    title TEXT NOT NULL,
                    authors TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    published VARCHAR(20),
                    pdf_url TEXT,
                    categories TEXT,
                    keyword VARCHAR(255),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            
            # Index simple sur le keyword pour retrouver l'historique
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS articles_keyword_idx 
                ON articles (keyword);
            """)

            # ✅ Table feedbacks
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS feedbacks (
                    id SERIAL PRIMARY KEY,
                    email VARCHAR(255) NOT NULL,
                    keyword_searched VARCHAR(255),
                    overall_rating INTEGER NOT NULL CHECK (overall_rating BETWEEN 1 AND 5),
                    relevance_rating INTEGER NOT NULL CHECK (relevance_rating BETWEEN 1 AND 5),
                    summary_quality_rating INTEGER NOT NULL CHECK (summary_quality_rating BETWEEN 1 AND 5),
                    would_recommend BOOLEAN NOT NULL,
                    comment TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

            # ✅ Table Semantic Scholar (Dashboard)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS semantic_scholar_papers (
                    id SERIAL PRIMARY KEY,
                    s2_paper_id VARCHAR(255) UNIQUE NOT NULL,
                    doi VARCHAR(255),
                    title TEXT NOT NULL,
                    authors TEXT,
                    year INTEGER,
                    publication_date VARCHAR(20),
                    abstract TEXT,
                    citation_count INTEGER DEFAULT 0,
                    influential_citation_count INTEGER DEFAULT 0,
                    fields_of_study TEXT,
                    venue TEXT,
                    pdf_url TEXT,
                    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS ss_papers_citations_idx
                ON semantic_scholar_papers (citation_count DESC);
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS ss_papers_date_idx
                ON semantic_scholar_papers (publication_date DESC);
            """)

            # ✅ Snapshots agrégés du dashboard (1 ligne par domaine/sujet).
            #    Le dashboard lit ici au lieu d'appeler Semantic Scholar à chaque chargement.
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS dashboard_trends (
                    topic       VARCHAR(255) PRIMARY KEY,
                    data        JSONB NOT NULL,
                    is_live     BOOLEAN DEFAULT TRUE,
                    updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

            conn.commit()
            cursor.close()
            conn.close()
            DatabaseManager._schema_ready = True  # ne plus rejouer le DDL
            print("✅ [Database] Table d'archivage PostgreSQL initialisée.")

        except Exception as e:
            print(f"⚠️ [Database] Erreur d'initialisation (si pas de BDD, ignoré) : {e}")

    
    def insert_article(self, article: Dict, keyword: str) -> bool:
        """
        Insert un article dans la base de données
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute("""
                INSERT INTO articles 
                (entry_id, title, authors, summary, published, pdf_url, categories, keyword)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (entry_id) DO NOTHING;
            """, (
                article['entry_id'],
                article['title'],
                json.dumps(article['authors']),
                article['summary'],
                article['published'],
                article['pdf_url'],
                json.dumps(article.get('categories', [])),
                keyword
            ))
            
            conn.commit()
            cursor.close()
            conn.close()
            return True
            
        except Exception as e:
            print(f"⚠️ Erreur lors de l'insertion de l'article : {e}")
            return False

    def store_multiple_articles(self, articles: List[Dict], keyword: str) -> int:
        """Stocke plusieurs articles d'un coup dans PostgreSQL"""
        count = 0
        for article in articles:
            if self.insert_article(article, keyword):
                count += 1
        return count
    
    def get_all_articles_by_keyword(self, keyword: str) -> List[Dict]:
        """Récupère tous les articles pour un mot-clé (Historique)"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor(cursor_factory=RealDictCursor)
            
            cursor.execute("""
                SELECT id, entry_id, title, authors, summary, published, pdf_url, categories
                FROM articles
                WHERE keyword = %s
                ORDER BY published DESC;
            """, (keyword,))
            
            results = cursor.fetchall()
            cursor.close()
            conn.close()
            
            articles = []
            for row in results:
                article = dict(row)
                article['authors'] = json.loads(article['authors'])
                article['categories'] = json.loads(article['categories'])
                articles.append(article)
            
            return articles
            
        except Exception:
            return []

    def insert_feedback(self, feedback: Dict) -> bool:
        """
        Insère un feedback utilisateur dans la base de données.
        
        Args:
            feedback: Dictionnaire contenant email, keyword_searched,
                      overall_rating, relevance_rating, summary_quality_rating,
                      would_recommend, comment
        Returns:
            True si succès, False sinon
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO feedbacks
                (email, keyword_searched, overall_rating, relevance_rating,
                 summary_quality_rating, would_recommend, comment)
                VALUES (%s, %s, %s, %s, %s, %s, %s);
            """, (
                feedback.get('email'),
                feedback.get('keyword_searched', ''),
                feedback.get('overall_rating'),
                feedback.get('relevance_rating'),
                feedback.get('summary_quality_rating'),
                feedback.get('would_recommend'),
                feedback.get('comment', ''),
            ))
            conn.commit()
            cursor.close()
            conn.close()
            return True
        except Exception as e:
            print(f"⚠️ [Database] Erreur lors de l'insertion du feedback : {e}")
            return False

    # =========================================================================
    # Semantic Scholar — Dashboard
    # =========================================================================

    def upsert_semantic_papers(self, papers: List[Dict]) -> Dict:
        """
        Insert les nouveaux articles et met à jour les statistiques
        (citation_count, influential_citation_count) des articles existants.

        Returns:
            {"inserted": N, "updated": N, "errors": N}
        """
        inserted = updated = errors = 0
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            for p in papers:
                try:
                    cursor.execute("""
                        INSERT INTO semantic_scholar_papers
                        (s2_paper_id, doi, title, authors, year, publication_date,
                         abstract, citation_count, influential_citation_count,
                         fields_of_study, venue, pdf_url, last_updated)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s, NOW())
                        ON CONFLICT (s2_paper_id) DO UPDATE SET
                            citation_count             = EXCLUDED.citation_count,
                            influential_citation_count = EXCLUDED.influential_citation_count,
                            last_updated               = NOW()
                        RETURNING (xmax = 0) AS is_insert;
                    """, (
                        p.get("s2_paper_id"), p.get("doi"), p.get("title"),
                        p.get("authors"), p.get("year"), p.get("publication_date"),
                        p.get("abstract"), p.get("citation_count"),
                        p.get("influential_citation_count"), p.get("fields_of_study"),
                        p.get("venue"), p.get("pdf_url"),
                    ))
                    row = cursor.fetchone()
                    if row and row[0]:
                        inserted += 1
                    else:
                        updated += 1
                except Exception as e:
                    errors += 1
                    print(f"⚠️ Upsert error ({p.get('title','?')[:40]}): {e}")
            conn.commit()
            cursor.close()
            conn.close()
        except Exception as e:
            print(f"⚠️ [Database] upsert_semantic_papers error: {e}")
        return {"inserted": inserted, "updated": updated, "errors": errors}

    def get_top_cited_papers(self, limit: int = 20) -> List[Dict]:
        """Retourne les articles les plus cités (pour le dashboard)."""
        try:
            conn = self._get_connection()
            cursor = conn.cursor(cursor_factory=RealDictCursor)
            cursor.execute("""
                SELECT s2_paper_id, title, authors, year, publication_date,
                       citation_count, influential_citation_count,
                       fields_of_study, venue, pdf_url
                FROM semantic_scholar_papers
                ORDER BY citation_count DESC
                LIMIT %s;
            """, (limit,))
            rows = [dict(r) for r in cursor.fetchall()]
            cursor.close(); conn.close()
            return rows
        except Exception:
            return []

    def get_latest_papers(self, limit: int = 20) -> List[Dict]:
        """Retourne les articles les plus récents."""
        try:
            conn = self._get_connection()
            cursor = conn.cursor(cursor_factory=RealDictCursor)
            cursor.execute("""
                SELECT s2_paper_id, title, authors, year, publication_date,
                       citation_count, influential_citation_count,
                       fields_of_study, venue, pdf_url
                FROM semantic_scholar_papers
                WHERE publication_date IS NOT NULL AND publication_date != ''
                ORDER BY publication_date DESC
                LIMIT %s;
            """, (limit,))
            rows = [dict(r) for r in cursor.fetchall()]
            cursor.close(); conn.close()
            return rows
        except Exception:
            return []

    def get_dashboard_stats(self) -> Dict:
        """KPIs globaux pour le dashboard."""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                SELECT
                    COUNT(*) AS total_papers,
                    COALESCE(AVG(citation_count),0) AS avg_citations,
                    COALESCE(MAX(citation_count),0) AS max_citations,
                    COALESCE(SUM(citation_count),0) AS total_citations,
                    COUNT(DISTINCT fields_of_study) AS nb_fields,
                    MAX(last_updated) AS last_sync
                FROM semantic_scholar_papers;
            """)
            row = cursor.fetchone()
            cursor.close(); conn.close()
            return {
                "total_papers":    row[0] or 0,
                "avg_citations":   round(float(row[1] or 0), 1),
                "max_citations":   row[2] or 0,
                "total_citations": row[3] or 0,
                "nb_fields":       row[4] or 0,
                "last_sync":       str(row[5]) if row[5] else "Jamais",
            }
        except Exception:
            return {
                "total_papers": 0, "avg_citations": 0,
                "max_citations": 0, "total_citations": 0,
                "nb_fields": 0, "last_sync": "Jamais",
            }

    def get_fields_distribution(self) -> List[Dict]:
        """Distribution des domaines d'étude pour le graphique."""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                SELECT fields_of_study, COUNT(*) AS nb
                FROM semantic_scholar_papers
                WHERE fields_of_study IS NOT NULL AND fields_of_study != ''
                GROUP BY fields_of_study
                ORDER BY nb DESC
                LIMIT 15;
            """)
            rows = [{"field": r[0], "count": r[1]} for r in cursor.fetchall()]
            cursor.close(); conn.close()
            return rows
        except Exception:
            return []

    # =========================================================================
    # Snapshots agrégés du dashboard (lecture/écriture depuis PostgreSQL)
    # =========================================================================

    def save_trends_snapshot(self, topic: str, data: Dict, is_live: bool = True) -> bool:
        """Insère / met à jour le snapshot agrégé d'un domaine (appelé par le cron)."""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO dashboard_trends (topic, data, is_live, updated_at)
                VALUES (%s, %s::jsonb, %s, NOW())
                ON CONFLICT (topic) DO UPDATE SET
                    data       = EXCLUDED.data,
                    is_live    = EXCLUDED.is_live,
                    updated_at = NOW();
            """, (topic, json.dumps(data), is_live))
            conn.commit()
            cursor.close(); conn.close()
            return True
        except Exception as e:
            print(f"⚠️ [Database] save_trends_snapshot error: {e}")
            return False

    def get_trends_snapshot(self, topic: str) -> Optional[Dict]:
        """Retourne le snapshot stocké pour un domaine, ou None s'il n'existe pas."""
        try:
            conn = self._get_connection()
            cursor = conn.cursor(cursor_factory=RealDictCursor)
            cursor.execute("""
                SELECT data, is_live, updated_at
                FROM dashboard_trends
                WHERE topic = %s;
            """, (topic,))
            row = cursor.fetchone()
            cursor.close(); conn.close()
            if not row:
                return None
            data = row["data"]
            if isinstance(data, str):   # selon la version du driver, JSONB peut revenir en str
                data = json.loads(data)
            return {
                "data": data,
                "is_live": row["is_live"],
                "updated_at": str(row["updated_at"]) if row["updated_at"] else None,
            }
        except Exception as e:
            print(f"⚠️ [Database] get_trends_snapshot error: {e}")
            return None

    def list_trends_snapshots(self) -> List[Dict]:
        """Liste des domaines en cache + date de mise à jour (pour le statut)."""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                SELECT topic, is_live, updated_at
                FROM dashboard_trends
                ORDER BY updated_at DESC;
            """)
            rows = [
                {"topic": r[0], "is_live": r[1], "updated_at": str(r[2]) if r[2] else None}
                for r in cursor.fetchall()
            ]
            cursor.close(); conn.close()
            return rows
        except Exception:
            return []

"""
RAG (Retrieval-Augmented Generation) — Implémentation From Scratch
=================================================================
Technologies utilisées : Python pur + NumPy uniquement
Algorithmes implémentés :
  - Préprocesseur de texte (tokenisation, stopwords, stemming)
  - Vectorisation TF-IDF from scratch (sparse-friendly via NumPy)
  - Scoring BM25 (Okapi BM25) — meilleur que TF-IDF classique
  - Similarité Cosinus from scratch
  - Chunking avec chevauchement (sliding window)
  - Index vectoriel en mémoire avec cache sur disque (pickle)
  - Retrieval Top-K optimisé (partial sort via np.argpartition)
"""
import re
import math
import os
import pickle
import hashlib
import time
from collections import Counter, defaultdict
from typing import List, Dict, Tuple, Optional
import numpy as np

# Briques "amélioration RAG" (toutes maison, sauf les modèles sentence-transformers)
from .semantic_chunker import SemanticChunker
from .embeddings import DenseEmbedder
from .reranker import CrossEncoderReranker
from .vector_store import get_store as get_vector_store
from .query_expansion import expand_query
from .pdf_fetch import fetch_fulltext

# Flags (env) — tout est activé par défaut sauf le full-text (coûteux en téléchargement)
_FLAG = lambda name, default: os.getenv(name, default).lower() == "true"
USE_DENSE      = _FLAG("RAG_USE_DENSE", "true")
USE_RERANK     = _FLAG("RAG_USE_RERANK", "true")
USE_EXPANSION  = _FLAG("RAG_QUERY_EXPANSION", "true")
USE_FULLTEXT   = _FLAG("RAG_INDEX_FULLTEXT", "false")
RRF_K          = int(os.getenv("RAG_RRF_K", "60"))


# =============================================================================
# STOPWORDS (Anglais + Français — articles scientifiques bilingues)
# =============================================================================
STOPWORDS = {
    # Anglais
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "is", "are", "was", "were", "be", "been",
    "being", "have", "has", "had", "do", "does", "did", "will", "would",
    "could", "should", "may", "might", "shall", "can", "this", "that",
    "these", "those", "it", "its", "we", "our", "they", "their", "he",
    "she", "his", "her", "you", "your", "not", "no", "so", "as", "if",
    "then", "than", "also", "both", "each", "more", "other", "such",
    "into", "through", "during", "before", "after", "above", "below",
    "between", "out", "about", "up", "down", "which", "who", "when",
    "where", "what", "how", "all", "most", "many", "much", "very",
    "just", "only", "even", "well", "back", "any", "good", "here",
    "first", "last", "new", "old", "high", "large", "small", "long",
    # Français
    "le", "la", "les", "un", "une", "des", "du", "de", "et", "en",
    "au", "aux", "par", "sur", "sous", "dans", "avec", "pour", "qui",
    "que", "dont", "où", "est", "sont", "était", "ont", "être", "avoir",
    "ce", "se", "sa", "son", "ses", "nous", "vous", "ils", "elles",
    "je", "tu", "il", "elle", "me", "te", "lui", "leur", "tout", "tous",
    "mais", "ou", "donc", "or", "ni", "car", "si", "très", "plus",
    "moins", "bien", "aussi", "comme", "quand", "même", "alors",
}


# =============================================================================
# ÉTAPE 1 : PRÉPROCESSEUR DE TEXTE
# =============================================================================
class TextPreprocessor:
    """Nettoie et prépare le texte pour la vectorisation"""

    # Dictionnaire de stemming manuel (suffixes scientifiques courants)
    STEM_SUFFIXES = [
        "ation", "ations", "izing", "ized", "izes", "ising", "ised",
        "ises", "ness", "ment", "ments", "tion", "tions", "ing", "ings",
        "ed", "er", "ers", "est", "ly", "ies", "ied", "ies", "al",
    ]

    def stem(self, word: str) -> str:
        """Stemming léger : supprime les suffixes courants"""
        if len(word) <= 4:
            return word
        for suffix in self.STEM_SUFFIXES:
            if word.endswith(suffix) and len(word) - len(suffix) >= 3:
                return word[: -len(suffix)]
        return word

    def tokenize(self, text: str) -> List[str]:
        """
        Tokenise et nettoie un texte complet
        - Minuscules
        - Supprime les URLs, chiffres, ponctuation
        - Supprime les stopwords
        - Applique le stemming
        """
        if not text:
            return []

        # Minuscules
        text = text.lower()

        # Supprimer les URLs
        text = re.sub(r"http\S+|www\.\S+", " ", text)

        # Supprimer les emails
        text = re.sub(r"\S+@\S+", " ", text)

        # Remplacer les tirets par des espaces (ex: state-of-the-art → state of the art)
        text = text.replace("-", " ").replace("_", " ")

        # Supprimer les chiffres seuls et la ponctuation
        text = re.sub(r"\b\d+\b", " ", text)
        text = re.sub(r"[^\w\s]", " ", text)

        # Découper en tokens
        tokens = text.split()

        # Filtrer : longueur min 3, pas un stopword
        tokens = [t for t in tokens if len(t) >= 3 and t not in STOPWORDS]

        # Stemming
        tokens = [self.stem(t) for t in tokens]

        return tokens


# =============================================================================
# ÉTAPE 2 : CHUNKING (Découpage des textes)
# =============================================================================
class TextChunker:
    """Découpe les textes longs en morceaux chevauchants"""

    def __init__(self, chunk_size: int = 100, overlap: int = 20):
        """
        Args:
            chunk_size: Nombre de mots par chunk
            overlap: Nombre de mots de chevauchement entre chunks
        """
        self.chunk_size = chunk_size
        self.overlap = overlap

    def chunk_text(self, text: str, doc_id: str) -> List[Dict]:
        """
        Découpe un texte en chunks avec métadonnées

        Args:
            text: Texte à découper
            doc_id: Identifiant du document source

        Returns:
            Liste de chunks avec leurs métadonnées
        """
        if not text:
            return []

        words = text.split()

        if len(words) <= self.chunk_size:
            # Texte court → un seul chunk
            return [{"id": f"{doc_id}_chunk_0", "text": text, "doc_id": doc_id, "chunk_index": 0}]

        chunks = []
        step = self.chunk_size - self.overlap
        start = 0
        chunk_index = 0

        while start < len(words):
            end = min(start + self.chunk_size, len(words))
            chunk_words = words[start:end]
            chunk_text = " ".join(chunk_words)

            chunks.append({
                "id": f"{doc_id}_chunk_{chunk_index}",
                "text": chunk_text,
                "doc_id": doc_id,
                "chunk_index": chunk_index,
            })

            if end == len(words):
                break

            start += step
            chunk_index += 1

        return chunks


# =============================================================================
# ÉTAPE 3 : VECTORISATION BM25 (meilleur que TF-IDF classique)
# =============================================================================
class BM25Vectorizer:
    """
    Implémentation de l'algorithme Okapi BM25 from scratch.
    BM25 est l'algorithme de référence en recherche d'information.
    Il améliore TF-IDF classique avec deux paramètres clés :
      - k1 : contrôle la saturation de la fréquence des termes
      - b  : contrôle la normalisation par la longueur du document
    """

    def __init__(self, k1: float = 1.5, b: float = 0.75):
        """
        Args:
            k1: Saturation de fréquence (1.2-2.0 recommandé)
            b : Normalisation longueur (0=désactivé, 1=total, 0.75=recommandé)
        """
        self.k1 = k1
        self.b = b
        self.preprocessor = TextPreprocessor()

        # Structures internes
        self.vocabulary: Dict[str, int] = {}       # mot → index
        self.idf: np.ndarray = None                 # vecteur IDF
        self.doc_vectors: np.ndarray = None         # matrice (N_docs × N_vocab)
        self.avg_doc_len: float = 0.0
        self.doc_lengths: List[int] = []
        self.is_fitted = False

    def _build_vocabulary(self, tokenized_docs: List[List[str]]) -> None:
        """Construit le vocabulaire à partir de tous les tokens"""
        vocab_set = set()
        for tokens in tokenized_docs:
            vocab_set.update(tokens)
        self.vocabulary = {word: idx for idx, word in enumerate(sorted(vocab_set))}

    def _compute_idf(self, tokenized_docs: List[List[str]]) -> np.ndarray:
        """
        Calcule l'IDF pour chaque terme du vocabulaire
        Formule BM25 IDF : log((N - df + 0.5) / (df + 0.5) + 1)
        où N = nombre de documents, df = document frequency
        """
        N = len(tokenized_docs)
        vocab_size = len(self.vocabulary)
        df = np.zeros(vocab_size, dtype=np.float32)

        for tokens in tokenized_docs:
            unique_tokens = set(tokens)
            for token in unique_tokens:
                if token in self.vocabulary:
                    df[self.vocabulary[token]] += 1

        # Formule IDF de BM25 (Robertson-Sparck Jones)
        idf = np.log((N - df + 0.5) / (df + 0.5) + 1.0)
        return idf

    def fit(self, tokenized_docs: List[List[str]]) -> "BM25Vectorizer":
        """
        Entraîne le vectoriseur sur un corpus de documents

        Args:
            tokenized_docs: Liste de listes de tokens

        Returns:
            self (pour chaînage)
        """
        if not tokenized_docs:
            return self

        print(f"   [BM25] Entraînement sur {len(tokenized_docs)} documents...")
        t0 = time.time()

        # Construction du vocabulaire
        self._build_vocabulary(tokenized_docs)
        vocab_size = len(self.vocabulary)
        print(f"   [BM25] Vocabulaire : {vocab_size} termes")

        # Longueurs des documents
        self.doc_lengths = [len(doc) for doc in tokenized_docs]
        self.avg_doc_len = np.mean(self.doc_lengths) if self.doc_lengths else 1.0

        # Calcul IDF
        self.idf = self._compute_idf(tokenized_docs)

        # Calcul des vecteurs BM25 pour tous les documents
        N = len(tokenized_docs)
        self.doc_vectors = np.zeros((N, vocab_size), dtype=np.float32)

        for doc_idx, tokens in enumerate(tokenized_docs):
            doc_len = self.doc_lengths[doc_idx]
            tf_counts = Counter(tokens)

            for term, count in tf_counts.items():
                if term not in self.vocabulary:
                    continue
                term_idx = self.vocabulary[term]

                # Formule BM25 TF
                tf = count
                bm25_tf = (tf * (self.k1 + 1)) / (
                    tf + self.k1 * (1 - self.b + self.b * doc_len / self.avg_doc_len)
                )

                self.doc_vectors[doc_idx, term_idx] = bm25_tf * self.idf[term_idx]

        # Normalisation L2 des vecteurs (pour la similarité cosinus)
        norms = np.linalg.norm(self.doc_vectors, axis=1, keepdims=True)
        norms[norms == 0] = 1.0  # Éviter division par zéro
        self.doc_vectors = self.doc_vectors / norms

        self.is_fitted = True
        print(f"   [BM25] Entraînement terminé en {time.time() - t0:.2f}s")
        return self

    def transform_query(self, tokens: List[str]) -> np.ndarray:
        """
        Transforme une requête en vecteur BM25

        Args:
            tokens: Tokens de la requête

        Returns:
            Vecteur numpy normalisé L2
        """
        if not self.is_fitted or not tokens:
            return np.zeros(len(self.vocabulary), dtype=np.float32)

        vocab_size = len(self.vocabulary)
        query_vector = np.zeros(vocab_size, dtype=np.float32)
        tf_counts = Counter(tokens)

        for term, count in tf_counts.items():
            if term in self.vocabulary:
                term_idx = self.vocabulary[term]
                # Pour une requête, on applique seulement IDF (TF=1 par terme unique)
                query_vector[term_idx] = self.idf[term_idx]

        # Normalisation L2
        norm = np.linalg.norm(query_vector)
        if norm > 0:
            query_vector /= norm

        return query_vector


# =============================================================================
# ÉTAPE 4 : SIMILARITÉ COSINUS FROM SCRATCH
# =============================================================================
def cosine_similarity_batch(query_vec: np.ndarray, doc_matrix: np.ndarray) -> np.ndarray:
    """
    Calcule la similarité cosinus entre un vecteur requête et une matrice de documents.
    Optimisé : produit matriciel vectorisé (O(N*D) avec NumPy BLAS).

    Formule : cos(θ) = (q · d) / (||q|| × ||d||)
    (les vecteurs sont déjà normalisés L2 → le dénominateur vaut 1)

    Args:
        query_vec : vecteur requête normalisé (D,)
        doc_matrix: matrice de documents normalisés (N, D)

    Returns:
        scores (N,) — valeurs entre -1 et 1
    """
    # Vecteurs déjà normalisés → similarité = produit scalaire simple
    return doc_matrix @ query_vec


def top_k_indices(scores: np.ndarray, k: int) -> np.ndarray:
    """
    Retourne les indices des k scores les plus élevés.
    Optimisé : np.argpartition est O(N) au lieu de O(N log N) pour un tri complet.

    Args:
        scores: tableau de scores (N,)
        k: nombre de top résultats

    Returns:
        Indices des k meilleurs, triés par score décroissant
    """
    k = min(k, len(scores))
    if k == 0:
        return np.array([], dtype=int)

    # Partition partielle : beaucoup plus rapide qu'un tri complet
    partitioned = np.argpartition(scores, -k)[-k:]

    # Tri des k éléments seulement
    sorted_top_k = partitioned[np.argsort(scores[partitioned])[::-1]]
    return sorted_top_k


# =============================================================================
# ÉTAPE 5 : INDEX VECTORIEL EN MÉMOIRE (avec cache disque)
# =============================================================================
class VectorIndex:
    """Index vectoriel en mémoire avec persistance sur disque"""

    def __init__(self, cache_dir: str = ".rag_cache"):
        self.cache_dir = cache_dir
        os.makedirs(cache_dir, exist_ok=True)

        self.chunks: List[Dict] = []           # textes et métadonnées
        self.vectorizer: Optional[BM25Vectorizer] = None
        self.preprocessor = TextPreprocessor()
        self.chunker = TextChunker(chunk_size=100, overlap=20)
        self._corpus_hash: str = ""

    def _compute_corpus_hash(self, documents: List[Dict]) -> str:
        """Calcule un hash unique du corpus pour invalider le cache"""
        corpus_str = "".join(d.get("entry_id", "") + d.get("title", "") for d in documents)
        return hashlib.md5(corpus_str.encode()).hexdigest()

    def _cache_path(self, corpus_hash: str) -> str:
        return os.path.join(self.cache_dir, f"rag_index_{corpus_hash}.pkl")

    def _save_cache(self, corpus_hash: str) -> None:
        """Sauvegarde l'index sur disque"""
        path = self._cache_path(corpus_hash)
        with open(path, "wb") as f:
            pickle.dump({
                "chunks": self.chunks,
                "vectorizer": self.vectorizer,
                "corpus_hash": corpus_hash,
            }, f, protocol=pickle.HIGHEST_PROTOCOL)
        print(f"   [Cache] Index sauvegardé → {path}")

    def _load_cache(self, corpus_hash: str) -> bool:
        """Charge l'index depuis le disque si disponible"""
        path = self._cache_path(corpus_hash)
        if os.path.exists(path):
            try:
                with open(path, "rb") as f:
                    data = pickle.load(f)
                if data.get("corpus_hash") == corpus_hash:
                    self.chunks = data["chunks"]
                    self.vectorizer = data["vectorizer"]
                    self._corpus_hash = corpus_hash
                    print(f"   [Cache] Index chargé depuis le cache ({len(self.chunks)} chunks)")
                    return True
            except Exception as e:
                print(f"   [Cache] Erreur de lecture cache : {e}")
        return False

    def build(self, documents: List[Dict], force_rebuild: bool = False) -> None:
        """
        Construit l'index vectoriel à partir d'une liste d'articles.

        Args:
            documents: Liste de dicts avec 'title', 'summary', 'entry_id', etc.
            force_rebuild: Forcer la reconstruction même si le cache existe
        """
        print(f"\n[RAG From Scratch] Construction de l'index pour {len(documents)} articles...")
        t0 = time.time()

        corpus_hash = self._compute_corpus_hash(documents)

        # Vérifier le cache
        if not force_rebuild and self._load_cache(corpus_hash):
            return

        # === Chunking ===
        print("   [Chunking] Découpage des textes...")
        self.chunks = []
        for doc in documents:
            text = f"{doc.get('title', '')} {doc.get('summary', '')}"
            doc_id = doc.get("entry_id", doc.get("title", "unknown"))[:50]
            chunks = self.chunker.chunk_text(text, doc_id)
            # Ajouter les métadonnées de l'article à chaque chunk
            for chunk in chunks:
                chunk["title"] = doc.get("title", "")
                chunk["authors"] = doc.get("authors", [])
                chunk["published"] = doc.get("published", "")
                chunk["pdf_url"] = doc.get("pdf_url", "")
            self.chunks.extend(chunks)

        print(f"   [Chunking] {len(self.chunks)} chunks créés")

        # === Tokenisation ===
        print("   [Tokenisation] Prétraitement des chunks...")
        tokenized_chunks = [self.preprocessor.tokenize(c["text"]) for c in self.chunks]

        # === Vectorisation BM25 ===
        self.vectorizer = BM25Vectorizer(k1=1.5, b=0.75)
        self.vectorizer.fit(tokenized_chunks)

        # Sauvegarder dans le cache
        self._corpus_hash = corpus_hash
        self._save_cache(corpus_hash)

        print(f"[RAG From Scratch] Index construit en {time.time() - t0:.2f}s ✅")

    def search(self, query: str, top_k: int = 5) -> List[Dict]:
        """
        Recherche les chunks les plus pertinents pour une requête.

        Args:
            query: Texte de la requête
            top_k: Nombre de résultats à retourner

        Returns:
            Liste des chunks les plus pertinents avec leurs scores
        """
        if not self.chunks or self.vectorizer is None:
            return []

        # Tokeniser la requête
        query_tokens = self.preprocessor.tokenize(query)
        if not query_tokens:
            return []

        # Vectoriser la requête
        query_vec = self.vectorizer.transform_query(query_tokens)

        # Calculer la similarité cosinus avec tous les chunks
        scores = cosine_similarity_batch(query_vec, self.vectorizer.doc_vectors)

        # Top-K optimisé
        top_indices = top_k_indices(scores, top_k)

        # Assembler les résultats
        results = []
        for idx in top_indices:
            score = float(scores[idx])
            if score > 0.0:  # Filtrer les résultats non pertinents
                result = self.chunks[idx].copy()
                result["similarity_score"] = round(score, 4)
                results.append(result)

        return results


# =============================================================================
# ÉTAPE 6 : MOTEUR RAG COMPLET
# =============================================================================
class CustomRAG:
    """
    Moteur RAG HYBRIDE From Scratch.

    Pipeline de récupération :
      1. Query expansion (synonymes/reformulations, via LLM ou lexique local).
      2. Récupération LEXICALE  : BM25 (from scratch) sur les chunks de la recherche.
      3. Récupération DENSE     : embeddings sentence-transformers + base vectorielle
         PERSISTANTE (from scratch) qui accumule la connaissance entre les recherches.
      4. Fusion RECIPROCAL RANK FUSION (RRF) des deux classements.
      5. Reranking par cross-encoder sur les meilleurs candidats.

    Chunking SÉMANTIQUE (par phrases) et indexation optionnelle du TEXTE INTÉGRAL
    des PDF. Tout dégrade proprement vers BM25 seul si les modèles sont absents.
    """

    def __init__(self, cache_dir: str = ".rag_cache", kb_dir: str = ".kb_store", llm=None):
        self.cache_dir = cache_dir
        self.llm = llm                       # pour la query expansion (optionnel)
        self.preprocessor = TextPreprocessor()
        self.chunker = SemanticChunker(max_chars=600, overlap_sentences=1)

        # Dense + persistance + reranking (chargés paresseusement, dégradation gracieuse)
        self.embedder = DenseEmbedder.get() if USE_DENSE else None
        self.reranker = CrossEncoderReranker.get() if USE_RERANK else None
        self.kb = get_vector_store(kb_dir) if USE_DENSE else None   # singleton partagé

        # État de la recherche courante (BM25 = lexical, par recherche)
        self._chunks: List[Dict] = []
        self._bm25: Optional[BM25Vectorizer] = None
        self._is_ready = False

    # ------------------------------------------------------------------ indexation
    def index_articles(self, articles: List[Dict], force_rebuild: bool = False) -> None:
        """Indexe les articles : chunking sémantique -> BM25 (lexical) + dense (KB)."""
        t0 = time.time()
        print(f"\n[RAG Hybride] Indexation de {len(articles)} articles "
              f"(dense={'on' if (self.embedder and self.embedder.is_available) else 'off'}, "
              f"fulltext={'on' if USE_FULLTEXT else 'off'})...")

        # 1) (option) texte intégral des PDF, en parallèle
        fulltexts = self._maybe_fetch_fulltexts(articles) if USE_FULLTEXT else {}

        # 2) chunking sémantique
        self._chunks = []
        for doc in articles:
            doc_id = (doc.get("entry_id") or doc.get("title", "unknown"))[:60]
            text = f"{doc.get('title','')}. {doc.get('summary','')}"
            ft = fulltexts.get(doc_id, "")
            if ft:
                text += "\n" + ft
            for ch in self.chunker.chunk_text(text, doc_id):
                ch.update({
                    "title": doc.get("title", ""),
                    "authors": doc.get("authors", []),
                    "published": doc.get("published", ""),
                    "pdf_url": doc.get("pdf_url", ""),
                })
                self._chunks.append(ch)

        if not self._chunks:
            self._is_ready = False
            return
        print(f"   [RAG Hybride] {len(self._chunks)} chunks sémantiques.")

        # 3) BM25 (lexical) sur les chunks de cette recherche
        tokenized = [self.preprocessor.tokenize(c["text"]) for c in self._chunks]
        self._bm25 = BM25Vectorizer(k1=1.5, b=0.75).fit(tokenized)

        # 4) Dense : embeddings + ajout à la base vectorielle persistante (dédup)
        if self.embedder and self.embedder.is_available and self.kb is not None:
            vecs = self.embedder.encode([c["text"] for c in self._chunks])
            if vecs is not None:
                added = self.kb.add(self._chunks, vecs)
                print(f"   [RAG Hybride] {added} nouveaux chunks dans la KB persistante "
                      f"(total {self.kb.stats()['chunks']}, ANN={self.kb.stats()['ann']}).")

        self._is_ready = True
        print(f"[RAG Hybride] Index prêt en {time.time()-t0:.2f}s ✅")

    def _maybe_fetch_fulltexts(self, articles: List[Dict]) -> Dict[str, str]:
        """Télécharge/extrait le texte intégral des PDF en parallèle (best-effort)."""
        from concurrent.futures import ThreadPoolExecutor, as_completed
        out: Dict[str, str] = {}
        jobs = {}
        with ThreadPoolExecutor(max_workers=4) as ex:
            for doc in articles:
                doc_id = (doc.get("entry_id") or doc.get("title", "unknown"))[:60]
                if doc.get("pdf_url"):
                    jobs[ex.submit(fetch_fulltext, doc["pdf_url"], doc_id)] = doc_id
            for fut in as_completed(jobs):
                try:
                    out[jobs[fut]] = fut.result() or ""
                except Exception:
                    out[jobs[fut]] = ""
        return out

    # ------------------------------------------------------------------ récupération
    def _bm25_search(self, query: str, top_k: int) -> List[Dict]:
        """Recherche lexicale BM25 sur les chunks de la recherche courante."""
        if not self._chunks or self._bm25 is None:
            return []
        toks = self.preprocessor.tokenize(query)
        if not toks:
            return []
        qv = self._bm25.transform_query(toks)
        scores = cosine_similarity_batch(qv, self._bm25.doc_vectors)
        idx = top_k_indices(scores, top_k)
        res = []
        for i in idx:
            if scores[i] > 0:
                c = dict(self._chunks[int(i)])
                c["lexical_score"] = round(float(scores[i]), 4)
                res.append(c)
        return res

    def _dense_search(self, query: str, top_k: int) -> List[Dict]:
        """Recherche dense (sémantique) sur la base vectorielle persistante."""
        if not (self.embedder and self.embedder.is_available and self.kb is not None):
            return []
        qv = self.embedder.encode_one(query)
        if qv is None:
            return []
        return self.kb.search(qv, top_k=top_k)

    @staticmethod
    def _rrf_fuse(rankings: List[List[Dict]], k: int = RRF_K) -> Dict[str, float]:
        """
        Reciprocal Rank Fusion : score(d) = Σ 1/(k + rang_d) sur chaque classement.
        Combine des listes ordonnées sans avoir besoin de scores comparables.
        """
        fused: Dict[str, float] = {}
        for ranking in rankings:
            for rank, item in enumerate(ranking):
                cid = item.get("id")
                if cid is None:
                    continue
                fused[cid] = fused.get(cid, 0.0) + 1.0 / (k + rank + 1)
        return fused

    def search(self, query: str, top_k: int = 5, pool: int = 20) -> List[Dict]:
        """
        Récupération hybride complète : (expansion) -> BM25 + dense -> RRF -> rerank.
        Renvoie une liste de chunks (avec 'fused_score' et éventuellement 'rerank_score').
        """
        if not self._is_ready:
            return []

        # 1) Query expansion
        queries = expand_query(query, llm=self.llm) if USE_EXPANSION else [query]

        # 2+3) Récupération lexicale + dense sur chaque variante
        by_id: Dict[str, Dict] = {}
        lex_rankings, dense_rankings = [], []
        for q in queries:
            lex = self._bm25_search(q, pool)
            den = self._dense_search(q, pool)
            for c in lex + den:
                by_id.setdefault(c["id"], c).update(
                    {kk: vv for kk, vv in c.items() if kk in ("lexical_score", "dense_score")}
                )
            if lex:
                lex_rankings.append(lex)
            if den:
                dense_rankings.append(den)

        if not by_id:
            return []

        # 4) Fusion RRF des classements lexicaux et denses
        fused_scores = self._rrf_fuse(lex_rankings + dense_rankings, k=RRF_K)
        candidates = []
        for cid, score in sorted(fused_scores.items(), key=lambda x: x[1], reverse=True):
            c = dict(by_id[cid])
            c["fused_score"] = round(score, 5)
            candidates.append(c)
        candidates = candidates[:pool]

        # 5) Reranking cross-encoder sur le pool fusionné
        if self.reranker and self.reranker.is_available and len(candidates) > 1:
            candidates = self.reranker.rerank(query, candidates, top_k=top_k)
        else:
            candidates = candidates[:top_k]

        return candidates

    # ------------------------------------------------------------------ contextes agents
    def get_context_for_summarizer(self, article_title: str, article_summary: str, top_k: int = 3) -> str:
        """Contexte pour le SUMMARIZER : passages proches de l'article (hors lui-même)."""
        if not self._is_ready:
            return ""
        query = f"{article_title} {article_summary[:300]}"
        results = self.search(query, top_k=top_k + 3, pool=25)

        filtered = [
            r for r in results
            if article_title[:40].lower() not in (r.get("text", "").lower()[:120])
        ][:top_k]
        if not filtered:
            return ""

        parts = []
        for i, r in enumerate(filtered, 1):
            score = r.get("rerank_score", r.get("fused_score", 0.0))
            parts.append(
                f"[Source {i} — Score: {score:.3f}]\n"
                f"Titre: {r.get('title', 'N/A')}\n"
                f"Passage: {r.get('text', '')[:400]}"
            )
        return "\n\n---\n\n".join(parts)

    def get_context_for_synthesizer(self, theme_query: str, top_k: int = 5) -> str:
        """Contexte pour le SYNTHESIZER : passages clés, dédoublonnés par article."""
        if not self._is_ready:
            return ""
        results = self.search(theme_query, top_k=top_k + 5, pool=30)

        seen, unique = set(), []
        for r in results:
            base_doc = (r.get("doc_id", "")).split("_chunk_")[0]
            if base_doc not in seen:
                seen.add(base_doc)
                unique.append(r)
            if len(unique) >= top_k:
                break

        if not unique:
            return ""
        parts = []
        for i, r in enumerate(unique, 1):
            authors = r.get("authors", []) or []
            authors_str = ", ".join(authors[:2]) + (" et al." if len(authors) > 2 else "")
            score = r.get("rerank_score", r.get("fused_score", 0.0))
            parts.append(
                f"[Article {i} — Pertinence: {score:.3f}]\n"
                f"Titre: {r.get('title', 'N/A')}\n"
                f"Auteurs: {authors_str}\n"
                f"Extrait: {r.get('text', '')[:500]}"
            )
        return "\n\n---\n\n".join(parts)

    def get_statistics(self) -> Dict:
        """Statistiques de l'index hybride."""
        if not self._is_ready:
            return {"status": "non initialisé"}
        stats = {
            "status": "prêt",
            "nombre_chunks": len(self._chunks),
            "taille_vocabulaire": len(self._bm25.vocabulary) if self._bm25 else 0,
            "dense": bool(self.embedder and self.embedder.is_available),
            "rerank": bool(self.reranker and self.reranker.is_available),
            "query_expansion": USE_EXPANSION,
            "fulltext": USE_FULLTEXT,
        }
        if self.kb is not None:
            stats["kb"] = self.kb.stats()
        return stats

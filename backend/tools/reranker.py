"""
Reranking par cross-encoder (sentence-transformers, modèle LOCAL gratuit).

Différence avec le bi-encoder (embeddings) :
  - bi-encoder  : encode requête et document séparément -> rapide, pour le 1er tri.
  - cross-encoder : lit (requête, document) ENSEMBLE -> bien plus précis, mais lent.
On l'utilise donc seulement sur les quelques meilleurs candidats (re-classement fin).

La logique de reranking est codée à la main ; seul le modèle vient de la lib.
Dégradation gracieuse : si indisponible, on renvoie les candidats inchangés.
"""
import os
import threading
from typing import List, Dict, Optional

_DEFAULT_MODEL = os.getenv("RAG_RERANK_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")


class CrossEncoderReranker:
    _instance: Optional["CrossEncoderReranker"] = None
    _lock = threading.Lock()

    def __init__(self, model_name: str = _DEFAULT_MODEL):
        self.model_name = model_name
        self._model = None
        self._failed = False

    @classmethod
    def get(cls) -> "CrossEncoderReranker":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = CrossEncoderReranker()
        return cls._instance

    def _load(self):
        if self._model is not None or self._failed:
            return
        with self._lock:
            if self._model is not None or self._failed:
                return
            try:
                from sentence_transformers import CrossEncoder
                print(f"🎯 [Reranker] Chargement du cross-encoder '{self.model_name}'...")
                self._model = CrossEncoder(self.model_name)
                print("🎯 [Reranker] Prêt.")
            except Exception as e:
                self._failed = True
                print(f"⚠️ [Reranker] Indisponible (pas de reranking) : {e}")

    @property
    def is_available(self) -> bool:
        self._load()
        return self._model is not None

    def rerank(self, query: str, candidates: List[Dict], top_k: int,
               text_key: str = "text") -> List[Dict]:
        """
        Re-classe `candidates` par pertinence vis-à-vis de `query` et renvoie le top_k.
        Ajoute un champ 'rerank_score' à chaque candidat conservé.
        Si le modèle est indisponible -> renvoie simplement candidates[:top_k].
        """
        if not candidates:
            return []
        self._load()
        if self._model is None:
            return candidates[:top_k]

        pairs = [(query, c.get(text_key, "")) for c in candidates]
        try:
            scores = self._model.predict(pairs)
        except Exception as e:
            print(f"⚠️ [Reranker] Échec predict, ordre conservé : {e}")
            return candidates[:top_k]

        ranked = sorted(
            zip(candidates, scores),
            key=lambda cs: float(cs[1]),
            reverse=True,
        )
        out = []
        for cand, score in ranked[:top_k]:
            c = dict(cand)
            c["rerank_score"] = round(float(score), 4)
            out.append(c)
        return out

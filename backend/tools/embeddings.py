"""
Embeddings denses via sentence-transformers (modèle LOCAL, gratuit, hors-ligne
après le 1er téléchargement). Aucune API payante (pas d'OpenAI/Bedrock).

⚠️ Le RAG reste "from scratch" : seul le MODÈLE d'embeddings vient d'une lib.
   Toute la logique (index, fusion, ANN, rerank) est codée à la main ailleurs.

Dégradation gracieuse : si sentence-transformers/torch ne sont pas installés ou
si le modèle ne charge pas, l'embedder devient indisponible (is_available=False)
et le RAG retombe automatiquement sur le BM25 seul.
"""
import os
import threading
from typing import List, Optional
import numpy as np

# Modèle léger (384 dim, ~80 Mo) : bon compromis vitesse/qualité, multilingue OK.
_DEFAULT_MODEL = os.getenv("RAG_EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2")


class DenseEmbedder:
    """
    Encodeur de phrases (bi-encoder). Singleton paresseux : le modèle n'est
    chargé qu'au premier appel, puis réutilisé pour tout le process.
    """

    _instance: Optional["DenseEmbedder"] = None
    _lock = threading.Lock()

    def __init__(self, model_name: str = _DEFAULT_MODEL):
        self.model_name = model_name
        self._model = None
        self._dim: Optional[int] = None
        self._failed = False

    @classmethod
    def get(cls) -> "DenseEmbedder":
        """Retourne l'instance partagée (thread-safe)."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = DenseEmbedder()
        return cls._instance

    def _load(self):
        if self._model is not None or self._failed:
            return
        with self._lock:
            if self._model is not None or self._failed:
                return
            try:
                from sentence_transformers import SentenceTransformer
                print(f"🧬 [Embeddings] Chargement du modèle '{self.model_name}'...")
                self._model = SentenceTransformer(self.model_name)
                self._dim = self._model.get_sentence_embedding_dimension()
                print(f"🧬 [Embeddings] Modèle prêt ({self._dim} dimensions).")
            except Exception as e:
                self._failed = True
                print(f"⚠️ [Embeddings] Indisponible (fallback BM25 seul) : {e}")

    @property
    def is_available(self) -> bool:
        self._load()
        return self._model is not None

    @property
    def dim(self) -> Optional[int]:
        self._load()
        return self._dim

    def encode(self, texts: List[str], batch_size: int = 32) -> Optional[np.ndarray]:
        """
        Encode une liste de textes en vecteurs L2-normalisés (N x D, float32).
        Retourne None si le modèle est indisponible.
        """
        self._load()
        if self._model is None or not texts:
            return None
        vecs = self._model.encode(
            texts,
            batch_size=batch_size,
            convert_to_numpy=True,
            normalize_embeddings=True,   # normalisation L2 -> cosinus = produit scalaire
            show_progress_bar=False,
        )
        return vecs.astype(np.float32)

    def encode_one(self, text: str) -> Optional[np.ndarray]:
        """Encode un seul texte -> vecteur (D,) ou None."""
        out = self.encode([text])
        return out[0] if out is not None else None

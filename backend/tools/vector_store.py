"""
Base vectorielle PERSISTANTE — FROM SCRATCH (NumPy uniquement).

Aucune lib de vector DB (pas de FAISS / Qdrant / pgvector / hnswlib). Tout est
écrit à la main :
  - stockage des vecteurs (N x D) + métadonnées, persistés sur disque ;
  - déduplication par identifiant de chunk / d'article ;
  - recherche EXACTE par similarité cosinus (vecteurs normalisés -> produit scalaire) ;
  - recherche APPROCHÉE (ANN) via un index IVF (Inverted File) construit avec un
    k-means maison : on cluster les vecteurs, et à la requête on ne fouille que les
    `nprobe` clusters les plus proches -> sous-linéaire quand la base grossit.

C'est ce qui rend le RAG :
  - persistant (la connaissance s'accumule entre les recherches) ;
  - scalable (ANN au lieu d'un balayage complet quand N devient grand).
"""
import os
import pickle
import threading
from pathlib import Path
from typing import List, Dict, Optional, Tuple
import numpy as np

# Au-delà de ce nombre de vecteurs, on bascule sur l'ANN (IVF) au lieu de l'exact.
ANN_THRESHOLD = int(os.getenv("RAG_ANN_THRESHOLD", "4000"))


# =============================================================================
# k-means FROM SCRATCH (Lloyd) pour l'index IVF
# =============================================================================
class KMeansIVF:
    """Index IVF : clusters k-means + listes inversées (cluster -> indices)."""

    def __init__(self, n_clusters: int, n_iter: int = 12, seed: int = 42):
        self.n_clusters = n_clusters
        self.n_iter = n_iter
        self.seed = seed
        self.centroids: Optional[np.ndarray] = None      # (k, D), normalisés
        self.assignments: Optional[np.ndarray] = None     # (N,) cluster de chaque vecteur

    def fit(self, X: np.ndarray) -> "KMeansIVF":
        """Entraîne le k-means sur X (déjà L2-normalisé)."""
        n = X.shape[0]
        k = min(self.n_clusters, n)
        rng = np.random.default_rng(self.seed)

        # Init : k centres choisis aléatoirement parmi les points
        idx = rng.choice(n, size=k, replace=False)
        centroids = X[idx].copy()

        assignments = np.zeros(n, dtype=np.int32)
        for _ in range(self.n_iter):
            # Affectation : cosinus = produit scalaire (vecteurs normalisés)
            sims = X @ centroids.T                      # (N, k)
            new_assign = np.argmax(sims, axis=1).astype(np.int32)
            if np.array_equal(new_assign, assignments):
                assignments = new_assign
                break
            assignments = new_assign
            # Mise à jour des centres = moyenne (re-normalisée) des points du cluster
            for c in range(k):
                members = X[assignments == c]
                if len(members):
                    v = members.mean(axis=0)
                    norm = np.linalg.norm(v)
                    centroids[c] = v / norm if norm > 0 else v

        self.centroids = centroids
        self.assignments = assignments
        return self

    def search(self, query: np.ndarray, X: np.ndarray, top_k: int,
               nprobe: int = 8) -> Tuple[np.ndarray, np.ndarray]:
        """
        Cherche les top_k voisins de `query` en ne fouillant que les `nprobe`
        clusters les plus proches. Renvoie (indices, scores).
        """
        if self.centroids is None:
            # Pas d'index -> exact
            sims = X @ query
            order = np.argsort(sims)[::-1][:top_k]
            return order, sims[order]

        # 1) clusters les plus proches de la requête
        cent_sims = self.centroids @ query              # (k,)
        probe = np.argsort(cent_sims)[::-1][:max(1, nprobe)]

        # 2) candidats = points de ces clusters
        mask = np.isin(self.assignments, probe)
        cand_idx = np.nonzero(mask)[0]
        if len(cand_idx) == 0:
            sims = X @ query
            order = np.argsort(sims)[::-1][:top_k]
            return order, sims[order]

        # 3) exact parmi les candidats
        cand_sims = X[cand_idx] @ query
        local = np.argsort(cand_sims)[::-1][:top_k]
        return cand_idx[local], cand_sims[local]


# =============================================================================
# Store persistant
# =============================================================================
class PersistentVectorStore:
    """Vecteurs + métadonnées persistés sur disque, avec recherche exacte / IVF."""

    def __init__(self, store_dir: str = ".kb_store", dim: Optional[int] = None):
        self.dir = Path(store_dir)
        self.dir.mkdir(exist_ok=True)
        self.dim = dim
        self.vectors: Optional[np.ndarray] = None      # (N, D) normalisés
        self.metas: List[Dict] = []
        self._ids: set = set()                          # ids de chunks (dédup)
        self._ivf: Optional[KMeansIVF] = None
        self._ivf_size: int = 0                         # N au dernier build IVF
        self._lock = threading.Lock()
        self._load()

    # ---- persistance ----
    @property
    def _vec_path(self) -> Path:  return self.dir / "vectors.npy"
    @property
    def _meta_path(self) -> Path: return self.dir / "metas.pkl"

    def _load(self):
        try:
            if self._vec_path.exists() and self._meta_path.exists():
                self.vectors = np.load(self._vec_path)
                with open(self._meta_path, "rb") as f:
                    self.metas = pickle.load(f)
                self._ids = {m.get("id") for m in self.metas}
                if self.vectors is not None and self.vectors.size:
                    self.dim = self.vectors.shape[1]
                print(f"📚 [KB] Base vectorielle chargée : {len(self.metas)} chunks.")
        except Exception as e:
            print(f"⚠️ [KB] Échec chargement, base repartie de zéro : {e}")
            self.vectors, self.metas, self._ids = None, [], set()

    def _save(self):
        try:
            if self.vectors is not None:
                np.save(self._vec_path, self.vectors)
            with open(self._meta_path, "wb") as f:
                pickle.dump(self.metas, f, protocol=pickle.HIGHEST_PROTOCOL)
        except Exception as e:
            print(f"⚠️ [KB] Échec sauvegarde : {e}")

    # ---- écriture ----
    def add(self, metas: List[Dict], vectors: np.ndarray) -> int:
        """
        Ajoute des chunks (dédupliqués par 'id'). `vectors` doit être (M, D)
        L2-normalisé et aligné avec `metas`. Retourne le nombre réellement ajouté.
        """
        if vectors is None or not len(metas):
            return 0
        with self._lock:
            keep_v, keep_m = [], []
            for m, v in zip(metas, vectors):
                cid = m.get("id")
                if cid in self._ids:
                    continue
                self._ids.add(cid)
                keep_m.append(m)
                keep_v.append(v)
            if not keep_m:
                return 0
            new = np.asarray(keep_v, dtype=np.float32)
            self.vectors = new if self.vectors is None else np.vstack([self.vectors, new])
            self.metas.extend(keep_m)
            self.dim = self.vectors.shape[1]
            self._save()
            self._maybe_build_ivf()
            return len(keep_m)

    def _maybe_build_ivf(self):
        """(Re)construit l'index IVF si la base est grande et a bien grossi."""
        n = 0 if self.vectors is None else self.vectors.shape[0]
        if n < ANN_THRESHOLD:
            self._ivf = None
            return
        # reconstruit si pas d'index ou si +30% de vecteurs depuis le dernier build
        if self._ivf is None or n > self._ivf_size * 1.3:
            k = max(8, int(np.sqrt(n)))          # règle classique : k ≈ sqrt(N)
            print(f"📚 [KB] (Re)construction de l'index IVF : N={n}, k={k}...")
            self._ivf = KMeansIVF(n_clusters=k).fit(self.vectors)
            self._ivf_size = n

    # ---- lecture ----
    def search(self, query_vec: np.ndarray, top_k: int = 5, nprobe: int = 8) -> List[Dict]:
        """Top-k chunks les plus proches de query_vec (exact si petit, IVF sinon)."""
        with self._lock:
            vecs = self.vectors
            metas = self.metas
            ivf = self._ivf
        if vecs is None or not len(metas):
            return []

        q = np.asarray(query_vec, dtype=np.float32)
        n = vecs.shape[0]

        if ivf is not None and n >= ANN_THRESHOLD:
            idx, scores = ivf.search(q, vecs, top_k, nprobe=nprobe)
        else:
            sims = vecs @ q                      # exact (vectorisé)
            idx = np.argsort(sims)[::-1][:top_k]
            scores = sims[idx]

        out = []
        for i, s in zip(idx, scores):
            m = dict(metas[int(i)])
            m["dense_score"] = round(float(s), 4)
            out.append(m)
        return out

    def stats(self) -> Dict:
        n = 0 if self.vectors is None else self.vectors.shape[0]
        return {
            "chunks": n,
            "dim": self.dim,
            "ann": "IVF" if (self._ivf is not None and n >= ANN_THRESHOLD) else "exact",
            "clusters": (self._ivf.n_clusters if self._ivf else 0),
        }


# Instances partagées par répertoire (1 seul store par process -> verrou commun,
# évite la corruption de fichiers lors de recherches concurrentes).
_INSTANCES: Dict[str, "PersistentVectorStore"] = {}
_INSTANCES_LOCK = threading.Lock()


def get_store(store_dir: str = ".kb_store", dim: Optional[int] = None) -> "PersistentVectorStore":
    """Retourne l'instance partagée du store pour ce répertoire (thread-safe)."""
    with _INSTANCES_LOCK:
        store = _INSTANCES.get(store_dir)
        if store is None:
            store = PersistentVectorStore(store_dir=store_dir, dim=dim)
            _INSTANCES[store_dir] = store
        return store

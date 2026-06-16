"""
Query expansion FROM SCRATCH.

But : enrichir la requête avec des synonymes / reformulations pour retrouver des
passages qui n'emploient pas exactement les mêmes mots.

- Si un LLM est fourni (le LLM CrewAI/Bedrock déjà configuré), on lui demande
  quelques variantes. Activable/désactivable via RAG_QUERY_EXPANSION.
- Fallback 100% local (aucun coût) : un petit lexique de synonymes du domaine,
  utilisé si le LLM est absent/désactivé/en échec.
La logique reste maison ; le LLM n'est qu'une source de variantes optionnelle.
"""
import os
import re
from typing import List, Optional

ENABLED = os.getenv("RAG_QUERY_EXPANSION", "true").lower() == "true"
MAX_VARIANTS = int(os.getenv("RAG_QUERY_EXPANSION_MAX", "4"))

# Lexique local minimal (sans coût) — sigles/synonymes fréquents en CS/IA.
_LOCAL_SYNONYMS = {
    "llm": ["large language model", "language model"],
    "rag": ["retrieval augmented generation", "retrieval-augmented generation"],
    "rl": ["reinforcement learning"],
    "cnn": ["convolutional neural network"],
    "gnn": ["graph neural network"],
    "nlp": ["natural language processing"],
    "vit": ["vision transformer"],
    "moe": ["mixture of experts"],
    "diffusion": ["diffusion models", "score-based generative"],
    "transformer": ["attention", "self-attention"],
}


def _local_expand(query: str) -> List[str]:
    q = query.strip().lower()
    variants = []
    for term, syns in _LOCAL_SYNONYMS.items():
        if re.search(rf"\b{re.escape(term)}\b", q):
            variants.extend(syns)
    return variants


def _parse_llm_output(text: str) -> List[str]:
    """Extrait des variantes d'une sortie LLM (lignes / puces / séparateurs)."""
    if not text:
        return []
    raw = re.split(r"[\n;]+", str(text))
    out = []
    for line in raw:
        line = re.sub(r"^\s*[-*\d.)]+\s*", "", line).strip().strip('"').strip()
        if 2 < len(line) < 120:
            out.append(line)
    return out


def expand_query(query: str, llm=None) -> List[str]:
    """
    Retourne une liste [requête_originale, variantes...] dédupliquée.
    `llm` : objet LLM CrewAI optionnel (doit exposer .call(messages) ou .call(str)).
    """
    query = (query or "").strip()
    if not query:
        return []
    variants: List[str] = [query]

    if ENABLED and llm is not None:
        try:
            prompt = (
                "Génère uniquement une liste de "
                f"{MAX_VARIANTS} reformulations / synonymes de cette requête de "
                "recherche scientifique, une par ligne, sans numérotation ni texte "
                f'en plus.\nRequête : "{query}"'
            )
            # CrewAI LLM.call accepte une chaîne ou une liste de messages
            try:
                out = llm.call(prompt)
            except Exception:
                out = llm.call([{"role": "user", "content": prompt}])
            variants.extend(_parse_llm_output(out))
        except Exception as e:
            print(f"⚠️ [QueryExpansion] LLM indisponible, fallback local : {e}")

    # Fallback / complément local
    variants.extend(_local_expand(query))

    # Déduplication insensible à la casse, en gardant l'ordre
    seen, dedup = set(), []
    for v in variants:
        key = v.lower().strip()
        if key and key not in seen:
            seen.add(key)
            dedup.append(v.strip())
    return dedup[: MAX_VARIANTS + 1]

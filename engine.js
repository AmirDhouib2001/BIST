// Search + RAG engine — désormais branché sur le backend Python (FastAPI).
// Toute la logique réelle (arXiv, scoring, RAG from scratch, résumés LLM Bedrock,
// synthèse) vit côté backend. Ici on ne fait que des appels API + fallback local.
(function () {
  const API = () => (window.API_BASE || "");

  async function api(path, opts = {}) {
    const res = await fetch(API() + path, {
      headers: { "Content-Type": "application/json" },
      ...opts,
    });
    if (!res.ok) {
      let detail = "HTTP " + res.status;
      try { detail = (await res.json()).detail || detail; } catch (e) {}
      throw new Error(detail);
    }
    return res.json();
  }

  // ---- Recherche : pipeline complet côté backend ----
  // Retourne une liste de papers { arxivId, title, authors[], date, category,
  // abstract, tldr, keywords[], relevance, pdf_url }.
  async function search(query, count) {
    const data = await api("/api/search", {
      method: "POST",
      body: JSON.stringify({ keyword: query, count }),
    });
    return data.papers || [];
  }

  // ---- Aperçu rapide (arXiv seul, sans LLM) : modale "Trending now" ----
  async function preview(query, n) {
    const data = await api(`/api/papers/preview?q=${encodeURIComponent(query)}&n=${n || 3}`);
    return data.papers || [];
  }

  // ---- Un article de remplacement (bouton 👎 sur une carte) ----
  async function nextReplacement(query, count, excludeIds) {
    const data = await api("/api/replace-article", {
      method: "POST",
      body: JSON.stringify({ keyword: query, count, excluded: excludeIds || [] }),
    });
    return data.paper || null;
  }

  // Nettoie un éventuel markdown renvoyé par le modèle.
  function cleanText(raw) {
    let s = (raw || "").trim();
    s = s.replace(/^#{1,6}\s+.*$/gim, "");
    s = s.replace(/\*\*(.*?)\*\*/g, "$1");
    s = s.replace(/^\s*[-*•]\s+/gim, "");
    s = s.replace(/^>\s?/gim, "");
    s = s.replace(/\n{2,}/g, " ").replace(/\n/g, " ");
    s = s.replace(/\s{2,}/g, " ").trim();
    return s;
  }

  // ---- Synthèse globale (agent Synthétiseur). angle => régénération sous 👎 ----
  async function liveSynthesis(query, papers, angle) {
    try {
      const data = await api("/api/synthesize", {
        method: "POST",
        body: JSON.stringify({ keyword: query, papers, angle: angle || null }),
      });
      const text = cleanText(data.text || "");
      if (text.length < 20) return { text: localSynthesis(query, papers), live: false };
      return { text, live: !!data.live };
    } catch (e) {
      return { text: localSynthesis(query, papers), live: false };
    }
  }

  // Fallback déterministe si le backend est injoignable.
  function localSynthesis(query, papers) {
    if (!papers.length) return "No papers matched this query.";
    const years = papers.map((p) => parseInt((p.date || "").slice(0, 4), 10)).filter(Boolean);
    const span = years.length ? `${Math.min(...years)}–${Math.max(...years)}` : "recent years";
    const lead = papers.slice(0, 3).map((p) => (p.title || "").split(":")[0]).join(", ");
    return (
      `Across ${papers.length} retrieved papers on “${query}” (spanning ${span}), ` +
      `the literature converges on shared threads. Recent work — including ${lead} — ` +
      `illustrates the field's current trajectory toward efficiency, alignment, and reliable evaluation. ` +
      `Backend offline: showing a local summary.`
    );
  }

  window.Engine = { search, preview, nextReplacement, liveSynthesis, localSynthesis, cleanText };
})();

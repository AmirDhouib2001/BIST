// Semantic Scholar trends layer.
// Tries the live Graph API; falls back to deterministic, realistic synthetic data
// so the dashboard always renders. Everything here is plain JS (no React).
(function () {
  const THIS_YEAR = new Date().getFullYear();
  const SPAN = 12; // years of history to chart
  const MIN_YEAR = THIS_YEAR - SPAN + 1;

  // Canonical list of scientific domains the dashboard lets you pick from.
  const SCI_DOMAINS = [
    "Computer Science", "Mathematics", "Statistics", "Physics", "Astronomy",
    "Chemistry", "Materials Science", "Engineering", "Biology", "Neuroscience",
    "Medicine", "Environmental Science", "Geology", "Psychology", "Economics",
    "Agricultural and Food Sciences",
  ];
  // Adjacent disciplines, so a picked domain produces a coherent breakdown.
  const DOMAIN_NEIGHBORS = {
    "Computer Science": ["Mathematics", "Engineering", "Statistics"],
    "Mathematics": ["Computer Science", "Physics", "Statistics"],
    "Statistics": ["Mathematics", "Computer Science", "Economics"],
    "Physics": ["Mathematics", "Materials Science", "Astronomy"],
    "Astronomy": ["Physics", "Mathematics", "Materials Science"],
    "Chemistry": ["Materials Science", "Biology", "Physics"],
    "Materials Science": ["Chemistry", "Physics", "Engineering"],
    "Engineering": ["Materials Science", "Computer Science", "Physics"],
    "Biology": ["Medicine", "Chemistry", "Neuroscience"],
    "Neuroscience": ["Biology", "Medicine", "Psychology"],
    "Medicine": ["Biology", "Neuroscience", "Chemistry"],
    "Environmental Science": ["Biology", "Geology", "Chemistry"],
    "Geology": ["Environmental Science", "Physics", "Chemistry"],
    "Psychology": ["Neuroscience", "Medicine", "Biology"],
    "Economics": ["Mathematics", "Statistics", "Computer Science"],
    "Agricultural and Food Sciences": ["Biology", "Chemistry", "Environmental Science"],
  };

  // ---- deterministic pseudo-random (stable per topic) ----
  function hash(str) {
    let h = 2166136261;
    for (let i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = Math.imul(h, 16777619); }
    return h >>> 0;
  }
  function rng(seed) {
    let s = seed >>> 0;
    return () => { s = (Math.imul(s, 1664525) + 1013904223) >>> 0; return s / 4294967296; };
  }

  // ---- live fetch (via le backend Python : Semantic Scholar + agrégation + archivage) ----
  async function fetchBackendTrends(query) {
    const base = window.API_BASE || "";
    const url = `${base}/api/dashboard/trends?topic=${encodeURIComponent(query)}`;
    const ctrl = new AbortController();
    const to = setTimeout(() => ctrl.abort(), 12000);
    try {
      const res = await fetch(url, { signal: ctrl.signal, headers: { Accept: "application/json" } });
      clearTimeout(to);
      if (!res.ok) throw new Error("HTTP " + res.status);
      return await res.json();
    } finally {
      clearTimeout(to);
    }
  }

  // ---- aggregate raw Semantic Scholar papers into dashboard shape ----
  function aggregate(papers) {
    const valid = papers.filter((p) => p.year && p.year >= 1990 && p.title);
    const byYear = {};
    for (let y = MIN_YEAR; y <= THIS_YEAR; y++) byYear[y] = 0;
    valid.forEach((p) => { if (p.year >= MIN_YEAR) byYear[p.year] = (byYear[p.year] || 0) + 1; });
    const yearly = Object.entries(byYear).map(([y, c]) => ({ year: +y, count: c }));

    const fieldCounts = {};
    valid.forEach((p) => (p.fieldsOfStudy || []).forEach((f) => { if (f) fieldCounts[f] = (fieldCounts[f] || 0) + 1; }));
    const fields = Object.entries(fieldCounts)
      .map(([name, count]) => ({ name, count }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 6);

    const top = [...valid]
      .sort((a, b) => (b.citationCount || 0) - (a.citationCount || 0))
      .slice(0, 24)
      .map((p) => {
        const fieldNames = fields.map((f) => f.name);
        const primary = (p.fieldsOfStudy || []).find((f) => fieldNames.includes(f)) || (p.fieldsOfStudy || [])[0] || "Other";
        return {
          title: p.title,
          year: p.year,
          field: primary,
          citations: p.citationCount || 0,
          authors: (p.authors || []).slice(0, 2).map((a) => a.name).join(", ") + ((p.authors || []).length > 2 ? " et al." : ""),
          url: p.url || (p.externalIds && p.externalIds.ArXiv ? `https://arxiv.org/abs/${p.externalIds.ArXiv}` : (p.externalIds && p.externalIds.DOI ? `https://doi.org/${p.externalIds.DOI}` : null)),
        };
      });

    const totalCitations = valid.reduce((s, p) => s + (p.citationCount || 0), 0);
    const last2 = yearly.slice(-3, -1); // compare the two most recent *complete-ish* years
    const yoy = last2.length === 2 && last2[0].count ? Math.round(((last2[1].count - last2[0].count) / last2[0].count) * 100) : 0;
    const peak = yearly.reduce((m, d) => (d.count > m.count ? d : m), yearly[0]);

    return {
      kpis: {
        papers: valid.length,
        citations: totalCitations,
        avgCitations: valid.length ? Math.round(totalCitations / valid.length) : 0,
        peakYear: peak.year,
        yoy,
      },
      yearly, fields, top,
    };
  }

  // ---- infer plausible scientific fields from a topic ----
  function inferFields(q) {
    q = (q || "").toLowerCase().trim();
    // exact pick from the domain list → that domain + its neighbours
    const exact = SCI_DOMAINS.find((d) => d.toLowerCase() === q);
    if (exact) return [exact, ...(DOMAIN_NEIGHBORS[exact] || [])].slice(0, 4);
    const map = [
      [["cancer", "tumor", "clinical", "disease", "drug", "immun", "vaccine", "patient", "therapy"], ["Medicine", "Biology", "Chemistry"]],
      [["gene", "crispr", "protein", "cell", "genome", "rna", "dna", "neuron", "brain", "microbi"], ["Biology", "Medicine", "Computer Science"]],
      [["climate", "carbon", "ocean", "ecology", "environment", "renewable", "solar", "emission", "energy"], ["Environmental Science", "Engineering", "Physics"]],
      [["quantum", "particle", "relativity", "cosmolog", "photon", "superconduct", "astro"], ["Physics", "Materials Science", "Mathematics"]],
      [["material", "battery", "nanomaterial", "polymer", "alloy", "semiconductor"], ["Materials Science", "Chemistry", "Engineering"]],
      [["machine learning", "neural", "deep learning", "transformer", "nlp", "reinforcement", "diffusion", "language model", "ai", "vision", "rag", "agent"], ["Computer Science", "Mathematics", "Engineering", "Statistics"]],
      [["economic", "market", "finance", "policy", "trade"], ["Economics", "Mathematics", "Computer Science"]],
    ];
    for (const [keys, fields] of map) { if (keys.some((k) => q.includes(k))) return fields; }
    return ["Computer Science", "Mathematics", "Engineering", "Statistics"];
  }

  const TITLE_TEMPLATES = [
    (q) => `A Systematic Review of ${q}`,
    (q) => `${cap(q)}: Methods, Trends, and Open Challenges`,
    (q) => `Large-Scale Analysis of ${q}`,
    (q) => `Advances in ${cap(q)}`,
    (q) => `${cap(q)}: A Comprehensive Survey`,
    (q) => `Emerging Frontiers in ${cap(q)}`,
    (q) => `Rethinking ${cap(q)} at Scale`,
    (q) => `Benchmarking ${cap(q)}: A Reproducibility Study`,
    (q) => `${cap(q)} for Real-World Applications`,
    (q) => `A Unified Framework for ${cap(q)}`,
  ];
  function cap(s) { return s.charAt(0).toUpperCase() + s.slice(1); }
  const AUTHORS = ["J. Chen et al.", "M. Rossi et al.", "A. Kumar et al.", "S. Tanaka et al.", "L. Müller et al.", "R. Silva et al."];

  // ---- deterministic synthetic fallback ----
  function fallback(query) {
    const rand = rng(hash(query.toLowerCase()));
    const base = 40 + Math.floor(rand() * 90);          // starting volume
    const growth = 1.12 + rand() * 0.34;                 // yearly growth factor
    const yearly = [];
    let v = base;
    for (let y = MIN_YEAR; y <= THIS_YEAR; y++) {
      const noise = 0.85 + rand() * 0.3;
      v = v * (y === MIN_YEAR ? 1 : growth) * noise;
      yearly.push({ year: y, count: Math.max(8, Math.round(v)) });
    }
    // latest (partial) year reads a bit lower so the curve feels live
    yearly[yearly.length - 1].count = Math.round(yearly[yearly.length - 1].count * (0.72 + rand() * 0.15));

    const fieldNames = inferFields(query);
    let share = 0.46 + rand() * 0.12;
    const totalPapers = yearly.reduce((s, d) => s + d.count, 0);
    const fields = [];
    let remaining = totalPapers;
    fieldNames.forEach((name, i) => {
      const c = i === fieldNames.length - 1 ? remaining : Math.round(totalPapers * share);
      fields.push({ name, count: Math.max(1, c) });
      remaining -= c;
      share *= 0.5 + rand() * 0.18;
    });
    // a couple of long-tail fields
    ["Mathematics", "Engineering", "Computer Science"].forEach((extra) => {
      if (!fields.some((f) => f.name === extra) && fields.length < 6 && remaining > 4) {
        const c = Math.round(remaining * (0.3 + rand() * 0.3));
        fields.push({ name: extra, count: c }); remaining -= c;
      }
    });
    fields.sort((a, b) => b.count - a.count);

    // Cited papers tagged by domain (round-robin over fields guarantees coverage).
    const domains = fields.map((f) => f.name);
    const top = [];
    const N = Math.min(14, Math.max(10, domains.length * 3));
    for (let i = 0; i < N; i++) {
      const domain = domains[i % domains.length];
      const base = TITLE_TEMPLATES[i % TITLE_TEMPLATES.length](query);
      const title = i < TITLE_TEMPLATES.length ? base : `${base} — A ${domain} Perspective`;
      top.push({
        title,
        field: domain,
        year: THIS_YEAR - Math.floor(rand() * 8),
        citations: Math.round(2700 * (0.18 + rand() * 0.92)),
        authors: AUTHORS[i % AUTHORS.length],
        url: `https://www.semanticscholar.org/search?q=${encodeURIComponent(query)}`,
      });
    }
    top.sort((a, b) => b.citations - a.citations);

    const totalCitations = top.reduce((s, p) => s + p.citations, 0) + Math.round(totalPapers * (12 + rand() * 30));
    const last2 = yearly.slice(-3, -1);
    const yoy = last2[0].count ? Math.round(((last2[1].count - last2[0].count) / last2[0].count) * 100) : 0;
    const peak = yearly.reduce((m, d) => (d.count > m.count ? d : m), yearly[0]);

    return {
      kpis: {
        papers: totalPapers,
        citations: totalCitations,
        avgCitations: Math.round(totalCitations / totalPapers),
        peakYear: peak.year,
        yoy,
      },
      yearly, fields, top,
    };
  }

  // ---- cache mémoire par domaine (évite de recharger en re-cliquant) ----
  const _trendsCache = new Map();

  // ---- public entry ----
  async function trends(query, opts) {
    const q = (query || "").trim();
    if (!q) return null;

    const force = opts && opts.force;
    if (!force && _trendsCache.has(q)) return _trendsCache.get(q);

    try {
      const res = await fetchBackendTrends(q);
      // Le backend renvoie soit l'agrégation complète (live:true),
      // soit {live:false, insufficient:true} si trop peu de signal.
      if (res && res.live && res.kpis && res.fields && res.fields.length) {
        _trendsCache.set(q, res);   // on ne cache QUE les vraies données
        return res;
      }
      throw new Error("insufficient live data");
    } catch (e) {
      // Données de démo : NON cachées -> on réessaiera (une fois la BDD remplie
      // par le seeding/refresh, on récupèrera les vraies données).
      const agg = fallback(q);
      agg.live = false;
      return agg;
    }
  }

  function formatNum(n) {
    if (n >= 1e6) return (n / 1e6).toFixed(n >= 1e7 ? 0 : 1) + "M";
    if (n >= 1e3) return (n / 1e3).toFixed(n >= 1e4 ? 0 : 1) + "k";
    return String(n);
  }

  window.Trends = { trends, formatNum, MIN_YEAR, THIS_YEAR, DOMAINS: SCI_DOMAINS, trending, frontStats };

  // ---- Curated trending research fronts (today's hot subjects) ----
  // Each: name, tag (parent domain), heat 0..1, momentum % (YoY), 12-pt momentum series.
  // Stable + curated rather than free-text, so the leaderboard always reads sensibly.
  const TRENDING_RAW = [
    { name: "AI Agents", tag: "Computer Science", heat: 0.99, mom: 412, query: "AI agents" },
    { name: "RAG", tag: "Computer Science", heat: 0.96, mom: 287, query: "retrieval augmented generation" },
    { name: "LLMs", tag: "Computer Science", heat: 0.94, mom: 233, query: "large language model" },
    { name: "Multimodal Models", tag: "Computer Science", heat: 0.9, mom: 198, query: "multimodal" },
    { name: "Diffusion Models", tag: "Computer Science", heat: 0.86, mom: 142, query: "diffusion models" },
    { name: "Mixture of Experts", tag: "Computer Science", heat: 0.82, mom: 176, query: "mixture of experts" },
    { name: "Reinforcement Learning", tag: "Computer Science", heat: 0.71, mom: 64, query: "reinforcement learning" },
    { name: "Quantum ML", tag: "Physics", heat: 0.68, mom: 88, query: "quantum machine learning" },
    { name: "Model Quantization", tag: "Engineering", heat: 0.64, mom: 121, query: "quantization efficient" },
    { name: "CRISPR", tag: "Biology", heat: 0.58, mom: 39, query: "CRISPR gene editing" },
    { name: "Federated Learning", tag: "Computer Science", heat: 0.55, mom: 47, query: "federated learning" },
    { name: "Graph Neural Networks", tag: "Computer Science", heat: 0.49, mom: 28, query: "graph neural network" },
  ];

  // Build a 12-point momentum curve that ends high in proportion to heat.
  function sparkSeries(seed, heat) {
    const rand = rng(hash(seed));
    const pts = [];
    let v = 0.18 + rand() * 0.2;
    const climb = 0.04 + heat * 0.09;
    for (let i = 0; i < 12; i++) {
      v = Math.min(1, v + climb * (0.6 + rand() * 0.9) - 0.02);
      pts.push(Math.max(0.05, v));
    }
    // normalise so the peak sits near `heat`
    const max = Math.max(...pts);
    return pts.map((p) => (p / max) * heat);
  }

  function trending() {
    return TRENDING_RAW
      .map((t) => ({ ...t, series: sparkSeries(t.name, t.heat) }))
      .sort((a, b) => b.heat - a.heat);
  }

  // Deterministic, plausible KPIs for a single trending front (used in the modal).
  function frontStats(item) {
    const rand = rng(hash(item.name + "stats"));
    const papersYear = 180 + Math.round(item.heat * 1700 * (0.7 + rand() * 0.6));
    const avgCitations = 6 + Math.round(item.heat * 70 * (0.5 + rand()));
    const totalCitations = papersYear * avgCitations * (2 + Math.round(rand() * 4));
    return { momentum: item.mom, papersYear, avgCitations, totalCitations };
  }
})();

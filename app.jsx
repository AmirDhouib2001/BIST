// PRISM — research watch console. Main orchestrator.
const { useState, useEffect, useRef, useCallback, useMemo } = React;

const SUGGESTIONS = ["machine learning", "diffusion models", "RLHF alignment", "retrieval augmented generation", "mixture of experts", "vision transformer", "quantum machine learning"];
const REGEN_ANGLES = [
  "Emphasize methodological tensions and disagreements between the works.",
  "Focus on open problems and what remains unsolved.",
  "Frame it around practical efficiency and deployment trade-offs.",
  "Highlight the historical trajectory and what changed over time.",
];

function orderPinnedFirst(papers, pinnedIds) {
  const pin = papers.filter((p) => pinnedIds.has(p.arxivId));
  const rest = papers.filter((p) => !pinnedIds.has(p.arxivId));
  return [...pin, ...rest];
}

// --- Persistance de session SANS login (localStorage navigateur) ---
// Garde la reading list (🔖) et les recherches récentes entre les rafraîchissements.
const SESSION_KEY = "bist_session_v1";
function loadSession() {
  try { return JSON.parse(localStorage.getItem(SESSION_KEY)) || {}; }
  catch (e) { return {}; }
}
function saveSession(data) {
  try { localStorage.setItem(SESSION_KEY, JSON.stringify(data)); } catch (e) {}
}
const _persisted = loadSession();

function App() {
  const _last = _persisted.last || {};
  const [t, setTweak] = useTweaks(TWEAK_DEFAULTS);
  const [page, setPage] = useState("search");
  // si une session précédente existe, on rouvre directement ses résultats
  const [view, setView] = useState(_last.query ? "results" : "home");
  const [query, setQuery] = useState(_last.query || "");
  const [draft, setDraft] = useState(_last.query || "");
  const [count, setCount] = useState(_last.count || t.defaultCount || 8);
  const [papers, setPapers] = useState(_last.papers || []);
  const [loading, setLoading] = useState(false);

  const [synthesis, setSynthesis] = useState(_last.synthesis || { text: "", live: false });
  const [synthLoading, setSynthLoading] = useState(false);
  const [synthRegen, setSynthRegen] = useState(false);
  const [synthFb, setSynthFb] = useState(null);

  // Favoris : liste PERMANENTE (persistée), survit aux nouvelles recherches et au refresh
  const [favorites, setFavorites] = useState(() => new Map((_persisted.favorites || []).map((p) => [p.arxivId, p])));
  // reading list restaurée depuis localStorage (persistée sans login)
  const [saved, setSaved] = useState(() => new Map((_persisted.saved || []).map((p) => [p.arxivId, p])));
  const [rejected, setRejected] = useState(() => new Set());
  const [newIds, setNewIds] = useState(() => new Set());
  const [recent, setRecent] = useState(_persisted.recent || []);

  const [toasts, pushToast] = useToasts();
  const synthToken = useRef(0);
  const regenCount = useRef(0);

  // ---- theme vars from tweaks ----
  useEffect(() => {
    const r = document.documentElement;
    r.style.setProperty("--accent", t.accent);
    r.style.setProperty("--font-display", t.serifDisplay ? "'Newsreader', Georgia, serif" : "'Public Sans', system-ui, sans-serif");
    const gap = t.density === "compact" ? "14px" : t.density === "comfy" ? "26px" : "20px";
    r.style.setProperty("--card-gap", gap);
    r.style.setProperty("--card-pad", t.density === "compact" ? "16px 18px" : t.density === "comfy" ? "26px 28px" : "21px 24px");
  }, [t.accent, t.serifDisplay, t.density]);

  // ---- persistance session SANS login (localStorage) ----
  // favoris + reading list = listes PERMANENTES ; last = dernière session (résultats/synthèse)
  useEffect(() => {
    saveSession({
      favorites: [...favorites.values()],
      saved: [...saved.values()],
      recent,
      last: { query, count, papers, synthesis },
    });
  }, [favorites, saved, recent, query, count, papers, synthesis]);

  // ---- synthesis ----
  const synthesize = useCallback(async (list, pinnedSet, q, opts = {}) => {
    const my = ++synthToken.current;
    if (opts.regen) setSynthRegen(true); else setSynthLoading(true);
    const ordered = orderPinnedFirst(list, pinnedSet);
    const angle = opts.regen ? REGEN_ANGLES[regenCount.current % REGEN_ANGLES.length] : null;
    const res = await Engine.liveSynthesis(q, ordered, angle);
    if (my !== synthToken.current) return;
    setSynthesis(res);
    setSynthLoading(false);
    setSynthRegen(false);
  }, []);

  // NB: la synthèse globale ne se régénère PAS quand on pin/dislike un article
  // (comme dans le backend d'origine). Elle ne change qu'au lancement d'une
  // recherche ou via le bouton 👎 de la synthèse (régénération avec angle).

  // ---- search ----
  const runSearch = useCallback(async (q, n) => {
    const clean = q.trim();
    if (!clean) return;
    setView("results");
    setQuery(clean);
    setDraft(clean);
    setLoading(true);
    setSynthFb(null);
    // les favoris NE sont PAS réinitialisés (liste permanente)
    setRejected(new Set());
    setNewIds(new Set());
    setRecent((r) => [clean, ...r.filter((x) => x !== clean)].slice(0, 6));

    // Pipeline réel côté backend : arXiv + scoring + RAG + résumés LLM
    try {
      const results = await Engine.search(clean, n);
      setPapers(results);
      setLoading(false);
      if (results.length) {
        synthesize(results, new Set(), clean);
      } else {
        setSynthesis({ text: "", live: false });
      }
    } catch (e) {
      setLoading(false);
      setPapers([]);
      pushToast("Search failed — is the backend running?", { kind: "warn", icon: "x" });
    }
  }, [synthesize, pushToast]);

  // ---- feedback handlers ----
  // 👍 Favori : liste permanente + l'article remonte tout en haut de la liste affichée
  function onFavorite(paper) {
    const isFav = favorites.has(paper.arxivId);
    setFavorites((prev) => {
      const next = new Map(prev);
      if (isFav) next.delete(paper.arxivId);
      else { next.set(paper.arxivId, paper); pushToast("Ajouté aux favoris", { kind: "good", icon: "check" }); }
      return next;
    });
    if (!isFav) {
      // remonter l'article liké en première position
      setPapers((cur) => {
        const idx = cur.findIndex((p) => p.arxivId === paper.arxivId);
        if (idx <= 0) return cur;
        const copy = [...cur];
        const [item] = copy.splice(idx, 1);
        copy.unshift(item);
        return copy;
      });
    }
  }

  function onUnfavorite(paper) {
    setFavorites((prev) => { const n = new Map(prev); n.delete(paper.arxivId); return n; });
  }

  async function onReject(paper, reason) {
    setNewIds(new Set());
    const exclude = [...rejected, ...papers.map((p) => p.arxivId)];
    let repl = null;
    try {
      repl = await Engine.nextReplacement(query, count, exclude);
    } catch (e) {
      pushToast("Replacement failed — backend unreachable.", { kind: "warn", icon: "x" });
    }
    setRejected((prev) => new Set(prev).add(paper.arxivId));
    setPapers((prev) => {
      const idx = prev.findIndex((p) => p.arxivId === paper.arxivId);
      let next;
      if (repl) {
        next = [...prev];
        next.splice(idx, 1, repl);
        setNewIds(new Set([repl.arxivId]));
        pushToast(`Swapped — “${reason}”. Fresh paper added.`, { icon: "refresh" });
      } else {
        next = prev.filter((p) => p.arxivId !== paper.arxivId);
        pushToast(`Removed — “${reason}”. No more candidates.`, { kind: "warn", icon: "x" });
      }
      // La synthèse globale reste inchangée : seul l'article est remplacé.
      return next;
    });
    setFavorites((prev) => { const n = new Map(prev); n.delete(paper.arxivId); return n; });
  }

  function onSave(paper) {
    setSaved((prev) => {
      const next = new Map(prev);
      if (next.has(paper.arxivId)) next.delete(paper.arxivId);
      else { next.set(paper.arxivId, paper); pushToast("Saved to reading list", { icon: "bookmark" }); }
      return next;
    });
  }

  function onSynthUp() {
    setSynthFb("up");
    pushToast("Glad it helped", { kind: "good", icon: "thumbUp" });
  }
  function onSynthDown() {
    regenCount.current += 1;
    setSynthFb(null);
    synthesize(papers, favorites, query, { regen: true });
    pushToast("Regenerating from a different angle", { icon: "refresh" });
  }
  function onCopy() {
    navigator.clipboard && navigator.clipboard.writeText(synthesis.text);
    pushToast("Synthesis copied", { icon: "check" });
  }

  // Télécharge le rapport PDF (synthèse + résumés + liens). Les `papers` envoyés
  // reflètent déjà les remplacements (👎), donc le PDF contient les bons articles.
  const [pdfLoading, setPdfLoading] = useState(false);
  async function onDownloadPdf() {
    if (!papers.length || pdfLoading) return;
    setPdfLoading(true);
    pushToast("Génération du PDF…", { icon: "doc" });
    try {
      const res = await fetch((window.API_BASE || "") + "/api/report", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ keyword: query, papers, global_synthesis: synthesis.text }),
      });
      if (!res.ok) throw new Error("HTTP " + res.status);
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `BIST_rapport_${(query || "veille").replace(/\s+/g, "_")}.pdf`;
      document.body.appendChild(a); a.click(); a.remove();
      URL.revokeObjectURL(url);
      pushToast("PDF téléchargé", { kind: "good", icon: "check" });
    } catch (e) {
      pushToast("Échec de la génération du PDF", { kind: "warn", icon: "x" });
    } finally {
      setPdfLoading(false);
    }
  }

  // Changer le nombre de papers relance le pipeline backend (debounce : on
  // attend la fin du drag du slider pour éviter une rafale de recherches).
  const reSearchTimer = useRef(null);
  function changeCount(n) {
    setCount(n);
    if (view !== "results") return;
    if (reSearchTimer.current) clearTimeout(reSearchTimer.current);
    reSearchTimer.current = setTimeout(() => { runSearch(query, n); }, 700);
  }

  const favoritePapers = useMemo(() => [...favorites.values()], [favorites]);
  const savedPapers = useMemo(() => [...saved.values()], [saved]);

  return (
    <div className="app">
      <Header
        page={page}
        onNav={setPage}
        onHome={() => { setPage("search"); setView("home"); }}
      />

      {page === "dashboard" ? (
        <Dashboard
          initialTopic={query || "machine learning"}
          onToast={pushToast}
          onExplore={(q) => { setPage("search"); setDraft(q); runSearch(q, count); }}
        />
      ) : view === "home" ? (
        <Hero
          draft={draft} setDraft={setDraft}
          count={count} setCount={changeCount}
          onSearch={() => runSearch(draft, count)}
          recent={recent}
          onPick={(q) => { setDraft(q); runSearch(q, count); }}
          showRelevanceNote
        />
      ) : (
        <main className="results">
          <SubBar
            draft={draft} setDraft={setDraft}
            onSearch={() => runSearch(draft, count)}
            count={count} setCount={changeCount}
            loading={loading}
          />

          <div className="results-grid">
            <div className="col-main">
              {loading ? (
                <PipelineLoader count={count} />
              ) : (
                <>
                  <SynthesisCard
                    text={synthesis.text} live={synthesis.live}
                    loading={synthLoading} regenerating={synthRegen}
                    query={query} count={papers.length} pinnedCount={favorites.size}
                    feedback={synthFb} onUp={onSynthUp} onDown={onSynthDown} onCopy={onCopy}
                    onDownload={onDownloadPdf} downloading={pdfLoading}
                  />

                  <div className="list-head">
                    <h2 className="list-title">Retrieved papers <span className="list-count mono">{papers.length}</span></h2>
                    <span className="list-hint mono"><Icon name="thumbUp" size={13} /> keep · <Icon name="thumbDown" size={13} /> swap</span>
                  </div>

                  <div className="card-list">
                    {papers.map((p, i) => (
                      <ArticleCard
                        key={p.arxivId} paper={p} index={i}
                        favorite={favorites.has(p.arxivId)}
                        saved={saved.has(p.arxivId)}
                        isNew={newIds.has(p.arxivId)}
                        onFavorite={onFavorite} onReject={onReject} onSave={onSave}
                      />
                    ))}
                    {!papers.length && <div className="empty mono">No more candidates — broaden your query.</div>}
                  </div>
                </>
              )}
            </div>

            <aside className="col-rail">
              <RailPanel
                count={count} setCount={changeCount}
                favoritePapers={favoritePapers}
                savedPapers={savedPapers}
                rejectedCount={rejected.size}
                onResetRejected={() => { setRejected(new Set()); pushToast("Rejections cleared", { icon: "refresh" }); }}
                onUnsave={onSave}
                onUnfavorite={onUnfavorite}
              />
            </aside>
          </div>
        </main>
      )}

      <ToastHost toasts={toasts} />
      <PrismTweaks t={t} setTweak={setTweak} />
    </div>
  );
}

ReactDOM.createRoot(document.getElementById("root")).render(<App />);

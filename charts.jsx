// Dashboard charts — pure SVG / CSS, interactive. + KPI cards.
const { useState: useCh1 } = React;

const FIELD_COLORS = ["var(--accent)", "#3f7ea3", "#5a9bb8", "#7aa6c2", "#9fbed0", "#c2d4df"];

// ---- Interactive distribution: number of articles per domain ----
// Click a bar to filter the cited list below; click again to clear.
function DistributionChart({ data, selected, onSelect }) {
  if (!data || !data.length) return null;
  const max = Math.max(...data.map((d) => d.count), 1);
  const total = data.reduce((s, d) => s + d.count, 0);
  return (
    <div className="dist">
      {data.map((d, i) => {
        const on = selected === d.name;
        const dim = selected && !on;
        return (
          <button
            key={d.name}
            className={"dist-row" + (on ? " on" : "") + (dim ? " dim" : "")}
            onClick={() => onSelect(on ? null : d.name)}
            title={`${d.count} articles — click to filter the papers below`}
          >
            <div className="dist-label">
              <span className="dist-name">{on && <Icon name="check" size={13} />}{d.name}</span>
              <span className="dist-count mono">
                {window.Trends.formatNum(d.count)}
                <span className="dist-pct"> · {Math.round((d.count / total) * 100)}%</span>
              </span>
            </div>
            <div className="dist-track">
              <div className="dist-fill" style={{ width: `${(d.count / max) * 100}%`, background: FIELD_COLORS[i % FIELD_COLORS.length] }} />
            </div>
          </button>
        );
      })}
    </div>
  );
}

// ---- Most-cited papers list (already filtered upstream) ----
function CitedList({ data }) {
  if (!data || !data.length) {
    return <div className="cited-empty mono">No cited papers tagged in this domain — try another.</div>;
  }
  const max = Math.max(...data.map((d) => d.citations), 1);
  return (
    <ol className="cited">
      {data.map((p, i) => (
        <li className="cited-row" key={i}>
          <span className="cited-rank mono">{String(i + 1).padStart(2, "0")}</span>
          <div className="cited-main">
            <a className="cited-title" href={p.url || "#"} target="_blank" rel="noreferrer">{p.title}</a>
            <div className="cited-meta">
              {p.field && <span className="cited-fieldtag">{p.field}</span>}
              <span className="mono">{p.authors || "—"} · {p.year}</span>
            </div>
            <div className="cited-track"><div className="cited-fill" style={{ width: `${(p.citations / max) * 100}%` }} /></div>
          </div>
          <div className="cited-count">
            <span className="cited-num">{window.Trends.formatNum(p.citations)}</span>
            <span className="cited-lbl mono">cites</span>
          </div>
        </li>
      ))}
    </ol>
  );
}

// ---- KPI card ----
function KpiCard({ label, value, sub, icon, trend }) {
  const trendCls = trend == null ? "" : trend >= 0 ? " up" : " down";
  return (
    <div className="kpi">
      <div className="kpi-top">
        <span className="kpi-icon"><Icon name={icon} size={16} /></span>
        {trend != null && (
          <span className={"kpi-trend mono" + trendCls}>
            {trend >= 0 ? "▲" : "▼"} {Math.abs(trend)}%
          </span>
        )}
      </div>
      <div className="kpi-value">{value}</div>
      <div className="kpi-label mono">{label}</div>
      {sub && <div className="kpi-sub">{sub}</div>}
    </div>
  );
}

Object.assign(window, { DistributionChart, CitedList, KpiCard, MomentumBar, TrendingPanel, TrendingModal });

// ---- Momentum bar: simple relative-heat indicator (replaces the curve) ----
function MomentumBar({ heat }) {
  return (
    <div className="mbar" title="relative momentum">
      <div className="mbar-track"><div className="mbar-fill" style={{ width: `${Math.round(heat * 100)}%` }} /></div>
    </div>
  );
}

// ---- Trending research fronts leaderboard ----
// No heat ticker, no curve — rank, name, domain, momentum %, and a momentum bar.
function TrendingPanel({ items, onOpen }) {
  if (!items || !items.length) return null;
  return (
    <div className="trend-grid">
      {items.map((t, i) => (
        <button key={t.name} className="trend-card" onClick={() => onOpen(t)} title={`${t.name} — see details`}>
          <div className="trend-top">
            <span className="trend-rank mono">{String(i + 1).padStart(2, "0")}</span>
            <span className="trend-mom mono">+{t.mom}%</span>
          </div>
          <div className="trend-name">{t.name}</div>
          <div className="trend-tag mono">{t.tag}</div>
          <MomentumBar heat={t.heat} />
        </button>
      ))}
    </div>
  );
}

// ---- Trending detail modal: a few KPIs + 3 papers ----
function TrendingModal({ item, onClose, onExplore }) {
  const { useEffect: useME, useState: useMS } = React;
  const [papers, setPapers] = useMS([]);
  const [loadingPapers, setLoadingPapers] = useMS(true);

  useME(() => {
    const onKey = (e) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  // Charge 3 papers de démarrage via le backend (arXiv + scoring + RAG + résumé).
  useME(() => {
    let alive = true;
    if (!item) return;
    setLoadingPapers(true);
    window.Engine.preview(item.query, 3)
      .then((res) => { if (alive) { setPapers(res || []); setLoadingPapers(false); } })
      .catch(() => { if (alive) { setPapers([]); setLoadingPapers(false); } });
    return () => { alive = false; };
  }, [item && item.query]);

  if (!item) return null;
  const stats = window.Trends.frontStats(item);
  const fmt = window.Trends.formatNum;

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()} role="dialog" aria-modal="true">
        <button className="modal-x" onClick={onClose} aria-label="Close"><Icon name="x" size={18} /></button>

        <div className="modal-head">
          <span className="modal-tag mono"><Icon name="spark" size={12} /> trending front · {item.tag}</span>
          <h3 className="modal-title">{item.name}</h3>
        </div>

        <div className="modal-kpis">
          <div className="mk">
            <div className="mk-val">+{stats.momentum}%</div>
            <div className="mk-lbl mono">momentum (YoY)</div>
          </div>
          <div className="mk">
            <div className="mk-val">{fmt(stats.papersYear)}</div>
            <div className="mk-lbl mono">papers this year</div>
          </div>
          <div className="mk">
            <div className="mk-val">{fmt(stats.avgCitations)}</div>
            <div className="mk-lbl mono">avg citations</div>
          </div>
        </div>

        <div className="modal-articles">
          <div className="modal-sub mono">3 papers to start with</div>
          {loadingPapers && <div className="empty mono">Loading papers…</div>}
          {!loadingPapers && !papers.length && <div className="empty mono">No papers found.</div>}
          {papers.map((p) => (
            <a key={p.arxivId} className="ma-row" href={`https://arxiv.org/abs/${p.arxivId}`} target="_blank" rel="noreferrer">
              <div className="ma-main">
                <div className="ma-title">{p.title}</div>
                <div className="ma-meta mono">{p.category} · {p.date.slice(0, 4)} · {p.authors.slice(0, 2).join(", ")}{p.authors.length > 2 ? " et al." : ""}</div>
              </div>
              <span className="ma-ext"><Icon name="external" size={15} /></span>
            </a>
          ))}
        </div>

        <div className="modal-foot">
          <button className="modal-cta" onClick={() => { onClose(); onExplore(item.query); }}>
            Read all in Discover <Icon name="arrow" size={16} />
          </button>
        </div>
      </div>
    </div>
  );
}

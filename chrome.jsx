// PRISM chrome: header, hero, sub-bar, session rail, tweaks. + TWEAK_DEFAULTS.
const { useState: useC1 } = React;

const TWEAK_DEFAULTS = /*EDITMODE-BEGIN*/{
  "accent": "#1b4965",
  "serifDisplay": true,
  "density": "regular",
  "defaultCount": 8
}/*EDITMODE-END*/;

// ---- Header ----
function Header({ page, onNav, onHome }) {
  return (
    <header className="topbar">
      <button className="brand" onClick={onHome} title="B.I.S.T home">
        <span className="brand-glyph"><Icon name="diamond" size={15} /></span>
        <span className="brand-name">B.I.S.T</span>
        <span className="brand-tag mono">be informed · science trends</span>
      </button>
      <nav className="topnav">
        <button className={"topnav-link" + (page === "search" ? " on" : "")} onClick={() => onNav("search")}>
          <Icon name="search" size={15} /> Discover
        </button>
        <button className={"topnav-link" + (page === "dashboard" ? " on" : "")} onClick={() => onNav("dashboard")}>
          <Icon name="chart" size={15} /> Trends
        </button>
      </nav>
      <div className="topbar-right mono">
        <span className="status-dot" /> arXiv · semantic scholar
      </div>
    </header>
  );
}

// ---- Count control (shared) ----
function CountControl({ count, setCount, compact }) {
  return (
    <div className={"count-ctl" + (compact ? " compact" : "")}>
      <label className="mono count-label">papers <b>{count}</b></label>
      <input
        type="range" min="3" max="20" step="1" value={count}
        onChange={(e) => setCount(parseInt(e.target.value, 10))}
        className="count-range"
      />
      {!compact && <div className="count-scale mono"><span>3</span><span>20</span></div>}
    </div>
  );
}

// ---- Hero (home) ----
function Hero({ draft, setDraft, count, setCount, onSearch, recent, onPick }) {
  return (
    <div className="hero">
      <div className="hero-inner">
        <div className="hero-kicker mono"><Icon name="spark" size={13} /> be informed · science trends</div>
        <h1 className="hero-title">Track the frontier<br/>of any science.</h1>
        <p className="hero-sub">
          Search a scientific topic. B.I.S.T pulls the most relevant papers, reads them through a
          retrieval-augmented model, and hands you one synthesis plus the sources behind it.
        </p>

        <form className="hero-search" onSubmit={(e) => { e.preventDefault(); onSearch(); }}>
          <span className="hero-search-icon"><Icon name="search" size={20} /></span>
          <input
            autoFocus value={draft} onChange={(e) => setDraft(e.target.value)}
            placeholder="e.g. machine learning, diffusion models, RLHF…"
            className="hero-input"
          />
          <button type="submit" className="hero-go" disabled={!draft.trim()}>
            Scan <Icon name="arrow" size={17} />
          </button>
        </form>

        <div className="hero-controls">
          <CountControl count={count} setCount={setCount} />
        </div>

        <div className="hero-chips">
          {SUGGESTIONS.map((s) => (
            <button key={s} className="topic-chip" onClick={() => onPick(s)}>{s}</button>
          ))}
        </div>

        {recent.length > 0 && (
          <div className="hero-recent mono">
            <Icon name="clock" size={13} /> recent:
            {recent.map((r) => (
              <button key={r} className="recent-link" onClick={() => onPick(r)}>{r}</button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

// ---- Sub-bar (results, sticky) ----
function SubBar({ draft, setDraft, onSearch, count, setCount, loading }) {
  return (
    <div className="subbar">
      <form className="subbar-search" onSubmit={(e) => { e.preventDefault(); onSearch(); }}>
        <span className="subbar-icon"><Icon name="search" size={17} /></span>
        <input value={draft} onChange={(e) => setDraft(e.target.value)} className="subbar-input" placeholder="Search a topic…" />
        <button type="submit" className="subbar-go" disabled={!draft.trim() || loading}>Scan</button>
      </form>
      <div className="subbar-count">
        <CountControl count={count} setCount={setCount} compact />
      </div>
    </div>
  );
}

// ---- Session rail ----
function RailPanel({ count, setCount, favoritePapers, savedPapers, rejectedCount, onResetRejected, onUnsave, onUnfavorite }) {
  return (
    <div className="rail">
      <div className="rail-card">
        <div className="rail-h mono">scan size</div>
        <CountControl count={count} setCount={setCount} />
        <div className="rail-note mono">{count} papers retrieved & synthesized</div>
      </div>

      <div className="rail-card">
        <div className="rail-h mono"><Icon name="thumbUp" size={13} /> favorites <span className="rail-num">{favoritePapers.length}</span></div>
        {favoritePapers.length ? (
          <ul className="rail-list saved">
            {favoritePapers.map((p) => (
              <li key={p.arxivId}>
                <a href={`https://arxiv.org/abs/${p.arxivId}`} target="_blank" rel="noreferrer">{p.title}</a>
                <button className="rail-x" onClick={() => onUnfavorite(p)} title="Remove from favorites"><Icon name="x" size={12} /></button>
              </li>
            ))}
          </ul>
        ) : <div className="rail-empty mono">Thumbs-up a paper to add it to your favorites (kept across searches).</div>}
      </div>

      <div className="rail-card">
        <div className="rail-h mono"><Icon name="bookmark" size={13} /> reading list <span className="rail-num">{savedPapers.length}</span></div>
        {savedPapers.length ? (
          <ul className="rail-list saved">
            {savedPapers.map((p) => (
              <li key={p.arxivId}>
                <a href={`https://arxiv.org/abs/${p.arxivId}`} target="_blank" rel="noreferrer">{p.title}</a>
                <button className="rail-x" onClick={() => onUnsave(p)} title="Remove"><Icon name="x" size={12} /></button>
              </li>
            ))}
          </ul>
        ) : <div className="rail-empty mono">Bookmark papers to revisit later.</div>}
      </div>

      {rejectedCount > 0 && (
        <button className="rail-reset mono" onClick={onResetRejected}>
          <Icon name="refresh" size={13} /> {rejectedCount} swapped out · reset
        </button>
      )}
    </div>
  );
}

// ---- Tweaks ----
function PrismTweaks({ t, setTweak }) {
  return (
    <TweaksPanel>
      <TweakSection label="Theme" />
      <TweakColor label="Accent" value={t.accent}
        options={["#1b4965", "#2f6b4f", "#7c3aed", "#c2410c", "#111111"]}
        onChange={(v) => setTweak("accent", v)} />
      <TweakToggle label="Serif headlines" value={t.serifDisplay}
        onChange={(v) => setTweak("serifDisplay", v)} />
      <TweakSection label="Layout" />
      <TweakRadio label="Density" value={t.density}
        options={["compact", "regular", "comfy"]}
        onChange={(v) => setTweak("density", v)} />
      <TweakSection label="Defaults" />
      <TweakSlider label="Default scan size" value={t.defaultCount} min={3} max={20} unit=" papers"
        onChange={(v) => setTweak("defaultCount", v)} />
    </TweaksPanel>
  );
}

Object.assign(window, { TWEAK_DEFAULTS, Header, Hero, SubBar, RailPanel, PrismTweaks, CountControl });

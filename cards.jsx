// Article card + AI synthesis card.
const { useState: useS2, useEffect: useE2, useRef: useR2 } = React;

const REJECT_REASONS = ["Off-topic", "Too old", "Too technical", "Already know it", "Low quality"];

function ArticleCard({ paper, index, favorite, saved, isNew, onFavorite, onReject, onSave }) {
  const [askReason, setAskReason] = useS2(false);
  const [exiting, setExiting] = useS2(false);
  const [flash, setFlash] = useS2(isNew);

  useE2(() => {
    if (isNew) {
      const t = setTimeout(() => setFlash(false), 1500);
      return () => clearTimeout(t);
    }
  }, [isNew]);

  function handleReject(reason) {
    setExiting(true);
    setTimeout(() => onReject(paper, reason), 340);
  }

  const authors = paper.authors.length > 3
    ? paper.authors.slice(0, 3).join(", ") + ", et al."
    : paper.authors.join(", ");

  return (
    <article
      className={"card" + (favorite ? " pinned" : "") + (exiting ? " exiting" : "") + (flash ? " flash" : "")}
      style={{ animationDelay: isNew ? "0ms" : `${Math.min(index, 8) * 45}ms` }}
    >
      <div className="card-rail" />
      <div className="card-main">
        <div className="card-meta">
          <span className="chip mono">{paper.category}</span>
          <span className="mono dim">{paper.date}</span>
          <span className="mono dim">arXiv:{paper.arxivId}</span>
          <div className="card-meta-spacer" />
          <RelevanceMeter value={paper.relevance} />
        </div>

        <h3 className="card-title">
          <a href={`https://arxiv.org/abs/${paper.arxivId}`} target="_blank" rel="noreferrer">{paper.title}</a>
        </h3>
        <div className="card-authors">{authors}</div>

        <p className="card-tldr">
          <span className="tldr-tag mono"><Icon name="spark" size={12} /> tl;dr</span>
          {paper.tldr}
        </p>

        <div className="card-foot">
          <div className="card-links">
            <a className="link-btn" href={`https://arxiv.org/abs/${paper.arxivId}`} target="_blank" rel="noreferrer">
              <Icon name="external" size={15} /> arXiv
            </a>
            <a className="link-btn" href={`https://arxiv.org/pdf/${paper.arxivId}`} target="_blank" rel="noreferrer">
              <Icon name="doc" size={15} /> PDF
            </a>
            <button className={"icon-btn" + (saved ? " active" : "")} onClick={() => onSave(paper)} title={saved ? "Saved" : "Save to reading list"}>
              <Icon name="bookmark" size={16} />
            </button>
          </div>

          <div className="card-fb">
            {favorite && <span className="pin-tag mono"><Icon name="check" size={12} /> favori</span>}
            <button
              className={"fb-btn up" + (favorite ? " on" : "")}
              onClick={() => onFavorite(paper)}
              title={favorite ? "Retirer des favoris" : "Ajouter aux favoris (remonte en haut)"}
            >
              <Icon name="thumbUp" size={16} />
            </button>
            <button
              className={"fb-btn down" + (askReason ? " on" : "")}
              onClick={() => setAskReason((v) => !v)}
              title="Not relevant — swap it out"
            >
              <Icon name="thumbDown" size={16} />
            </button>
          </div>
        </div>

        {askReason && (
          <div className="reason-row">
            <span className="reason-lead mono">why swap it?</span>
            <div className="reason-chips">
              {REJECT_REASONS.map((r) => (
                <button key={r} className="reason-chip" onClick={() => handleReject(r)}>{r}</button>
              ))}
            </div>
            <button className="reason-x" onClick={() => setAskReason(false)}><Icon name="x" size={14} /></button>
          </div>
        )}
      </div>
    </article>
  );
}

function SynthesisCard({ text, live, loading, regenerating, query, count, pinnedCount, feedback, onUp, onDown, onCopy, onDownload, downloading }) {
  return (
    <section className={"synth" + (feedback === "up" ? " liked" : "")}>
      <div className="synth-head">
        <div className="synth-badge">
          <Icon name="spark" size={16} />
          <span className="mono">AI SYNTHESIS</span>
          <span className={"synth-src mono " + (live ? "on" : "")}>{live ? "live model" : "local"}</span>
        </div>
        <div className="synth-sub mono">
          {count} papers{pinnedCount ? ` · ${pinnedCount} favoris` : ""} · “{query}”
        </div>
      </div>

      <div className="synth-body">
        {loading || regenerating ? (
          <div className="synth-skeleton">
            <span /><span /><span /><span className="short" />
            <div className="synth-working mono">{regenerating ? "Re-synthesizing from a fresh angle…" : "Reading abstracts…"}</div>
          </div>
        ) : (
          <p className="synth-text">{text}</p>
        )}
      </div>

      <div className="synth-foot">
        <div className="synth-actions">
          <button className="ghost-btn" onClick={onCopy} disabled={loading || regenerating}>
            <Icon name="doc" size={15} /> Copy
          </button>
          <button className="ghost-btn" onClick={onDown} disabled={loading || regenerating} title="Not useful — regenerate">
            <Icon name="refresh" size={15} /> Regenerate
          </button>
          <button className="ghost-btn" onClick={onDownload} disabled={loading || regenerating || downloading} title="Download the full report (PDF)">
            <Icon name="external" size={15} /> {downloading ? "PDF…" : "Download PDF"}
          </button>
        </div>
        <div className="synth-fb">
          <span className="synth-fb-q mono">useful?</span>
          <button className={"fb-btn up" + (feedback === "up" ? " on" : "")} onClick={onUp} disabled={loading || regenerating} title="Helpful">
            <Icon name="thumbUp" size={16} />
          </button>
          <button className="fb-btn down" onClick={onDown} disabled={loading || regenerating} title="Not helpful — try another angle">
            <Icon name="thumbDown" size={16} />
          </button>
        </div>
      </div>
    </section>
  );
}

Object.assign(window, { ArticleCard, SynthesisCard });

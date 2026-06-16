// B.I.S.T — Trends Dashboard. Owns its own topic + data state.
const { useState: useDb, useEffect: useDbE, useCallback: useDbC, useRef: useDbR } = React;

function Dashboard({ initialTopic, onToast, onExplore }) {
  const DOMAINS = window.Trends.DOMAINS;
  const [topic, setTopic] = useDb(DOMAINS.includes(initialTopic) ? initialTopic : "Computer Science");
  const [data, setData] = useDb(null);
  const [loading, setLoading] = useDb(true);
  const [field, setField] = useDb(null); // selected domain filter (null = all)
  const [front, setFront] = useDb(null); // selected trending front for the modal
  const token = useDbR(0);

  const load = useDbC(async (q) => {
    const my = ++token.current;
    setLoading(true);
    setTopic(q);
    setField(null);
    const res = await window.Trends.trends(q);
    if (my !== token.current) return;
    setData(res);
    setLoading(false);
    if (res && onToast) onToast(res.live ? "Live data from Semantic Scholar" : "Showing representative sample data", { icon: res.live ? "check" : "spark", kind: res.live ? "good" : "info" });
  }, [onToast]);

  useDbE(() => { load(topic); /* eslint-disable-next-line */ }, []);

  const k = data ? data.kpis : null;
  const fmt = window.Trends.formatNum;
  const domains = data ? data.fields.map((f) => f.name) : [];
  const citedAll = data ? data.top : [];
  const cited = (field ? citedAll.filter((p) => p.field === field) : citedAll).slice(0, 8);

  return (
    <main className="dash">
      <div className="dash-head">
        <div className="dash-head-text">
          <div className="dash-kicker mono"><Icon name="spark" size={13} /> trends dashboard · semantic scholar</div>
          <h1 className="dash-title">Research Trends</h1>
          <p className="dash-sub">A bird's-eye view of any scientific field — how fast it's publishing, which disciplines drive it, and the work everyone cites.</p>
        </div>
      </div>

      {/* Trending research fronts — today's hot subjects */}
      <section className="panel panel-wide trend-panel">
        <div className="panel-head">
          <div>
            <h2 className="panel-title">Trending now <span className="trend-live mono">● live fronts</span></h2>
            <p className="panel-desc">The research fronts gaining the most momentum right now — click any for a quick snapshot.</p>
          </div>
        </div>
        <TrendingPanel items={window.Trends.trending()} onOpen={setFront} />
      </section>

      <div className="dash-picker">
        <span className="dash-picker-label mono"><Icon name="filter" size={13} /> scientific domain</span>
        <div className="dash-chips">
          {DOMAINS.map((d) => (
            <button key={d} className={"topic-chip" + (d === topic ? " on" : "")} onClick={() => load(d)} disabled={loading && d === topic}>{d}</button>
          ))}
        </div>
      </div>

      <div className="dash-context">
        <span className="dash-topic-tag">{topic}</span>
        <span className={"dash-src mono " + (data && data.live ? "on" : "")}>
          {loading ? "loading…" : data && data.live ? "● live" : "● sample data"}
        </span>
      </div>

      {/* KPI row */}
      <div className="kpi-row">
        {loading || !k ? (
          [0, 1, 2, 3].map((i) => <div className="kpi skeleton-kpi" key={i} />)
        ) : (
          <>
            <KpiCard icon="doc" label="papers tracked" value={fmt(k.papers)} sub={`since ${window.Trends.MIN_YEAR}`} />
            <KpiCard icon="diamond" label="total citations" value={fmt(k.citations)} sub="across the field" />
            <KpiCard icon="spark" label="avg citations / paper" value={fmt(k.avgCitations)} sub="research impact" />
            <KpiCard icon="clock" label="momentum (YoY)" value={k.peakYear} sub="busiest year" trend={k.yoy} />
          </>
        )}
      </div>

      {/* Interactive distribution: articles per domain */}
      <section className="panel panel-wide">
        <div className="panel-head">
          <div>
            <h2 className="panel-title">Articles by domain</h2>
            <p className="panel-desc">How this field's output splits across scientific disciplines — click a domain to filter the papers below.</p>
          </div>
          {field && (
            <button className="panel-clear mono" onClick={() => setField(null)}>
              <Icon name="x" size={13} /> clear filter
            </button>
          )}
        </div>
        {loading || !data
          ? <div className="bars-skeleton">{[0,1,2,3,4].map((i) => <span key={i} />)}</div>
          : <DistributionChart data={data.fields} selected={field} onSelect={setField} />}
      </section>

      {/* Most-cited papers, filterable by domain */}
      <section className="panel">
        <div className="panel-head">
          <div>
            <h2 className="panel-title">Most-cited papers</h2>
            <p className="panel-desc">{field ? `High-impact work in ${field}.` : "The foundational and high-impact work across all domains."}</p>
          </div>
        </div>
        {!loading && data && (
          <div className="cited-filter">
            <button className={"cf-chip" + (!field ? " on" : "")} onClick={() => setField(null)}>All domains</button>
            {domains.map((d) => (
              <button key={d} className={"cf-chip" + (field === d ? " on" : "")} onClick={() => setField(field === d ? null : d)}>{d}</button>
            ))}
          </div>
        )}
        {loading || !data
          ? <div className="cited-skeleton">{[0,1,2,3].map((i) => <span key={i} />)}</div>
          : <CitedList data={cited} />}
      </section>

      <div className="dash-foot mono">
        Data via Semantic Scholar Academic Graph · scientific publications only
      </div>

      {front && <TrendingModal item={front} onClose={() => setFront(null)} onExplore={onExplore} />}
    </main>
  );
}

Object.assign(window, { Dashboard });

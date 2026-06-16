// Shared UI primitives: icons, relevance meter, pipeline loader, toast host.
const { useState, useEffect, useRef, useCallback } = React;

// ---- Icons (simple line glyphs) ----
function Icon({ name, size = 18, stroke = 1.7, style }) {
  const c = { width: size, height: size, viewBox: "0 0 24 24", fill: "none",
    stroke: "currentColor", strokeWidth: stroke, strokeLinecap: "round", strokeLinejoin: "round", style };
  switch (name) {
    case "search": return (<svg {...c}><circle cx="11" cy="11" r="7" /><path d="m20 20-3.2-3.2" /></svg>);
    case "thumbUp": return (<svg {...c}><path d="M7 11v9H4a1 1 0 0 1-1-1v-7a1 1 0 0 1 1-1z" /><path d="M7 11l4-7a2 2 0 0 1 2.6 2.8L12.5 9H18a2 2 0 0 1 2 2.3l-1 6A2 2 0 0 1 17 19H7" /></svg>);
    case "thumbDown": return (<svg {...c}><path d="M17 13V4h3a1 1 0 0 1 1 1v7a1 1 0 0 1-1 1z" /><path d="M17 13l-4 7a2 2 0 0 1-2.6-2.8L11.5 15H6a2 2 0 0 1-2-2.3l1-6A2 2 0 0 1 7 5h10" /></svg>);
    case "bookmark": return (<svg {...c}><path d="M6 4h12v16l-6-4-6 4z" /></svg>);
    case "external": return (<svg {...c}><path d="M14 4h6v6" /><path d="M20 4 10 14" /><path d="M19 13v6a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1h6" /></svg>);
    case "doc": return (<svg {...c}><path d="M7 3h7l4 4v14a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z" /><path d="M14 3v4h4" /><path d="M9 13h6M9 17h4" /></svg>);
    case "spark": return (<svg {...c}><path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z" /></svg>);
    case "refresh": return (<svg {...c}><path d="M4 10a8 8 0 0 1 14-4l2 2" /><path d="M20 4v4h-4" /><path d="M20 14a8 8 0 0 1-14 4l-2-2" /><path d="M4 20v-4h4" /></svg>);
    case "check": return (<svg {...c}><path d="m4 12 5 5 11-11" /></svg>);
    case "x": return (<svg {...c}><path d="M6 6l12 12M18 6 6 18" /></svg>);
    case "arrow": return (<svg {...c}><path d="M5 12h14M13 6l6 6-6 6" /></svg>);
    case "diamond": return (<svg {...c} fill="currentColor" stroke="none"><path d="M12 2 22 12 12 22 2 12z" /></svg>);
    case "filter": return (<svg {...c}><path d="M3 5h18M6 12h12M10 19h4" /></svg>);
    case "clock": return (<svg {...c}><circle cx="12" cy="12" r="8" /><path d="M12 8v4l3 2" /></svg>);
    case "chart": return (<svg {...c}><path d="M4 20V10M10 20V4M16 20v-7M22 20H2" /></svg>);
    default: return null;
  }
}

// ---- Relevance meter ----
function RelevanceMeter({ value }) {
  const pct = Math.round(value * 100);
  const segs = 5;
  const lit = Math.round(value * segs);
  return (
    <div className="meter" title={`Relevance ${pct}%`}>
      <div className="meter-bars">
        {Array.from({ length: segs }).map((_, i) => (
          <span key={i} className={"meter-seg" + (i < lit ? " on" : "")} />
        ))}
      </div>
      <span className="meter-val">{pct}%</span>
    </div>
  );
}

// ---- Pipeline loader ----
const PIPELINE = [
  { key: "query", label: "Querying arXiv" },
  { key: "retrieve", label: "Retrieving candidate papers" },
  { key: "embed", label: "Embedding & ranking (RAG)" },
  { key: "synth", label: "Synthesizing with LLM" },
];

function PipelineLoader({ count }) {
  const [step, setStep] = useState(0);
  useEffect(() => {
    const timers = [];
    PIPELINE.forEach((_, i) => {
      timers.push(setTimeout(() => setStep(i + 1), 380 * (i + 1)));
    });
    return () => timers.forEach(clearTimeout);
  }, []);
  return (
    <div className="loader">
      <div className="loader-spark"><Icon name="spark" size={22} /></div>
      <ul className="loader-steps">
        {PIPELINE.map((s, i) => {
          const done = i < step;
          const active = i === step;
          return (
            <li key={s.key} className={"loader-step" + (done ? " done" : "") + (active ? " active" : "")}>
              <span className="loader-dot">
                {done ? <Icon name="check" size={13} /> : <span className="loader-pulse" />}
              </span>
              <span className="loader-label">{s.label}{s.key === "retrieve" && step > 1 ? ` · ${count} found` : ""}</span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

// ---- Toast host ----
function ToastHost({ toasts }) {
  return (
    <div className="toast-host">
      {toasts.map((t) => (
        <div key={t.id} className={"toast toast-" + (t.kind || "info")}>
          {t.icon && <Icon name={t.icon} size={15} />}
          <span>{t.text}</span>
        </div>
      ))}
    </div>
  );
}

function useToasts() {
  const [toasts, setToasts] = useState([]);
  const push = useCallback((text, opts = {}) => {
    const id = Math.random().toString(36).slice(2);
    setToasts((t) => [...t, { id, text, ...opts }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), opts.duration || 2600);
  }, []);
  return [toasts, push];
}

Object.assign(window, { Icon, RelevanceMeter, PipelineLoader, ToastHost, useToasts });

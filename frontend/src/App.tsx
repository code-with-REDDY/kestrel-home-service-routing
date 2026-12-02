import { FormEvent, useEffect, useState } from "react";

type TeamCount = { team: string; count: number };
type Metrics = {
  training_requests: number;
  validation_requests: number;
  validation_accuracy: number;
  validation_macro_f1: number;
  auto_route_coverage: number;
  auto_route_count_estimate: number;
  human_review_count_estimate: number;
  teams: TeamCount[];
  transfer_context: {
    first_final_team_differences: number;
    first_final_difference_rate: number;
    requests_with_transfers: number;
    requests_with_transfers_rate: number;
    transfer_events: number;
    policy_transfer_cost_rs: number;
  };
  annual_bot_license_rs: number;
  metrics_scope: string;
};
type Prediction = {
  request_id?: string | null;
  team: string;
  confidence: {
    tier: "high" | "standard" | "review";
    decision_margin: number;
    interpretation: string;
  };
  review_recommended: boolean;
  reasons: { type: string; text: string }[];
};
type HistoryItem = {
  key: string;
  time: string;
  product: string;
  team: string;
  review: boolean;
};
type AuthUser = {
  id: number;
  email: string;
  display_name: string;
  created_at: string;
};

const products = [
  "Air Fryer",
  "Ceiling Fan",
  "Induction Cooktop",
  "Mixer Grinder",
  "Robot Vacuum",
  "Room Heater",
  "Water Purifier"
];
const teamColors: Record<string, string> = {
  Repairs: "#2f6fed",
  Billing: "#8d67db",
  "Product Advice": "#14a58a",
  "Returns & Replacement": "#e58a42",
  "Warranty Claims": "#df627a",
  Consumables: "#49a2bd",
  Installations: "#64748b"
};
const percentage = (value: number) => `${(value * 100).toFixed(1)}%`;
const number = (value: number) => new Intl.NumberFormat("en-IN").format(value);
const rupees = (value: number) => `₹${(value / 100000).toFixed(1)}L`;

export default function App() {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [checkingSession, setCheckingSession] = useState(true);
  const [sessionError, setSessionError] = useState("");

  useEffect(() => {
    let active = true;
    fetch("/auth/me")
      .then(async (response) => {
        if (response.status === 401) return null;
        if (!response.ok) throw new Error("Could not check your sign-in session.");
        const result = (await response.json()) as { user: AuthUser };
        return result.user;
      })
      .then((currentUser) => {
        if (!active) return;
        setUser(currentUser);
        setSessionError("");
      })
      .catch(() => {
        if (!active) return;
        setSessionError("The account service is unavailable. Check that the API is running.");
      })
      .finally(() => {
        if (active) setCheckingSession(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function logout() {
    const response = await fetch("/auth/logout", { method: "POST" });
    if (!response.ok) throw new Error("Could not sign out. Please try again.");
    setUser(null);
  }

  if (checkingSession) {
    return <div className="auth-loading" role="status">Checking your sign-in…</div>;
  }
  if (!user) {
    return (
      <AuthScreen
        initialError={sessionError}
        onAuthenticated={(authenticatedUser) => {
          setUser(authenticatedUser);
          setSessionError("");
        }}
      />
    );
  }
  return <Dashboard user={user} onLogout={logout} />;
}

function AuthScreen({
  initialError,
  onAuthenticated
}: {
  initialError: string;
  onAuthenticated: (user: AuthUser) => void;
}) {
  const [mode, setMode] = useState<"login" | "signup">("login");
  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(initialError);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const response = await fetch(mode === "signup" ? "/auth/signup" : "/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(
          mode === "signup"
            ? { display_name: displayName, email, password }
            : { email, password }
        )
      });
      const result = await response.json();
      if (!response.ok) {
        const validation = Array.isArray(result.details)
          ? result.details.map((item: { message: string }) => item.message).join(" ")
          : "";
        throw new Error(
          validation || result.detail || result.error || "Could not sign in."
        );
      }
      onAuthenticated(result.user as AuthUser);
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "The account request failed. Please try again."
      );
    } finally {
      setBusy(false);
    }
  }

  function changeMode(nextMode: "login" | "signup") {
    setMode(nextMode);
    setError("");
    setPassword("");
  }

  return (
    <main className="auth-page">
      <section className="auth-card" aria-labelledby="auth-title">
        <div className="auth-brand">
          <div className="brand-mark">K</div>
          <div><strong>Kestrel</strong><span>HOME SERVICE DESK</span></div>
        </div>
        <div className="auth-heading">
          <div className="eyebrow">SERVICE ROUTING WORKSPACE</div>
          <h1 id="auth-title">{mode === "login" ? "Welcome back" : "Create your account"}</h1>
          <p>
            {mode === "login"
              ? "Sign in to continue to the service desk."
              : "Set up an account to access the local routing workspace."}
          </p>
        </div>
        <div className="auth-tabs" role="tablist" aria-label="Account options">
          <button
            type="button"
            role="tab"
            aria-selected={mode === "login"}
            className={mode === "login" ? "auth-tab active" : "auth-tab"}
            onClick={() => changeMode("login")}
          >
            Sign in
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode === "signup"}
            className={mode === "signup" ? "auth-tab active" : "auth-tab"}
            onClick={() => changeMode("signup")}
          >
            Sign up
          </button>
        </div>
        {error && <div className="error-banner auth-error" role="alert">{error}</div>}
        <form className="auth-form" onSubmit={submit}>
          {mode === "signup" && (
            <label>
              Name
              <input
                autoComplete="name"
                maxLength={80}
                minLength={1}
                onChange={(event) => setDisplayName(event.target.value)}
                required
                value={displayName}
              />
            </label>
          )}
          <label>
            Work email
            <input
              autoComplete="email"
              onChange={(event) => setEmail(event.target.value)}
              required
              type="email"
              value={email}
            />
          </label>
          <label>
            Password
            <input
              autoComplete={mode === "signup" ? "new-password" : "current-password"}
              maxLength={128}
              minLength={mode === "signup" ? 12 : 1}
              onChange={(event) => setPassword(event.target.value)}
              required
              type="password"
              value={password}
            />
            {mode === "signup" && (
              <span className="auth-field-hint">Use at least 12 characters.</span>
            )}
          </label>
          <button className="primary-button auth-submit" disabled={busy} type="submit">
            {busy
              ? "Please wait…"
              : mode === "login"
                ? "Sign in"
                : "Create account"}
          </button>
        </form>
        <p className="auth-footnote">Local account storage · no external auth service</p>
      </section>
    </main>
  );
}

function Dashboard({ user, onLogout }: { user: AuthUser; onLogout: () => Promise<void> }) {
  const [tab, setTab] = useState<"overview" | "new" | "history">("overview");
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [apiOnline, setApiOnline] = useState(false);
  const [apiError, setApiError] = useState("");
  const [logoutError, setLogoutError] = useState("");
  const [loggingOut, setLoggingOut] = useState(false);
  const [busy, setBusy] = useState(false);
  const [prediction, setPrediction] = useState<Prediction | null>(null);
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [channel, setChannel] = useState("chat");
  const [product, setProduct] = useState("Water Purifier");
  const [warranty, setWarranty] = useState("in_warranty");
  const [requestText, setRequestText] = useState(
    "Water purifier leaking water from bottom and not working"
  );

  useEffect(() => {
    let active = true;
    Promise.all([
      fetch("/health").then(async (response) => {
        if (!response.ok) throw new Error("Routing API health check failed.");
        return response.json();
      }),
      fetch("/metrics").then(async (response) => {
        if (!response.ok) throw new Error("Could not load validation metrics.");
        return response.json() as Promise<Metrics>;
      })
    ])
      .then(([, data]) => {
        if (!active) return;
        setApiOnline(true);
        setMetrics(data);
        setApiError("");
      })
      .catch(() => {
        if (!active) return;
        setApiOnline(false);
        setApiError(
          "The local routing API is unavailable. Start the backend using the README instructions."
        );
      });
    return () => {
      active = false;
    };
  }, []);

  async function submitRequest(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setApiError("");
    setPrediction(null);
    try {
      const response = await fetch("/predict", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          channel,
          product_family: product,
          warranty_status: warranty,
          request_text: requestText
        })
      });
      const result = await response.json();
      if (!response.ok) {
        const details = Array.isArray(result.details)
          ? result.details.map((item: { message: string }) => item.message).join(" ")
          : result.error;
        throw new Error(details || "The routing request could not be processed.");
      }
      const routed = result as Prediction;
      setPrediction(routed);
      setHistory((items) =>
        [
          {
            key: `${Date.now()}-${Math.random()}`,
            time: new Date().toLocaleTimeString(),
            product,
            team: routed.team,
            review: routed.review_recommended
          },
          ...items
        ].slice(0, 12)
      );
    } catch (error) {
      setApiError(
        error instanceof Error ? error.message : "The routing request failed."
      );
    } finally {
      setBusy(false);
    }
  }

  async function submitLogout() {
    setLoggingOut(true);
    setLogoutError("");
    try {
      await onLogout();
    } catch (error) {
      setLogoutError(
        error instanceof Error ? error.message : "Could not sign out. Please try again."
      );
    } finally {
      setLoggingOut(false);
    }
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">K</div>
          <div>
            <strong>Kestrel</strong>
            <span>HOME SERVICE DESK</span>
          </div>
        </div>
        <div className="nav-caption">WORKSPACE</div>
        <nav aria-label="Main navigation">
          <button className={tab === "overview" ? "nav-item active" : "nav-item"} onClick={() => setTab("overview")}>
            <span className="nav-icon">◫</span> Overview
          </button>
          <button className={tab === "new" ? "nav-item active" : "nav-item"} onClick={() => setTab("new")}>
            <span className="nav-icon">＋</span> New request
          </button>
          <button className={tab === "history" ? "nav-item active" : "nav-item"} onClick={() => setTab("history")}>
            <span className="nav-icon">↺</span> Session history
          </button>
        </nav>
        <div className="sidebar-foot">
          <span className={apiOnline ? "status-dot online" : "status-dot"} />
          <span>{apiOnline ? "Routing API online" : "Connecting to API"}</span>
          <small>Local, no paid API</small>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div className="breadcrumb">Operations <span>/</span> Service routing</div>
          <div className="account-actions">
            <div className="user-chip">
              <span>{user.display_name.split(/\s+/).slice(0, 2).map((part) => part[0]).join("").toUpperCase()}</span>
              {user.display_name}
            </div>
            <button className="logout-button" disabled={loggingOut} onClick={submitLogout} type="button">
              {loggingOut ? "Signing out…" : "Sign out"}
            </button>
          </div>
        </header>

        <section className="page-heading">
          <div>
            <div className="eyebrow">ROUTING INTELLIGENCE</div>
            <h1>{tab === "overview" ? "Service overview" : tab === "new" ? "Route a request" : "Session history"}</h1>
            <p>Decision support for Kestrel Home service requests.</p>
          </div>
          <button className="primary-button" onClick={() => setTab("new")}>＋ <span>New request</span></button>
        </section>

        {logoutError && <div className="error-banner" role="alert">{logoutError}</div>}
        {apiError && <div className="error-banner" role="alert">{apiError}</div>}

        {tab === "overview" && (
          <>
            <div className="scope-note"><span>i</span> Metrics below are historical validation and training data, not live production traffic.</div>
            <section className="metric-grid" aria-label="Model metrics">
              <MetricCard label="CRM training requests" value={metrics ? number(metrics.training_requests) : "—"} detail="Used to fit the local model" icon="▤" />
              <MetricCard label="Exact-match accuracy" value={metrics ? percentage(metrics.validation_accuracy) : "—"} detail={metrics ? `${number(metrics.validation_requests)} request holdout` : "Loading validation"} icon="◎" tone="blue" />
              <MetricCard label="Auto-route coverage" value={metrics ? percentage(metrics.auto_route_coverage) : "—"} detail="Holdout estimate after review guards" icon="↗" tone="green" />
              <MetricCard label="Requests for review" value={metrics ? number(metrics.human_review_count_estimate) : "—"} detail="Estimated in held-out period" icon="◷" tone="amber" />
            </section>

            <section className="content-grid">
              <article className="panel distribution-panel">
                <div className="panel-heading">
                  <div><h2>Training queue mix</h2><p>CRM labels normalized to seven stable teams</p></div>
                  <span className="tag">HISTORICAL</span>
                </div>
                <div className="team-bars">
                  {metrics?.teams.map((item) => {
                    const max = Math.max(...metrics.teams.map((team) => team.count), 1);
                    return (
                      <div className="team-row" key={item.team}>
                        <div className="team-row-label"><span className="team-swatch" style={{ background: teamColors[item.team] }} />{item.team}<b>{number(item.count)}</b></div>
                        <div className="bar-track"><div className="bar-fill" style={{ width: `${(item.count / max) * 100}%`, background: teamColors[item.team] }} /></div>
                      </div>
                    );
                  })}
                </div>
              </article>
              <article className="panel decision-panel">
                <div className="panel-heading">
                  <div><h2>Operational context</h2><p>Recent held-out quarter</p></div>
                  <span className="tag">APR–JUN 2026</span>
                </div>
                <div className="decision-number">{metrics ? percentage(metrics.transfer_context.first_final_difference_rate) : "—"}</div>
                <p className="decision-copy">of requests ended in a different team than the bot's first queue.</p>
                <div className="context-line"><span>Transfer events</span><strong>{metrics ? number(metrics.transfer_context.transfer_events) : "—"}</strong></div>
                <div className="context-line"><span>Policy handling-cost proxy</span><strong>{metrics ? rupees(metrics.transfer_context.policy_transfer_cost_rs) : "—"}</strong></div>
                <div className="context-line"><span>Annual bot licence</span><strong>{metrics ? rupees(metrics.annual_bot_license_rs) : "—"}</strong></div>
                <p className="fine-print">Transfer cost is not claimed as avoidable by this model. Bot-label agreement does not prove first-route correctness.</p>
              </article>
            </section>

            <section className="bottom-grid">
              <article className="panel score-panel">
                <div className="panel-heading"><div><h2>Validation snapshot</h2><p>Chronological CRM holdout</p></div><span className="score-pill">{metrics ? percentage(metrics.validation_macro_f1) : "—"} macro F1</span></div>
                <div className="score-row"><span>Exact-match accuracy</span><strong>{metrics ? percentage(metrics.validation_accuracy) : "—"}</strong></div>
                <div className="score-row"><span>Automatic-route coverage</span><strong>{metrics ? percentage(metrics.auto_route_coverage) : "—"}</strong></div>
                <div className="score-row"><span>Human review estimate</span><strong>{metrics ? percentage(1 - metrics.auto_route_coverage) : "—"}</strong></div>
              </article>
              <article className="review-callout">
                <div className="callout-icon">!</div>
                <div><strong>Use shadow mode before replacing the bot</strong><p>The model learns the bot's initial labels. Audit intended routes, transfers, recontacts, and operating costs before switching over.</p><button className="text-button" onClick={() => setTab("new")}>Try a request <span>→</span></button></div>
              </article>
            </section>
          </>
        )}

        {tab === "new" && (
          <section className="request-layout">
            <article className="panel request-panel">
              <div className="panel-heading"><div><h2>Request details</h2><p>Enter the fields available at service intake.</p></div><span className="tag">ONE REQUEST</span></div>
              <form onSubmit={submitRequest}>
                <div className="field-row">
                  <label>Product family
                    <select value={product} onChange={(event) => setProduct(event.target.value)}>{products.map((item) => <option key={item}>{item}</option>)}</select>
                  </label>
                  <label>Channel
                    <select value={channel} onChange={(event) => setChannel(event.target.value)}>{["chat", "whatsapp", "ivr", "email"].map((item) => <option key={item}>{item}</option>)}</select>
                  </label>
                </div>
                <label>Warranty / Shield status
                  <select value={warranty} onChange={(event) => setWarranty(event.target.value)}>
                    <option value="in_warranty">Standard warranty</option>
                    <option value="shield">Kestrel Shield</option>
                    <option value="out_of_warranty">Out of warranty</option>
                  </select>
                </label>
                <label>Customer request
                  <textarea value={requestText} onChange={(event) => setRequestText(event.target.value)} maxLength={3000} required placeholder="Describe the customer's request..." />
                  <span className="field-hint">Maximum 3,000 characters · Avoid including unnecessary personal details.</span>
                </label>
                <div className="form-footer"><span>Product model and purchase date are not in the supplied intake data.</span><button className="primary-button" type="submit" disabled={busy || !apiOnline}>{busy ? "Routing…" : "Get recommendation →"}</button></div>
              </form>
            </article>
            <article className="panel result-panel">
              <div className="panel-heading"><div><h2>Routing recommendation</h2><p>Model output with employee-readable context</p></div></div>
              {!prediction && <div className="empty-result"><div className="empty-icon">◎</div><strong>Ready when you are</strong><span>Complete the request details to see a suggested team.</span></div>}
              {prediction && <div className="result-content">
                <span className={prediction.review_recommended ? "result-status needs-review" : "result-status"}>{prediction.review_recommended ? "HUMAN REVIEW RECOMMENDED" : "MODEL SUGGESTION"}</span>
                <div className="predicted-team">{prediction.team}</div>
                <div className="confidence-line"><span className={`confidence-dot ${prediction.confidence.tier}`} />{prediction.confidence.tier} confidence tier <span>· margin {prediction.confidence.decision_margin.toFixed(3)}</span></div>
                <p className="fine-print">{prediction.confidence.interpretation}</p>
                {prediction.review_recommended && <div className="review-alert">Check the evidence below before routing. This prediction is not a calibrated probability or a substitute for policy.</div>}
                <h3>Why this suggestion</h3>
                <ul className="reason-list">{prediction.reasons.map((reason, index) => <li key={`${reason.type}-${index}`}>{reason.text}</li>)}</ul>
                <p className="fine-print">Historical-label prediction: the target reflects the bot's initial queue, not necessarily the team that should close the case.</p>
              </div>}
            </article>
          </section>
        )}

        {tab === "history" && (
          <article className="panel history-panel">
            <div className="panel-heading"><div><h2>This session</h2><p>Recent requests handled in this browser session only. Nothing is persisted.</p></div><span className="tag">LOCAL SESSION</span></div>
            {history.length === 0 ? <div className="empty-result"><div className="empty-icon">↺</div><strong>No requests yet</strong><span>Predictions you make appear here until this page is refreshed.</span></div> : (
              <div className="table-wrap"><table><thead><tr><th>Time</th><th>Product family</th><th>Recommended team</th><th>Status</th></tr></thead><tbody>
                {history.map((item) => <tr key={item.key}><td>{item.time}</td><td>{item.product}</td><td><span className="history-team"><i style={{ background: teamColors[item.team] }} />{item.team}</span></td><td><span className={item.review ? "history-state review" : "history-state"}>{item.review ? "Review" : "Suggested"}</span></td></tr>)}
              </tbody></table></div>
            )}
          </article>
        )}

        <footer className="app-footer">Kestrel Home · Local decision-support prototype <span>Validation labels are historical bot queues, not audited outcomes.</span></footer>
      </main>
    </div>
  );
}

function MetricCard({ label, value, detail, icon, tone = "" }: { label: string; value: string; detail: string; icon: string; tone?: string }) {
  return <article className="metric-card"><div className={`metric-icon ${tone}`}>{icon}</div><div className="metric-label">{label}</div><div className="metric-value">{value}</div><div className="metric-detail">{detail}</div></article>;
}

import React, { useState } from "react";
import { createRoot } from "react-dom/client";
import "./app.css";

// The token is kept in memory only: a reload signs you out.
async function api(token, path, options = {}) {
  const res = await fetch(path, {
    ...options,
    headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json", ...options.headers },
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.reason_code || body.error || `request failed (${res.status})`);
  return body;
}

const SourceTag = ({ source }) => (
  <span className={`tag ${source}`}>
    {source === "model" ? "Model judgment" : source === "code" ? "Computed by code" : "Fallback: not a model decision"}
  </span>
);

function Citations({ items }) {
  return (
    <ul className="cites">
      {items.map((c, i) => (
        <li key={i}><strong>{c.ref_id}</strong> <em>“{c.quote}”</em></li>
      ))}
    </ul>
  );
}

function Confirm({ token, result }) {
  const [action, setAction] = useState("confirm");
  const [outcome, setOutcome] = useState(result.draft.outcome);
  const [reason, setReason] = useState("");
  const [message, setMessage] = useState("");
  const [requestId] = useState(() => `confirm-${crypto.randomUUID()}`);

  async function submit(e) {
    e.preventDefault();
    try {
      await api(token, `/claims/${result.claim_id}/confirmation`, {
        method: "POST",
        body: JSON.stringify({
          request_id: requestId, draft_version: result.draft_version, action,
          final_outcome: action === "confirm" ? result.draft.outcome : outcome, reason: reason || null,
        }),
      });
      setMessage("Recorded.");
    } catch (err) { setMessage(err.message); }
  }

  return (
    <form onSubmit={submit} className="card">
      <h3>Your decision</h3>
      <label>Action
        <select value={action} onChange={(e) => setAction(e.target.value)}>
          <option value="confirm">Confirm the recommendation</option>
          <option value="change">Change the outcome</option>
          <option value="reject">Reject the recommendation</option>
        </select>
      </label>
      {action !== "confirm" && (
        <>
          <label>Final outcome
            <select value={outcome} onChange={(e) => setOutcome(e.target.value)}>
              {["approve", "deny", "flag", "route"].map((o) => <option key={o}>{o}</option>)}
            </select>
          </label>
          <label>Reason (required)
            <textarea required value={reason} onChange={(e) => setReason(e.target.value)} />
          </label>
        </>
      )}
      <button>Record</button> <span role="status">{message}</span>
    </form>
  );
}

function App() {
  const [token, setToken] = useState("");
  const [claims, setClaims] = useState(null);
  const [claim, setClaim] = useState(null);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function run(fn) {
    setError(""); setBusy(true);
    try { await fn(); } catch (e) { setError(e.message); }
    setBusy(false);
  }
  const signIn = (e) => { e.preventDefault(); run(async () => setClaims((await api(token, "/claims")).claims)); };
  const open = (id) => run(async () => {
    setResult(null); setClaim(null);
    const [detail, docs] = await Promise.all([api(token, `/claims/${id}`), api(token, `/claims/${id}/documents`)]);
    const texts = await Promise.all(docs.documents.map((d) => api(token, `/claims/${id}/documents/${d.document_id}`)));
    setClaim({ ...detail, documents: texts });
  });
  const recommend = () => run(async () =>
    setResult(await api(token, `/claims/${claim.claim.claim_id}/recommendation`, { method: "POST" })));

  if (!claims) {
    return (
      <main>
        <h1>ClaimSense</h1>
        <form onSubmit={signIn} className="card">
          <label>Access token
            <input type="password" required value={token} onChange={(e) => setToken(e.target.value.trim())} />
          </label>
          <button disabled={busy}>Sign in</button>
          {error && <p role="alert">{error}</p>}
        </form>
      </main>
    );
  }

  return (
    <main>
      <h1>ClaimSense</h1>
      <p>The system recommends. You decide. Synthetic data only.</p>
      <label>Claim
        <select defaultValue="" onChange={(e) => open(e.target.value)}>
          <option value="" disabled>Choose one of your {claims.length} claims</option>
          {claims.map((c) => <option key={c}>{c}</option>)}
        </select>
      </label>
      {error && <p role="alert">{error}</p>}
      {busy && <p>Working…</p>}
      {claim && (
        <section className="card">
          <h2>{claim.claim.claim_id}</h2>
          <p>{claim.claim.narrative}</p>
          <p><SourceTag source="code" /> Loss {claim.period.loss_date}; term {claim.period.term_start} to {claim.period.term_end};
            {claim.period.within_term ? " inside the term." : ` outside the term by ${claim.period.days_outside_term} days.`}
            {" "}Estimate {claim.money.repair_estimate ?? "none"}; payable after excess {claim.money.payable_after_excess ?? "n/a"}.</p>
          {claim.documents.map((d) => (
            <details key={d.document_id}><summary>{d.kind} · {d.document_id}</summary><pre>{d.text}</pre></details>
          ))}
          <button onClick={recommend} disabled={busy}>Get recommendation</button>
        </section>
      )}
      {result && (
        <>
          <section className="card">
            <h2>Recommendation: {result.draft.outcome.toUpperCase()}</h2>
            <p><SourceTag source={result.draft.decision_source} /> Pending your confirmation.</p>
            <p>{result.draft.reasoning}</p>
            {result.reader?.suspicious_instructions_found.length > 0 && (
              <p role="alert">Suspicious instructions in the file: {result.reader.suspicious_instructions_found.join(" | ")}</p>
            )}
            <h3>Evidence</h3>
            <Citations items={result.draft.citations} />
            <p>Clauses retrieved: {result.retrieved_clause_ids.join(", ") || "none"}</p>
          </section>
          <Confirm key={result.request_id} token={token} result={result} />
        </>
      )}
    </main>
  );
}

createRoot(document.getElementById("root")).render(<App />);

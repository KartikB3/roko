"use client";

import { useCallback, useEffect, useState } from "react";
import { apiBase } from "@/lib/api";
import CheckStats from "@/components/CheckStats";

// Proof from real use: what happened on Roko's calls, counted by the server, failures included.

type Stats = {
  since: string | null;
  calls: { total: number; phone: number; web: number; help: number; ends: Record<string, number> };
  situations: Record<string, number>;
  office: { placed: number; answered: number; usable: number; unclear: number; no_answer: number; phone: number; browser: number;
            joined: number; blocked_lines: number; answered_pct: number | null; usable_pct: number | null };
  verdicts: Record<string, number>;
  reply_ms: { n: number; median: number | null; p90: number | null; phone_n: number; phone_median: number | null };
  failures: { at: string; what: string; why: string }[];
  note: string;
};

const VERDICT: Record<string, string> = {
  no: "No such bill or message (fake)", yes: "Yes, it's real", need_person: "Will only speak to the person",
  promised: "Promised a date", refused: "Refused", paid: "Says it's paid", unclear: "No clear answer", no_answer: "No answer",
};
const SITUATION: Record<string, string> = { is_this_real: "Is this real?", owe_me: "Money owed", threatened: "Threatened", money_gone: "Money gone", unknown: "Situation not identified" };

function sec(ms: number | null) {
  return ms == null ? "–" : `${(ms / 1000).toFixed(1)} s`;
}

export default function ProofPage() {
  const [since, setSince] = useState("");
  const [s, setS] = useState<Stats | null>(null);
  const [err, setErr] = useState(false);
  const load = useCallback(() => {
    fetch(`${apiBase()}/api/stats${since ? `?since=${since}` : ""}`, { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then((d) => { setS(d); setErr(false); })
      .catch(() => setErr(true));
  }, [since]);
  useEffect(() => { load(); const id = setInterval(load, 10000); return () => clearInterval(id); }, [load]);

  const o = s?.office;
  return (
    <main className="landing">
      <h1>What happened on real calls</h1>
      <section className="card proof-history">
        <h3>Every real phone call so far (from Twilio&apos;s own call log)</h3>
        <p className="muted small">Twilio, our phone provider, keeps its own record of every call, which we can&apos;t edit or reset. As of 13 Dec, 14:30 IST.</p>
        <div className="tiles">
          <div className="tile"><div className="big">37</div><div>real phone calls completed</div><div className="muted small">11–13 Dec: people rung by Roko, and the bank, family and employer calls it placed</div></div>
          <div className="tile"><div className="big">52 min</div><div>talked on real phones</div><div className="muted small">Twilio&apos;s billed duration, all calls</div></div>
          <div className="tile"><div className="big">33</div><div>answered and talked</div><div className="muted small">20 seconds or longer</div></div>
          <div className="tile"><div className="big">2</div><div>missed calls rung back</div><div className="muted small">refused unanswered, nobody billed</div></div>
        </div>
        <h3>Tested before every change</h3>
        <ul className="plain">
          <li><b>508</b> automated tests (Twilio and models faked)</li>
          <li><b>23 of 23</b> off-script conversations end without a dead end</li>
          <li><b>39 of 39</b> known scams caught and <b>0 of 33</b> genuine messages called a scam, including near misses</li>
          <li>Held-out set, scored before the rules saw it: <b>22 of 24</b> scams caught, <b>2 of 16</b> genuine wrongly flagged (both since fixed)</li>
        </ul>
        <p className="muted small">These calls were by the team, family and friends testing Roko; no outside users yet.</p>
      </section>
      <h2 className="since-head">Since the server last restarted</h2>
      <p className="lede">Counted live by the server from every call{s?.since ? ` since ${s.since}` : ""}, failures included. It starts again at each update, so it&apos;s smaller than the log above. No names, numbers or stories are shown.</p>
      <label className="since">Count from <input type="date" value={since} onChange={(e) => setSince(e.target.value)} /></label>
      {err ? <div className="note warn">The voice server isn&apos;t reachable.</div> : null}
      {s && o ? (
        <>
          <div className="tiles">
            <div className="tile"><div className="big">{s.calls.total}</div><div>calls to Roko</div><div className="muted small">{s.calls.phone} on real phones · {s.calls.web} in a browser</div></div>
            <div className="tile"><div className="big">{o.placed}</div><div>calls Roko made</div><div className="muted small">{o.phone} to real phones · {o.browser} to the office page</div></div>
            <div className="tile"><div className="big">{o.answered_pct ?? "–"}{o.answered_pct != null ? "%" : ""}</div><div>picked up and talked</div><div className="muted small">{o.answered} of {o.placed}</div></div>
            <div className="tile"><div className="big">{o.usable_pct ?? "–"}{o.usable_pct != null ? "%" : ""}</div><div>gave a clear answer</div><div className="muted small">{o.usable} of {o.answered} who talked</div></div>
            <div className="tile"><div className="big">{sec(s.reply_ms.phone_n ? s.reply_ms.phone_median : s.reply_ms.median)}</div><div>median reply time</div><div className="muted small">{s.reply_ms.phone_n ? `${s.reply_ms.phone_n} phone turns` : `${s.reply_ms.n} turns, browser`} · 90% under {sec(s.reply_ms.p90)}</div></div>
            <div className="tile"><div className="big">{o.blocked_lines}</div><div>lines stopped by the code check</div><div className="muted small">{o.joined} calls joined to family or an office</div></div>
          </div>
          <div className="two-col">
            <section className="card">
              <h3>What the offices said</h3>
              {Object.keys(s.verdicts).length ? (
                <ul className="plain">{Object.entries(s.verdicts).sort((a, b) => b[1] - a[1]).map(([k, n]) => <li key={k}><b>{n}</b> {VERDICT[k] || k}</li>)}</ul>
              ) : <p className="muted">No calls out yet.</p>}
              <h3>Why people called</h3>
              <ul className="plain">{Object.entries(s.situations).map(([k, n]) => <li key={k}><b>{n}</b> {SITUATION[k] || k}</li>)}</ul>
            </section>
            <section className="card">
              <h3>Every failure</h3>
              {s.failures.length ? (
                <ul className="plain failures">{s.failures.map((f, i) => <li key={i}><span className="muted small">{f.at?.replace("T", " ").slice(0, 16)}</span> {f.what} <span className="muted">({f.why})</span></li>)}</ul>
              ) : <p className="muted">None recorded.</p>}
            </section>
          </div>
          <p className="muted small">{s.note} Reply time runs from the end of the caller&apos;s speech to Roko&apos;s voice being ready: speech-to-text, understanding, the decision and voice synthesis.</p>
        </>
      ) : null}
      <CheckStats />
    </main>
  );
}

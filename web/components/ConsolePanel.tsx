"use client";

import { useEffect, useRef } from "react";
import type { CallState, Field } from "@/lib/reducer";
import { BANK_NAMES, END_REASON, FIELD_ORDER, fmtClock, langLabel } from "@/lib/reducer";

interface Props {
  s: CallState;
  now: Date;             // the moment shown: real time for live calls, replay time for replays
  label?: string;        // "Replay of a real call…", "Scripted simulation…"
  onTakeover?: () => void;
  exportHref?: string;
}

const STATUS_TEXT: Record<string, string> = { missing: "Missing", heard: "Heard", confirmed: "Confirmed", unverified: "Unverified" };

export default function ConsolePanel({ s, now, label, onTakeover, exportHref }: Props) {
  const trRef = useRef<HTMLDivElement>(null);
  const decRef = useRef<HTMLDivElement>(null);
  useEffect(() => { trRef.current?.scrollTo({ top: trRef.current.scrollHeight, behavior: "smooth" }); }, [s.transcript.length]);
  useEffect(() => { decRef.current?.scrollTo({ top: decRef.current.scrollHeight, behavior: "smooth" }); }, [s.decisions.length]);

  const filed = (s.ticket?.status === "lien_requested" || s.ticket?.status === "registered") && s.ticket.ack_no;
  const noHold = s.ticket?.status === "registered";
  const handoff = s.flags.find((f) => f.kind === "handoff");
  const flags = dedupeFlags(s.flags);

  return (
    <div className="console">
      <div className="console-top">
        <div className="console-title">
          <span className="dot-live" data-on={!s.ended && s.state !== "IDLE"} />
          Officer console
          {s.callId ? <span className="muted"> · {s.callId}</span> : null}
        </div>
        {label ? <div className="console-label">{label}</div> : null}
      </div>

      <div className="strip">
        <Metric k="Time to answer" v={s.metrics.time_to_answer !== undefined ? `${s.metrics.time_to_answer.toFixed(1)} s` : "—"} />
        <Metric k="Time to file" v={s.metrics.time_to_file !== undefined ? fmtClock(s.metrics.time_to_file) : "—"} accent={!!filed} />
        <Metric k="Re-asks" v={String(s.metrics.reasks ?? 0)} />
        <Metric k="Language" v={langLabel(s.language)} />
        <Metric k="Understanding" v={providerName(s.latency?.nlu || s.providers.nlu)} />
        <Metric k="Step" v={stepName(s.state)} />
      </div>

      <div className="grid2">
        <section className="card">
          <h3>Complaint</h3>
          <div className="fields">
            {FIELD_ORDER.map(({ key, label, optional }) => <FieldRow key={key} label={label} f={s.fields[key]} optional={optional} />)}
          </div>
          {flags.length ? (
            <div className="flags">
              {flags.map((f, i) => <span key={i} className={`flag flag-${f.kind}`}>{flagText(f)}</span>)}
            </div>
          ) : null}
        </section>

        <div className="stack">
          <GoldenHour s={s} now={now} />
          <BankMatch s={s} />
          {s.registry ? (
            <section className="card registry">
              <div className="registry-badge">Scammer list</div>
              <div className="registry-id">{s.registry.identifier}</div>
              <div className="registry-n">
                Reported <b>{s.registry.reports_last_hour + (filed ? 1 : 0)} times</b> in the last hour
              </div>
              <div className="sim">Simulated registry</div>
            </section>
          ) : null}
        </div>
      </div>

      <section className={`filing ${filed ? "done" : handoff ? "handoff" : s.ticket ? "busy" : ""}`}>
        {filed ? (
          <>
            <div className="filing-k">{noHold
              ? "Complaint registered · no hold: the bank didn't confirm this payment, so an officer checks it first"
              : `Freeze request filed · hold requested${s.ticket?.banks?.length ? ` at ${s.ticket.banks.map((b) => BANK_NAMES[b] || b).join(" and ")}` : ""}`}</div>
            <div className="filing-ack">{groupAck(s.ticket!.ack_no!)}</div>
            <div className="filing-sub">Acknowledgement number · SMS sent to the caller · Simulated ticket system</div>
          </>
        ) : handoff ? (
          <>
            <div className="filing-k">Handed to an officer</div>
            <div className="filing-sub">Reason: {String(handoff.reason || "").replace(/_/g, " ")} · full summary attached, caller repeats nothing</div>
          </>
        ) : s.ticket ? (
          <div className="filing-k">Submitting to the ticket system…</div>
        ) : s.ended ? (
          <div className="filing-k">{END_REASON[s.ended.reason] || s.ended.reason}</div>
        ) : (
          <div className="filing-k muted">{s.state === "CONSENT" ? "Waiting for the caller's spoken consent" : "Not filed yet: collecting the minimum facts"}</div>
        )}
        {s.ticket?.summary_en ? <div className="filing-sum">{s.ticket.summary_en}</div> : null}
      </section>

      <div className="grid2 bottom">
        <section className="card">
          <h3>Transcript <span className="muted">with English for the officer</span></h3>
          <div className="transcript" ref={trRef}>
            {s.transcript.map((l) => (
              <div key={l.seq} className={`tr ${l.who}`}>
                <span className="tr-t">{fmtClock(l.t)}</span>
                <span className="tr-who">{l.who === "roko" ? "Roko" : "Caller"}</span>
                <span className="tr-text">
                  {l.text}
                  {l.redacted ? <em className="redacted"> (code removed)</em> : null}
                  {l.gloss ? <span className="tr-gloss">{l.gloss}</span> : null}
                </span>
              </div>
            ))}
          </div>
        </section>
        <section className="card">
          <h3>Decision log <span className="muted">code decides every step</span></h3>
          <div className="decisions" ref={decRef}>
            {s.decisions.map((d, i) => (
              <div key={i} className="dec"><span className="tr-t">{fmtClock(d.t)}</span>{d.text}</div>
            ))}
          </div>
        </section>
      </div>

      {(onTakeover || exportHref) ? (
        <div className="console-actions">
          {onTakeover ? <button className="btn" onClick={onTakeover} disabled={!!s.ended}>Take over</button> : null}
          {exportHref ? <a className="btn ghost" href={exportHref}>Export case</a> : null}
        </div>
      ) : null}
    </div>
  );
}

function Metric({ k, v, accent }: { k: string; v: string; accent?: boolean }) {
  return (
    <div className={`metric ${accent ? "accent" : ""}`}>
      <div className="metric-v">{v}</div>
      <div className="metric-k">{k}</div>
    </div>
  );
}

function FieldRow({ label, f, optional }: { label: string; f: Field; optional?: boolean }) {
  const status = f?.status || "missing";
  const cls = status === "missing" && optional ? "optional" : status;
  return (
    <div className={`field st-${cls}`}>
      <div className="field-k">{label}</div>
      <div className="field-v">{f?.display || (f?.value != null ? String(f.value) : "—")}</div>
      <div className="field-s">{cls === "optional" ? "Optional" : STATUS_TEXT[status]}</div>
    </div>
  );
}

function GoldenHour({ s, now }: { s: CallState; now: Date }) {
  const v = s.fields.fraud_time?.value as string | null;
  const at = v ? new Date(v) : null;
  const mins = at ? Math.max(0, (now.getTime() - at.getTime()) / 60000) : null;
  const left = mins === null ? null : Math.max(0, 60 - mins);
  const frac = mins === null ? 0 : Math.min(1, mins / 60);
  const R = 34;
  const C = 2 * Math.PI * R;
  const tone = left === null ? "idle" : left > 30 ? "ok" : left > 10 ? "warn" : "late";
  return (
    <section className="card golden">
      <svg width="88" height="88" viewBox="0 0 88 88" className={`ring ring-${tone}`}>
        <circle cx="44" cy="44" r={R} className="ring-bg" />
        <circle cx="44" cy="44" r={R} className="ring-fg" strokeDasharray={`${C * frac} ${C}`} transform="rotate(-90 44 44)" />
        <text x="44" y="42" textAnchor="middle" className="ring-n">{left === null ? "—" : Math.floor(left)}</text>
        <text x="44" y="58" textAnchor="middle" className="ring-u">{left === null ? "" : "min left"}</text>
      </svg>
      <div>
        <h3>Golden hour</h3>
        <div className="muted small">
          {mins === null ? "Starts from the time of the debit" : `Debit was ${Math.floor(mins)} min ago. Banks can still hold money reported fast.`}
        </div>
      </div>
    </section>
  );
}

function BankMatch({ s }: { s: CallState }) {
  const m = s.match;
  const c = m?.candidate;
  return (
    <section className={`card match match-${m?.status || "idle"}`}>
      <h3>Bank match <span className="muted">registered mobile + amount + time</span></h3>
      {!m ? <div className="muted small">Runs once amount, time and bank are known.</div> : null}
      {m?.status === "searching" ? <div className="small">Asking the bank for the debit…</div> : null}
      {m?.status === "none" ? <div className="small">No match yet: falling back to the UTR from the bank's SMS.</div> : null}
      {m?.status === "rejected" ? <div className="small">Caller didn't confirm: using the UTR instead.</div> : null}
      {c && (m?.status === "found" || m?.status === "confirmed") ? (
        <div className="txn">
          <div className="txn-amt">₹{c.amount_inr.toLocaleString("en-IN")}</div>
          <div className="txn-row"><span>To</span><b>{c.beneficiary}</b></div>
          <div className="txn-row"><span>At</span><b>{c.at.slice(11, 16)}</b></div>
          <div className="txn-row"><span>UTR</span><b>{c.ref}</b></div>
          <div className={`txn-st ${m.status}`}>{m.status === "confirmed" ? "Caller confirmed: one “haan” replaced 12 digits" : "Waiting for the caller's yes"}</div>
        </div>
      ) : null}
      <div className="sim">Simulated bank lookup</div>
    </section>
  );
}

function dedupeFlags(flags: CallState["flags"]) {
  const seen = new Set<string>();
  return flags.filter((f) => (seen.has(f.kind) ? false : (seen.add(f.kind), true)));
}

function flagText(f: { kind: string; [k: string]: any }) {
  switch (f.kind) {
    case "ongoing_contact": return "Scammer still in contact: told to hang up";
    case "sensitive": return `${String(f.what || "OTP").toUpperCase()} stopped and removed`;
    case "distress": return "Caller distressed: slower voice";
    case "handoff": return "Officer handoff";
    default: return f.kind;
  }
}

function providerName(p?: string) {
  return ({ haiku: "Claude Haiku", gemini: "Gemini", rules: "Rules (no key)" } as Record<string, string>)[p || ""] || "—";
}

function stepName(st: string) {
  return ({ IDLE: "Waiting", GREET: "Greeting", STORY: "Listening", SAFETY: "Safety check", ASK: "Asking", CONFIRM: "Confirming",
    CONSENT: "Consent", FIX: "Fixing a detail", FILE: "Filing", ACK: "Filed", HANDOFF: "Handoff", END: "Ended" } as Record<string, string>)[st] || st;
}

function groupAck(a: string) {
  return a.replace(/(\d{4})(?=\d)/g, "$1 ");
}

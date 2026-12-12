"use client";

import LiabilityClock from "@/components/LiabilityClock";
import { useEffect, useRef } from "react";
import type { CallState, OfficeView } from "@/lib/reducer";

// The person's side of a v2 case: what Roko plans to do and won't do, the call it places
// (live transcript, both sides), the answer, and what happens next.

interface Props {
  s: CallState;
  caseData?: any;                 // polled case, newest wins over the event stream
  liveCalls?: any[];              // polled office calls still running (follow-ups)
  onApprove?: () => void;
  onDecline?: () => void;
  onAdvance?: () => void;
  advancing?: boolean;
  officeHint?: React.ReactNode;
}

const SITUATION: Record<string, string> = {
  is_this_real: "Is this real?",
  owe_me: "Money owed",
  threatened: "Threatened",
  money_gone: "Money already gone",
  unknown: "Listening",
};

const STATUS: Record<string, string> = {
  intake: "Listening",
  awaiting_approval: "Waiting for your yes",
  calling: "Calling now",
  answered: "Answered",
  chasing: "Following up",
  closed: "Closed",
};

export default function CasePanel({ s, caseData, liveCalls, onApprove, onDecline, onAdvance, advancing, officeHint }: Props) {
  const c = caseData || s.caseInfo;
  const plan = c?.plan || s.plan;
  const lastCall = c?.calls?.length ? c.calls[c.calls.length - 1] : null;
  const office = pickOffice(s.office, liveCalls, lastCall);
  const verdict = office?.verdict || c?.verdict;
  const linesRef = useRef<HTMLDivElement>(null);
  useEffect(() => { linesRef.current?.scrollTo({ top: linesRef.current.scrollHeight, behavior: "smooth" }); }, [office?.lines.length]);

  if (!c && !s.situation) {
    return (
      <div className="console">
        <div className="console-top"><div className="console-title">Your case</div></div>
        <section className="card">
          <h3>What Roko does</h3>
          <ol className="mini-steps">
            <li><b>You tell it what happened</b>, in Hindi, Marathi, Kannada, Telugu, English or a mix.</li>
            <li><b>It shows you the plan</b>: which office, which official number and where that number was checked, the one question it will ask, and what it will never say. Nothing is dialled until you say yes.</li>
            <li><b>It calls, as an AI</b>, asks that one question, and brings back the answer.</li>
            <li><b>It keeps going</b>: chases a promised date, drafts the free complaint, or calls family when you are threatened.</li>
          </ol>
        </section>
      </div>
    );
  }

  const awaiting = c?.status === "awaiting_approval" && !s.ended;
  const flagged = s.flags.find((f) => f.kind === "scam_number");
  const scam: string | null = flagged?.number
    ? spaced(flagged.number)
    : c?.details?.message_number && c.details.message_number_official === false ? spaced(c.details.message_number) : null;

  return (
    <div className="console">
      <div className="console-top">
        <div className="console-title">
          <span className="dot-live" data-on={!s.ended} /> Your case
          {c?.id ? <span className="muted"> · {c.id}</span> : null}
        </div>
        <div className="pills">
          {c?.situation ? <span className="pill">{SITUATION[c.situation] || c.situation}</span> : null}
          {c?.status ? <span className={`pill st-${c.status}`}>{STATUS[c.status] || c.status}</span> : null}
          {c?.clock_offset_days ? <span className="pill warn">Demo clock +{c.clock_offset_days} days</span> : null}
        </div>
      </div>

      {plan ? (
        <section className={`card plan ${awaiting ? "attn" : ""}`}>
          <h3>The plan {plan.approved_at ? <span className="ok-tag">approved</span> : <span className="muted">needs your yes</span>}</h3>
          <div className="plan-grid">
            {scam ? (<>
              <div className="k">Not this</div>
              <div className="scam-number"><s>{scam}</s> <span className="bad-tag">from the message · not {plan.office_name}&apos;s number · never dialled</span></div>
            </>) : null}
            <div className="k">Calls</div>
            <div><b>{plan.office_name}</b> on <b>{plan.number_display}</b>{scam ? <span className="ok-tag">official</span> : null}</div>
            {plan.source ? (<>
              <div className="k">Number from</div>
              <div><a href={plan.source} target="_blank" rel="noreferrer">{host(plan.source)}</a>{plan.checked ? <span className="muted">, checked {plan.checked}</span> : null}</div>
            </>) : (<>
              <div className="k">Number from</div>
              <div>you, on this call</div>
            </>)}
            <div className="k">Asks only</div>
            <div>
              <div className="q">{cap(plan.question_local || plan.question_en)}</div>
              {plan.question_local && plan.question_local !== plan.question_en ? <div className="gloss">{cap(plan.question_en)}</div> : null}
            </div>
            <div className="k">Says about you</div>
            <div>{sharedText(plan)}</div>
            <div className="k">Never</div>
            <div className="never">pays or agrees to anything · shares an OTP, PIN or ID · dials 112 or 1930 · pretends to be a person</div>
          </div>
          {awaiting && (onApprove || onDecline) ? (
            <div className="plan-actions">
              {onApprove ? <button className="btn primary" onClick={onApprove}>Yes, call them</button> : null}
              {onDecline ? <button className="btn" onClick={onDecline}>Don&apos;t call</button> : null}
              <span className="small muted">or just say “haan” / “yes”</span>
            </div>
          ) : null}
        </section>
      ) : null}

      {office ? (
        <section className="card office-card">
          <h3>
            Roko ↔ {office.office || plan?.office_name}
            <span className={`pill call-${office.state.toLowerCase()}`}>{callState(office.state)}</span>
            {office.blocked ? <span className="pill warn">{office.blocked} line{office.blocked > 1 ? "s" : ""} blocked by the safety check</span> : null}
          </h3>
          {office.state === "RINGING" && office.join ? (
            <div className="note">
              Ringing the demo office. {officeHint}{" "}
              <a href={office.join} target="_blank" rel="noreferrer">Open the office side</a> on any phone or tab to answer as {office.office || "the office"}.
            </div>
          ) : null}
          <div className="olines" ref={linesRef}>
            {office.lines.map((l, i) => (
              <div key={i} className={`oline ${l.who}`}>
                <div className="who">{l.who === "roko" ? "Roko (AI)" : office.office || "Office"}</div>
                <div className="txt">{l.text}</div>
                {l.gloss ? <div className="gloss">{l.gloss}</div> : null}
                {l.who === "office" && l.answer && l.answer !== "unclear" ? <div className="heard">Code read this as: <b>{answerName(l.answer, office.purpose)}</b></div> : null}
              </div>
            ))}
            {office.lines.length === 0 ? <div className="muted small">Waiting for them to pick up…</div> : null}
          </div>
        </section>
      ) : null}

      {verdict && verdict.answer ? (
        <section className={`card verdict v-${tone(verdict, plan?.purpose || office?.purpose)}`}>
          <h3>The answer</h3>
          <div className="verdict-main">{verdictText(verdict, plan?.purpose || office?.purpose)}</div>
          <div className="small muted">
            {verdict.known ? "Known answer from an official advisory; no call needed." : `From ${verdict.office || plan?.office_name}${verdict.at ? `, ${verdict.at.replace("T", " ")}` : ""}${verdict.heard_by ? ` · read by ${verdict.heard_by === "rules" ? "code" : `${verdict.heard_by}, checked by code`}` : ""}`}
            {verdict.reference ? ` · reference ${verdict.reference}` : ""}
          </div>
        </section>
      ) : null}

      {c?.situation === "owe_me" && (c?.next_action_at || c?.claim_draft) ? (
        <section className="card">
          <h3>Next</h3>
          {c.next_action_at ? <p>Roko asks again on <b>{c.next_action_at}</b> if the money hasn&apos;t come.</p> : null}
          {onAdvance && c.status === "chasing" && c.next_action_at ? (
            <button className="btn" onClick={onAdvance} disabled={advancing}>⏩ Jump to {c.next_action_at} (demo clock)</button>
          ) : null}
          {c.claim_draft ? (
            <div className="claim">
              <div className="small muted">Free claim, ready to file on samadhan.labour.gov.in or at a Common Service Centre</div>
              <pre>{c.claim_draft}</pre>
              <button className="btn ghost" onClick={() => navigator.clipboard?.writeText(c.claim_draft).catch(() => {})}>Copy</button>
            </div>
          ) : null}
        </section>
      ) : null}

      {s.bridge ? (
        <section className="card callback">
          <h3>📞 One call now: you and the {s.bridge.with}</h3>
          <p>Roko joined the two phone calls and stepped out. It doesn&apos;t listen or speak on the joined call.</p>
        </section>
      ) : null}

      {c?.details?.complaint ? (
        <section className="card complaint">
          <h3>For 1930 or cybercrime.gov.in</h3>
          <p className="small muted">Roko never dials 1930. Call it yourself, or file at <a href="https://cybercrime.gov.in" target="_blank" rel="noreferrer">cybercrime.gov.in</a>, and read or paste this:</p>
          <p className="complaint-text">{c.details.complaint}</p>
          <button type="button" className="btn" onClick={() => navigator.clipboard?.writeText(c.details.complaint)}>Copy the complaint</button>
        </section>
      ) : null}

      {c?.details?.liability ? (
        <section className="card complaint">
          <h3>Your RBI liability clock</h3>
          <LiabilityClock l={c.details.liability} />
          {c.details.dispute_letter ? (
            <details className="draft">
              <summary>Letter to your bank (send today)</summary>
              <pre className="complaint-text">{c.details.dispute_letter}</pre>
              <button type="button" className="btn" onClick={() => navigator.clipboard?.writeText(c.details.dispute_letter)}>Copy the letter</button>
            </details>
          ) : null}
          {c.details.ombudsman ? (
            <details className="draft">
              <summary>RBI Ombudsman complaint (only if the bank doesn&apos;t resolve it in 30 days)</summary>
              <pre className="complaint-text">{c.details.ombudsman}</pre>
              <button type="button" className="btn" onClick={() => navigator.clipboard?.writeText(c.details.ombudsman)}>Copy the complaint</button>
            </details>
          ) : null}
        </section>
      ) : null}

      {c?.details?.callback || s.callback ? (
        <section className="card callback">
          <h3>📞 Roko called you back</h3>
          <p>{(c?.details?.callback || s.callback).text}</p>
        </section>
      ) : null}

      {c?.timeline?.length ? (
        <section className="card">
          <h3>Timeline</h3>
          <ul className="timeline">
            {c.timeline.slice(-12).map((t: any, i: number) => <li key={i}><span className="muted">{t.at.slice(5).replace("T", " ")}</span> {t.text}</li>)}
          </ul>
        </section>
      ) : null}
    </div>
  );
}

function pickOffice(fromEvents: OfficeView | null, live?: any[], last?: any): OfficeView | null {
  // A follow-up call (placed after this page's call ended) only shows up in the polled case.
  const l = live && live.length ? live[live.length - 1] : (last && (!fromEvents || last.id !== fromEvents.id) ? last : null);
  if (l && (!fromEvents || fromEvents.id !== l.id)) {
    return {
      id: l.id, office: l.office, number: l.number, purpose: l.purpose, state: l.state, join: l.join || undefined,
      lines: (l.transcript || []).map((t: any) => ({ who: t.who, text: t.text, gloss: t.gloss, key: t.key, answer: t.answer })),
      verdict: l.verdict, blocked: l.blocked || 0,
    };
  }
  return fromEvents;
}

function host(u: string): string {
  try { return new URL(u).host.replace(/^www\./, ""); } catch { return u; }
}

function cap(t: string): string {
  return t ? t[0].toUpperCase() + t.slice(1) : t;
}

function sharedText(plan: any): string {
  const parts: string[] = [];
  parts.push(plan.first_name ? `that Roko is an AI calling for ${plan.first_name}` : "that Roko is an AI calling for you");
  const f = plan.facts || {};
  if (f.consumer_number) parts.push(`consumer number ${f.consumer_number}`);
  if (f.account_last4) parts.push(`account ending ${f.account_last4}`);
  if (f.tracking_number) parts.push(`tracking number ${f.tracking_number}`);
  if (plan.purpose === "fraud") {
    if (f.amount_inr) parts.push(`a payment of ₹${Number(f.amount_inr).toLocaleString("en-IN")} you didn't make${f.when ? `, at ${f.when}` : ""}`);
    parts.push("then Roko joins you into the call");
    return parts.join(" · ");
  }
  if (f.amount_inr) parts.push(`₹${Number(f.amount_inr).toLocaleString("en-IN")} owed${f.month ? ` for ${f.month === "last_month" ? "last month" : cap(f.month)}` : ""}`);
  return parts.join(" · ");
}

function callState(st: string): string {
  return ({ RINGING: "Ringing", INTRO: "Talking", ASK: "Talking", LISTEN: "Listening", HOLD: "On hold", REF: "Talking", ENDED: "Call ended" } as Record<string, string>)[st] || st;
}

function answerName(a: string, purpose?: string): string {
  if (purpose === "fraud") return a === "need_person" ? "a person heard the report" : a;
  if (purpose === "family") return a === "yes" ? "coming" : a === "no" ? "can't come" : a;
  return ({ no: "no such bill or message", yes: "yes, it exists", need_person: "account holder only", promised: "a date was promised", refused: "refused", paid: "already paid" } as Record<string, string>)[a] || a;
}

function tone(v: any, purpose?: string): string {
  if (purpose === "fraud") return v.join || v.reason === "told" ? "good" : "neutral";
  if (purpose === "family") return v.answer === "yes" ? "good" : "bad";
  if (purpose === "wages") return v.answer === "paid" || v.answer === "promised" ? "good" : v.answer === "refused" ? "bad" : "neutral";
  return v.answer === "no" ? "fake" : v.answer === "yes" ? "real" : "neutral";
}

function verdictText(v: any, purpose?: string): string {
  const a = v.answer;
  if (purpose === "family") return a === "yes" ? "Your family member is calling you now." : "Couldn't reach them. Roko asks for another number.";
  if (purpose === "fraud") {
    if (v.join) return "A person at the bank heard what happened. You're connected to them now: ask them to block your card and UPI and raise a complaint.";
    if (v.reason === "told") return "The bank heard the report. Call them yourself now on the number above and say: unauthorised transaction.";
    return "Couldn't reach a person at the bank. Call the number above yourself now, and report it on 1930.";
  }
  if (purpose === "wages") {
    if (a === "promised") return `They promised to pay by ${v.promised_date}.`;
    if (a === "paid") return "They say it has been paid. Check your account.";
    if (a === "refused") return "They refused. Your free claim is drafted below.";
    if (a === "no_answer") return "No answer. Roko tries again tomorrow.";
    return "No date given. Roko asks again.";
  }
  if (v.known) return "Scam. Official advisories say no real agency does this.";
  if (a === "no") return "Fake. The office says there is no such bill, notice or message from them.";
  if (a === "yes") return `Real: ${v.amount_inr ? `₹${Number(v.amount_inr).toLocaleString("en-IN")} ` : ""}unpaid. Pay only through the official app or website, never the link in the message.`;
  if (a === "need_person") return "The office will only talk to the account holder. Call the official number yourself.";
  if (a === "no_answer") return "The office didn't pick up. Don't act on the message meanwhile.";
  return "No clear answer. Don't act on the message; use only the official number.";
}

function spaced(n: string): string {
  const d = n.replace(/\D/g, "").slice(-10);
  return d.length === 10 ? `${d.slice(0, 5)} ${d.slice(5)}` : n;
}

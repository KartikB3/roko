"use client";

import { useState } from "react";
import { CallMeStatus } from "@/lib/useWatchCall";

// The judge types their own number; Roko rings that phone. An optional second phone
// plays the office (or the family member), so two judges can each take a part.
// Without the judge code, a one-time code on that phone comes first (Twilio Verify).

const LABEL: Record<CallMeStatus, string> = {
  idle: "",
  placing: "Placing the call…",
  ringing: "Ringing your phone. Pick up and tell Roko what happened.",
  "in-progress": "On the call. Everything Roko hears and says shows here.",
  ended: "Call ended.",
  failed: "",
};

const SHIELD_LABEL: Partial<Record<CallMeStatus, string>> = {
  ringing: "Roko is calling you. Answer it, then tap Merge (or Add call, then Merge) to bring Roko into the suspicious call.",
  "in-progress": "Roko is on the call and listening. Warnings show here and are spoken on the call.",
};

export default function CallMe({ status, message, onCall, onSendCode, onCodeChange, ready, code, shield }: {
  status: CallMeStatus;
  message: string | null;
  onCall: (phone: string, officePhone: string, otp: string) => void;
  onSendCode: (phone: string, channel: "call" | "sms") => Promise<string | null>;
  onCodeChange: (code: string) => void;
  ready: boolean | null;   // null while the server is still being asked
  code: string;
  shield?: boolean;        // Shield: Roko rings you to be merged into a suspicious call
}) {
  const [phone, setPhone] = useState("");
  const [office, setOffice] = useState("");
  const [here, setHere] = useState(true);   // the office is a practice agent on this page: nothing real is dialled
  const [otp, setOtp] = useState("");
  const [sent, setSent] = useState<"call" | "sms" | null>(null);
  const [sending, setSending] = useState(false);
  const [codeErr, setCodeErr] = useState<string | null>(null);
  const busy = status === "placing" || status === "ringing" || status === "in-progress";
  const ok = phone.replace(/\D/g, "").length >= 10;
  const judge = !!code;
  const send = async (channel: "call" | "sms") => {
    setSending(true); setCodeErr(null);
    const err = await onSendCode(phone, channel);
    setSending(false);
    if (err) setCodeErr(err); else setSent(channel);
  };
  const canCall = ok && !busy && (judge || otp.replace(/\D/g, "").length >= 4);
  return (
    <form className="callme" onSubmit={(e) => { e.preventDefault(); if (canCall) onCall(phone, here && !shield ? "@browser" : judge ? office : "", judge ? "" : otp); }}>
      <div className="callme-head">
        <h2 className="callme-title">{shield ? "Bring Roko into my call" : "Call me on my phone"}</h2>
        <p className="small muted">{shield
          ? "While you're on a call you don't trust, Roko rings you. Merge the two calls and Roko listens to both sides."
          : "Roko rings you. Tell it what happened, and watch the case fill in here."}</p>
      </div>
      <label>Your mobile
        <input inputMode="tel" autoComplete="tel" value={phone} onChange={(e) => { setPhone(e.target.value); setSent(null); setOtp(""); }}
               placeholder="98765 43210" disabled={busy} />
      </label>
      <label className="judge"><span>Judge code <span className="muted">(optional, skips the one-time code)</span></span>
        <input value={code} onChange={(e) => onCodeChange(e.target.value)} autoComplete="off" disabled={busy} />
      </label>
      {!shield ? (
        <label className="toggle"><input type="checkbox" checked={here} onChange={(e) => setHere(e.target.checked)} disabled={busy} />
          {" "}The bank answers on this page <span className="muted">(a practice agent, simulated; no real bank is called)</span></label>
      ) : null}
      {judge && !shield && !here ? (
        <div className="office-pick">
          <label>Second phone, plays the office <span className="muted">(leave empty and Roko calls the real office)</span>
            <input inputMode="tel" value={office} onChange={(e) => setOffice(e.target.value)} placeholder="98765 43210" disabled={busy} />
          </label>
        </div>
      ) : judge ? null : (
        <div className="otp-step">
          <div className="small muted">First, a one-time code on that phone, so Roko only calls people who asked.</div>
          <div className="row">
            <button type="button" className="btn ghost" disabled={!ready || !ok || sending || busy} onClick={() => send("call")}>
              {sent === "call" ? "Call again" : "Get code by call"}</button>
            <button type="button" className="btn ghost" disabled={!ready || !ok || sending || busy} onClick={() => send("sms")}>
              {sent === "sms" ? "SMS again" : "by SMS"}</button>
          </div>
          {sent ? <div className="small">{sent === "call" ? "Your phone will ring and read out a code." : "Code sent by SMS."}</div> : null}
          {sent ? (
            <label>Code
              <input inputMode="numeric" autoComplete="one-time-code" value={otp} onChange={(e) => setOtp(e.target.value)} placeholder="6 digits" disabled={busy} />
            </label>
          ) : null}
          {codeErr ? <div className="small warn-text">{codeErr}</div> : null}
        </div>
      )}
      <button className="btn primary" disabled={!ready || !canCall}>{busy ? "Calling…" : shield ? "Ring me to merge" : "Call me"}</button>
      {ready === false ? <div className="small muted">The phone line isn&apos;t set up on this server yet.</div> : null}
      {(shield && SHIELD_LABEL[status]) || LABEL[status] ? (
        <div className="small">{(shield && SHIELD_LABEL[status]) || LABEL[status]}</div>) : null}
      {message ? <div className="small warn-text">{message}</div> : null}
      <div className="small muted">Calls come from a US number and show as an international call. Indian numbers only; never emergency lines.</div>
    </form>
  );
}

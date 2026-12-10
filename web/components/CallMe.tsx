"use client";

import { useState } from "react";
import { CallMeStatus } from "@/lib/useWatchCall";

// The judge types their own number; Roko rings that phone. An optional second phone
// plays the office (or the family member), so two judges can each take a part.

const LABEL: Record<CallMeStatus, string> = {
  idle: "",
  placing: "Placing the call…",
  ringing: "Ringing your phone. Pick up and tell Roko what happened.",
  "in-progress": "On the call. Everything Roko hears and says shows here.",
  ended: "Call ended.",
  failed: "",
};

export default function CallMe({ status, message, onCall, ready, code }: {
  status: CallMeStatus;
  message: string | null;
  onCall: (phone: string, officePhone: string) => void;
  ready: boolean;
  code: string;
}) {
  const [phone, setPhone] = useState("");
  const [office, setOffice] = useState("");
  const busy = status === "placing" || status === "ringing" || status === "in-progress";
  const ok = phone.replace(/\D/g, "").length >= 10;
  return (
    <form className="callme" onSubmit={(e) => { e.preventDefault(); if (ok && !busy) onCall(phone, office); }}>
      <div className="callme-title">📞 Call me on my phone</div>
      <label>Your mobile
        <input inputMode="tel" autoComplete="tel" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="98765 43210" disabled={busy} />
      </label>
      <label>Second phone, plays the office <span className="muted">(optional)</span>
        <input inputMode="tel" value={office} onChange={(e) => setOffice(e.target.value)} placeholder="leave empty to answer on /office" disabled={busy} />
      </label>
      <button className="btn primary" disabled={!ready || !ok || busy}>{busy ? "Calling…" : "Call me"}</button>
      {!ready ? <div className="small muted">The phone line isn&apos;t set up on this server yet.</div> : null}
      {ready && !code ? <div className="small muted">Needs the judge code (in the demo drawer below).</div> : null}
      {LABEL[status] ? <div className="small">{LABEL[status]}</div> : null}
      {message ? <div className="small warn-text">{message}</div> : null}
      <div className="small muted">Calls come from a US number and show as an international call. Indian numbers only; never emergency lines.</div>
    </form>
  );
}

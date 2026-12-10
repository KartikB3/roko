"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { apiBase, getHealth, Health, visitorId } from "@/lib/api";

// Demo Pay: put a simulated payment in the simulated bank, then call Roko about it.
// Deliberately plain: it must not look like any real payment app.

const BANKS: [string, string][] = [["SBI", "SBI"], ["HDFC", "HDFC Bank"], ["ICICI", "ICICI Bank"], ["AXIS", "Axis Bank"],
  ["KOTAK", "Kotak Bank"], ["PNB", "PNB"], ["BOB", "Bank of Baroda"], ["CANARA", "Canara Bank"]];

export default function PayPage() {
  const [health, setHealth] = useState<Health | null>(null);
  const [phone, setPhone] = useState("");
  const [bank, setBank] = useState("SBI");
  const [amount, setAmount] = useState("48000");
  const [to, setTo] = useState("refund.help@ybl");
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { getHealth(visitorId()).then((h) => setHealth(h)); }, []);

  const pay = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true); setErr(null); setRes(null);
    try {
      const r = await fetch(`${apiBase()}/api/demo-pay`, {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ phone: phone || null, bank, amount_inr: parseInt(amount.replace(/\D/g, ""), 10) || 0, to }),
      });
      const j = await r.json();
      if (!r.ok) setErr(j.message || "That didn't work."); else setRes(j);
    } catch { setErr("The voice server isn't reachable."); }
    setBusy(false);
  };

  const strict = (res?.ledger || health?.bank_ledger) === "strict";
  return (
    <main className="landing">
      <div className="label-banner scripted">Simulated. No real money, bank or app is involved.</div>
      <h1>Demo Pay</h1>
      <p className="lede">Make a pretend payment to a scam UPI ID. It lands in Roko&apos;s simulated bank, next to a few everyday payments. Then call Roko and tell it what happened.</p>
      <form className="callme" onSubmit={pay} style={{ maxWidth: 460 }}>
        <label>Paid from mobile <span className="muted">(empty = the browser demo phone)</span>
          <input inputMode="tel" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="the phone you'll call Roko from" />
        </label>
        <label>Bank
          <select value={bank} onChange={(e) => setBank(e.target.value)}>{BANKS.map(([v, n]) => <option key={v} value={v}>{n}</option>)}</select>
        </label>
        <label>Amount (₹)<input inputMode="numeric" value={amount} onChange={(e) => setAmount(e.target.value)} /></label>
        <label>To UPI ID<input value={to} onChange={(e) => setTo(e.target.value)} /></label>
        <button className="btn primary" disabled={busy}>{busy ? "…" : "Pay (pretend)"}</button>
        {err ? <div className="small warn-text">{err}</div> : null}
      </form>
      {res ? (
        <section className="card" style={{ maxWidth: 460 }}>
          <h3>In the simulated ledger</h3>
          <p>₹{res.debit.amount_inr.toLocaleString("en-IN")} from {res.from} ({res.debit.bank}) to <b>{res.debit.beneficiary}</b> at {res.debit.at.slice(11, 16)}. Ref {res.debit.ref}.</p>
          <p className="small">Now <Link href="/live">call Roko</Link> (or call from that phone) and say what happened. Roko asks the bank and confirms this payment with one &quot;haan&quot;.</p>
          {strict ? <p className="small"><b>Try lying</b>: a different amount or a payment you never made. The bank won&apos;t find it, and Roko won&apos;t ask for a hold.</p>
            : <p className="small muted">This server runs the bank in &quot;open&quot; mode, which finds any story. Set BANK_LEDGER=strict to make it refuse payments that aren&apos;t in the ledger.</p>}
        </section>
      ) : null}
    </main>
  );
}

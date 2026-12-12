"use client";

import { useEffect, useState } from "react";
import CallMe from "@/components/CallMe";
import { getHealth, Health, visitorId } from "@/lib/api";
import type { ShieldEnd } from "@/lib/reducer";
import { useLiveCall } from "@/lib/useLiveCall";
import { useWatchCall } from "@/lib/useWatchCall";

// Shield: Roko listens in on a call you don't trust and speaks up when the caller follows a
// scam script. Two ways in: the call on speaker next to this device (nothing on the phone
// network can fail), or Roko rings you and you merge it into the call.

const LANGS: [string, string][] = [["hi", "Hindi / Hinglish"], ["en", "English"], ["mr", "Marathi"], ["kn", "Kannada"], ["te", "Telugu"]];
const STAMP: Record<ShieldEnd["verdict"], string> = { scam: "SCAM", suspicious: "SUSPICIOUS", nothing_found: "NOTHING FOUND" };

export default function ShieldPage() {
  const live = useLiveCall();
  const watch = useWatchCall();
  const [health, setHealth] = useState<Health | null | undefined>(undefined);
  const [lang, setLang] = useState("hi");
  const [name, setName] = useState("");
  const [judgeCode, setJudgeCode] = useState("");
  const [copied, setCopied] = useState(false);
  const [typed, setTyped] = useState("");
  useEffect(() => { getHealth(visitorId()).then((h) => setHealth(h)); }, []);

  const watching = watch.status !== "idle" && watch.status !== "failed";
  const s = watching ? watch.state : live.state;
  const sh = s.shield;
  const listening = live.status === "live" && !s.ended;
  const end = sh?.end || null;

  const start = (mode: "voice" | "text" = "voice") =>
    live.start({ mode, language: lang, flow: "shield", name, code: judgeCode || undefined });
  const copy = async () => {
    if (!end?.complaint_text) return;
    try { await navigator.clipboard.writeText(end.complaint_text); setCopied(true); setTimeout(() => setCopied(false), 2000); } catch { /* ignore */ }
  };

  return (
    <main className="shield-page">
      <header className="shield-head">
        <h1>Shield</h1>
        <p className="lede">On a call you don&apos;t trust? Let Roko listen in. It says who it is, stays quiet while the call is
          ordinary, and speaks up the moment the caller asks for an OTP, threatens arrest, or wants money moved.</p>
      </header>

      <section className="shield-ways">
        <div className="shield-way">
          <h2>On speaker, next to this device</h2>
          <p className="small muted">Put the call on speaker and keep it near this screen. Roko hears it through the microphone
            and answers through this device&apos;s speaker, so everyone on the call hears it.</p>
          <label>Your name <span className="muted">(Roko says it when it joins; optional)</span>
            <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Kamala" disabled={listening} maxLength={30} />
          </label>
          <label>Roko speaks
            <select value={lang} onChange={(e) => setLang(e.target.value)} disabled={listening}>
              {LANGS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </label>
          {listening ? (
            <button className="btn big" onClick={() => live.hangup()}>Stop listening</button>
          ) : (
            <div className="row">
              <button className="btn primary big" onClick={() => start("voice")} disabled={live.status === "connecting" || watching}>
                {live.status === "connecting" ? "Starting…" : "Start listening"}</button>
              <button className="btn ghost" onClick={() => start("text")} disabled={live.status === "connecting" || watching}>
                Try it by typing</button>
            </div>
          )}
          {listening ? (
            <form className="row" onSubmit={(e) => { e.preventDefault(); live.sendText(typed); setTyped(""); }}>
              <input value={typed} onChange={(e) => setTyped(e.target.value)} placeholder="Type what the caller says…"
                     aria-label="What the caller says" style={{ flex: 1 }} />
              <button className="btn" disabled={!typed.trim()}>Send</button>
            </form>
          ) : null}
          {live.message ? <div className="note warn">{live.message}</div> : null}
        </div>

        <div className="shield-way">
          <CallMe shield status={watch.status} message={watch.message} code={judgeCode} onCodeChange={setJudgeCode}
                  ready={health === undefined ? null : !!health?.call_me} onSendCode={watch.sendCode}
                  onCall={(phone, _office, otp) => watch.callMe(phone, { code: judgeCode, otp, language: lang, shield: true, name })} />
          <p className="small muted">Your phone needs conference calling (most do). Roko&apos;s call comes from a US number.</p>
        </div>
      </section>

      {(sh || listening || watching) ? (
        <section className="shield-live" aria-live="polite">
          <div className={`shield-status ${sh?.listening ? "on" : ""}`}>
            <span className="dot" aria-hidden="true" />
            {sh?.listening ? "Roko is listening" : end ? "Call over" : "Connecting…"}
            <span className="muted small">{s.transcript.filter((l) => l.who === "caller").length} sentences heard</span>
          </div>

          <div className="shield-cols">
            <div>
              <h3>What Roko caught</h3>
              {sh && sh.cues.length ? (
                <ul className="shield-cues">
                  {sh.cues.map((c, i) => (
                    <li key={i} className={c.red ? "red" : "amber"}>
                      <b>{c.red ? "Red flag" : "Watch out"}</b> {c.detail}
                      {c.said ? <div className="said">&ldquo;{c.said}&rdquo;</div> : null}
                    </li>
                  ))}
                </ul>
              ) : <p className="small muted">Nothing yet. Ordinary talk stays ordinary.</p>}
            </div>
            <div>
              <h3>On the call</h3>
              <ol className="shield-feed">
                {s.transcript.slice(-12).map((l) => (
                  <li key={l.seq} className={l.who}>
                    <span className="who">{l.who === "roko" ? "Roko said" : "Heard"}</span> {l.text}
                    {l.gloss ? <div className="small muted">{l.gloss}</div> : null}
                  </li>
                ))}
              </ol>
            </div>
          </div>

          {end ? (
            <div className="shield-end">
              <div className={`shield-stamp ${end.verdict}`}>{STAMP[end.verdict]}</div>
              <div>
                <p>{end.red.length ? `${end.red.length} red flag${end.red.length > 1 ? "s" : ""} in ${end.minutes} min.` :
                  "No scam script heard. That doesn't prove the caller is genuine: never share an OTP or PIN."}</p>
                {end.family_alert?.status === "calling" ? <p className="small">Roko is letting your {end.family_alert.relation} know.</p> : null}
                {end.complaint_text ? (
                  <>
                    <h3>Ready to report</h3>
                    <pre className="shield-complaint">{end.complaint_text}</pre>
                    <div className="row">
                      <button className="btn" onClick={copy}>{copied ? "Copied" : "Copy the complaint"}</button>
                      <a className="btn ghost" href="https://cybercrime.gov.in" target="_blank" rel="noreferrer">cybercrime.gov.in</a>
                      <a className="btn ghost" href="tel:1930">Call 1930</a>
                    </div>
                  </>
                ) : null}
              </div>
            </div>
          ) : null}
        </section>
      ) : null}

      <p className="small muted shield-foot">Roko announces itself when it joins. It keeps only the sentences that set off a
        warning, with any code hidden, so you can report the call. It never asks for anything.</p>
    </main>
  );
}

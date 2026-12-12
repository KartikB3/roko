"use client";

// "Is this real?": paste, say or screenshot a message; the server's rules give a verdict with
// a reason and a source for each check, and Roko reads the summary aloud.

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { apiBase, visitorId } from "@/lib/api";
import { browserRecognizer } from "@/lib/mic";
import { Speaker } from "@/lib/voice";
import { useLang } from "@/lib/i18n";
import LiabilityClock, { Liability } from "@/components/LiabilityClock";

type Status = "fail" | "warn" | "pass" | "skip";
interface Check { id: string; label: string; status: Status; detail: string; source: string | null; also?: string[] }
interface Result {
  verdict: "scam" | "suspicious" | "no_red_flags" | "need_more";
  red: number;
  amber: number;
  checks: Check[];
  brand: { id: string; name: string } | null;
  call: { office_id: string; name: string; number: string; source: string } | null;
  say: string;
  lang: string;
  read_from_image?: { text?: string; sender?: string } | null;
  family_alert?: { status: string; relation?: string } | null;
  debit?: { amount_inr: number; bank?: string; payee_upi?: string; ref?: string; account_end?: string; liability: Liability } | null;
  report?: { chakshu: string } | null;
}

const LANGS: [string, string][] = [["en", "English"], ["hi", "हिंदी"], ["mr", "मराठी"], ["kn", "ಕನ್ನಡ"], ["te", "తెలుగు"], ["ta", "தமிழ் (beta)"], ["bn", "বাংলা (beta)"]];
const SPEECH_LANG: Record<string, string> = { en: "en-IN", hi: "hi-IN", mr: "mr-IN", kn: "kn-IN", te: "te-IN", ta: "ta-IN", bn: "bn-IN" };

const STAMP: Record<Result["verdict"], { top: string; main: string; sub: string }> = {
  scam: { top: "Checked by Roko", main: "Scam", sub: "Don't call, click or pay" },
  suspicious: { top: "Checked by Roko", main: "Suspicious", sub: "Check with the office first" },
  no_red_flags: { top: "Checked by Roko", main: "No red flags", sub: "Not proof it's real" },
  need_more: { top: "Roko needs", main: "More detail", sub: "Paste the whole message" },
};

const MARK: Record<Status, string> = { fail: "✕", warn: "!", pass: "✓", skip: "–" };
const MARK_LABEL: Record<Status, string> = { fail: "Red flag", warn: "Warning", pass: "Passed", skip: "Not checked" };

const EXAMPLES: { label: string; text: string; sender: string }[] = [
  { label: "Electricity cut tonight", sender: "+91 98765 12345",
    text: "Dear consumer, your electricity power will be disconnected tonight at 9.30 pm because your previous month bill was not updated. Please immediately contact our electricity officer 9876512345." },
  { label: "Bank KYC link", sender: "VK-SBIUPD",
    text: "Dear SBI customer, your YONO account will be blocked today. Update your PAN card now: http://sbi-yono-kyc.xyz/login" },
  { label: "A real OTP", sender: "AX-HDFCBK-S",
    text: "123456 is your OTP for a transaction of Rs 1,250.00 at AMAZON on HDFC Bank card XX4421. Valid for 5 minutes. Do not share this OTP with anyone." },
];

function host(url: string) {
  try { return new URL(url).hostname.replace(/^www\./, ""); } catch { return url; }
}

export default function CheckCard({ compact = false }: { compact?: boolean }) {
  const [text, setText] = useState("");
  const [sender, setSender] = useState("");
  const { lang: siteLang, d } = useLang();
  const c = d.cc;
  const [lang, setLang] = useState<string>(siteLang);
  useEffect(() => { setLang(siteLang); }, [siteLang]);
  const [image, setImage] = useState<{ data: string; name: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [listening, setListening] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const speaker = useRef<Speaker | null>(null);
  const rec = useRef<ReturnType<typeof browserRecognizer>>(null);
  const resultRef = useRef<HTMLDivElement>(null);
  const [canListen, setCanListen] = useState(false);
  const [qrRead, setQrRead] = useState<string | null>(null);
  const [masking, setMasking] = useState(false);
  const [maskedN, setMaskedN] = useState<number | null>(null);

  useEffect(() => {
    const s = new Speaker();
    s.onIdle = () => setSpeaking(false);
    s.onStart = () => setSpeaking(true);
    speaker.current = s;
    setCanListen(typeof window !== "undefined" && !!((window as any).SpeechRecognition || (window as any).webkitSpeechRecognition));
    return () => { s.stop(); rec.current?.stop(); };
  }, []);

  function toggleMic() {
    if (listening) { rec.current?.stop(); setListening(false); return; }
    const r = browserRecognizer(SPEECH_LANG[lang] || "en-IN", (t) => setText((old) => (old ? old + " " : "") + t.trim()));
    if (!r) return;
    rec.current = r;
    r.start();
    setListening(true);
  }

  function pickImage(f: File | undefined) {
    if (!f) return;
    if (f.size > 4 * 1024 * 1024) { setError("That picture is over 4 MB. Crop it to just the message."); return; }
    const fr = new FileReader();
    fr.onload = async () => {
      const data = String(fr.result);
      setQrRead(null); setMaskedN(null);
      setMasking(true);
      try {
        const q = await readQR(data);
        if (q) {
          // A payment QR: its link is the whole content, so the picture itself isn't sent to be read.
          setText((old) => (old.includes(q) ? old : (old ? old + "\n" : "") + q));
          setImage(null);
          setQrRead(f.name);
          return;
        }
        // Black out one-time codes here, before the picture is sent to be read.
        try {
          const { maskCodes } = await import("@/lib/maskCodes");
          const m = await maskCodes(data);
          setImage({ data: m.url, name: f.name });
          setMaskedN(m.masked);
        } catch {
          setImage({ data, name: f.name });
        }
      } finally {
        setMasking(false);
      }
    };
    fr.readAsDataURL(f);
  }

  // A payment QR in the picture: decode it here (jsQR) and add its upi:// link to the message, so the
  // server's rules can say who it really pays. Nothing leaves the browser for this step.
  async function readQR(dataUrl: string): Promise<string | null> {
    try {
      const jsQR = (await import("jsqr")).default;
      const img = new Image();
      await new Promise((ok, bad) => { img.onload = ok; img.onerror = bad; img.src = dataUrl; });
      const scale = Math.min(1, 1600 / Math.max(img.width, img.height));
      const cv = document.createElement("canvas");
      cv.width = Math.round(img.width * scale); cv.height = Math.round(img.height * scale);
      const ctx = cv.getContext("2d");
      if (!ctx) return null;
      ctx.drawImage(img, 0, 0, cv.width, cv.height);
      const px = ctx.getImageData(0, 0, cv.width, cv.height);
      const code = jsQR(px.data, px.width, px.height);
      return code && /^upi:\/\//i.test(code.data) ? code.data : null;
    } catch {
      return null;
    }
  }

  async function speak(r: Result) {
    const s = speaker.current;
    if (!s) return;
    s.stop();
    try {
      const a = await fetch(`${apiBase()}/api/check/say`, {
        method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ text: r.say, lang: r.lang }),
      });
      if (a.ok) {
        const url = URL.createObjectURL(await a.blob());
        s.push({ url, text: r.say, lang: r.lang, onDone: () => URL.revokeObjectURL(url) });
        return;
      }
    } catch { /* the browser's own voice reads it instead */ }
    s.push({ text: r.say, lang: r.lang });
  }

  async function run(t = text, snd = sender) {
    rec.current?.stop();
    setListening(false);
    speaker.current?.stop();
    setBusy(true); setError(null); setResult(null);
    try {
      const r = await fetch(`${apiBase()}/api/check`, {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ text: t, sender: snd, lang, image: image?.data || "", visitor_id: visitorId() }),
      });
      const j = await r.json();
      if (!r.ok) { setError(j.message || "That check didn't go through. Try again."); return; }
      setResult(j);
      requestAnimationFrame(() => resultRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" }));
      speak(j);
    } catch {
      setError("Roko's server didn't answer. Check your connection and try again.");
    } finally {
      setBusy(false);
    }
  }

  function example(i: number) {
    const e = EXAMPLES[i];
    setText(e.text); setSender(e.sender); setImage(null);
    run(e.text, e.sender);
  }

  const empty = !text.trim() && !sender.trim() && !image;
  const stamp = result ? STAMP[result.verdict] : null;

  return (
    <div className={`checkcard${compact ? " compact" : ""}`}>
      <form className="checkcard-in" onSubmit={(e) => { e.preventDefault(); if (!empty) run(); }}>
        <label className="checkcard-msg">
          <span>{c.msg}</span>
          <textarea value={text} onChange={(e) => setText(e.target.value)} rows={compact ? 4 : 5}
                    placeholder={c.ph} />
        </label>
        <div className="checkcard-row">
          <label className="checkcard-sender"><span>{c.sender} <span className="muted">{c.opt}</span></span>
            <input value={sender} onChange={(e) => setSender(e.target.value)} placeholder={c.senderPh} autoComplete="off" />
          </label>
          <label className="checkcard-lang"><span>{c.answers}</span>
            <select value={lang} onChange={(e) => setLang(e.target.value)}>
              {LANGS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </label>
        </div>
        <div className="checkcard-actions">
          <button className="btn primary" type="submit" disabled={busy || empty || masking}>{busy ? c.checking : masking ? "Hiding codes…" : c.check}</button>
          {canListen ? (
            <button type="button" className={`btn${listening ? " on" : ""}`} onClick={toggleMic} aria-pressed={listening}>
              {listening ? c.micStop : c.mic}
            </button>
          ) : null}
          <label className="btn file">
            {image ? c.shotAdded : c.shot}
            <input type="file" accept="image/png,image/jpeg,image/webp" onChange={(e) => pickImage(e.target.files?.[0])} />
          </label>
          {image ? <button type="button" className="linkish" onClick={() => setImage(null)}>{c.remove} {image.name}</button> : null}
          {image ? <img className="shot-thumb" src={image.data} alt="The screenshot as it will be sent" /> : null}
          {image && maskedN ? <span className="small muted">{maskedN} code{maskedN > 1 ? "s" : ""} blacked out on this device before reading.</span> : null}
          {qrRead && !image ? <span className="small muted">Payment QR read from {qrRead}: its link is in the message box.</span> : null}
        </div>
        <div className="checkcard-examples">
          <span className="muted small">{c.tryOne}</span>
          {EXAMPLES.map((e, i) => (
            <button key={e.label} type="button" className="chip" onClick={() => example(i)} disabled={busy}>{c.ex[i] || e.label}</button>
          ))}
        </div>
        {error ? <p className="checkcard-error" role="alert">{error}</p> : null}
      </form>

      <div className="checkcard-out" ref={resultRef} aria-live="polite">
        {!result ? (
          <div className="checkcard-empty">
            <p>{c.empty}</p>
            <p className="muted small">{c.empty2}</p>
          </div>
        ) : (
          <>
            <div className={`verdict v-${result.verdict}`}>
              <div className="vstamp" key={result.say}>
                <span className="vstamp-top">{stamp!.top}</span>
                <span className="vstamp-main">{stamp!.main}</span>
                <span className="vstamp-sub">{stamp!.sub}</span>
              </div>
              <div className="verdict-say">
                <p>{result.say}</p>
                <button type="button" className="linkish" onClick={() => (speaking ? speaker.current?.stop() : speak(result))}>
                  {speaking ? c.stop : c.again}
                </button>
              </div>
            </div>

            {result.read_from_image?.text ? (
              <details className="checkcard-read">
                <summary>What Roko read in the screenshot</summary>
                <p>{result.read_from_image.sender ? <b>{result.read_from_image.sender}: </b> : null}{result.read_from_image.text}</p>
              </details>
            ) : null}

            <ul className="checks">
              {result.checks.map((c, i) => (
                <li key={c.id + i} className={`ck ck-${c.status}`} style={{ animationDelay: `${120 + i * 70}ms` }}>
                  <span className="ck-mark" aria-label={MARK_LABEL[c.status]} title={MARK_LABEL[c.status]}>{MARK[c.status]}</span>
                  <div>
                    <b>{c.label}</b>
                    <p>{c.detail}</p>
                    {c.source ? (
                      <span className="ck-srcs">
                        <a className="ck-src" href={c.source} target="_blank" rel="noreferrer">Source: {host(c.source)}</a>
                        {(c.also || []).map((u) => (
                          <a key={u} className="ck-src" href={u} target="_blank" rel="noreferrer">Explained: {host(u)}</a>
                        ))}
                      </span>
                    ) : null}
                  </div>
                </li>
              ))}
            </ul>

            {result.call && !result.debit ? (
              <div className="checkcard-call">
                <div>
                  <b>To be sure, Roko can ask {result.call.name} itself.</b>
                  <p className="small">Their number on their own website: <span className="num">{result.call.number}</span>{" "}
                    <a href={result.call.source} target="_blank" rel="noreferrer">({host(result.call.source)})</a>. Never the number in the message.</p>
                </div>
                <Link className="btn primary" href="/help">Have Roko call them</Link>
              </div>
            ) : null}

            {result.debit ? (
              <div className="checkcard-debit">
                <b>This reads like your bank&apos;s own debit alert: ₹{result.debit.amount_inr.toLocaleString("en-IN")}
                  {result.debit.payee_upi ? <> to {result.debit.payee_upi}</> : null}{result.debit.bank ? <>, {result.debit.bank}</> : null}.</b>
                <p className="small">If you didn&apos;t make this payment, the clock is already running.</p>
                <LiabilityClock l={result.debit.liability} />
                <Link className="btn primary" href="/help">Have Roko call {result.debit.bank || "your bank"}</Link>
              </div>
            ) : null}

            {result.report ? (
              <p className="small checkcard-report">
                Didn&apos;t lose money? Report the message to the government&apos;s Chakshu service, so the number can be blocked:{" "}
                <a href={result.report.chakshu} target="_blank" rel="noreferrer">sancharsaathi.gov.in/sfc</a>. If money is already gone, call 1930 instead.
              </p>
            ) : null}

            {result.family_alert?.status === "calling" ? (
              <p className="small checkcard-family">Roko is ringing your {result.family_alert.relation || "family member"} to let them know.</p>
            ) : null}
          </>
        )}
      </div>
    </div>
  );
}

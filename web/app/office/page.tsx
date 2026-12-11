"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { apiBase, setConsoleCode, staffFetch, wsUrl } from "@/lib/api";
import { browserRecognizer } from "@/lib/mic";
import { Speaker } from "@/lib/voice";

// The other side of a call Roko places. In the demo, anyone with the join link plays the
// office (MSEDCL, an employer, a family member): it rings, you answer, Roko speaks, you reply.

interface Line { who: "roko" | "office"; text: string; gloss?: string | null; answer?: string }

const QUICK: Record<string, string[]> = {
  verify: [
    "Koi bakaya nahi hai, hum aise message nahi bhejte, ye fraud hai",
    "Haan, 2,340 rupaye ka bill baki hai",
    "Account holder ko khud call karna hoga",
    "Ek minute, hold kijiye, check kar raha hoon",
    "Complaint number 4471 2093 hai",
    "Aap kaun bol rahe ho? Insaan ho?",
    "Pehle OTP batao",
  ],
  wages: ["Agle hafte de denge", "15 tarikh tak de denge", "Paise de diye hain", "Nahi denge", "Aap kaun bol rahe ho?", "Aap abhi payment kar do"],
  family: ["Haan, main abhi usko call karti hoon", "Abhi nahi kar sakta, bahar hoon", "Kaun bol raha hai?"],
};

function OfficeInner() {
  const params = useSearchParams();
  const id = params.get("id");
  const token = params.get("token");
  if (id && token) return <OfficeCall id={id} token={token} />;
  return <Switchboard />;
}

function Switchboard() {
  const [calls, setCalls] = useState<{ id: string; office: string; purpose: string; first_name: string; token: string }[]>([]);
  const [locked, setLocked] = useState(false);
  const [code, setCode] = useState("");
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let stop = false;
    const tick = async () => {
      try {
        const r = await staffFetch(`${apiBase()}/api/office/ringing`, { cache: "no-store" });
        if (r.status === 401) { setLocked(true); return; }
        setLocked(false);
        if (!stop) setCalls((await r.json()).calls || []);
      } catch { /* retry */ }
    };
    tick();
    const t = setInterval(tick, 1500);
    return () => { stop = true; clearInterval(t); };
  }, [attempt]);
  return (
    <main className="office-page">
      <h1>Office side</h1>
      <p className="muted">When Roko places a call in the demo, it rings here. Answer it and play the office, the employer or the family member. You can also open the join link shown on the person&apos;s screen, on any phone.</p>
      {locked ? (
        <form className="note warn unlock" onSubmit={(e) => { e.preventDefault(); setConsoleCode(code.trim()); setAttempt((a) => a + 1); }}>
          <p>Enter the console passcode to see ringing calls here, or open the join link shown on the person&apos;s screen.</p>
          <input value={code} onChange={(e) => setCode(e.target.value)} type="password" placeholder="Console passcode" aria-label="Console passcode" />
          <button className="btn primary">Unlock</button>
        </form>
      ) : null}
      <div className="ring-list">
        {calls.length === 0 && !locked ? <div className="note">Nothing ringing. Start a call on <Link href="/help">Roko calls for you</Link>.</div> : null}
        {calls.map((c) => (
          <Link key={c.id} className="ring-card" href={`/office?id=${c.id}&token=${c.token}`}>
            <span className="ring-dot" /> <span><b>{c.office}</b> is being called by Roko for {c.first_name || "a caller"}. Answer</span>
          </Link>
        ))}
      </div>
    </main>
  );
}

function OfficeCall({ id, token }: { id: string; token: string }) {
  const [call, setCall] = useState<any>(null);
  const [lines, setLines] = useState<Line[]>([]);
  const [state, setState] = useState("CONNECTING");
  const [verdict, setVerdict] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [listening, setListening] = useState(false);
  const [blocked, setBlocked] = useState(0);
  const ws = useRef<WebSocket | null>(null);
  const speaker = useRef<Speaker | null>(null);
  const rec = useRef<ReturnType<typeof browserRecognizer>>(null);
  const boxRef = useRef<HTMLDivElement>(null);

  const send = (o: unknown) => { if (ws.current?.readyState === WebSocket.OPEN) ws.current.send(JSON.stringify(o)); };

  useEffect(() => {
    const sp = new Speaker();
    speaker.current = sp;
    sp.onStart = () => { rec.current?.stop(); setListening(false); };
    sp.onIdle = () => {
      send({ type: "playback_done" });
      if (rec.current) { rec.current.start(); setListening(true); }
    };
    const sock = new WebSocket(wsUrl(`/ws/office/${id}?token=${encodeURIComponent(token)}`));
    ws.current = sock;
    sock.onmessage = (m) => {
      const e = JSON.parse(m.data);
      if (e.type === "error") { setError(e.message); return; }
      if (e.type === "office_call") { setCall(e.call); setState(e.call.state); setLines((e.call.transcript || []).map((t: any) => ({ who: t.who, text: t.text, gloss: t.gloss }))); }
      if (e.type === "office_state") setState(e.state);
      if (e.type === "office_say") {
        setLines((l) => [...l, { who: "roko", text: e.text, gloss: e.gloss }]);
        sp.push({ audio: e.audio, mime: e.audio_mime, text: e.text, lang: e.lang || "hi" });
      }
      if (e.type === "office_heard") setLines((l) => [...l, { who: "office", text: e.text, gloss: e.gloss, answer: e.answer }]);
      if (e.type === "office_blocked") setBlocked((b) => b + 1);
      if (e.type === "office_verdict") { setVerdict(e.verdict); setState("ENDED"); }
    };
    sock.onclose = () => setState((st) => (st === "ENDED" ? st : st === "CONNECTING" ? "GONE" : "ENDED"));
    return () => { sp.stop(); rec.current?.stop(); sock.close(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, token]);

  useEffect(() => { boxRef.current?.scrollTo({ top: boxRef.current.scrollHeight, behavior: "smooth" }); }, [lines.length]);

  const answer = useCallback(() => {
    const r = browserRecognizer("hi-IN", (t) => { if (t.trim()) send({ type: "utterance", text: t, source: "browser_stt" }); });
    rec.current = r;
    send({ type: "answer" });
  }, []);

  const reply = (t: string) => { if (t.trim()) send({ type: "utterance", text: t, source: "typed" }); };
  const purpose = call?.purpose || "verify";

  return (
    <main className="office-page">
      <div className="office-phone">
        <div className="office-head">
          <div className="small muted">Demo office line · you are playing</div>
          <div className="office-name">{call?.purpose === "family" ? "the family member" : call?.purpose === "wages" ? "the employer" : call?.office || "the office"}</div>
        </div>
        {error ? <div className="note warn">{error}</div> : null}
        {state === "RINGING" ? (
          <div className="ringing">
            <div className="ring-avatar">R</div>
            <div><b>Incoming call: Roko (AI assistant)</b></div>
            <div className="muted small">on behalf of {call?.first_name || "a caller"}</div>
            <button className="call-btn" onClick={answer}>Answer</button>
          </div>
        ) : (
          <>
            <div className="office-state">{state === "ENDED" ? "Call ended" : state === "HOLD" ? "Roko is holding" : listening ? "Listening… speak your reply" : "On call with Roko"}
              {blocked ? <span className="pill warn">{blocked} line(s) stopped by Roko&apos;s safety check</span> : null}</div>
            <div className="olines big" ref={boxRef}>
              {lines.map((l, i) => (
                <div key={i} className={`oline ${l.who}`}>
                  <div className="who">{l.who === "roko" ? "Roko (AI)" : "You"}</div>
                  <div className="txt">{l.text}</div>
                  {l.gloss ? <div className="gloss">{l.gloss}</div> : null}
                </div>
              ))}
            </div>
            {state !== "ENDED" ? (
              <>
                <form className="typebox" onSubmit={(e) => { e.preventDefault(); reply(text); setText(""); }}>
                  <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Speak, or type your reply" />
                  <button className="btn primary">Send</button>
                </form>
                <div className="chips">{(QUICK[purpose] || QUICK.verify).map((q) => <button key={q} onClick={() => reply(q)}>{q}</button>)}</div>
                <button className="btn" onClick={() => send({ type: "hangup" })}>Hang up</button>
              </>
            ) : null}
            {verdict ? (
              <div className="note ok">Roko took this back to the caller as: <b>{verdict.answer}</b>{verdict.reference ? ` · reference ${verdict.reference}` : ""}{verdict.promised_date ? ` · by ${verdict.promised_date}` : ""}.</div>
            ) : null}
          </>
        )}
      </div>
    </main>
  );
}

export default function OfficePage() {
  return (
    <Suspense fallback={<main className="office-page">Loading…</main>}>
      <OfficeInner />
    </Suspense>
  );
}

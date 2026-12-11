"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import ConsolePanel from "@/components/ConsolePanel";
import Phone from "@/components/Phone";
import { apiBase, getHealth, Health, visitorId } from "@/lib/api";
import { useLiveCall } from "@/lib/useLiveCall";

const CALLERS: { name: string; lang: string; lines: string[] }[] = [
  { name: "Hinglish · UPI fraud", lang: "hi", lines: ["Bank wala ban ke call aaya, OTP le liya, mere SBI account se 48,000 kat gaye, aadha ghanta pehle.", "Nahi, ab call kat gaya hai.", "Haan, wahi hai.", "Haan, kar dijiye."] },
  { name: "English · missing details", lang: "en", lines: ["Someone called pretending to be from my bank and I lost fifty thousand rupees.", "No.", "About twenty minutes ago.", "HDFC Bank.", "Yes, that's it.", "Yes please."] },
  { name: "मराठी · State Bank", lang: "mr", lines: ["माझ्या स्टेट बँक खात्यातून 25,000 रुपये गेले, दहा मिनिटांपूर्वी.", "नाही, आता कोणी फोन करत नाही.", "होय, बरोबर आहे.", "होय, नोंदवा."] },
];
const CHIPS = ["Mere account se 48,000 kat gaye, aadha ghanta pehle", "SBI", "Haan", "Nahi", "Pata nahi", "Mujhe officer se baat karni hai"];

export default function Live() {
  const call = useLiveCall();
  const [health, setHealth] = useState<Health | null | undefined>(undefined);
  const [text, setText] = useState("");
  const [lang, setLang] = useState("hi");
  const [script, setScript] = useState<{ lines: string[]; lang: string; i: number } | null>(null);
  const [noise, setNoise] = useState(false);
  const noiseRef = useRef<{ stop: () => void } | null>(null);

  useEffect(() => { getHealth(visitorId()).then((h) => setHealth(h)); }, []);

  // Scripted caller: answers each time Roko finishes a question.
  const lastRoko = [...call.state.transcript].reverse().find(() => true);
  useEffect(() => {
    if (!script || call.status !== "live" || !lastRoko || lastRoko.who !== "roko" || call.state.ended) return;
    const id = setTimeout(() => {
      if (script.i < script.lines.length) {
        // spoken in a caller voice, queued after Roko's own audio, then sent
        call.sayAsCaller(script.lines[script.i], script.lang);
        setScript({ ...script, i: script.i + 1 });
      }
    }, 1200);
    return () => clearTimeout(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lastRoko?.seq, call.status]);

  useEffect(() => {
    if (!noise) { noiseRef.current?.stop(); noiseRef.current = null; return; }
    noiseRef.current = busNoise();
    return () => { noiseRef.current?.stop(); };
  }, [noise]);

  const live = call.status === "live" || call.status === "connecting";
  const keyless = health && health.mode === "no-key";
  const startVoice = () => { setScript(null); call.start({ mode: "voice", language: lang }); };
  const startText = (lines?: string[], scriptLang = "hi") => { setScript(lines ? { lines, lang: scriptLang, i: 0 } : null); call.start({ mode: "text", language: lang }); };

  return (
    <main className="split-page">
      <div className="replay-head">
        <div>
          <h1>Try it live</h1>
          <p className="muted">The report flow: talk to Roko in Hindi, Hinglish, Marathi or English as if money was just taken from your account. The bank, ticket system and SMS are simulated. Please don't share real personal details. For the new flow, where Roko calls the office for you, open <Link href="/help">Roko calls for you</Link>. To test the bank match, make a pretend payment on <Link href="/pay">Demo Pay</Link> first.</p>
        </div>
      </div>
      {health === null ? (
        <div className="note warn">The voice server isn&apos;t reachable{apiBase() ? "" : " here"}. <Link href="/watch">Watch a recorded call</Link> instead.</div>
      ) : keyless ? (
        <div className="note">Keys not set on this server: running in <b>no-key mode</b> with the browser&apos;s own speech and the rule-based parser. Live AI voices need the keys in <code>.env</code>. <Link href="/watch">Or watch a recorded call</Link>.</div>
      ) : health ? (
        <div className="note ok">Live: {nice(health.providers.stt.chain?.[0])} hears you, {nice(health.providers.nlu.chain?.[0])} understands, {nice(health.providers.tts.chain?.[0])} speaks. {health.calls_left_today !== null ? `${health.calls_left_today} live calls left for you today.` : ""}</div>
      ) : null}
      {call.message ? <div className="note warn">{call.message} {call.status === "limited" || call.status === "error" ? <Link href="/watch">Watch a recorded call</Link> : null}</div> : null}

      <div className="split">
        <div className="phone-col">
          <Phone s={call.state} elapsed={call.elapsed} active={live} onCall={health === null ? undefined : startVoice}
                 onHangup={call.hangup} onDtmf={call.dtmf} interim={call.interim} listening={call.listening}
                 callLabel="Call Roko (mic)" />
          {!live && call.status !== "ended" ? (
            <div className="live-start">
              {keyless ? (
                <label className="small">Recogniser language&nbsp;
                  <select value={lang} onChange={(e) => setLang(e.target.value)}>
                    <option value="hi">Hindi / Hinglish</option><option value="mr">Marathi</option><option value="en">English</option>
                  </select>
                </label>
              ) : null}
              <button className="btn" onClick={() => startText()} disabled={health === null}>Type instead</button>
              <span className="small muted">Best with headphones, so Roko doesn&apos;t hear itself.</span>
            </div>
          ) : null}
          {call.status === "ended" ? <button className="btn primary" onClick={() => location.reload()}>New call</button> : null}
          {live ? (
            <form className="typebox" onSubmit={(e) => { e.preventDefault(); call.sendText(text); setText(""); }}>
              <input value={text} onChange={(e) => setText(e.target.value)} placeholder={call.mode === "voice" ? "Speak, or type here" : "Type what you'd say"} />
              <button className="btn primary">Send</button>
            </form>
          ) : null}
          {live ? (
            <div className="chips">{CHIPS.map((c) => <button key={c} onClick={() => call.sendText(c)}>{c}</button>)}</div>
          ) : null}
          <details className="drawer">
            <summary>Demo drawer</summary>
            <div className="small muted">Scripted callers type their lines into a live text call, each labelled as computer-generated.</div>
            <div className="drawer-row">
              {CALLERS.map((c) => <button key={c.name} className="btn ghost" disabled={live || health === null} onClick={() => startText(c.lines, c.lang)}>{c.name}</button>)}
            </div>
            <label className="toggle"><input type="checkbox" checked={noise} onChange={(e) => setNoise(e.target.checked)} /> Bus noise in the room</label>
          </details>
        </div>
        <ConsolePanel s={call.state} now={new Date()} label={script ? "Scripted caller: computer-generated lines in a live call" : undefined}
                      exportHref={call.state.callId && call.state.ended ? `${apiBase()}/api/calls/${call.state.callId}/export${call.callToken ? `?token=${call.callToken}` : ""}` : undefined} />
      </div>
    </main>
  );
}

const NICE: Record<string, string> = {
  "wispr": "Wispr Flow",
  "cloud-speech": "Google Speech-to-Text",
  "claude-haiku-5-5": "Claude Haiku 5.5",
  "gemini-3.1-flash-lite": "Gemini 3.1 Flash-Lite",
  "gemini-2.5-flash": "Gemini 2.5 Flash",
  "gemini-3.5-flash-lite": "Gemini 3.5 Flash-Lite",
  "gemini-3.8-flash": "Gemini 3.8 Flash",
};
function nice(id?: string): string {
  if (!id) return "";
  if (NICE[id]) return NICE[id];
  if (id.startsWith("Chirp3-HD")) return "Google Chirp 3 HD voice";
  if (id.startsWith("Wavenet")) return "Google WaveNet voice";
  return id;
}

function busNoise(): { stop: () => void } {
  const ctx = new AudioContext();
  const len = ctx.sampleRate * 2;
  const buf = ctx.createBuffer(1, len, ctx.sampleRate);
  const d = buf.getChannelData(0);
  let last = 0;
  for (let i = 0; i < len; i++) {
    const white = Math.random() * 2 - 1;
    last = (last + 0.02 * white) / 1.02;
    d[i] = last * 3.5 + (Math.random() * 2 - 1) * 0.02;
  }
  const src = ctx.createBufferSource();
  src.buffer = buf;
  src.loop = true;
  const gain = ctx.createGain();
  gain.gain.value = 0.35;
  src.connect(gain).connect(ctx.destination);
  src.start();
  return { stop: () => { src.stop(); ctx.close().catch(() => {}); } };
}

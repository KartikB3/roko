"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import CallMe from "@/components/CallMe";
import CasePanel from "@/components/CasePanel";
import Phone from "@/components/Phone";
import { apiBase, getHealth, Health, visitorId, wsUrl } from "@/lib/api";
import { useLiveCall } from "@/lib/useLiveCall";
import { useWatchCall } from "@/lib/useWatchCall";
import { useLang } from "@/lib/i18n";
import { AgentLine, runBankAgent } from "@/lib/bankAgent";

// Roko calls the office for you. The person's phone on the left, the case on the right.
// A scripted demo can play both the person and the office from this one page, for a
// single-screen pitch; otherwise the office is played on /office (any phone or tab).

type Scenario = { name: string; lang: string; person: string[]; office: string[] };

const SCENARIOS: Scenario[] = [
  {
    // No office lines: the practice bank agent answers, with a voice.
    name: "Money gone (Axis Bank)",
    lang: "en",
    person: ["Fifteen thousand rupees went from my Axis Bank account by UPI just now, I didn't send it", "Kartik", "Yes, call them"],
    office: [],
  },
  {
    // No office lines: the practice agent answers as the son, with a voice.
    name: "Son in trouble? (ask the real person)",
    lang: "hi",
    person: [
      "Mere bete ke naam se message aaya hai: Mummy, accident ho gaya, 50,000 bhejo is number pe 98765 43210",
      "Mera beta hai, uska number 98123 12345 hai",
      "Sunita",
      "Haan, call karo",
    ],
    office: [],
  },
  {
    name: "Fake electricity SMS (MSEDCL)",
    lang: "hi",
    person: [
      "Bijli wale ka message aaya hai, MSEDCL ke naam se, aaj raat 9:30 baje connection kat jayega, officer ko 98765 12345 pe call karo",
      "Consumer number 1700 1234 5678 hai",
      "Kartik",
      "Haan, call kar do",
    ],
    office: [
      "Main check karta hoon. Is consumer number par koi bakaya nahi hai, aur MSEDCL personal number se aise message nahi bhejta, ye fraud hai",
      "Complaint number 4471 2093 hai",
    ],
  },
  {
    name: "Wages not paid (employer)",
    lang: "hi",
    person: [
      "Maine do mahine kaam kiya, malik ne November ki 12,000 rupaye salary nahi di",
      "Sharma Construction",
      "98765 43210",
      "Ramesh",
      "Haan",
    ],
    office: ["Haan haan, agle hafte de denge"],
  },
  {
    name: "Fake CBI video call (family)",
    lang: "hi",
    person: [
      "Ek CBI officer video call pe hai, bol raha hai digital arrest hai, jail bhejega",
      "Haan abhi bhi call pe hai",
      "Meri behen ko bulao, 98123 12345",
      "Sunita",
      "Haan",
    ],
    office: ["Haan, main abhi usko call karti hoon"],
  },
];

const CHIPS = ["Haan", "Nahi", "Pata nahi", "Bijli katne ka message aaya hai", "Malik ne salary nahi di", "Police wala dhamki de raha hai"];

export default function HelpPage() {
  const call = useLiveCall();
  const watch = useWatchCall();
  const [health, setHealth] = useState<Health | null | undefined>(undefined);
  const [text, setText] = useState("");
  const [lang, setLang] = useState("hi");
  const { lang: siteLang } = useLang();
  useEffect(() => { if (siteLang !== "en") setLang(siteLang); }, [siteLang]);
  const [judgeCode, setJudgeCodeRaw] = useState("");
  // Kept for this browser tab, so a reload on stage doesn't drop the judge code.
  useEffect(() => { const c = sessionStorage.getItem("roko-judge"); if (c) setJudgeCodeRaw(c); }, []);
  const setJudgeCode = (c: string) => { setJudgeCodeRaw(c); try { sessionStorage.setItem("roko-judge", c); } catch { /* private mode */ } };
  const [scenario, setScenario] = useState<Scenario | null>(null);
  const [step, setStep] = useState(0);
  const [autoOffice, setAutoOffice] = useState(true);
  const [polled, setPolled] = useState<{ case?: any; live_calls?: any[] } | null>(null);
  const [advancing, setAdvancing] = useState(false);
  const officeSocks = useRef<Set<string>>(new Set());
  const [agentOn, setAgentOn] = useState(false);       // Call me with the bank played on this page
  const [agentLines, setAgentLines] = useState<AgentLine[]>([]);

  useEffect(() => { getHealth(visitorId()).then((h) => setHealth(h)); }, []);

  // A "Call me" call on a real phone takes over the screen once it starts.
  const watching = watch.status !== "idle" && watch.status !== "failed";
  const s = watching ? watch.state : call.state;
  const caseId: string | undefined = s.caseInfo?.id;
  const caseToken = watching ? watch.caseToken : s.caseToken;
  const watchLive = watch.status === "in-progress" && !watch.state.ended;

  // Scripted person: answers each time Roko asks something.
  const last = s.transcript[s.transcript.length - 1];
  useEffect(() => {
    if (!scenario || call.status !== "live" || !last || last.who !== "roko" || s.ended) return;
    if (["P_CALLING", "P_WAITING"].includes(last.key || "")) return;
    if (last.key === "P_ANYTHING_ELSE") return;
    const id = setTimeout(() => {
      if (step < scenario.person.length) {
        call.sayAsCaller(scenario.person[step], scenario.lang);
        setStep(step + 1);
      }
    }, 1200);
    return () => clearTimeout(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [last?.seq, call.status]);

  // Scripted office: joins the ringing call with its signed link and answers.
  const playOffice = useCallback((join: string, lines: string[]) => {
    const u = new URL(join, window.location.origin);
    const id = u.searchParams.get("id");
    const token = u.searchParams.get("token");
    if (!id || !token || officeSocks.current.has(id)) return;
    officeSocks.current.add(id);
    const ws = new WebSocket(wsUrl(`/ws/office/${id}?token=${encodeURIComponent(token)}`));
    let i = 0;
    ws.onopen = () => setTimeout(() => ws.send(JSON.stringify({ type: "answer" })), 1500);
    ws.onmessage = (m) => {
      const e = JSON.parse(m.data);
      if (e.type === "office_say" && e.key && ["O_ASK", "O_CLARIFY", "O_CLARIFY_WAGES", "O_REF_ASK", "O_WHO", "O_HELLO"].includes(e.key)) {
        const line = lines[i] ?? (e.key === "O_REF_ASK" ? "Reference number nahi hai" : lines[lines.length - 1]);
        i += 1;
        setTimeout(() => ws.send(JSON.stringify({ type: "utterance", text: line, source: "typed" })), 1800);
      }
      if (e.type === "office_verdict") setTimeout(() => ws.close(), 500);
    };
  }, []);

  useEffect(() => {
    const join = s.office?.join;
    if (!(autoOffice && scenario && join && s.office?.state === "RINGING")) return;
    if (scenario.office.length) { playOffice(join, scenario.office); return; }
    if (officeSocks.current.has(join)) return;
    officeSocks.current.add(join);
    setAgentLines([]);
    runBankAgent(join, s.office?.office || "", scenario.lang, (l) => setAgentLines((x) => [...x, l]));
  }, [s.office?.join, s.office?.state, autoOffice, scenario, playOffice]);

  // After the call (or for follow-ups), the case page polls.
  useEffect(() => {
    if (!caseId || !caseToken) return;
    let stop = false;
    const tick = async () => {
      try {
        const r = await fetch(`${apiBase()}/api/cases/${caseId}?token=${caseToken}`, { cache: "no-store" });
        if (r.ok && !stop) setPolled(await r.json());
      } catch { /* offline for a moment */ }
    };
    tick();
    const id = setInterval(tick, call.status === "live" || watchLive ? 4000 : 2000);
    return () => { stop = true; clearInterval(id); };
  }, [caseId, caseToken, call.status, watchLive]);

  useEffect(() => {
    const live = polled?.live_calls?.[0];
    if (autoOffice && scenario?.office.length && live?.join && live.state === "RINGING") playOffice(live.join, ["Abhi paise nahi hai, nahi denge"]);
  }, [polled, autoOffice, scenario, playOffice]);

  // Call me with "the bank answers on this page": a practice agent picks up Roko's office call here.
  useEffect(() => {
    if (!agentOn || !watching) return;
    const lc = polled?.live_calls?.[0];
    if (!lc?.join || lc.state !== "RINGING" || officeSocks.current.has(lc.join)) return;
    officeSocks.current.add(lc.join);
    setAgentLines([]);
    runBankAgent(lc.join, lc.office || "", s.language || lang, (l) => setAgentLines((x) => [...x, l]));
  }, [polled, agentOn, watching, s.language, lang]);

  const advance = async () => {
    if (!caseId || !caseToken) return;
    setAdvancing(true);
    try {
      await fetch(`${apiBase()}/api/cases/${caseId}/advance?token=${caseToken}`, { method: "POST" });
    } finally {
      setAdvancing(false);
    }
  };

  const live = call.status === "live" || call.status === "connecting" || watching;
  const keyless = health && health.mode === "no-key";
  const begin = (mode: "voice" | "text", sc: Scenario | null = null) => {
    setScenario(sc);
    setStep(0);
    setPolled(null);
    officeSocks.current.clear();
    call.start({ mode, language: sc?.lang || lang, flow: "help", code: judgeCode || undefined, scripted: !!sc });
  };
  const yes = () => call.sendText(s.language === "en" ? "yes" : "haan");
  const no = () => call.sendText(s.language === "en" ? "no" : "nahi");

  return (
    <main className="split-page">
      <div className="replay-head">
        <div>
          <h1>Roko calls the real office for you</h1>
          <p className="muted">
            Tell Roko what happened. It finds the official number in a <Link href="/directory">checked list</Link>, tells you what it will say, and calls only after you say yes.
          </p>
        </div>
      </div>
      {health === null ? <div className="note warn">The voice server isn&apos;t reachable.</div> : null}
      {keyless ? <div className="note">No keys on this server: the browser&apos;s own speech and the rule-based reader are used.</div> : null}
      {call.message ? <div className="note warn">{call.message}</div> : null}

      <div className={`split ${call.status === "idle" ? "idle" : ""}`}>
        <div className="phone-col">
          {watching ? (
            <Phone s={s} elapsed={watch.elapsed} active={watch.status === "in-progress" && !s.ended}
                   footer={<div className="small muted">{watch.status === "ringing" || watch.status === "placing" ? "Ringing your phone…" : "Live from your phone call"}</div>} />
          ) : (
            <Phone s={s} elapsed={call.elapsed} active={live} onCall={health === null ? undefined : () => begin("voice")}
                   onHangup={call.hangup} onDtmf={call.dtmf} interim={call.interim} listening={call.listening}
                   callLabel="Call Roko (mic)" />
          )}
          {watch.status === "ended" ? <button className="btn primary" onClick={() => location.reload()}>New call</button> : null}
          {!live && call.status !== "ended" ? (
            <div className="live-start">
              {true ? (
                <label className="small">Roko speaks&nbsp;
                  <select value={lang} onChange={(e) => setLang(e.target.value)}>
                    <option value="hi">Hindi / Hinglish</option><option value="mr">Marathi</option><option value="kn">Kannada (new)</option><option value="te">Telugu (new)</option><option value="ta">Tamil (beta)</option><option value="bn">Bengali (beta)</option><option value="en">English</option>
                  </select>
                </label>
              ) : null}
              <button className="btn" onClick={() => begin("text")} disabled={health === null}>Type instead</button>
            </div>
          ) : null}
          {call.status === "ended" ? <button className="btn primary" onClick={() => location.reload()}>New call</button> : null}
          {live && !watching ? (
            <form className="typebox" onSubmit={(e) => { e.preventDefault(); call.sendText(text); setText(""); }}>
              <input value={text} onChange={(e) => setText(e.target.value)} placeholder={call.mode === "voice" ? "Speak, or type here" : "Type what you'd say"} />
              <button className="btn primary">Send</button>
            </form>
          ) : null}
          {live && !watching ? <div className="chips">{CHIPS.map((c) => <button key={c} onClick={() => call.sendText(c)}>{c}</button>)}</div> : null}
          <details className="drawer" open>
            <summary>Demo drawer</summary>
            <div className="small muted">Scripted demos type the person&apos;s lines into a live call and, if you leave the box ticked, answer as the office from this page too. Every line is labelled computer-generated.</div>
            <div className="drawer-row">
              {SCENARIOS.map((sc) => <button key={sc.name} className="btn ghost" disabled={live || health === null} onClick={() => begin("text", sc)}>{sc.name}</button>)}
            </div>
            <label className="toggle"><input type="checkbox" checked={autoOffice} onChange={(e) => setAutoOffice(e.target.checked)} /> Play the office from this page (untick to answer on /office)</label>
          </details>
        </div>
        <div className="side-col">
          {call.status === "idle" ? (
            <CallMe status={watch.status} message={watch.message} ready={health === undefined ? null : !!health?.call_me} code={judgeCode}
                    onCodeChange={setJudgeCode} onSendCode={watch.sendCode}
                    onCall={(phone, officePhone, otp) => { setAgentOn(officePhone === "@browser"); officeSocks.current.clear();
                      watch.callMe(phone, { officePhone, code: judgeCode, otp, language: lang }); }} />
          ) : null}
        {agentLines.length ? (
          <section className="agent-call stage">
            {agentLines.some((l) => l.family)
              ? <h3>Roko&apos;s call to your family <span className="pill">practice family member · simulated</span></h3>
              : <h3>Roko&apos;s call to the bank <span className="pill">practice bank agent · simulated</span></h3>}
            {agentLines.map((l, i) => (
              <div key={i} className={`oline ${l.who}`}><div className="who">{l.who === "roko" ? "Roko (AI)" : l.family ? "Family member (practice)" : "Bank (practice agent)"}</div><div className="txt">{l.text}</div></div>
            ))}
          </section>
        ) : null}
        <CasePanel s={s} caseData={polled?.case} liveCalls={polled?.live_calls}
                   onApprove={live && !watching ? yes : undefined} onDecline={live && !watching ? no : undefined}
                   onAdvance={advance} advancing={advancing}
                   officeHint={scenario && autoOffice ? "This page will answer it in a moment." : watching && agentOn ? "The practice bank agent on this page will answer it." : watching ? "Answer it on the second phone, or on /office." : null} />

        </div>
      </div>
    </main>
  );
}

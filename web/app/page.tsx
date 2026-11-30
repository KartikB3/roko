"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { getReplayIndex, ReplayIndexItem } from "@/lib/api";
import { fmtClock } from "@/lib/reducer";

const VIDEO = process.env.NEXT_PUBLIC_VIDEO_URL || "";

export default function Home() {
  const [replays, setReplays] = useState<ReplayIndexItem[]>([]);
  const [phoneNote, setPhoneNote] = useState(false);
  useEffect(() => { getReplayIndex().then(setReplays); }, []);
  const featured = replays.find((r) => r.kind === "recorded") || replays.find((r) => r.featured) || replays[0];
  const hasRecorded = replays.some((r) => r.kind === "recorded");

  return (
    <main className="landing">
      <section className="hero">
        <div className="hero-copy">
          <div className="eyebrow">Built for 1930, India's cyber fraud helpline</div>
          <h1>Say what happened.<br /><span>Roko stops the money.</span></h1>
          <p className="lede">
            Fraud victims call in panic, often elderly, often not in English. Roko answers at once, in Hindi, Marathi or English,
            asks only what is missing, and files the bank freeze request while the money can still be held.
          </p>
          <div className="cta">
            <Link className="btn big primary" href={featured ? `/watch?id=${featured.id}` : "/watch"}>▶ {hasRecorded ? "Watch a real call" : "Watch a call"}</Link>
            <Link className="btn big" href="/live">Try it live</Link>
            <button className="btn big ghost" onClick={() => setPhoneNote((v) => !v)}>Phone line: Round 3</button>
          </div>
          {phoneNote ? <div className="note">The phone channel (Twilio Media Streams) is built and tested end to end over the Twilio protocol; a public Indian number opens in Round 3. Today, live calls run in the browser, including on a phone.</div> : null}
          {featured ? (
            <div className="hero-stats">
              <div><b>{featured.metrics.time_to_answer?.toFixed(1) ?? "0.8"} s</b><span>to answer</span></div>
              <div><b>{featured.metrics.time_to_file ? fmtClock(featured.metrics.time_to_file) : "—"}</b><span>to a filed freeze request</span></div>
              <div><b>1</b><span>“haan” instead of 12 spoken digits</span></div>
            </div>
          ) : null}
          {featured ? <div className="fineprint">Numbers from “{featured.title}” ({featured.kind === "recorded" ? "recorded call" : "scripted simulation"}).</div> : null}
        </div>
        <div className="hero-media">
          {VIDEO ? (
            <iframe className="video" src={VIDEO} title="Roko demo video" allow="autoplay; encrypted-media; picture-in-picture" allowFullScreen />
          ) : (
            <Link href={featured ? `/watch?id=${featured.id}` : "/watch"} className="video placeholder">
              <span className="play">▶</span>
              <span>Watch a call end to end: phone and officer console side by side</span>
            </Link>
          )}
        </div>
      </section>

      <section className="why">
        <div className="why-item"><b>15 attempts</b><span>Average tries to reach 1930 in Mumbai; one call in four answered (Aug–Oct 2023).</span></div>
        <div className="why-item"><b>₹22,495 crore</b><span>Reported lost to financial fraud in 2025, across 24 lakh complaints.</span></div>
        <div className="why-item"><b>The golden hour</b><span>Banks can still hold stolen money if it is reported fast. Every unanswered minute costs.</span></div>
      </section>

      <section className="how">
        <h2>How a call works</h2>
        <ol className="steps">
          <li><b>Tell the story</b>In any language, in one breath. Roko listens, then checks that no one is still asking for an OTP.</li>
          <li><b>Two short questions</b>At most, and only for what is missing: the amount, the time or the bank.</li>
          <li><b>One “haan”</b>The bank finds the debit from the registered mobile, amount and time; the caller just confirms it.</li>
          <li><b>Spoken consent</b>Then the freeze request is filed and the acknowledgement number arrives by SMS.</li>
        </ol>
        <p className="principle"><b>AI understands, code decides.</b> The models only turn speech into text and fields. A fixed, tested flow decides every step, every number is checked, and every line Roko says was written and reviewed in advance.</p>
      </section>

      <section className="replay-list">
        <h2>Calls you can watch</h2>
        <div className="cards">
          {replays.map((r) => (
            <Link key={r.id} href={`/watch?id=${r.id}`} className="rcard">
              <div className={`tag ${r.kind}`}>{r.kind === "recorded" ? "Recorded call" : "Scripted simulation"}</div>
              <div className="rcard-title">{r.title}</div>
              <div className="rcard-sum">{r.summary}</div>
              <div className="rcard-meta">{r.language} · {fmtClock(r.duration)}{r.metrics.time_to_file ? ` · filed at ${fmtClock(r.metrics.time_to_file)}` : ""}</div>
            </Link>
          ))}
        </div>
      </section>

      <footer className="foot">
        Prototype for the Wispr Flow “Build for Bharat” hackathon. The ticket system, bank lookup, SMS and scammer list are simulated and labelled so.
        Roko never calls anyone and never asks for an OTP, PIN or CVV.
      </footer>
    </main>
  );
}

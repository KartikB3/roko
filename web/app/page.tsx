"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { getReplayIndex, ReplayIndexItem } from "@/lib/api";
import { fmtClock } from "@/lib/reducer";

const VIDEO = process.env.NEXT_PUBLIC_VIDEO_URL || "";

export default function Home() {
  const [replays, setReplays] = useState<ReplayIndexItem[]>([]);
  useEffect(() => { getReplayIndex().then(setReplays); }, []);
  const featured = replays.find((r) => r.kind === "recorded") || replays.find((r) => r.featured) || replays[0];
  const hasRecorded = replays.some((r) => r.kind === "recorded");

  return (
    <main className="landing">
      <section className="hero">
        <div className="hero-copy">
          <div className="eyebrow">An AI that makes the call you can&apos;t</div>
          <h1>Not sure it&apos;s real?<br /><span>Roko calls the real office for you.</span></h1>
          <p className="lede">
            A “your power will be cut tonight” SMS. A “CBI officer” on a video call. Wages your employer won&apos;t pay.
            Tell Roko in Hindi, Marathi or English. It finds the office&apos;s official number in a checked list, tells you exactly
            what it will say, calls only after you say yes, says it is an AI, asks one question, and brings back the answer.
            Then it keeps going until it is solved.
          </p>
          <div className="cta">
            <Link className="btn big primary" href="/help">▶ Try it: Roko calls for you</Link>
            <Link className="btn big" href="/office">Play the office</Link>
            <Link className="btn big ghost" href="/directory">The checked numbers</Link>
          </div>
          <div className="fineprint">Demo: calls ring the office page, or a test phone, instead of real offices. Money already gone? Roko still files the bank freeze request: <Link href={featured ? `/watch?id=${featured.id}` : "/watch"}>watch that flow</Link>.</div>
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
        <h2>How it works</h2>
        <ol className="steps">
          <li><b>Say what happened</b>In any language, in one breath: a message you doubt, money you are owed, a threat.</li>
          <li><b>See the plan</b>Which office, which official number and where it was checked, the one question Roko will ask, and what it will never say. Nothing is dialled until you say yes.</li>
          <li><b>Roko calls, as an AI</b>It says who it is and for whom, asks that one question, and reads the answer into a yes, no or date.</li>
          <li><b>It keeps going</b>Tells you the answer, asks again when a promised date passes, drafts the free claim, or calls your family when you are threatened.</li>
        </ol>
        <p className="principle"><b>AI understands, code decides.</b> Models turn speech into text and fields. Code picks every step and every line, and a safety check runs on each sentence Roko says on a call: it never pays, agrees to anything, shares an OTP or PIN, says digits you didn&apos;t approve, or dials 112 or 1930.</p>
      </section>

      <section className="replay-list">
        <h2>The report flow: money already gone</h2>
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
        Prototype for the Scaler × Wispr Flow hackathon. An independent demo service, not a government helpline. The bank lookup, ticket system and SMS
        are simulated and labelled so; in demo mode Roko&apos;s calls ring the office page, not real offices. Roko never asks anyone for an OTP, PIN or CVV.
      </footer>
    </main>
  );
}

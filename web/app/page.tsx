"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import CheckCard from "@/components/CheckCard";
import HeroCheck from "@/components/HeroCheck";
import { getReplayIndex, ReplayIndexItem } from "@/lib/api";
import { fmtClock } from "@/lib/reducer";

const LANG: Record<string, string> = { hi: "Hindi", en: "English", mr: "Marathi", kn: "Kannada", te: "Telugu" };

function language(code: string) {
  const base = (code || "").split("-")[0];
  return LANG[base] || code;
}

export default function Home() {
  const [replays, setReplays] = useState<ReplayIndexItem[]>([]);
  useEffect(() => { getReplayIndex().then(setReplays); }, []);

  return (
    <main className="home">
      <section className="hero">
        <div className="hero-copy">
          <h1>Not sure a message is real? Roko calls the real office and asks.</h1>
          <p className="lede">
            Tell Roko what happened, in Hindi, Marathi, Kannada, Telugu or English. It finds the office&apos;s official number in a checked
            list, calls only after you say yes, says it&apos;s an AI, asks one question, and tells you what the office said.
          </p>
          <div className="cta">
            <Link className="btn primary big" href="/help">Call me now</Link>
            <Link className="btn big" href="/office">Answer as the office</Link>
          </div>
          <p className="fineprint">
            This is a demo. Roko&apos;s calls ring a test phone or the office page, not real offices.
          </p>
        </div>
        <HeroCheck />
      </section>

      <section className="band checker" id="check">
        <h2>Got a message you&apos;re not sure about?</h2>
        <p className="muted">Paste it here. Roko checks it against India&apos;s own rules and says why, with a source for each rule. No call needed.</p>
        <CheckCard compact />
      </section>

      <section className="band">
        <h2>What happens on a call</h2>
        <ol className="flow">
          <li><b>You tell Roko</b><span>In one breath, in your language: a message you doubt, wages someone owes you, or a threat.</span></li>
          <li><b>Roko shows the plan</b><span>Which office, its official number and where that number came from, the one question, and what Roko will never say.</span></li>
          <li><b>You say yes</b><span>Nothing is dialled before that. The number in the message is never dialled at all.</span></li>
          <li><b>Roko calls and reports back</b><span>It says it&apos;s an AI, asks the question, and tells you the answer. If nobody picks up, it offers one more try.</span></li>
        </ol>
      </section>

      <section className="band rules">
        <div>
          <h2>Rules the code enforces</h2>
          <p className="muted">The AI only turns speech into text and a few checked fields. Code decides every step, and every sentence Roko says is written in advance and checked before it&apos;s spoken.</p>
        </div>
        <ul className="rule-list">
          <li>Never asks for an OTP, PIN or password, and stops you if you start reading one out</li>
          <li>Never dials 112, 100, 108, 1930 or any emergency line</li>
          <li>Never pays, promises or agrees to anything on your behalf</li>
          <li>Calls an office only on a number from its checked list, at most three times a day</li>
          <li>Says it&apos;s an AI in its first sentence, every call</li>
          <li>Rings a visitor&apos;s phone only after a one-time code sent to it</li>
        </ul>
      </section>

      <section className="band">
        <h2>Watch a recorded run</h2>
        <p className="muted">These play in the browser, even with the server off.</p>
        <ul className="runs">
          {replays.slice(0, 4).map((r) => (
            <li key={r.id}>
              <Link href={`/watch?id=${r.id}`}>
                <span className="run-title">{r.title}</span>
                <span className="run-sum">{r.summary}</span>
                <span className="run-meta">{language(r.language)}, {fmtClock(r.duration)}, {r.kind === "recorded" ? "recorded call" : "scripted simulation"}</span>
              </Link>
            </li>
          ))}
        </ul>
        {replays.length > 4 ? <p className="more"><Link href="/watch">All {replays.length} recorded runs</Link></p> : null}
      </section>

      <section className="band next">
        <h2>Where this goes</h2>
        <p>
          Today, the office side is a person answering the phone. Next, an office connects its own records, and Roko&apos;s one
          question (&ldquo;is anything due on this consumer number?&rdquo;) is answered in seconds, with no queue and no phone menu.
          The phone call stays as the fallback for offices that aren&apos;t connected.
        </p>
      </section>

      <footer className="foot">
        Built for the Scaler × Wispr Flow hackathon. Roko is an independent demo, not a government helpline. The bank, ticket
        system and SMS are simulated and labelled so. <a href="https://github.com/KartikB3/roko" target="_blank" rel="noreferrer">Source on GitHub</a>
      </footer>
    </main>
  );
}

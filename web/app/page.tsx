"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import CheckCard from "@/components/CheckCard";
import HeroCall from "@/components/HeroCall";
import QR from "@/components/QR";
import { getReplayIndex, ReplayIndexItem } from "@/lib/api";
import { LANGS, useLang } from "@/lib/i18n";
import { fmtClock } from "@/lib/reducer";

const LANG: Record<string, string> = { hi: "Hindi", en: "English", mr: "Marathi", kn: "Kannada", te: "Telugu" };
const ROKO_NUMBER = { display: "+1 984 333 5620", tel: "+19843335620" };
const MISSED_NUMBER = { display: "+1 949 368 0637", tel: "+19493680637" };

// What a person says, in one of the five languages, for each thing Roko does. These stay in their
// own language whatever the site's language is: the point is that any of them works.
const SAYS: { lang: string; text: string }[] = [
  { lang: "hi", text: "मेरे खाते से ₹15,000 चले गए। मैंने नहीं भेजे।" },
  { lang: "en", text: "Got an SMS saying my SBI KYC is pending, with a link to sbi-kyc-update.xyz. Is it real?" },
  { lang: "mr", text: "मालकाने दोन महिन्यांचा पगार दिला नाही." },
  { lang: "kn", text: "ಸಿಬಿಐ ಅಧಿಕಾರಿ ವಿಡಿಯೋ ಕಾಲ್‌ನಲ್ಲಿದ್ದಾರೆ, ಡಿಜಿಟಲ್ ಅರೆಸ್ಟ್ ಅಂತಿದ್ದಾರೆ." },
  { lang: "te", text: "ఫోన్‌లో ఒకతను OTP చెప్పమంటున్నాడు." },
];

// The headline is a setup and a punchline: two sentences in every language.
function pair(h1: string): [string, string] {
  const m = h1.match(/^(.+?[.।])\s+(.+)$/);
  return m ? [m[1], m[2]] : ["", h1];
}

function language(code: string) {
  return LANG[(code || "").split("-")[0]] || code;
}

export default function Home() {
  const { d } = useLang();
  const [replays, setReplays] = useState<ReplayIndexItem[]>([]);
  useEffect(() => { getReplayIndex().then(setReplays); }, []);

  return (
    <main className="home">
      <section className="hero">
        <div className="hero-copy">
          <h1 className="h1-pair">
            <span className="h1-setup">{pair(d.hero.h1)[0]}</span>{" "}
            <span className="h1-punch">{pair(d.hero.h1)[1]}</span>
          </h1>
          <p className="lede">{d.hero.lede}</p>
          <div className="callbox">
            <div className="callbox-main">
              <span className="callbox-k">{d.hero.callRoko}</span>
              <a className="callbox-num" href={`tel:${ROKO_NUMBER.tel}`}>{ROKO_NUMBER.display}</a>
              <Link className="btn primary big" href="/help">{d.hero.callYou}</Link>
              <span className="callbox-note">{d.hero.usNote}</span>
              <span className="callbox-note">{d.hero.missed} <a href={`tel:${MISSED_NUMBER.tel}`}>{MISSED_NUMBER.display}</a></span>
            </div>
            <div className="callbox-qr">
              <QR label={d.hero.qr} />
              <span>{d.hero.qr}</span>
            </div>
          </div>
          <p className="fineprint">{d.hero.fine}</p>
        </div>
        <HeroCall />
      </section>

      <section className="band who">
        <div className="who-head">
          <h2>{d.who.h2}</h2>
          <p className="muted">{d.who.sub}</p>
        </div>
        <ul className="who-list">
          {d.who.rows.map((row, i) => (
            <li key={i}>
              <blockquote className="who-say" lang={SAYS[i].lang}>
                <p>{SAYS[i].text}</p>
                <cite>{LANGS.find((l) => l.code === SAYS[i].lang)?.name}</cite>
              </blockquote>
              <div className="who-calls">
                <span className="who-k">{d.who.callsLabel}</span>
                <b>{row.who}</b>
              </div>
              <p className="who-does">{row.does}</p>
            </li>
          ))}
        </ul>
      </section>

      <section className="band checker" id="check">
        <h2>{d.check.h2}</h2>
        <p className="muted">{d.check.sub}</p>
        <CheckCard compact />
      </section>

      <section className="band">
        <h2>{d.flow.h2}</h2>
        <ol className="flow">
          {d.flow.steps.map((s, i) => (
            <li key={i}><b>{s.b}</b><span>{s.s}</span></li>
          ))}
        </ol>
      </section>

      <section className="band rules">
        <div>
          <h2>{d.rules.h2}</h2>
          <p className="muted">{d.rules.sub}</p>
        </div>
        <ul className="rule-list">
          {d.rules.list.map((r, i) => <li key={i}>{r}</li>)}
        </ul>
      </section>

      <section className="band">
        <h2>{d.runs.h2}</h2>
        <p className="muted">{d.runs.sub}</p>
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
        {replays.length > 4 ? <p className="more"><Link href="/watch">{d.runs.all.replace("{n}", String(replays.length))}</Link></p> : null}
      </section>

      <section className="band next">
        <h2>{d.next.h2}</h2>
        <p>{d.next.p}</p>
      </section>

      <footer className="foot">
        {d.foot.text} <a href="https://github.com/KartikB3/roko" target="_blank" rel="noreferrer">{d.foot.src}</a>
      </footer>
    </main>
  );
}

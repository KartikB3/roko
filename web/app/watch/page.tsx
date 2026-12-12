"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import CasePanel from "@/components/CasePanel";
import ConsolePanel from "@/components/ConsolePanel";
import Phone from "@/components/Phone";
import { getReplayIndex, ReplayIndexItem } from "@/lib/api";
import { fmtClock } from "@/lib/reducer";
import { useReplay } from "@/lib/useReplay";

function Watch() {
  const params = useSearchParams();
  const router = useRouter();
  const [index, setIndex] = useState<ReplayIndexItem[]>([]);
  useEffect(() => { getReplayIndex().then(setIndex); }, []);
  const fallback = index.find((r) => r.kind === "recorded")?.id || index.find((r) => r.featured)?.id || index[0]?.id || null;
  const id = params.get("id") || fallback;
  const source = params.get("src") === "api" ? "api" : "static";
  const r = useReplay(id, source);
  const startedAt = r.startedAt;
  const now = new Date(startedAt.getTime() + r.pos * 1000);
  const progress = r.data ? Math.min(100, (r.pos / Math.max(1, r.data.duration)) * 100) : 0;
  const label = r.data?.label;

  return (
    <main className="split-page">
      <div className="replay-bar">
        <div className="replay-tabs">
          {index.map((x) => (
            <button key={x.id} className={x.id === id ? "on" : ""} onClick={() => router.replace(`/watch?id=${x.id}`)}>
              {x.kind === "recorded" ? "● " : ""}{x.title.split(":")[0]}
            </button>
          ))}
        </div>
      </div>
      <div className="replay-head">
        <div>
          <h1>{r.data?.title || "Recorded call"}</h1>
          {r.data?.summary ? <p className="muted">{r.data.summary}</p> : null}
        </div>
        <div className="controls">
          {r.playing ? <button className="btn primary" onClick={r.pause}>❚❚ Pause</button>
            : <button className="btn primary" onClick={r.play} disabled={!r.data}>▶ {r.pos > 0 ? "Resume" : "Play call"}</button>}
          <button className="btn ghost" onClick={r.restart} disabled={!r.data}>↺ Restart</button>
          <button className="btn ghost" onClick={() => r.setRate(r.rate === 1 ? 2 : r.rate === 2 ? 4 : 1)} disabled={!r.data}>{r.rate}×</button>
          <button className="btn ghost" onClick={r.finish} disabled={!r.data}>⏭ Result</button>
          {r.data?.kind === "scripted" ? (
            <label className="toggle"><input type="checkbox" checked={r.voice} onChange={(e) => r.setVoice(e.target.checked)} /> Browser voice</label>
          ) : null}
          <span className="time">{fmtClock(r.pos)} / {fmtClock(r.data?.duration || 0)}</span>
        </div>
      </div>
      <div className="progress"><div style={{ width: `${progress}%` }} /></div>
      {label ? <div className={`label-banner ${r.data?.kind}`}>{label}</div> : null}
      {r.error ? <div className="note">Couldn't load this replay ({r.error}). <Link href="/watch">Pick another</Link>.</div> : null}
      <div className="split">
        <Phone s={r.state} elapsed={Math.max(0, r.pos - 0.8)} active={r.playing || r.pos > 0} clockBase={startedAt}
               onCall={r.data ? r.play : undefined} callLabel="Play this call" />
        {r.data?.flow === "help" || r.state.flow === "help" ? <CasePanel s={r.state} /> : <ConsolePanel s={r.state} now={now} />}
      </div>
    </main>
  );
}

export default function WatchPage() {
  return <Suspense fallback={<main className="split-page"><p>Loading…</p></main>}><Watch /></Suspense>;
}

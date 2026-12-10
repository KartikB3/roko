"use client";

import { useEffect, useState } from "react";
import { apiBase, withCode } from "@/lib/api";

// The checked directory: every number Roko may call, where it was read and when.

export default function DirectoryPage() {
  const [d, setD] = useState<{ checked_on: string; about: string; entries: any[]; wanted_count?: number } | null>(null);
  const [wanted, setWanted] = useState<{ name: string; kind: string | null; asks: number; last: string }[] | null>(null);
  const [err, setErr] = useState(false);
  useEffect(() => {
    fetch(`${apiBase()}/api/directory`).then((r) => r.json()).then(setD).catch(() => setErr(true));
    // names come from what callers said, so only staff see them; everyone sees the count
    fetch(withCode(`${apiBase()}/api/directory/wanted`)).then((r) => (r.ok ? r.json() : null)).then((j) => setWanted(j?.wanted ?? null)).catch(() => {});
  }, []);
  return (
    <main className="landing">
      <h1>Numbers Roko may call</h1>
      <p className="lede">{d?.about || "Loading…"}</p>
      {err ? <div className="note warn">The voice server isn&apos;t reachable.</div> : null}
      {d ? <p className="muted">Last checked {d.checked_on}. {d.entries.filter((e) => e.status === "checked").length} of {d.entries.length} entries checked on the organisation&apos;s own site or a government page.</p> : null}
      {d?.wanted_count ? (
        <section className="card">
          <h3>Asked about, not checked yet ({d.wanted_count})</h3>
          <p className="small muted">Every case adds to the list: when someone asks about an organisation the list doesn&apos;t have, Roko calls no one and queues the name here, to be checked on the organisation&apos;s own site.</p>
          {wanted?.length ? (
            <ul className="plain">{wanted.map((w) => <li key={w.name}><b>{w.name}</b> <span className="muted small">{w.kind ? `${w.kind} · ` : ""}asked {w.asks}× · last {w.last.replace("T", " ")}</span></li>)}</ul>
          ) : <p className="small muted">Names are shown to staff only (they come from what callers said).</p>}
        </section>
      ) : null}
      <div className="dir">
        {d?.entries.map((e) => (
          <div key={e.id} className={`dir-row ${e.status}`}>
            <div className="dir-main">
              <b>{e.name}</b> <span className="muted small">{e.kind} · {e.region}</span>
              <div className="dir-nums">
                {e.numbers.length ? e.numbers.map((n: any) => <span key={n.display} className="num">{n.display}</span>) : <span className="muted small">no phone line</span>}
              </div>
              {e.known_answer ? <div className="small"><b>Known answer:</b> {e.known_answer.en}</div> : null}
              {e.note ? <div className="small muted">{e.note}</div> : null}
              {e.ladder?.length ? (
                <div className="small muted">Then: {e.ladder.map((l: any) => `${l.step}${l.after_days ? ` (+${l.after_days} d, ${l.basis === "rule" ? "rule" : "Roko's pace"})` : ""}`).join(" → ")}</div>
              ) : null}
            </div>
            <div className="dir-side">
              <span className={`pill st-${e.status}`}>{e.status}</span>
              <span className={`pill ${e.roko_dials ? "ok" : ""}`}>{e.roko_dials ? "Roko may dial" : "never dialled"}</span>
              <a className="small" href={e.source} target="_blank" rel="noreferrer">source</a>
            </div>
          </div>
        ))}
      </div>
    </main>
  );
}

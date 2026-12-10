"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import ConsolePanel from "@/components/ConsolePanel";
import { apiBase, consoleCode, getReplayIndex, ReplayIndexItem, setConsoleCode, withCode, wsUrl } from "@/lib/api";
import { CallEvent, CallState, emptyState, END_REASON, fmtClock, reduce } from "@/lib/reducer";

interface Row { id: string; channel: string; live: boolean; state: CallState; started?: string }

// One officer watches every call: live ones stream in over a WebSocket; finished ones and
// recorded replays open from the list.
export default function ConsolePage() {
  const [calls, setCalls] = useState<Record<string, Row>>({});
  const [past, setPast] = useState<{ call_id: string; channel: string; started_at: string; end_reason: string; ack_no?: string }[]>([]);
  const [replays, setReplays] = useState<ReplayIndexItem[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [connected, setConnected] = useState<boolean | null>(null);
  const [locked, setLocked] = useState(false);
  const [codeInput, setCodeInput] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [, setTick] = useState(0);
  const callsRef = useRef(calls);
  callsRef.current = calls;

  const apply = useCallback((e: CallEvent) => {
    const id = e.call_id as string;
    if (!id) return;
    setCalls((prev) => {
      const row = prev[id] || { id, channel: e.channel || "web", live: true, state: emptyState(id) };
      const state = reduce(row.state, e);
      return { ...prev, [id]: { ...row, state, live: !state.ended, channel: state.channel } };
    });
    setSelected((sel) => sel ?? id);
  }, []);

  useEffect(() => {
    let ws: WebSocket | null = null;
    let stop = false;
    const connect = () => {
      ws = new WebSocket(wsUrl(withCode("/ws/console")));
      ws.onopen = () => setConnected(true);
      ws.onclose = (ev) => {
        setConnected(false);
        if (ev.code === 4401) { setLocked(true); stop = true; return; }
        if (!stop) setTimeout(connect, 3000);
      };
      ws.onerror = () => setConnected(false);
      ws.onmessage = (m) => {
        const msg = JSON.parse(m.data);
        if (msg.type === "error") { setLocked(true); stop = true; return; }
        if (msg.type === "snapshot") {
          setLocked(false);
          const rows: Record<string, Row> = {};
          for (const c of msg.calls) {
            let st = emptyState(c.call_id);
            for (const e of c.events) st = reduce(st, e);
            rows[c.call_id] = { id: c.call_id, channel: c.channel, live: !c.ended, state: st, started: c.started_at };
          }
          setCalls((prev) => ({ ...rows, ...prev }));
        } else apply(msg);
      };
    };
    connect();
    fetch(withCode(`${apiBase()}/api/calls?limit=20`)).then((r) => (r.ok ? r.json() : { calls: [] })).then((d) => setPast(d.calls || [])).catch(() => {});
    getReplayIndex().then(setReplays);
    const t = setInterval(() => setTick((x) => x + 1), 1000);
    return () => { stop = true; ws?.close(); clearInterval(t); };
  }, [apply, attempt]);

  const openPast = async (id: string) => {
    if (callsRef.current[id]) { setSelected(id); return; }
    const r = await fetch(withCode(`${apiBase()}/api/calls/${id}`));
    if (!r.ok) return;
    const d = await r.json();
    let st = emptyState(id);
    for (const e of d.events || []) st = reduce(st, e);
    setCalls((prev) => ({ ...prev, [id]: { id, channel: d.channel, live: false, state: st, started: d.started_at } }));
    setSelected(id);
  };

  const row = selected ? calls[selected] : null;
  const rows = Object.values(calls).sort((a, b) => Number(b.live) - Number(a.live) || (b.started || "").localeCompare(a.started || ""));
  const liveCount = rows.filter((r) => r.live).length;

  return (
    <main className="console-page">
      <aside className="calls">
        <div className="calls-head">
          <b>Calls</b>
          <span className={`conn ${connected ? "on" : ""}`}>{connected === null ? "…" : connected ? `${liveCount} live` : "offline"}</span>
        </div>
        {rows.length === 0 ? <div className="muted small pad">No live calls. Start one from <Link href="/live">Try it live</Link>.</div> : null}
        {rows.map((r) => (
          <button key={r.id} className={`call-row ${selected === r.id ? "on" : ""}`} onClick={() => setSelected(r.id)}>
            <span className={`dot ${r.live ? "live" : ""}`} />
            <span className="call-row-main">
              <b>{r.state.fields.amount_inr?.display || "New call"}</b>
              <span className="muted small">{r.channel} · {r.live ? `${r.state.state.toLowerCase()} · ${fmtClock(r.state.t)}` : END_REASON[r.state.ended?.reason || ""] || "ended"}</span>
            </span>
          </button>
        ))}
        {past.filter((p) => !calls[p.call_id]).length ? <div className="calls-sub">Earlier today</div> : null}
        {past.filter((p) => !calls[p.call_id]).map((p) => (
          <button key={p.call_id} className="call-row" onClick={() => openPast(p.call_id)}>
            <span className="dot" />
            <span className="call-row-main"><b>{p.call_id}</b><span className="muted small">{p.channel} · {END_REASON[p.end_reason] || p.end_reason || "ended"}</span></span>
          </button>
        ))}
        <div className="calls-sub">Replays</div>
        {replays.map((r) => (
          <Link key={r.id} className="call-row" href={`/watch?id=${r.id}`}>
            <span className="dot replay" />
            <span className="call-row-main"><b>{r.title.split(":")[0]}</b><span className="muted small">{r.kind === "recorded" ? "recorded call" : "scripted simulation"}</span></span>
          </Link>
        ))}
      </aside>
      <section className="console-main">
        {locked ? (
          <form className="note warn" onSubmit={(e) => { e.preventDefault(); setConsoleCode(codeInput.trim()); setLocked(false); setAttempt((a) => a + 1); }}>
            This console is locked. Enter the console passcode to watch live calls.{" "}
            <input value={codeInput} onChange={(e) => setCodeInput(e.target.value)} placeholder="Passcode" type="password" />{" "}
            <button className="btn primary">Unlock</button>
            {consoleCode() ? <span className="small muted"> The saved passcode was not accepted.</span> : null}
          </form>
        ) : null}
        {row ? (
          <ConsolePanel s={row.state} now={new Date()}
                        onTakeover={row.live ? () => fetch(withCode(`${apiBase()}/api/calls/${row.id}/takeover`), { method: "POST" }) : undefined}
                        exportHref={withCode(`${apiBase()}/api/calls/${row.id}/export`)} />
        ) : (
          <div className="empty-console">
            <h2>One officer, many calls</h2>
            <p className="muted">Live calls appear here the moment they start: fields fill in, the golden-hour timer runs, and the officer can take over with the full context.</p>
            <div className="cta"><Link className="btn primary" href="/live">Start a live call</Link><Link className="btn" href="/watch">Watch a recorded call</Link></div>
          </div>
        )}
      </section>
    </main>
  );
}

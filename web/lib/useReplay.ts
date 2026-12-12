"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { apiBase } from "./api";
import { CallEvent, CallState, emptyState, reduce } from "./reducer";
import { Speaker } from "./voice";

export interface ReplayData {
  call_id: string;
  kind: "scripted" | "recorded";
  label: string;
  title?: string;
  summary?: string;
  channel: string;
  language: string;
  duration: number;
  metrics?: Record<string, number>;
  flow?: string;
  events: CallEvent[];
}

// Plays a recorded or scripted call: the same events a live call produces, on a timeline,
// with each line's audio clip (recorded calls) or the browser's voice (scripted ones).
export function useReplay(id: string | null, source: "static" | "api" = "static") {
  const [data, setData] = useState<ReplayData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [state, setState] = useState<CallState>(emptyState());
  const [pos, setPos] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [voice, setVoice] = useState(true);
  const idx = useRef(0);
  const posRef = useRef(0);
  const last = useRef<number | null>(null);
  const raf = useRef<number | null>(null);
  const speaker = useRef<Speaker | null>(null);
  const voiceRef = useRef(true);
  voiceRef.current = voice;
  const [rate, setRate] = useState(1);
  const rateRef = useRef(1);
  rateRef.current = rate;

  const clipBase = source === "api" ? `${apiBase()}/api/calls/${id}/clips/` : `/replays/${id}/`;

  useEffect(() => {
    if (!id) return;
    let cancelled = false;
    setData(null);
    setError(null);
    const url = source === "api" ? `${apiBase()}/api/calls/${id}/replay` : `/replays/${id}/replay.json`;
    fetch(url, { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then((d: ReplayData) => { if (!cancelled) { setData(d); reset(); } })
      .catch((e) => { if (!cancelled) setError(String(e)); });
    return () => { cancelled = true; stopLoop(); speaker.current?.stop(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, source]);

  const stopLoop = () => {
    if (raf.current !== null) cancelAnimationFrame(raf.current);
    raf.current = null;
    last.current = null;
  };

  const reset = useCallback(() => {
    stopLoop();
    speaker.current?.stop();
    idx.current = 0;
    posRef.current = 0;
    setPos(0);
    setPlaying(false);
    setState(emptyState(id || ""));
  }, [id]);

  const tick = useCallback((ts: number) => {
    if (!data) return;
    if (last.current === null) last.current = ts;
    const dt = (ts - last.current) / 1000;
    last.current = ts;
    // Scripted calls are voiced by the browser, whose lines run longer than the script's
    // timings: hold the clock while a line is still being spoken, so no line is cut off
    // and the screen stays in step with what you hear.
    if (data.kind === "scripted" && voiceRef.current && speaker.current?.busy) {
      raf.current = requestAnimationFrame(tick);
      return;
    }
    posRef.current += dt * rateRef.current;
    const events = data.events;
    let s: CallState | null = null;
    while (idx.current < events.length && events[idx.current].t <= posRef.current) {
      const e = events[idx.current];
      idx.current += 1;
      s = reduce(s ?? stateRef.current, e);
      voiceFor(e);
    }
    if (s) { stateRef.current = s; setState(s); }
    setPos(posRef.current);
    if (idx.current >= events.length && posRef.current >= data.duration + 0.5) {
      setPlaying(false);
      stopLoop();
      return;
    }
    raf.current = requestAnimationFrame(tick);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data]);

  const stateRef = useRef<CallState>(state);
  stateRef.current = state;

  const voiceFor = (e: CallEvent) => {
    if (!speaker.current) speaker.current = new Speaker();
    const sp = speaker.current;
    if (e.type === "say" || (e.type === "caption" && !e.redacted)) {
      if (e.clip) {
        // recorded calls are retimed so each clip starts after the previous one ends
        sp.push({ url: clipBase + e.clip, text: e.text, lang: e.lang || e.language || "hi" });
      } else if (voiceRef.current && !e.unclear) {
        sp.push({ text: e.text, lang: e.lang || e.language || "hi", caller: e.type === "caption", slow: e.slow });
      }
    }
  };

  const play = useCallback(() => {
    if (!data) return;
    if (idx.current >= data.events.length) {
      idx.current = 0;
      posRef.current = 0;
      stateRef.current = emptyState(id || "");
      setState(stateRef.current);
    }
    setPlaying(true);
    stopLoop();
    raf.current = requestAnimationFrame(tick);
  }, [data, tick, id]);

  const pause = useCallback(() => {
    setPlaying(false);
    stopLoop();
    speaker.current?.stop();
  }, []);

  // Jump to the end: every remaining event at once (the case's final state, for a short clip).
  const finish = useCallback(() => {
    if (!data) return;
    stopLoop();
    speaker.current?.stop();
    let s = stateRef.current;
    while (idx.current < data.events.length) {
      s = reduce(s, data.events[idx.current]);
      idx.current += 1;
    }
    stateRef.current = s;
    setState(s);
    posRef.current = data.duration;
    setPos(data.duration);
    setPlaying(false);
  }, [data]);

  const startedAt = state.startedAt ? new Date(state.startedAt) : data?.events?.[0]?.started_at ? new Date(data.events[0].started_at) : new Date();
  return { data, error, state, pos, playing, play, pause, restart: () => { reset(); setTimeout(play, 50); }, voice, setVoice, startedAt,
           rate, setRate, finish };
}

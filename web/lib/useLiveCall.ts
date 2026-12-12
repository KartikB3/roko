"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { apiBase, visitorId, wsUrl } from "./api";
import { Mic, browserRecognizer } from "./mic";
import { bcp47, CallEvent, CallState, emptyState, reduce } from "./reducer";
import { Speaker } from "./voice";

export type LiveStatus = "idle" | "connecting" | "live" | "ended" | "error" | "limited";

// A live browser call: microphone → server (or the browser's own recogniser without keys),
// events back → phone and console, Roko's voice played in order.
export function useLiveCall() {
  const [status, setStatus] = useState<LiveStatus>("idle");
  const [state, setState] = useState<CallState>(emptyState());
  const [message, setMessage] = useState<string | null>(null);
  const [interim, setInterim] = useState("");
  const [listening, setListening] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [mode, setMode] = useState<"voice" | "text">("voice");
  const [stt, setStt] = useState<"server" | "browser" | "text">("text");
  const [callToken, setCallToken] = useState<string | null>(null);
  const ws = useRef<WebSocket | null>(null);
  const speaker = useRef<Speaker | null>(null);
  const mic = useRef<Mic | null>(null);
  const rec = useRef<ReturnType<typeof browserRecognizer>>(null);
  const started = useRef<number>(0);
  const stateRef = useRef<CallState>(state);
  const recLang = useRef("hi-IN");
  const sttRef = useRef<"server" | "browser" | "text">("text");

  const send = (obj: unknown) => {
    if (ws.current?.readyState === WebSocket.OPEN) ws.current.send(JSON.stringify(obj));
  };

  useEffect(() => {
    if (status !== "live") return;
    const id = setInterval(() => setElapsed((Date.now() - started.current) / 1000), 250);
    return () => clearInterval(id);
  }, [status]);

  const cleanup = useCallback(() => {
    mic.current?.stop();
    mic.current = null;
    rec.current?.stop();
    rec.current = null;
    setListening(false);
  }, []);

  useEffect(() => () => { cleanup(); speaker.current?.stop(); ws.current?.close(); }, [cleanup]);

  const onEvent = useCallback((e: CallEvent) => {
    if (e.type === "error") {
      setMessage(e.message);
      setStatus("error");
      return;
    }
    const s = reduce(stateRef.current, e);
    stateRef.current = s;
    setState(s);
    if (e.type === "language" && rec.current && sttRef.current === "browser") {
      recLang.current = bcp47(e.language);
    }
    if (e.type === "say") {
      speaker.current?.push({ audio: e.audio, mime: e.audio_mime, text: e.text, lang: e.lang, slow: e.slow });
    }
    if (e.type === "call_ended") {
      setStatus("ended");
      setTimeout(() => { cleanup(); ws.current?.close(); }, 9000);
    }
  }, [cleanup]);

  const start = useCallback(async (opts: { mode: "voice" | "text"; language?: string; flow?: "report" | "help" | "shield";
                                          code?: string; name?: string; scripted?: boolean }) => {
    const shield = opts.flow === "shield";   // listening in: the call next to the mic must never cut Roko off
    setMessage(null);
    setStatus("connecting");
    setMode(opts.mode);
    stateRef.current = emptyState();
    setState(stateRef.current);
    setElapsed(0);
    let r: Response;
    try {
      r = await fetch(`${apiBase()}/api/calls`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mode: opts.mode, visitor_id: visitorId(), language: opts.language || "hi",
                               flow: opts.flow || "report", code: opts.code || undefined, name: opts.name || undefined,
                               scripted: opts.scripted || undefined }),
      });
    } catch {
      setStatus("error");
      setMessage("The voice server isn't reachable right now. Watch a recorded call instead.");
      return;
    }
    const body = await r.json().catch(() => ({}));
    if (r.status === 429 || !body.ok) {
      setStatus("limited");
      setMessage(body.message || "Live calls are used up for today. Watch a recorded call instead.");
      return;
    }
    setStt(body.stt);
    setCallToken(body.token || null);
    sttRef.current = body.stt;
    const sp = new Speaker();
    speaker.current = sp;
    sp.onStart = () => { rec.current?.stop(); setListening(false); };
    sp.onIdle = () => {
      send({ type: "playback_done" });
      if (stateRef.current.ended) return;
      if (body.stt === "browser" && rec.current) { rec.current.start(); setListening(true); }
      if (body.stt === "server") setListening(true);
    };
    const sock = new WebSocket(wsUrl(body.ws_path));
    ws.current = sock;
    sock.onmessage = (m) => onEvent(JSON.parse(m.data));
    sock.onclose = () => { if (stateRef.current.ended == null) setStatus((st) => (st === "live" ? "ended" : st)); };
    sock.onerror = () => { setStatus("error"); setMessage("Connection to the voice server dropped."); };
    sock.onopen = async () => {
      started.current = Date.now();
      setStatus("live");
      if (opts.mode !== "voice") return;
      try {
        if (body.stt === "server") {
          const m = new Mic({
            isRokoSpeaking: () => !!speaker.current?.busy,
            onSpeechStart: (barge) => {
              if (barge && !shield) { speaker.current?.stop(); send({ type: "barge_in" }); }
              else send({ type: "speech_start" });
              setInterim("…");
            },
            onUtterance: (wav) => { setInterim(""); send({ type: "audio", data: wav, mime: "audio/wav", rate: 16000 }); },
          });
          await m.start();
          mic.current = m;
          setListening(true);
        } else {
          recLang.current = bcp47(opts.language || "hi");
          const r2 = browserRecognizer(recLang.current, (text, conf) => {
            setInterim("");
            if (text.trim()) send({ type: "utterance", text, source: "browser_stt", confidence: conf });
          }, (t) => setInterim(t));
          if (!r2) {
            setMessage("This browser has no speech recognition. Use Chrome, or type your replies below.");
            setMode("text");
          }
          rec.current = r2;
        }
      } catch {
        setMessage("Microphone permission was denied. You can type your replies instead.");
        setMode("text");
      }
    };
  }, [onEvent]);

  const sendText = useCallback((text: string) => {
    if (!text.trim()) return;
    send({ type: "utterance", text, source: "typed" });
  }, []);

  // Scripted callers: speak the line in a caller voice after Roko has finished, then send it.
  const sayAsCaller = useCallback((text: string, lang: string) => {
    if (!text.trim()) return;
    const sp = speaker.current;
    if (!sp) { send({ type: "utterance", text, source: "typed" }); return; }
    sp.push({ text, lang, caller: true, onDone: () => send({ type: "utterance", text, source: "typed" }) });
  }, []);

  const dtmf = useCallback((digits: string) => send({ type: "dtmf", digits }), []);

  const hangup = useCallback(() => {
    send({ type: "hangup" });
    speaker.current?.stop();
    cleanup();
    setStatus("ended");
  }, [cleanup]);

  return { status, state, message, interim, listening, elapsed, mode, stt, callToken, start, sendText, sayAsCaller, dtmf, hangup };
}

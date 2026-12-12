"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { apiBase, visitorId, wsUrl } from "./api";
import { CallEvent, CallState, emptyState, reduce } from "./reducer";

// "Call me": Roko rings a real phone. This page doesn't hear that call; it watches it,
// event by event, so the room can see the transcript and the case while the phone talks.

export type CallMeStatus = "idle" | "placing" | "ringing" | "in-progress" | "ended" | "failed";

const ENDED = ["completed", "busy", "no-answer", "failed", "canceled"];

export function useWatchCall() {
  const [status, setStatus] = useState<CallMeStatus>("idle");
  const [message, setMessage] = useState<string | null>(null);
  const [state, setState] = useState<CallState>(emptyState());
  const [caseToken, setCaseToken] = useState<string | null>(null);
  const [elapsed, setElapsed] = useState(0);
  const stateRef = useRef<CallState>(state);
  const ws = useRef<WebSocket | null>(null);
  const poll = useRef<ReturnType<typeof setInterval> | null>(null);
  const started = useRef(0);

  const stopPoll = () => { if (poll.current) clearInterval(poll.current); poll.current = null; };
  useEffect(() => () => { stopPoll(); ws.current?.close(); }, []);

  useEffect(() => {
    if (status !== "in-progress") return;
    const id = setInterval(() => setElapsed((Date.now() - started.current) / 1000), 250);
    return () => clearInterval(id);
  }, [status]);

  const watch = useCallback((callId: string, token: string) => {
    if (ws.current) return;
    started.current = Date.now();
    const sock = new WebSocket(wsUrl(`/ws/watch/${callId}?token=${encodeURIComponent(token)}`));
    ws.current = sock;
    sock.onmessage = (m) => {
      const e = JSON.parse(m.data) as CallEvent;
      if (e.type === "error") { setMessage(e.message); return; }
      const s = reduce(stateRef.current, e);
      stateRef.current = s;
      setState(s);
      if (e.type === "call_ended") setStatus("ended");
    };
    sock.onclose = () => { ws.current = null; };
  }, []);

  const callMe = useCallback(async (phone: string, opts: { officePhone?: string; code?: string; otp?: string; language?: string;
                                                          shield?: boolean; name?: string }) => {
    setMessage(null);
    setStatus("placing");
    stateRef.current = emptyState();
    setState(stateRef.current);
    try {
      const r = await fetch(`${apiBase()}/api/callme`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ phone, office_phone: opts.officePhone && opts.officePhone !== "@browser" ? opts.officePhone : null,
                               office_browser: opts.officePhone === "@browser", code: opts.code || null, otp: opts.otp || null,
                               language: opts.language || "hi", visitor_id: visitorId(),
                               shield: !!opts.shield, name: opts.name || "" }),
      });
      const j = await r.json();
      if (!r.ok) { setStatus("failed"); setMessage(j.message || "Couldn't place the call."); return; }
      setStatus("ringing");
      const { ref, token } = j;
      stopPoll();
      poll.current = setInterval(async () => {
        try {
          const q = await fetch(`${apiBase()}/api/callme/${ref}?token=${encodeURIComponent(token)}`, { cache: "no-store" });
          if (!q.ok) return;
          const st = await q.json();
          if (st.call_id && st.call_token) {
            setStatus((x) => (x === "ended" ? x : "in-progress"));
            if (st.case_token) setCaseToken(st.case_token);
            watch(st.call_id, st.call_token);
          }
          if (ENDED.includes(st.status)) {
            stopPoll();
            if (!st.call_id) {
              setStatus("failed");
              setMessage(st.status === "no-answer" ? "No answer. Try again?" : st.status === "busy" ? "The phone was busy." : `The call ended: ${st.status}.`);
            }
          }
        } catch { /* try again on the next tick */ }
      }, 1500);
    } catch {
      setStatus("failed");
      setMessage("The voice server isn't reachable.");
    }
  }, [watch]);

  // Anyone without the judge code first gets a one-time code on that phone (Twilio Verify).
  const sendCode = useCallback(async (phone: string, channel: "call" | "sms"): Promise<string | null> => {
    try {
      const r = await fetch(`${apiBase()}/api/callme/code`, {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ phone, channel, visitor_id: visitorId() }),
      });
      const j = await r.json();
      return r.ok ? null : (j.message || "Couldn't send the code.");
    } catch {
      return "The voice server isn't reachable.";
    }
  }, []);

  return { status, message, state, caseToken, elapsed, callMe, sendCode };
}

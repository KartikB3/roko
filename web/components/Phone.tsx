"use client";

import { useEffect, useRef, useState } from "react";
import type { CallState } from "@/lib/reducer";
import { fmtClock, langLabel } from "@/lib/reducer";

interface Props {
  s: CallState;
  elapsed: number;
  active: boolean;
  onCall?: () => void;
  onHangup?: () => void;
  onDtmf?: (digits: string) => void;
  interim?: string;
  listening?: boolean;
  callLabel?: string;
  footer?: React.ReactNode;
  clockBase?: Date;
  dial?: { number: string; sub: string; name: string; sms: string };
}

const DIAL = { number: "Roko", sub: "Independent AI helper · demo", name: "Roko · AI assistant", sms: "ROKO" };

export default function Phone({ s, elapsed, active, onCall, onHangup, onDtmf, interim, listening, callLabel, footer, clockBase, dial = DIAL }: Props) {
  const [tab, setTab] = useState<"call" | "sms">("call");
  const [keypad, setKeypad] = useState(false);
  const [typed, setTyped] = useState("");
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  const capRef = useRef<HTMLDivElement>(null);
  const smsCount = s.sms.length;
  const lines = s.transcript.slice(-6);

  useEffect(() => {
    capRef.current?.scrollTo({ top: capRef.current.scrollHeight, behavior: "smooth" });
  }, [s.transcript.length, interim]);

  useEffect(() => {
    if (smsCount > 0) {
      const id = setTimeout(() => setTab("sms"), 1200);
      return () => clearTimeout(id);
    }
  }, [smsCount]);

  useEffect(() => {
    if (!active && s.transcript.length === 0) setTab("call");
  }, [active, s.transcript.length]);

  const now = clockBase ? new Date(clockBase.getTime() + elapsed * 1000) : new Date();
  const clock = mounted ? now.toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit", hour12: false, timeZone: "Asia/Kolkata" }) : "";
  const speaking = s.speaking && active;

  return (
    <div className="phone">
      <div className="phone-notch" />
      <div className="phone-status">
        <span>{clock}</span>
        <span className="phone-icons">
          <span className="sig"><i /><i /><i /><i /></span> 4G <span className="batt"><i /></span>
        </span>
      </div>
      <div className="phone-tabs">
        <button className={tab === "call" ? "on" : ""} onClick={() => setTab("call")}>Call</button>
        <button className={tab === "sms" ? "on" : ""} onClick={() => setTab("sms")}>
          Messages{smsCount ? <span className="badge">{smsCount}</span> : null}
        </button>
      </div>

      {tab === "call" ? (
        <div className="phone-body">
          {!active && s.transcript.length === 0 ? (
            <div className="dial">
              <div className="dial-num">{dial.number}</div>
              <div className="dial-sub">{dial.sub}</div>
              {onCall ? (
                <button className="call-btn" onClick={onCall} aria-label={`Call ${dial.number}`}>
                  <PhoneIcon /> <span>{callLabel || `Call ${dial.number}`}</span>
                </button>
              ) : null}
            </div>
          ) : (
            <>
              <div className="call-head">
                <div className={`avatar ${speaking ? "talk" : listening ? "listen" : ""}`}>R</div>
                <div>
                  <div className="call-name">{dial.name}</div>
                  <div className="call-meta">
                    {s.ended ? "Call ended" : fmtClock(elapsed)} · <span className="lang">{langLabel(s.language)}</span>
                  </div>
                </div>
              </div>
              <div className="call-state">
                {s.ended ? "" : speaking ? "Roko is speaking…" : listening ? "Listening…" : active ? "…" : ""}
              </div>
              <div className="captions" ref={capRef}>
                {lines.map((l) => (
                  <div key={l.seq} className={`cap ${l.who}`}>
                    <div className="cap-text">{l.text}</div>
                  </div>
                ))}
                {interim ? <div className="cap caller interim"><div className="cap-text">{interim}</div></div> : null}
              </div>
              {keypad && onDtmf ? (
                <div className="keypad">
                  <div className="keypad-typed">{typed || " "}</div>
                  <div className="keys">
                    {["1", "2", "3", "4", "5", "6", "7", "8", "9", "*", "0", "#"].map((k) => (
                      <button key={k} onClick={() => {
                        if (k === "#") { if (typed) onDtmf(typed); setTyped(""); setKeypad(false); }
                        else setTyped((t) => (t + k).slice(0, 16));
                      }}>{k}</button>
                    ))}
                  </div>
                </div>
              ) : null}
              <div className="call-actions">
                {onDtmf ? (
                  <button className="round" onClick={() => setKeypad((k) => !k)} aria-label="Keypad">
                    <KeypadIcon />
                  </button>
                ) : <span />}
                {onHangup && !s.ended ? (
                  <button className="round end" onClick={onHangup} aria-label="End call"><PhoneIcon /></button>
                ) : <span />}
                <span />
              </div>
            </>
          )}
        </div>
      ) : (
        <div className="phone-body sms-body">
          <div className="sms-head">{dial.sms}</div>
          {s.sms.length === 0 ? <div className="sms-empty">No messages yet</div> : null}
          {s.sms.map((m, i) => (
            <div key={i} className="sms">
              {m.body}
              <div className="sms-sim">Simulated SMS</div>
            </div>
          ))}
        </div>
      )}
      {footer ? <div className="phone-footer">{footer}</div> : null}
    </div>
  );
}

function PhoneIcon() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor" aria-hidden>
      <path d="M6.6 10.8a15.1 15.1 0 006.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.1.4 2.3.6 3.6.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1A17 17 0 013 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.5.6 3.6.1.3 0 .7-.2 1l-2.3 2.2z" />
    </svg>
  );
}

function KeypadIcon() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor" aria-hidden>
      {[4, 12, 20].flatMap((x) => [4, 10, 16].map((y) => <circle key={`${x}-${y}`} cx={x} cy={y} r="2" />))}
      <circle cx="12" cy="22" r="2" />
    </svg>
  );
}

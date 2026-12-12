"use client";

import { useCallback, useEffect, useRef, useState } from "react";

// The home page's one moving piece: a scam SMS on a phone, checked the way Roko checks it.
// The number in the message is struck out, the office's official number arrives from the
// checked list, Roko calls and asks one question, and the answer is stamped on the message.
// Content is MSEDCL's real entry in api/app/data/directory.json and the demo's own script.

const STEPS = [
  "A message says your power will be cut tonight.",
  "The number in it isn't MSEDCL's. Roko never dials it.",
  "Roko takes MSEDCL's official number from its checked list.",
  "It calls as an AI and asks one question.",
  "The office answers. No bill is due.",
  "The message is fake.",
];
const AT = [0, 900, 2100, 3300, 4600, 5700]; // ms from start for each step

export default function HeroCheck() {
  const [step, setStep] = useState(0);
  const [run, setRun] = useState(0);
  const stage = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (still) { setStep(STEPS.length - 1); return; }
    setStep(0);
    const timers = AT.slice(1).map((t, i) => setTimeout(() => setStep(i + 1), t));
    return () => timers.forEach(clearTimeout);
  }, [run]);

  // The scene leans a little toward the pointer. Pointer only; touch and keyboard get the resting angle.
  const lean = useCallback((e: React.PointerEvent) => {
    if (e.pointerType !== "mouse" || !stage.current) return;
    const r = stage.current.getBoundingClientRect();
    const x = (e.clientX - r.left) / r.width - 0.5;
    const y = (e.clientY - r.top) / r.height - 0.5;
    stage.current.style.setProperty("--lx", `${(x * 8).toFixed(2)}deg`);
    stage.current.style.setProperty("--ly", `${(-y * 6).toFixed(2)}deg`);
  }, []);
  const rest = useCallback(() => {
    stage.current?.style.setProperty("--lx", "0deg");
    stage.current?.style.setProperty("--ly", "0deg");
  }, []);

  const done = step === STEPS.length - 1;
  return (
    <figure className="check" data-step={step} ref={stage} onPointerMove={lean} onPointerLeave={rest}>
      <div className="check-scene">
        <div className="handset" aria-hidden="true">
          <div className="handset-bar"><span>Messages</span></div>
          <div className="handset-from">Unknown sender</div>
          <div className="handset-time">Today, 6:42 pm</div>
          <p className="handset-sms">
            Dear consumer, your electricity connection will be disconnected tonight at 9:30 pm as your previous
            month&apos;s bill was not updated. Please call our electricity officer immediately on{" "}
            <span className="scam">98765 12345</span>
          </p>
          <div className="scam-note">Not MSEDCL&apos;s number. Never dialled.</div>
          <div className="stamp">
            <span className="stamp-top">Checked with MSEDCL</span>
            <span className="stamp-main">No bill due</span>
            <span className="stamp-sub">Asked by phone, 6:44 pm</span>
          </div>
        </div>

        <div className="slip" aria-hidden="true">
          <div className="slip-row">
            <span className="slip-k">Official number</span>
            <span className="slip-num">1912</span>
          </div>
          <div className="slip-src">MSEDCL (Mahavitaran), from mahadiscom.in, checked 10 Dec</div>
          <div className="slip-call">
            <div className="slip-line roko"><b>Roko, an AI:</b> Is any bill unpaid on consumer number 1700 1234 5678?</div>
            <div className="slip-line office"><b>MSEDCL:</b> Koi bakaya nahi hai. Hum aise message nahi bhejte.</div>
          </div>
        </div>

        <svg className="wire" viewBox="0 0 100 40" preserveAspectRatio="none" aria-hidden="true">
          <path d="M2 34 C 30 34, 55 4, 98 6" />
        </svg>
      </div>

      <figcaption className="check-caption">
        <span aria-live="polite">{STEPS[step]}</span>
        {done ? <button type="button" className="linkish" onClick={() => setRun((r) => r + 1)}>Play again</button> : null}
      </figcaption>
    </figure>
  );
}

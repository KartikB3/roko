"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useLang } from "@/lib/i18n";

// The home page's one moving piece: money leaves an account, the person tells Roko, and Roko
// rings the bank's official line, gets through its menu, says one checked sentence and joins
// the person in. The number and source are Axis Bank's real entry in api/app/data/directory.json;
// the call follows the money-gone path in api/app/help/flow.py and api/app/outcall/office.py.

const AT = [0, 1300, 2600, 3900, 5300, 6700]; // ms from start for each step

export default function HeroCall() {
  const { d } = useLang();
  const a = d.anim;
  const [step, setStep] = useState(0);
  const [run, setRun] = useState(0);
  const stage = useRef<HTMLDivElement>(null);
  const last = a.steps.length - 1;

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) { setStep(last); return; }
    setStep(0);
    const timers = AT.slice(1).map((t, i) => setTimeout(() => setStep(i + 1), t));
    return () => timers.forEach(clearTimeout);
  }, [run, last]);

  // The scene leans a little toward the pointer. Pointer only; touch and keyboard get the resting angle.
  const lean = useCallback((e: React.PointerEvent) => {
    if (e.pointerType !== "mouse" || !stage.current) return;
    const r = stage.current.getBoundingClientRect();
    stage.current.style.setProperty("--lx", `${(((e.clientX - r.left) / r.width - 0.5) * 8).toFixed(2)}deg`);
    stage.current.style.setProperty("--ly", `${(-((e.clientY - r.top) / r.height - 0.5) * 6).toFixed(2)}deg`);
  }, []);
  const rest = useCallback(() => {
    stage.current?.style.setProperty("--lx", "0deg");
    stage.current?.style.setProperty("--ly", "0deg");
  }, []);

  return (
    <figure className="check call-anim" data-step={step} ref={stage} onPointerMove={lean} onPointerLeave={rest}>
      <div className="check-scene">
        <div className="handset" aria-hidden="true">
          <div className="handset-bar"><span>Messages</span></div>
          <div className="handset-from">AX-AXISBK-S</div>
          <div className="handset-time">Today, 6:40 pm</div>
          <p className="handset-sms">
            Rs <b>15,000.00</b> debited from your A/c XX4821 by UPI to fraud.pay@ybl on 12-12-26.
          </p>
          <p className="handset-say"><span className="say-to">Roko</span>{a.say}</p>
          <div className="stamp">
            <span className="stamp-top">{a.stampTop}</span>
            <span className="stamp-main">{a.stampMain}</span>
            <span className="stamp-sub">{a.stampSub}</span>
          </div>
        </div>

        <div className="slip" aria-hidden="true">
          <div className="slip-k">{a.official}</div>
          <div className="slip-num">+91 22 6798 7700</div>
          <div className="slip-src">{a.src}</div>
          <div className="slip-call">
            <div className="slip-line l1">{a.menu}</div>
            <div className="slip-line l2 roko"><b>Roko, an AI:</b> I&apos;m calling for Kartik, a customer. ₹15,000 left their account at 6:40 pm, and they didn&apos;t make that payment.</div>
          </div>
        </div>

        <svg className="wire" viewBox="0 0 100 40" preserveAspectRatio="none" aria-hidden="true">
          <path d="M2 34 C 30 34, 55 4, 98 6" />
        </svg>
      </div>

      <figcaption className="check-caption">
        <span aria-live="polite">{a.steps[step]}</span>
        {step === last ? <button type="button" className="linkish" onClick={() => setRun((r) => r + 1)}>{a.again}</button> : null}
      </figcaption>
    </figure>
  );
}

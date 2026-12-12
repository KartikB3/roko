"use client";

// One call, start to finish, as paper objects in 3D space: the phone, the card index of checked
// numbers, the plan slip that gets stamped, the bank, and the RBI clock. Six steps scroll past a
// stage that stays on screen; each step moves the camera and brings its object forward.
// CSS 3D only (no WebGL): light, sharp text, and still when the visitor asks for reduced motion.

import { useEffect, useRef, useState } from "react";

const STEPS = [
  { title: "You tell Roko what happened", body: "In Hindi, Marathi, Kannada, Telugu, English or a mix. On your own phone: Roko rings you. Or paste the bank's SMS and nothing has to be dictated." },
  { title: "Rules read it first", body: "Code reads the amount, the bank and the time. An OTP read out is stopped here and removed: it never reaches a model. A model only helps when the rules can't tell what you mean." },
  { title: "The official number, never the scammer's", body: "Roko looks the bank up in a checked list: each number with the page it was read from and the day it was checked. A number from the message is never dialled." },
  { title: "The plan, then your yes", body: "Roko tells you whom it will call, the exact sentence it will say, and what it will never say. Nothing is dialled until you say yes." },
  { title: "Roko makes the call", body: "Through the bank's phone menu to a person. Every sentence passes a code check before it's spoken: no payment, no consent, no OTP. Then you're joined in, and Roko steps out." },
  { title: "Your clock, in writing", body: "RBI's rule: report within 3 working days and, if it wasn't your fault, you lose nothing. Roko shows your deadline and drafts the letter to the bank." },
];

// Real entries from Roko's checked directory (api/app/data/directory.json).
const CARDS = [
  { name: "State Bank of India", num: "1800 1234", src: "sbi.bank.in", on: "10 Dec" },
  { name: "HDFC Bank", num: "1800 1600", src: "hdfc.bank.in", on: "10 Dec" },
  { name: "MSEDCL", num: "1912", src: "mahadiscom.in", on: "10 Dec" },
  { name: "ICICI Bank", num: "1800 1080", src: "icici.bank.in", on: "10 Dec" },
  { name: "Jio", num: "1800 889 9999", src: "jio.com", on: "10 Dec" },
  { name: "Axis Bank", num: "+91 22 6798 7700", src: "axis.bank.in", on: "12 Dec", hit: true },
];

export default function CallJourney() {
  const [step, setStep] = useState(0);
  const stage = useRef<HTMLDivElement>(null);
  const refs = useRef<(HTMLElement | null)[]>([]);

  useEffect(() => {
    const io = new IntersectionObserver((es) => {
      for (const e of es) if (e.isIntersecting) setStep(Number((e.target as HTMLElement).dataset.step));
    }, { rootMargin: "-45% 0px -45% 0px" });
    refs.current.forEach((r) => r && io.observe(r));
    return () => io.disconnect();
  }, []);

  // The stage leans towards the pointer, a few degrees at most.
  useEffect(() => {
    const el = stage.current;
    if (!el || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let raf = 0;
    const move = (e: PointerEvent) => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        const r = el.getBoundingClientRect();
        const x = (e.clientX - r.left) / r.width - 0.5;
        const y = (e.clientY - r.top) / r.height - 0.5;
        el.style.setProperty("--lean-x", `${(-y * 6).toFixed(2)}deg`);
        el.style.setProperty("--lean-y", `${(x * 8).toFixed(2)}deg`);
      });
    };
    window.addEventListener("pointermove", move);
    return () => { window.removeEventListener("pointermove", move); cancelAnimationFrame(raf); };
  }, []);

  return (
    <div className="journey">
      <div className="journey-stage" ref={stage} data-step={step} aria-hidden="true">
        <div className="world">
          {/* the phone */}
          <div className="j-phone">
            <div className="j-phone-back" />
            <div className="j-phone-face">
              <div className="j-notch" />
              <div className="j-sms">
                <div className="j-sms-from">AX-AXISBK-S</div>
                Rs 15,000.00 debited from A/c XX4821 by UPI to quick.cash@ybl
              </div>
              <div className="j-said">&ldquo;Mere Axis account se 15,000 chale gaye, maine nahi bheje&rdquo;</div>
              <div className="j-otp"><span>OTP 4 8 2 9 1 3</span><b>stopped</b></div>
            </div>
          </div>

          {/* the rules: a sheet everything passes through */}
          <div className="j-rules">
            <div className="j-rules-title">Rules first</div>
            <div className="j-rules-row"><span>amount</span><b>₹15,000</b></div>
            <div className="j-rules-row"><span>bank</span><b>Axis Bank</b></div>
            <div className="j-rules-row"><span>when</span><b>today, 00:16</b></div>
            <div className="j-rules-row miss"><span>OTP</span><b>removed</b></div>
          </div>

          {/* the card index of checked numbers */}
          <div className="j-index">
            {CARDS.map((c, i) => (
              <div key={c.name} className={`j-card${c.hit ? " hit" : ""}`} style={{ ["--i" as string]: i }}>
                <div className="j-card-name">{c.name}</div>
                <div className="j-card-num">{c.num}</div>
                <div className="j-card-src">from {c.src}, checked {c.on}</div>
              </div>
            ))}
          </div>

          {/* the plan slip, stamped on a yes */}
          <div className="j-plan">
            <div className="j-plan-title">The plan</div>
            <div className="j-plan-row"><span>Calls</span>Axis Bank, +91 22 6798 7700</div>
            <div className="j-plan-row"><span>Says</span>&ldquo;Roko, an AI, for Kartik: ₹15,000 he didn&apos;t send.&rdquo;</div>
            <div className="j-plan-row never"><span>Never</span>pays, agrees, shares an OTP, or dials 112 or 1930</div>
            <div className="j-stamp">Yes, call</div>
          </div>

          {/* the bank, and the call between */}
          <div className="j-bank">
            <div className="j-bank-roof" />
            <div className="j-bank-name">Axis Bank</div>
            <div className="j-bank-line">Fraud desk</div>
            <div className="j-checks">
              <span>✓ checked</span><span>✓ checked</span><span>✓ checked</span>
            </div>
          </div>
          <svg className="j-arc" viewBox="0 0 600 200" preserveAspectRatio="none">
            <path d="M 20 170 C 180 -40, 420 -40, 580 150" />
          </svg>

          {/* the RBI clock */}
          <div className="j-clock">
            <div className="j-clock-title">Your RBI liability clock</div>
            <div className="j-clock-bar">
              <div className="z"><b>Zero</b><span>until Wed 16 Dec</span></div>
              <div className="c"><b>Capped</b><span>until Mon 21 Dec</span></div>
              <div className="p"><b>Bank&apos;s policy</b><span>after that</span></div>
            </div>
          </div>
        </div>
      </div>

      <ol className="journey-steps">
        {STEPS.map((s, i) => (
          <li key={s.title} data-step={i} ref={(el) => { refs.current[i] = el; }} className={i === step ? "on" : ""}>
            <span className="journey-n">{i + 1}</span>
            <h2>{s.title}</h2>
            <p>{s.body}</p>
          </li>
        ))}
      </ol>
    </div>
  );
}

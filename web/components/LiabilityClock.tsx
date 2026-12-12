"use client";

// RBI's customer-protection clock (circular of 6 Jul 2017): where the person stands today after an
// unauthorised debit. Computed on the server (api/app/money.py); this only shows it.

export interface Liability {
  band: "zero" | "limited" | "policy";
  working_days_used: number;
  zero_by: string;
  limited_by: string;
  reversal_within_working_days: number;
  summary: string;
  caveat: string;
  source: string;
}

const fmt = (iso: string) => new Date(iso + "T00:00:00").toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" });

export default function LiabilityClock({ l }: { l: Liability }) {
  const steps = [
    { key: "zero", label: "Zero liability", until: `until ${fmt(l.zero_by)}` },
    { key: "limited", label: "Loss capped", until: `until ${fmt(l.limited_by)}` },
    { key: "policy", label: "Bank's policy", until: "after that" },
  ];
  return (
    <div className={`clock clock-${l.band}`}>
      <ol className="clock-bar" aria-label="RBI liability clock">
        {steps.map((s) => (
          <li key={s.key} aria-current={s.key === l.band ? "step" : undefined}>
            <b>{s.label}</b><span>{s.until}</span>
          </li>
        ))}
      </ol>
      <p>{l.summary}</p>
      <p className="small muted">
        {l.caveat} Once you report it, the bank must credit the amount back (a shadow reversal) within {l.reversal_within_working_days} working
        days while it investigates. Working days here skip Sundays and 2nd/4th Saturdays; public holidays aren&apos;t counted.{" "}
        <a href={l.source} target="_blank" rel="noreferrer">RBI circular, 6 Jul 2017</a>
      </p>
    </div>
  );
}

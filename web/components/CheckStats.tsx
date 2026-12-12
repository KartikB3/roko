"use client";

import { useEffect, useState } from "react";
import { apiBase } from "@/lib/api";

interface Stats {
  today: Record<string, number>;
  week: Record<string, number>;
  by_source: Record<string, number>;
  top_scam_links: { domain: string; people: number }[];
  scam_numbers_week: number;
  note: string;
}

const SOURCE: Record<string, string> = { web: "typed or pasted", screenshot: "screenshots", whatsapp: "WhatsApp", voice: "on calls", shield: "Shield" };

export default function CheckStats() {
  const [s, setS] = useState<Stats | null>(null);
  useEffect(() => {
    const load = () => fetch(`${apiBase()}/api/check/stats`, { cache: "no-store" }).then((r) => (r.ok ? r.json() : null)).then(setS).catch(() => {});
    load();
    const id = setInterval(load, 15000);
    return () => clearInterval(id);
  }, []);
  if (!s) return null;
  const total = Object.values(s.week).reduce((a, b) => a + b, 0);
  return (
    <section className="card check-stats">
      <h2>Messages checked this week</h2>
      {total === 0 ? <p className="muted">None yet since the server last started. <a href="/check">Check one</a>.</p> : (
        <>
          <div className="tiles">
            <div className="tile"><div className="big">{total}</div><div>checked</div></div>
            <div className="tile"><div className="big">{s.week.scam || 0}</div><div>scams</div></div>
            <div className="tile"><div className="big">{s.week.suspicious || 0}</div><div>suspicious</div></div>
            <div className="tile"><div className="big">{s.scam_numbers_week}</div><div>scam numbers seen</div></div>
          </div>
          <p className="small">
            {Object.entries(s.by_source).map(([k, v], i) => <span key={k}>{i ? ", " : "Came in: "}{v} {SOURCE[k] || k}</span>)}
          </p>
          {s.top_scam_links.length ? (
            <p className="small">Scam links seen most: {s.top_scam_links.slice(0, 5).map((l) => `${l.domain} (${l.people})`).join(", ")}</p>
          ) : null}
        </>
      )}
      <p className="small muted">{s.note}</p>
    </section>
  );
}

"use client";

import qrcode from "qrcode-generator";
import { useEffect, useState } from "react";

// A QR code for this site's /help page, drawn as one SVG path. On localhost it points at the
// public site instead, so a printed or projected code always works on a phone.
const PUBLIC = "https://roko-five.vercel.app";

export default function QR({ path = "/help", label }: { path?: string; label: string }) {
  const [d, setD] = useState<{ path: string; n: number } | null>(null);

  useEffect(() => {
    const origin = /localhost|127\.0\.0\.1/.test(window.location.host) ? PUBLIC : window.location.origin;
    const q = qrcode(0, "M");
    q.addData(origin + path);
    q.make();
    const n = q.getModuleCount();
    let p = "";
    for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) if (q.isDark(r, c)) p += `M${c} ${r}h1v1h-1z`;
    setD({ path: p, n });
  }, [path]);

  return (
    <svg className="qr" viewBox={d ? `-2 -2 ${d.n + 4} ${d.n + 4}` : "0 0 10 10"} role="img" aria-label={label} shapeRendering="crispEdges">
      <rect x="-2" y="-2" width="100%" height="100%" fill="#fff" />
      {d ? <path d={d.path} fill="currentColor" /> : null}
    </svg>
  );
}

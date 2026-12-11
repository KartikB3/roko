// Where the voice server lives. Same origin in Docker (Caddy routes /api and /ws), or a
// Cloud Run URL on Vercel via NEXT_PUBLIC_API_URL.
export function apiBase(): string {
  return (process.env.NEXT_PUBLIC_API_URL || "").replace(/\/$/, "");
}

export function wsUrl(path: string): string {
  const base = apiBase();
  if (base) return base.replace(/^http/, "ws") + path;
  if (typeof window === "undefined") return path;
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}${path}`;
}

// The console passcode, if this server has one. Kept in this browser only.
export function consoleCode(): string {
  try {
    return localStorage.getItem("roko-console-code") || "";
  } catch {
    return "";
  }
}

export function setConsoleCode(code: string) {
  try {
    localStorage.setItem("roko-console-code", code);
  } catch {
    /* storage unavailable */
  }
}

// Staff requests carry the passcode in a header, so it never lands in an address or a log.
export function codeHeaders(): Record<string, string> {
  const c = consoleCode();
  return c ? { "x-roko-code": c } : {};
}

export function staffFetch(url: string, init: RequestInit = {}): Promise<Response> {
  return fetch(url, { ...init, headers: { ...(init.headers as Record<string, string> | undefined), ...codeHeaders() } });
}

// Only where a header can't be sent: a WebSocket and a download link. The server masks
// this parameter in its access log.
export function withCode(url: string): string {
  const c = consoleCode();
  return c ? `${url}${url.includes("?") ? "&" : "?"}code=${encodeURIComponent(c)}` : url;
}

export interface Health {
  ok: boolean;
  mode: "full" | "partial" | "no-key";
  providers: Record<string, { live: boolean; chain?: string[] }>;
  keys_missing: string[];
  spend_today_usd: number;
  spend_cap_usd: number;
  calls_left_today: number | null;
  live_calls: number;
  console_locked?: boolean;
  outcall_mode?: string;
  office_leg?: string;
  call_me?: boolean;
  bank_ledger?: string;
}

export async function getHealth(visitor?: string): Promise<Health | null> {
  try {
    const r = await fetch(`${apiBase()}/api/health${visitor ? `?visitor=${encodeURIComponent(visitor)}` : ""}`, { cache: "no-store" });
    if (!r.ok) return null;
    return await r.json();
  } catch {
    return null;
  }
}

export function visitorId(): string {
  try {
    let v = localStorage.getItem("roko-visitor");
    if (!v) {
      v = Math.random().toString(36).slice(2) + Date.now().toString(36);
      localStorage.setItem("roko-visitor", v);
    }
    return v;
  } catch {
    return "anon";
  }
}

export interface ReplayIndexItem {
  id: string;
  title: string;
  summary: string;
  kind: "scripted" | "recorded";
  label: string;
  language: string;
  duration: number;
  metrics: { time_to_answer?: number; time_to_file?: number; reasks?: number };
  featured?: boolean;
}

export async function getReplayIndex(): Promise<ReplayIndexItem[]> {
  try {
    const r = await fetch("/replays/index.json", { cache: "no-store" });
    return (await r.json()).replays as ReplayIndexItem[];
  } catch {
    return [];
  }
}

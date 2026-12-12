// One reducer turns the event stream of a call (live or replayed) into what the phone and
// the officer console show. Live calls and replays use exactly the same events.

export type FieldStatus = "missing" | "heard" | "confirmed" | "unverified";

export interface Field {
  value: unknown;
  status: FieldStatus;
  display?: string;
  attempts?: number;
}

export interface Line {
  seq: number;
  t: number;
  who: "roko" | "caller";
  text: string;
  gloss?: string | null;
  lang?: string;
  key?: string;
  redacted?: boolean;
  unclear?: boolean;
  clip?: string;
  audio?: string;
  audioMime?: string;
  browserVoice?: boolean;
  slow?: boolean;
}

export interface Txn {
  ref: string;
  amount_inr: number;
  at: string;
  channel: string;
  beneficiary: string;
  beneficiary_bank?: string | null;
}

export interface CallEvent {
  type: string;
  t: number;
  seq: number;
  call_id?: string;
  [k: string]: any;
}

// v2: the person's case and the call Roko places for them (to an office, employer or family).
export interface OfficeLine {
  who: "roko" | "office";
  text: string;
  gloss?: string | null;
  key?: string;
  answer?: string;
  act?: string | null;
}

export interface OfficeView {
  id: string;
  office?: string;
  number?: string;
  purpose?: string;
  state: string;
  join?: string;
  lines: OfficeLine[];
  verdict?: any;
  blocked: number;
}

export interface CallState {
  callId: string;
  channel: string;
  startedAt?: string;
  state: string;
  language: string;
  fields: Record<string, Field>;
  transcript: Line[];
  decisions: { t: number; text: string }[];
  match: { status: string; candidate?: Txn; candidates?: Txn[]; query?: any } | null;
  registry: { identifier: string; reports_last_hour: number; total_reports?: number; first_seen?: string } | null;
  ticket: { status: string; ack_no?: string; summary_en?: string; banks?: string[] } | null;
  sms: { to: string; body: string; t: number }[];
  flags: { kind: string; t: number; [k: string]: any }[];
  metrics: { time_to_answer?: number; time_to_file?: number; reasks?: number };
  latency: { stt_ms?: number | null; nlu_ms?: number; nlu?: string; stt?: string | null } | null;
  providers: { stt?: string; tts?: string; nlu?: string };
  consentAt?: string;
  ended: { reason: string } | null;
  speaking: boolean;
  t: number;
  msisdn?: string;
  flow: "report" | "help" | "shield";
  switched?: boolean;     // a help call handed over to the report flow (money already gone)
  situation?: string;
  caseInfo?: any;
  caseToken?: string;
  plan?: any;
  office: OfficeView | null;
  callback?: { text: string; lang: string } | null;
  bridge?: { with: string; purpose: string } | null;
  // Shield: Roko listening in on a live call
  shield?: { listening: boolean; cues: ShieldCue[]; end: ShieldEnd | null } | null;
}

export interface ShieldCue { cue: string; red: boolean; detail: string; said?: string; t: number }
export interface ShieldEnd {
  verdict: "scam" | "suspicious" | "nothing_found";
  red: { cue: string; detail: string; said?: string; at: string }[];
  amber: { cue: string; detail: string; said?: string; at: string }[];
  sentences_heard: number;
  minutes: number;
  complaint_text: string | null;
  where_to_report: string[];
  family_alert?: { relation: string; status: string } | null;
}

export const FIELD_ORDER: { key: string; label: string; optional?: boolean }[] = [
  { key: "amount_inr", label: "Amount" },
  { key: "fraud_time", label: "Time of debit" },
  { key: "bank", label: "Victim's bank" },
  { key: "transaction_ids", label: "Transaction ID (UTR)" },
  { key: "scammer_upi_id", label: "Money went to (UPI)", optional: true },
  { key: "scammer_phone", label: "Scammer's phone", optional: true },
  { key: "fraud_type", label: "Fraud type", optional: true },
];

export const BANK_NAMES: Record<string, string> = {
  SBI: "SBI", HDFC: "HDFC Bank", ICICI: "ICICI Bank", AXIS: "Axis Bank", KOTAK: "Kotak Bank", PNB: "PNB",
  BOB: "Bank of Baroda", CANARA: "Canara Bank", UNION: "Union Bank", BOI: "Bank of India", IDFC: "IDFC First",
  INDUSIND: "IndusInd Bank", YES: "Yes Bank", PAYTM: "Paytm Payments Bank", AIRTEL: "Airtel Payments Bank",
};

export function emptyState(callId = ""): CallState {
  const fields: Record<string, Field> = {};
  for (const f of FIELD_ORDER) fields[f.key] = { value: null, status: "missing" };
  return {
    callId,
    channel: "web",
    state: "IDLE",
    language: "hi",
    fields,
    transcript: [],
    decisions: [],
    match: null,
    registry: null,
    ticket: null,
    sms: [],
    flags: [],
    metrics: {},
    latency: null,
    providers: {},
    ended: null,
    speaking: false,
    t: 0,
    flow: "report",
    office: null,
    callback: null,
    bridge: null,
  };
}

export function reduce(s: CallState, e: CallEvent): CallState {
  const n: CallState = { ...s, t: Math.max(s.t, e.t || 0) };
  switch (e.type) {
    case "shield":
      n.flow = "shield";
      n.shield = { listening: true, cues: [], end: null };
      break;
    case "shield_cue":
      n.shield = { ...(n.shield || { listening: true, cues: [], end: null }),
                   cues: [...(n.shield?.cues || []), { cue: e.cue, red: !!e.red, detail: e.detail, said: e.said, t: e.t }] };
      break;
    case "shield_end":
      n.shield = { ...(n.shield || { listening: false, cues: [], end: null }), listening: false, end: e as unknown as ShieldEnd };
      break;
    case "call_started":
      n.callId = e.call_id || s.callId;
      n.channel = e.channel || s.channel;
      n.startedAt = e.started_at;
      n.language = e.language || s.language;
      n.providers = { stt: e.stt, tts: e.tts, nlu: e.nlu };
      n.msisdn = e.msisdn;
      n.state = "GREET";
      break;
    case "state":
      n.state = e.state;
      break;
    case "language":
      n.language = e.language;
      break;
    case "say":
      n.transcript = [...s.transcript, {
        seq: e.seq, t: e.t, who: "roko", text: e.text, gloss: e.gloss, lang: e.lang, key: e.key,
        clip: e.clip, audio: e.audio, audioMime: e.audio_mime, browserVoice: e.browser_voice, slow: e.slow,
      }];
      n.speaking = true;
      break;
    case "caption":
      n.transcript = [...s.transcript, {
        seq: e.seq, t: e.t, who: "caller", text: e.text, lang: e.language, redacted: e.redacted, unclear: e.unclear, clip: e.clip,
      }];
      n.speaking = false;
      break;
    case "gloss":
      n.transcript = s.transcript.map((l) => (l.seq === e.of ? { ...l, gloss: e.text } : l));
      break;
    case "field":
      n.fields = { ...s.fields, [e.field]: { value: e.value, status: e.status, display: e.display, attempts: e.attempts } };
      break;
    case "decision":
      n.decisions = [...s.decisions, { t: e.t, text: e.text }];
      break;
    case "match":
      if (e.status === "confirmed") n.match = { ...(s.match || {}), status: "confirmed", candidate: e.candidate };
      else if (e.status === "rejected") n.match = { ...(s.match || {}), status: "rejected" };
      else n.match = { status: e.status, candidate: e.candidate, candidates: e.candidates, query: e.query ?? s.match?.query };
      break;
    case "registry":
      n.registry = { identifier: e.identifier, reports_last_hour: e.reports_last_hour, total_reports: e.total_reports, first_seen: e.first_seen };
      break;
    case "ticket":
      n.ticket = { status: e.status, ack_no: e.ack_no ?? s.ticket?.ack_no, summary_en: e.summary_en ?? s.ticket?.summary_en, banks: e.banks };
      break;
    case "consent":
      n.consentAt = e.at;
      break;
    case "sms":
      n.sms = [...s.sms, { to: e.to, body: e.body, t: e.t }];
      break;
    case "flag":
      n.flags = [...s.flags, { ...e, kind: e.kind, t: e.t }];
      break;
    case "metric":
      n.metrics = { ...s.metrics, ...pick(e, ["time_to_answer", "time_to_file", "reasks"]) };
      break;
    case "latency":
      n.latency = { stt_ms: e.stt_ms, nlu_ms: e.nlu_ms, nlu: e.nlu, stt: e.stt };
      break;
    case "handoff":
      n.flags = [...s.flags, { kind: "handoff", reason: e.reason, t: e.t }];
      break;
    case "flow":
      n.flow = e.flow;
      n.switched = true;
      break;
    case "situation":
      n.situation = e.situation;
      n.flow = "help";
      break;
    case "case":
      n.caseInfo = e.case;
      n.caseToken = e.token ?? s.caseToken;
      if (!s.switched) n.flow = "help";
      if (e.case?.plan) n.plan = e.case.plan;
      break;
    case "plan":
      n.plan = e.plan;
      break;
    case "callback":
      n.callback = { text: e.text, lang: e.lang };
      break;
    case "bridge":
      n.bridge = { with: e.with, purpose: e.purpose };
      break;
    case "office":
      n.office = reduceOffice(s.office, e);
      break;
    case "call_ended":
      n.ended = { reason: e.reason };
      n.state = "END";
      n.speaking = false;
      break;
  }
  return n;
}

export function reduceOffice(o: OfficeView | null, e: CallEvent): OfficeView {
  const id = e.office_call_id as string;
  const cur: OfficeView = o && o.id === id ? o : { id, state: "RINGING", lines: [], blocked: 0 };
  const n: OfficeView = { ...cur };
  switch (e.kind) {
    case "office_ring":
      n.office = e.call?.office;
      n.number = e.call?.number;
      n.purpose = e.call?.purpose;
      n.join = e.join;
      n.state = "RINGING";
      break;
    case "office_state":
      n.state = e.state;
      break;
    case "office_say":
      n.lines = [...cur.lines, { who: "roko", text: e.text, gloss: e.gloss, key: e.key }];
      break;
    case "office_heard":
      n.lines = [...cur.lines, { who: "office", text: e.text, gloss: e.gloss, answer: e.answer, act: e.act }];
      break;
    case "office_dtmf":
      n.lines = [...cur.lines, { who: "roko", text: `Pressed ${e.key} on the phone menu`, gloss: e.why, key: "O_DTMF" }];
      break;
    case "office_menu":
      n.lines = [...cur.lines, { who: "office", text: e.detail, act: `menu:${e.state}` }];
      break;
    case "office_blocked":
      n.blocked = cur.blocked + 1;
      break;
    case "office_verdict":
      n.verdict = e.verdict;
      n.state = "ENDED";
      break;
  }
  return n;
}

function pick(o: any, keys: string[]) {
  const out: any = {};
  for (const k of keys) if (o[k] !== undefined && o[k] !== null) out[k] = o[k];
  return out;
}

export function fmtClock(sec: number): string {
  const s = Math.max(0, Math.floor(sec));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

export function langLabel(l: string): string {
  return ({ hi: "हिन्दी · Hinglish", mr: "मराठी", en: "English", kn: "ಕನ್ನಡ", te: "తెలుగు" } as Record<string, string>)[l] || l;
}

export function bcp47(l: string): string {
  return ({ hi: "hi-IN", mr: "mr-IN", en: "en-IN", kn: "kn-IN", te: "te-IN" } as Record<string, string>)[l] || "hi-IN";
}

export const END_REASON: Record<string, string> = {
  filed: "Request filed",
  handoff: "Handed to a person",
  joined: "Joined to one call; Roko stepped out",
  silence: "Caller went silent: partial saved",
  caller_hung_up: "Caller hung up",
  time_limit: "Demo time limit reached",
  done: "Done",
  unclear: "Ended: not understood",
};

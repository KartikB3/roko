// A practice office for demos without a second phone: it picks up Roko's call in this tab,
// plays Roko's voice, and answers with a computer voice. Simulated, and labelled so wherever it shows.
import { wsUrl } from "@/lib/api";
import { Speaker } from "@/lib/voice";

export interface AgentLine { who: "roko" | "office"; text: string; family?: boolean }

const SAY: Record<string, { greet: string; close: string; answer: string }> = {
  en: { greet: "{office}, customer care. How may I help you?",
        close: "Thank you. I've noted the payment; we'll take it up as soon as the customer calls.",
        answer: "No, we haven't sent any such message. That one is a fraud." },
  hi: { greet: "{office} customer care, namaste. Bataiye, main aapki kya madad kar sakti hoon?",
        close: "Dhanyavaad. Maine ye payment note kar liya hai; customer ke call karte hi hum isko dekhenge.",
        answer: "Nahi, humne aisa koi message nahi bheja. Ye fraud hai." },
};

// The family member Roko rings: "did you send a message asking for money?" (a family check),
// or "can you go to them now?" (a threat). Also simulated, and labelled so.
const FAMILY: Record<string, { greet: string; check: string; threat: string; close: string }> = {
  en: { greet: "Hello?", check: "No, I didn't send any message. I'm fine, I'm at work.",
        threat: "Yes, I'm calling her right now.", close: "Okay, thank you for calling." },
  hi: { greet: "Haan, hello?", check: "Nahi, maine koi message nahi bheja. Main theek hoon, office mein hoon.",
        threat: "Haan, main abhi unko call karta hoon.", close: "Theek hai, dhanyavaad." },
};

function speakAs(text: string, lang: string): Promise<void> {
  return new Promise((done) => {
    if (typeof window === "undefined" || !window.speechSynthesis) return done();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = lang === "en" ? "en-IN" : "hi-IN";
    u.rate = 1.02;
    u.pitch = 1.15;
    const v = window.speechSynthesis.getVoices().find((x) => x.lang === u.lang);
    if (v) u.voice = v;
    u.onend = () => done();
    u.onerror = () => done();
    window.speechSynthesis.speak(u);
    setTimeout(done, 9000);
  });
}

export function runBankAgent(join: string, office: string, lang: string, onLine: (l: AgentLine) => void): () => void {
  const u = new URL(join, window.location.origin);
  const id = u.searchParams.get("id");
  const token = u.searchParams.get("token");
  if (!id || !token) return () => {};
  const L = SAY[lang === "en" ? "en" : "hi"];
  const F = FAMILY[lang === "en" ? "en" : "hi"];
  let family = false;
  let check = false;
  const sp = new Speaker();
  const ws = new WebSocket(wsUrl(`/ws/office/${id}?token=${encodeURIComponent(token)}`));
  const send = (o: unknown) => { if (ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(o)); };
  const agent = async (text: string, toRoko: boolean) => {
    onLine({ who: "office", text, family });
    await speakAs(text, lang);
    if (toRoko) send({ type: "utterance", text, source: "typed" });
  };
  sp.onIdle = () => send({ type: "playback_done" });
  let answered = false;
  let replied = false;
  ws.onmessage = async (m) => {
    const e = JSON.parse(m.data);
    if (e.type === "office_call" && !answered) {
      answered = true;
      family = e.call?.purpose === "family";
      check = e.call?.qkind === "family_check";
      await new Promise((r) => setTimeout(r, 2500));          // two rings
      await agent(family ? F.greet : L.greet.replace("{office}", office || "Bank"), false);
      send({ type: "answer" });
    }
    if (e.type === "office_say") {
      onLine({ who: "roko", text: e.text });
      sp.push({ audio: e.audio, mime: e.audio_mime, text: e.text, lang: e.lang || lang });
      if (!replied && ["O_ASK", "O_CLARIFY", "O_HELLO", "O_WHO"].includes(e.key)) {
        replied = true;
        setTimeout(() => agent(family ? (check ? F.check : F.threat) : L.answer, true), 1200);
      }
    }
    if (e.type === "office_verdict") {
      const wait = () => sp.busy ? setTimeout(wait, 400) : setTimeout(() => agent(family ? F.close : L.close, false).then(() => ws.close()), 1200);
      wait();
    }
  };
  return () => { sp.stop(); window.speechSynthesis?.cancel(); ws.close(); };
}

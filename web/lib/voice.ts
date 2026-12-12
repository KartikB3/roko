// Plays Roko's lines in order: server audio when the voice key is set, otherwise the
// browser's own speechSynthesis. Reports when everything queued has finished.

export interface SpeakItem {
  audio?: string;        // base64
  mime?: string;
  url?: string;          // replay clip
  text: string;
  lang: string;          // hi | en | mr
  slow?: boolean;
  caller?: boolean;      // replays: voice the caller too, differently
  onDone?: () => void;   // called once this item has finished (or failed)
}

function voiceFor(lang: string): SpeechSynthesisVoice | undefined {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return undefined;
  const voices = window.speechSynthesis.getVoices();
  const want = lang === "en" ? ["en-IN", "en-GB", "en-US"] : lang === "mr" ? ["mr-IN", "hi-IN"]
    : lang === "kn" ? ["kn-IN"] : lang === "te" ? ["te-IN"] : ["hi-IN"];
  for (const w of want) {
    const v = voices.find((x) => x.lang.replace("_", "-").toLowerCase() === w.toLowerCase());
    if (v) return v;
  }
  return voices.find((x) => x.lang.toLowerCase().startsWith(["en", "kn", "te"].includes(lang) ? lang : "hi"));
}

export class Speaker {
  private queue: SpeakItem[] = [];
  private playing = false;
  private current: HTMLAudioElement | null = null;
  onIdle: () => void = () => {};
  onStart: () => void = () => {};
  muted = false;

  push(item: SpeakItem) {
    this.queue.push(item);
    if (!this.playing) this.next();
  }

  get busy() {
    return this.playing;
  }

  stop() {
    this.queue = [];
    if (this.current) {
      this.current.pause();
      this.current = null;
    }
    if (typeof window !== "undefined" && "speechSynthesis" in window) window.speechSynthesis.cancel();
    this.playing = false;
  }

  private next() {
    const item = this.queue.shift();
    if (!item) {
      this.playing = false;
      this.onIdle();
      return;
    }
    this.playing = true;
    this.onStart();
    let finished = false;
    const done = () => {
      if (finished) return;
      finished = true;
      try { item.onDone?.(); } catch { /* ignore */ }
      this.next();
    };
    if (this.muted) {
      setTimeout(done, 50);
      return;
    }
    if (item.audio || item.url) {
      const a = new Audio(item.url || `data:${item.mime || "audio/mpeg"};base64,${item.audio}`);
      this.current = a;
      a.onended = done;
      a.onerror = done;
      a.play().catch(done);
      return;
    }
    if (typeof window === "undefined" || !("speechSynthesis" in window)) {
      setTimeout(done, 400);
      return;
    }
    const u = new SpeechSynthesisUtterance(item.text);
    u.lang = ({ en: "en-IN", mr: "mr-IN", kn: "kn-IN", te: "te-IN" } as Record<string, string>)[item.lang] || "hi-IN";
    const v = voiceFor(item.lang);
    if (v) u.voice = v;
    u.rate = item.slow ? 0.85 : item.caller ? 1.05 : 0.98;
    u.pitch = item.caller ? 1.25 : 1.0;
    // Chrome sometimes never fires onend (long lines, no voice installed): move on anyway.
    const guard = setTimeout(() => { window.speechSynthesis.cancel(); done(); }, 3000 + item.text.length * 110);
    u.onend = () => { clearTimeout(guard); done(); };
    u.onerror = () => { clearTimeout(guard); done(); };
    window.speechSynthesis.speak(u);
  }
}

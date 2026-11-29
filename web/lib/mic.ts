// Microphone capture with simple voice detection. Each caller turn becomes one 16 kHz WAV
// sent to the server for speech-to-text. While Roko is talking, a louder, longer run of
// speech is needed, so the speakers' echo isn't taken as the caller interrupting.

export interface MicCallbacks {
  onSpeechStart: (bargeIn: boolean) => void;
  onUtterance: (wavBase64: string) => void;
  onLevel?: (rms: number) => void;
  isRokoSpeaking: () => boolean;
}

export class Mic {
  private ctx: AudioContext | null = null;
  private stream: MediaStream | null = null;
  private node: ScriptProcessorNode | null = null;
  private chunks: Float32Array[] = [];
  private pre: Float32Array[] = [];
  private inSpeech = false;
  private loud = 0;
  private quiet = 0;
  private noise = 0.004;
  private rate = 48000;
  paused = false;

  constructor(private cb: MicCallbacks) {}

  async start() {
    this.stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 },
    });
    this.ctx = new AudioContext();
    this.rate = this.ctx.sampleRate;
    const src = this.ctx.createMediaStreamSource(this.stream);
    this.node = this.ctx.createScriptProcessor(2048, 1, 1);
    this.node.onaudioprocess = (ev) => this.process(ev.inputBuffer.getChannelData(0));
    src.connect(this.node);
    this.node.connect(this.ctx.destination);
  }

  stop() {
    this.node?.disconnect();
    this.stream?.getTracks().forEach((t) => t.stop());
    this.ctx?.close().catch(() => {});
    this.ctx = null;
  }

  private process(input: Float32Array) {
    const buf = new Float32Array(input);
    let sum = 0;
    for (let i = 0; i < buf.length; i++) sum += buf[i] * buf[i];
    const rms = Math.sqrt(sum / buf.length);
    this.cb.onLevel?.(rms);
    if (this.paused) return;
    const roko = this.cb.isRokoSpeaking();
    const threshold = Math.max(this.noise * (roko ? 6 : 3), roko ? 0.04 : 0.015);
    const frameMs = (buf.length / this.rate) * 1000;
    const isLoud = rms > threshold;
    if (!this.inSpeech) {
      if (!isLoud) this.noise = 0.95 * this.noise + 0.05 * rms;
      this.pre.push(buf);
      if (this.pre.length > 8) this.pre.shift();
      this.loud = isLoud ? this.loud + 1 : 0;
      const needMs = roko ? 260 : 120;
      if (this.loud * frameMs >= needMs) {
        this.inSpeech = true;
        this.chunks = [...this.pre];
        this.quiet = 0;
        this.cb.onSpeechStart(roko);
      }
      return;
    }
    this.chunks.push(buf);
    this.quiet = isLoud ? 0 : this.quiet + 1;
    const total = this.chunks.length * frameMs;
    if (this.quiet * frameMs >= 750 || total > 20000) {
      this.inSpeech = false;
      this.loud = 0;
      const audio = this.chunks;
      this.chunks = [];
      this.pre = [];
      if (total - this.quiet * frameMs > 250) this.cb.onUtterance(encodeWav(audio, this.rate, 16000));
    }
  }
}

function encodeWav(chunks: Float32Array[], inRate: number, outRate: number): string {
  const len = chunks.reduce((a, c) => a + c.length, 0);
  const all = new Float32Array(len);
  let o = 0;
  for (const c of chunks) {
    all.set(c, o);
    o += c.length;
  }
  const ratio = inRate / outRate;
  const outLen = Math.floor(len / ratio);
  const pcm = new Int16Array(outLen);
  for (let i = 0; i < outLen; i++) {
    const start = Math.floor(i * ratio);
    const end = Math.min(len, Math.floor((i + 1) * ratio));
    let acc = 0;
    for (let j = start; j < end; j++) acc += all[j];
    const v = Math.max(-1, Math.min(1, acc / Math.max(1, end - start)));
    pcm[i] = v < 0 ? v * 0x8000 : v * 0x7fff;
  }
  const buffer = new ArrayBuffer(44 + pcm.length * 2);
  const view = new DataView(buffer);
  const w = (off: number, s: string) => { for (let i = 0; i < s.length; i++) view.setUint8(off + i, s.charCodeAt(i)); };
  w(0, "RIFF"); view.setUint32(4, 36 + pcm.length * 2, true); w(8, "WAVE"); w(12, "fmt ");
  view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
  view.setUint32(24, outRate, true); view.setUint32(28, outRate * 2, true); view.setUint16(32, 2, true);
  view.setUint16(34, 16, true); w(36, "data"); view.setUint32(40, pcm.length * 2, true);
  new Int16Array(buffer, 44).set(pcm);
  let bin = "";
  const bytes = new Uint8Array(buffer);
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(bin);
}

// Browser speech recognition (Chrome): the no-key way to hear the caller.
export function browserRecognizer(lang: string, onFinal: (text: string, confidence: number) => void,
                                  onInterim?: (text: string) => void): { start: () => void; stop: () => void } | null {
  if (typeof window === "undefined") return null;
  const SR: any = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
  if (!SR) return null;
  const rec = new SR();
  rec.lang = lang;
  rec.continuous = false;
  rec.interimResults = true;
  rec.maxAlternatives = 1;
  let active = false;
  rec.onresult = (ev: any) => {
    const r = ev.results[ev.results.length - 1];
    if (r.isFinal) onFinal(r[0].transcript, r[0].confidence ?? 0.8);
    else onInterim?.(r[0].transcript);
  };
  rec.onend = () => {
    if (active) {
      try { rec.start(); } catch { /* already started */ }
    }
  };
  rec.onerror = () => {};
  return {
    start: () => { active = true; try { rec.start(); } catch { /* already started */ } },
    stop: () => { active = false; try { rec.stop(); } catch { /* not started */ } },
  };
}

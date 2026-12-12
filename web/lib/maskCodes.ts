// Blacks out one-time codes in a screenshot before it leaves the browser.
// Tesseract (open source, running here, files served from our own site) finds the words; any word
// that is just 4 to 8 digits (an OTP, a PIN, a card or account fragment) is covered with a black box.
// Amounts (after Rs/₹/INR, or with commas), years and times are left, because the checks need them.

type Box = { x0: number; y0: number; x1: number; y1: number };
type Word = { text: string; bbox: Box };

let workerP: Promise<any> | null = null;
function worker() {
  if (!workerP) {
    workerP = import("tesseract.js").then(({ createWorker }) =>
      createWorker("eng", 1, { workerPath: "/tesseract/worker.min.js", corePath: "/tesseract/core", langPath: "/tesseract/lang", gzip: true }));
  }
  return workerP;
}

export function isCode(word: string, prev: string): boolean {
  const w = word.replace(/^[^\d]+|[^\d]+$/g, "");
  if (!/^\d{4,8}$/.test(w)) return false;
  if (/^(rs\.?|₹|inr|rs:)$/i.test(prev.trim()) || /^(rs\.?|₹|inr)/i.test(word)) return false;   // an amount
  if (/^(19|20)\d\d$/.test(w)) return false;                                                       // a year
  return true;
}

export async function maskCodes(dataUrl: string): Promise<{ url: string; masked: number }> {
  const img = new Image();
  await new Promise((ok, bad) => { img.onload = ok; img.onerror = bad; img.src = dataUrl; });
  const cv = document.createElement("canvas");
  cv.width = img.width; cv.height = img.height;
  const ctx = cv.getContext("2d");
  if (!ctx) return { url: dataUrl, masked: 0 };
  ctx.drawImage(img, 0, 0);
  const w = await worker();
  const { data } = await w.recognize(cv, {}, { blocks: true });
  const words: Word[] = [];
  for (const b of data.blocks || []) for (const p of b.paragraphs || []) for (const l of p.lines || []) for (const x of l.words || []) words.push(x);
  let masked = 0;
  ctx.fillStyle = "#000";
  words.forEach((x, i) => {
    if (!isCode(x.text, i > 0 ? words[i - 1].text : "")) return;
    const pad = 3;
    ctx.fillRect(x.bbox.x0 - pad, x.bbox.y0 - pad, x.bbox.x1 - x.bbox.x0 + 2 * pad, x.bbox.y1 - x.bbox.y0 + 2 * pad);
    masked += 1;
  });
  return { url: masked ? cv.toDataURL("image/png") : dataUrl, masked };
}

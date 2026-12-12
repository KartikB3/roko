// Serves the in-browser text recognizer from our own site (no CDN at the venue):
// the worker, the recognizer core and English data go to public/tesseract/.
import { cpSync, mkdirSync, readdirSync } from "node:fs";
const out = "public/tesseract";
mkdirSync(`${out}/lang`, { recursive: true });
cpSync("node_modules/tesseract.js/dist/worker.min.js", `${out}/worker.min.js`);
for (const f of readdirSync("node_modules/tesseract.js-core")) {
  if (/-lstm\.wasm\.js$/.test(f)) cpSync(`node_modules/tesseract.js-core/${f}`, `${out}/core/${f}`, { recursive: true });
}
cpSync("node_modules/@tesseract.js-data/eng/4.0.0_best_int/eng.traineddata.gz", `${out}/lang/eng.traineddata.gz`);
console.log("tesseract assets copied");

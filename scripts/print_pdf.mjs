#!/usr/bin/env node
// Print a local HTML page to PDF with headless Chrome through the DevTools protocol.
// No npm packages needed (Node 22+ has a built-in WebSocket).
//
// Usage: node scripts/print_pdf.mjs <file.html> <out.pdf> [--tagged] [--outline] [--footer "text"]
//   --tagged   keep the accessibility structure tree (much larger file)
//   --outline  add PDF bookmarks from the headings (needs --tagged in current Chrome)
//   --footer   text printed at the bottom of every page next to the page number
// CHROME=/path/to/chrome overrides the browser binary.
import { spawn } from "node:child_process";
import { createWriteStream, mkdtempSync, rmSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";

const args = process.argv.slice(2);
const positional = args.filter((a, i) => !a.startsWith("--") && args[i - 1] !== "--footer");
if (positional.length !== 2) {
  console.error("usage: node scripts/print_pdf.mjs <file.html> <out.pdf> [--tagged] [--outline] [--footer text]");
  process.exit(2);
}
const [input, output] = positional.map((p) => resolve(p));
if (!existsSync(input)) {
  console.error(`not found: ${input}`);
  process.exit(2);
}
const tagged = args.includes("--tagged");
const outline = args.includes("--outline");
const footerIdx = args.indexOf("--footer");
const footer = footerIdx >= 0 ? args[footerIdx + 1] || "" : "";

const chromeBin = process.env.CHROME || "google-chrome";
const profile = mkdtempSync(join(tmpdir(), "pdfprint-"));
const chrome = spawn(chromeBin, [
  "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
  "--allow-file-access-from-files", `--user-data-dir=${profile}`, "--remote-debugging-port=0", "about:blank",
], { stdio: ["ignore", "ignore", "pipe"] });

const cleanup = (code) => {
  try { chrome.kill("SIGKILL"); } catch {}
  try { rmSync(profile, { recursive: true, force: true }); } catch {}
  process.exit(code);
};
const timer = setTimeout(() => { console.error("timed out after 30 minutes"); cleanup(1); }, 30 * 60 * 1000);

const wsUrl = await new Promise((ok, fail) => {
  let buf = "";
  chrome.stderr.on("data", (d) => {
    buf += d.toString();
    const m = buf.match(/DevTools listening on (ws:\/\/\S+)/);
    if (m) ok(m[1]);
  });
  chrome.on("exit", (c) => fail(new Error(`chrome exited (${c}) before it was ready: ${chromeBin}`)));
}).catch((e) => { console.error(e.message); cleanup(1); });

const ws = new WebSocket(wsUrl);
await new Promise((ok) => ws.addEventListener("open", ok, { once: true }));
let nextId = 0;
const pending = new Map();
const waiters = [];
ws.addEventListener("message", (ev) => {
  const msg = JSON.parse(ev.data);
  if (msg.id && pending.has(msg.id)) {
    const { ok, fail } = pending.get(msg.id);
    pending.delete(msg.id);
    msg.error ? fail(new Error(msg.error.message)) : ok(msg.result);
  } else if (msg.method) {
    for (const w of waiters) if (w.method === msg.method && (!w.sessionId || w.sessionId === msg.sessionId)) w.ok(msg.params);
  }
});
const send = (method, params = {}, sessionId) => new Promise((ok, fail) => {
  const id = ++nextId;
  pending.set(id, { ok, fail });
  ws.send(JSON.stringify({ id, method, params, ...(sessionId ? { sessionId } : {}) }));
});
const once = (method, sessionId) => new Promise((ok) => waiters.push({ method, sessionId, ok }));

try {
  const { targetId } = await send("Target.createTarget", { url: "about:blank" });
  const { sessionId } = await send("Target.attachToTarget", { targetId, flatten: true });
  await send("Page.enable", {}, sessionId);
  const loaded = once("Page.loadEventFired", sessionId);
  await send("Page.navigate", { url: pathToFileURL(input).href }, sessionId);
  await loaded;
  // wait until every web font has loaded, so no page is printed with a fallback font
  await send("Runtime.evaluate", { expression: "document.fonts.ready.then(() => true)", awaitPromise: true }, sessionId);
  const esc = (s) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const res = await send("Page.printToPDF", {
    printBackground: true, preferCSSPageSize: true, transferMode: "ReturnAsStream",
    generateTaggedPDF: tagged, generateDocumentOutline: outline,
    displayHeaderFooter: true, headerTemplate: "<span></span>",
    footerTemplate: `<div style="width:100%;font-size:8px;color:#777;padding:0 12mm;display:flex;justify-content:space-between;font-family:sans-serif">` +
      `<span>${esc(footer)}</span><span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>`,
    marginTop: 0.5, marginBottom: 0.6, marginLeft: 0.5, marginRight: 0.5,
  }, sessionId);
  const out = createWriteStream(output);
  for (;;) {
    const chunk = await send("IO.read", { handle: res.stream, size: 4 * 1024 * 1024 }, sessionId);
    out.write(Buffer.from(chunk.data, chunk.base64Encoded ? "base64" : "utf8"));
    if (chunk.eof) break;
  }
  await send("IO.close", { handle: res.stream }, sessionId);
  await new Promise((ok) => out.end(ok));
  clearTimeout(timer);
  console.log(`wrote ${output}`);
  cleanup(0);
} catch (e) {
  console.error(`PDF failed: ${e.message}`);
  cleanup(1);
}

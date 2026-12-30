// Test an artifact copy under artifact-like rules. Start serve.py on port 4196 first.
// Usage: node tools/artifact/test.mjs NAME DEBUG_PORT PICTURES_DIR        NAME is the folder made by build.py; exit code 1 when something fails
// Checks: fonts, broken images, script errors and blocked requests while scrolling, and that submitting forms stays on the page.
// Page-specific checks (languages, effects) belong in PROJECT/artifact/test.mjs.
import { spawn, spawnSync } from "node:child_process"; import { existsSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs"; import { tmpdir } from "node:os"; import { join } from "node:path";
const [name, port, out] = process.argv.slice(2), sleep = ms => new Promise(r => setTimeout(r, ms)); if (!out) { console.error("Usage: node tools/artifact/test.mjs NAME DEBUG_PORT PICTURES_DIR"); process.exit(2); }
const exe = ["C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", "C:/Program Files/Microsoft/Edge/Application/msedge.exe", "C:/Program Files/Google/Chrome/Application/chrome.exe"].find(existsSync);
mkdirSync(out, { recursive: true }); const prof = mkdtempSync(join(tmpdir(), "at-")), br = spawn(exe, ["--headless=new", "--remote-debugging-port=" + port, "--user-data-dir=" + prof, "--no-first-run", "--enable-unsafe-swiftshader", "about:blank"], { stdio: "ignore" });
try {
  let p; for (let i = 0; i < 40 && !p; i++) { await sleep(250); try { p = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === "page"); } catch {} }
  if (!p) throw Error("browser did not start");
  const ws = new WebSocket(p.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r); let id = 0; const w = new Map(), err = [];
  ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id) { w.get(d.id)?.(d); w.delete(d.id); } else if (d.method === "Runtime.exceptionThrown") err.push(d.params.exceptionDetails.exception?.description || d.params.exceptionDetails.text); else if (d.method === "Log.entryAdded" && d.params.entry.level === "error") err.push(d.params.entry.text + " " + (d.params.entry.url || "")); };
  const send = (method, params = {}) => new Promise(r => { w.set(++id, r); ws.send(JSON.stringify({ id, method, params })); }), js = async e => { const r = (await send("Runtime.evaluate", { expression: e, awaitPromise: true, returnByValue: true, userGesture: true })).result; if (r.exceptionDetails) throw Error(r.exceptionDetails.exception?.description); return r.result.value; };
  const shot = async n => writeFileSync(join(out, `${name}-${n}.jpg`), Buffer.from((await send("Page.captureScreenshot", { format: "jpeg", quality: 80 })).result.data, "base64"));
  for (const d of ["Runtime", "Page", "Log"]) await send(d + ".enable"); await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 800, deviceScaleFactor: 1, mobile: false });
  const url = `http://127.0.0.1:4196/${name}/index.html`; await send("Page.navigate", { url }); await sleep(3000); await js(`document.documentElement.style.scrollBehavior="auto"`); await shot("top");
  const fonts = await js(`document.fonts.ready.then(()=>[...document.fonts].filter(f=>f.status==="error").map(f=>f.family))`);
  await js(`(async()=>{document.querySelectorAll("img").forEach(i=>i.loading="eager");for(let y=0;y<document.documentElement.scrollHeight;y+=700){scrollTo(0,y);await new Promise(r=>setTimeout(r,60))}scrollTo(0,document.documentElement.scrollHeight/2);await Promise.race([Promise.all([...document.images].filter(i=>i.src).map(i=>i.decode().catch(()=>{}))),new Promise(r=>setTimeout(r,5000))])})()`); await sleep(500); await shot("middle");
  const broken = await js(`[...document.images].filter(i=>i.getAttribute("src")&&!i.naturalWidth).map(i=>i.getAttribute("src"))`), forms = await js(`(async()=>{for(const f of document.forms){try{f.requestSubmit()}catch{}await new Promise(r=>setTimeout(r,150))}return document.forms.length})()`); await sleep(500);
  const stayed = (await js("location.href")).split(/[?#]/)[0] === url, bad = fonts.length || broken.length || err.length || !stayed; ws.close();
  console.log(bad ? "FAIL" : "PASS", name, JSON.stringify({ fontsFailed: fonts, broken, forms, stayedOnPage: stayed, errors: [...new Set(err)].slice(0, 8) })); process.exitCode = bad ? 1 : 0;
} finally { spawnSync("taskkill", ["/T", "/F", "/PID", String(br.pid)]); await sleep(300); try { rmSync(prof, { recursive: true, force: true }); } catch {} }

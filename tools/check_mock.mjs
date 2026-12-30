// Test a mock in a real browser and write PROJECT/review-auto.json. The mock is read from disk, never changed.
// Usage: node tools/check_mock.mjs projects/<slug>          exit code 1 when something fails
// Checks: unofficial notice, noindex, forms that send nothing, outside requests, script errors, broken images, sideways
// scroll at 375/768/1440, contrast, labels, alt text, image origin and credits.
// Image origin: each file in mock/img is compared with assets/original-site by look. Anything else must be listed in
// PROJECT/image-sources.json: {"rua.webp": {"from": "assets/commons/File.jpg"}, "gear.webp": {"own": "drawn by us"}}. "name*" works as a pattern.
// It cannot judge facts, tone or whether every function in the brief works: the reviewer does that.
import { spawn, spawnSync } from "node:child_process"; import { createHash } from "node:crypto"; import { existsSync, mkdtempSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from "node:fs"; import { tmpdir } from "node:os"; import { basename, join, resolve } from "node:path"; import { pathToFileURL } from "node:url";
const dir = resolve(process.argv[2] || "."), mock = join(dir, "mock"), sleep = ms => new Promise(r => setTimeout(r, ms)), results = [];
if (!existsSync(join(mock, "index.html"))) { console.error("no mock/index.html in " + dir); process.exit(2); }
const add = (check, fails, level = "fail") => results.push({ check, result: fails.length ? level : "pass", details: [...new Set(fails)].slice(0, 25) });
const walk = d => readdirSync(d).sort().flatMap(n => { const p = join(d, n); return statSync(p).isDirectory() ? walk(p) : [p]; });
// same recipe in check_email.py: sha256 over "relative/path\0" + bytes, files sorted by path
const files = walk(mock).map(p => [p.slice(mock.length + 1).replaceAll("\\", "/"), p]).sort((a, b) => (a[0] < b[0] ? -1 : 1)), h = createHash("sha256");
for (const [n, p] of files) { h.update(n + "\0"); h.update(readFileSync(p)); }
const version = h.digest("hex").slice(0, 16);

// --- image origin
const declared = existsSync(join(dir, "image-sources.json")) ? JSON.parse(readFileSync(join(dir, "image-sources.json"), "utf8")) : {}, commons = existsSync(join(dir, "assets/commons/sources.json")) ? JSON.parse(readFileSync(join(dir, "assets/commons/sources.json"), "utf8")) : [];
const source = n => declared[n] || Object.entries(declared).find(([k]) => k.endsWith("*") && n.startsWith(k.slice(0, -1)))?.[1];
// Compares each undeclared mock image with every original. Shrunken copies of the originals are kept in assets/.image-signatures.json
// (by path, size and date), and block sums rule out most candidates; the match found is the same as comparing everything.
const py = `
import sys,json,base64
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
mock,site,cache=Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]); declared=set(json.load(sys.stdin))
def sig(p):
    try: im=Image.open(p); im.load(); im=im.convert("RGBA"); bg=Image.new("RGBA",im.size,"white"); bg.alpha_composite(im); return bg.convert("RGB").resize((24,24),Image.BOX).tobytes()
    except Exception: return None
def blocks(s): return [sum(s[i:i+36]) for i in range(0,len(s),36)]
want=[p for p in mock.rglob("*") if p.is_file() and p.name not in declared]; res={}
if want:
    try: old=json.loads(cache.read_text("utf8"))
    except Exception: old={}
    files=[p for p in site.rglob("*") if p.is_file() and p.suffix.lower() not in(".html",".htm",".js",".css",".json")]
    def one(p):
        st=p.stat(); k=f"{p.relative_to(site).as_posix()}|{st.st_size}|{st.st_mtime_ns}"
        if k in old: return p,k,old[k]
        s=sig(p); return p,k,base64.b64encode(s).decode() if s else ""
    with ThreadPoolExecutor(4) as ex: got=list(ex.map(one,files)); mine=list(ex.map(sig,want))
    new={k:v for _,k,v in got}
    if new!=old and site.exists(): cache.write_text(json.dumps(new),"utf8")
    o=[(str(p),s,blocks(s)) for p,_,v in got if v for s in [base64.b64decode(v)]]
    for f,s in zip(want,mine):
        if not s: continue
        t=blocks(s); best=(999*len(s),"")
        for low,q,r in sorted((sum(abs(x-y) for x,y in zip(t,b)),q,r) for q,r,b in o):
            if low>best[0]: break
            best=min(best,(sum(abs(x-y) for x,y in zip(s,r)),q))
        res[f.name]=[round(best[0]/len(s),1),best[1]]
print(json.dumps(res))`;
const looking = !existsSync(join(mock, "img")) ? Promise.resolve({}) : new Promise(done => { // runs while the browser works
  const c = spawn("python", ["-I", "-c", py, join(mock, "img"), join(dir, "assets/original-site"), join(dir, "assets/.image-signatures.json")], { stdio: ["pipe", "pipe", "ignore"] }); let s = "";
  c.stdout.on("data", d => s += d); c.on("error", () => done(null)); c.on("close", () => { try { done(JSON.parse(s)); } catch { done(null); } });
  c.stdin.on("error", () => {}); c.stdin.end(JSON.stringify(files.map(([n]) => basename(n)).filter(source)));
});
const originCheck = async () => { const look = await looking;
const origin = {}, bad = [], needCredit = new Map();
if (!look) bad.push("could not compare images (is Pillow installed?)");
for (const [n, p] of files.filter(([n]) => n.startsWith("img/")).map(([n, p]) => [basename(n), p])) {
  const s = source(n), m = look?.[n];
  if (s?.own) origin[n] = "ours: " + s.own;
  else if (s?.from) { if (/web-references/.test(s.from)) bad.push(`${n}: comes from web-references, which may not be used`); else if (!existsSync(join(dir, s.from))) bad.push(`${n}: ${s.from} does not exist`); else { origin[n] = s.from; if (s.from.includes("commons")) { const c = commons.find(c => c.file === basename(s.from)); c ? needCredit.set(c.file, c) : bad.push(`${n}: ${basename(s.from)} has no licence in assets/commons/sources.json`); } } }
  else if (m && m[0] <= 4) origin[n] = m[1].slice(dir.length + 1).replaceAll("\\", "/");
  else bad.push(`${n}: no matching photo on the original site; list its origin in image-sources.json`);
}
results.unshift({ check: "every image has a known origin", result: bad.length ? "fail" : "pass", details: [...new Set(bad)].slice(0, 25) }); return { origin, needCredit }; };

// --- in the browser
const exe = ["C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", "C:/Program Files/Microsoft/Edge/Application/msedge.exe", "C:/Program Files/Google/Chrome/Application/chrome.exe"].find(existsSync);
if (!exe) { console.error("No Edge or Chrome found"); process.exit(2); }
const PAGE = `(()=>{const q=s=>[...document.querySelectorAll(s)],vis=e=>{const r=e.getBoundingClientRect(),c=getComputedStyle(e);return r.width>1&&r.height>1&&c.visibility!=="hidden"&&c.display!=="none"&&!e.closest("[hidden],[aria-hidden=true],[inert]")};
const name=e=>(e.tagName.toLowerCase()+(e.id?"#"+e.id:"")+(typeof e.className==="string"&&e.className?"."+e.className.trim().split(/\\s+/)[0]:""));
const rgb=s=>{const m=s.match(/[\\d.]+/g).map(Number);return [m[0],m[1],m[2],m[3]??1]},lum=c=>{const f=c.slice(0,3).map(v=>{v/=255;return v<=.03928?v/12.92:((v+.055)/1.055)**2.4});return .2126*f[0]+.7152*f[1]+.0722*f[2]};
const low=[],unsure=[];for(const e of q("body *")){if(!vis(e)||e.closest("svg")||![...e.childNodes].some(n=>n.nodeType===3&&n.data.trim()))continue;const c=getComputedStyle(e);if(!/^rgb/.test(c.color))continue;let b=null,p=e,o=1,img=false;while(p){const k=getComputedStyle(p);o*=+k.opacity;if(!b){if(k.backgroundImage!=="none")img=true;if(/^rgba?/.test(k.backgroundColor)){const x=rgb(k.backgroundColor);if(x[3]>.95)b=x;else if(x[3]>0)img=true}}p=p.parentElement}if(o<.95)continue;const t=rgb(c.color);if(t[3]<1)img=true;b=b||[255,255,255,1];const A=lum(t),B=lum(b),r=(Math.max(A,B)+.05)/(Math.min(A,B)+.05),px=parseFloat(c.fontSize),big=px>=24||(px>=18.66&&+c.fontWeight>=700);if(r<(big?3:4.5)){const pos=getComputedStyle(e).position;(img||pos==="absolute"||pos==="fixed"||e.closest(".stage,.hero,[class*=hero]")?unsure:low).push(name(e)+" \\""+e.textContent.trim().slice(0,30)+"\\" "+r.toFixed(1)+":1")}}
return{low,unsure,notice:q("body *").filter(e=>vis(e)&&e.children.length<4&&e.textContent.length<300&&/(não é o site oficial|proposta|not the official|unofficial|proposal|no es el sitio oficial|propuesta|site officiel|proposition)/i.test(e.textContent)&&e.getBoundingClientRect().top+scrollY<300).length,
noindex:/noindex/i.test(document.querySelector("meta[name=robots]")?.content||""),lang:document.documentElement.lang,viewport:!!document.querySelector("meta[name=viewport]"),
labels:q("input,select,textarea").filter(e=>!["hidden","submit","button","reset"].includes(e.type)&&!e.labels?.length&&!e.getAttribute("aria-label")&&!e.getAttribute("aria-labelledby")).map(name),
buttons:q("button,a[href]").filter(e=>!(e.textContent.trim()||e.getAttribute("aria-label")||e.title||e.querySelector("img[alt]:not([alt='']),svg[aria-label],svg title"))).map(name),
alt:q("img").filter(e=>!e.hasAttribute("alt")).map(e=>e.getAttribute("src")||name(e)),broken:[...document.images].filter(i=>i.getAttribute("src")&&!i.naturalWidth).map(i=>i.src),
actions:q("form[action],button[formaction]").map(e=>e.getAttribute("action")||e.getAttribute("formaction")).filter(a=>/^(https?:|\\/\\/|mailto:)/i.test(a||"")),h1:q("h1").length,text:document.body.textContent,
over:document.documentElement.scrollWidth-innerWidth}})()`;
const prof = mkdtempSync(join(tmpdir(), "check-")), port = 9900 + Math.floor(Math.random() * 90), br = spawn(exe, ["--headless=new", `--remote-debugging-port=${port}`, `--user-data-dir=${prof}`, "--no-first-run", "--hide-scrollbars", "--force-prefers-reduced-motion", "--enable-unsafe-swiftshader", "about:blank"], { stdio: "ignore" });
try {
  let page; for (let i = 0; i < 60 && !page; i++) { await sleep(250); try { page = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === "page"); } catch {} }
  if (!page) throw Error("browser did not start");
  const ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r); let id = 0, phase = "load"; const wait = new Map(), errors = [], outside = [], sent = [];
  ws.onmessage = m => { const d = JSON.parse(m.data), p = d.params; if (d.id) { wait.get(d.id)?.(d); wait.delete(d.id); }
    else if (d.method === "Runtime.exceptionThrown") errors.push(p.exceptionDetails.exception?.description?.split("\n")[0] || p.exceptionDetails.text); else if (d.method === "Runtime.consoleAPICalled" && p.type === "error") errors.push("console: " + p.args.map(a => a.value).join(" "));
    else if (d.method === "Network.requestWillBeSent" && !/^(file|data|blob|about|edge|chrome):/.test(p.request.url)) (phase === "load" ? outside : sent).push(p.request.method + " " + p.request.url.slice(0, 150)); };
  const send = (method, params = {}) => new Promise(r => { wait.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
  const js = async e => { const r = await send("Runtime.evaluate", { expression: e, awaitPromise: true, returnByValue: true }); if (r.result.exceptionDetails) throw Error(r.result.exceptionDetails.exception?.description); return r.result.result.value; };
  for (const d of ["Runtime", "Page", "Network"]) await send(d + ".enable");
  const at = {};
  for (const w of [375, 768, 1440]) {
    await send("Emulation.setDeviceMetricsOverride", { width: w, height: 900, deviceScaleFactor: 1, mobile: w < 700 }); await send("Page.navigate", { url: pathToFileURL(join(mock, "index.html")).href }); await sleep(1200);
    await js(`document.querySelectorAll("img").forEach(i=>i.loading="eager");(async()=>{for(let y=0;y<document.documentElement.scrollHeight;y+=700){scrollTo(0,y);await new Promise(r=>setTimeout(r,25))}scrollTo(0,0);await Promise.race([Promise.all([...document.images].filter(i=>i.src).map(i=>i.decode().catch(()=>{}))),new Promise(r=>setTimeout(r,5000))])})()`);
    at[w] = await js(PAGE);
  }
  const { origin, needCredit } = await originCheck(), one = at[1440], all = k => Object.entries(at).flatMap(([w, r]) => r[k].map(x => `${x} (${w} px)`));
  add("notice that this is a proposal", Object.entries(at).filter(([, r]) => !r.notice).map(([w]) => `not visible at the top at ${w} px`));
  add("noindex", one.noindex ? [] : ["robots meta tag is missing"]);
  add("no sideways scroll", Object.entries(at).filter(([, r]) => r.over > 0).map(([w, r]) => `${r.over} px too wide at ${w} px`));
  add("no requests to other servers on load", outside); add("no broken images", all("broken")); add("text contrast", all("low")); add("text contrast over pictures: look at these", all("unsure"), "look");
  add("fields have labels", one.labels); add("buttons and links have names", one.buttons); add("images have alt", one.alt); add("language and viewport set", [one.lang ? "" : "html lang missing", one.viewport ? "" : "viewport missing"].filter(Boolean)); add("one main heading", one.h1 === 1 ? [] : [`${one.h1} h1 elements`], "look");
  const plain = t => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/\s+/g, " "), text = plain(one.text);
  add("open-licence photos credited", [...needCredit.values()].flatMap(c => { const who = plain(c.author).replace(/ from .*/, "").trim(), miss = []; if (!text.includes(who)) miss.push(`${c.file}: author "${c.author}" not shown`); if (!text.includes(plain(c.licence))) miss.push(`${c.file}: licence ${c.licence} not shown`); return miss; }));
  // fill and submit every form; nothing may leave the page
  phase = "forms"; const forms = await js(`(async()=>{let n=0;for(const f of document.forms){for(const e of f.elements){if(e.type==="email")e.value="teste@example.com";else if(e.type==="tel")e.value="210000000";else if(["text","search","textarea",""].includes(e.type))e.value="Teste";else if(e.type==="checkbox"&&e.required)e.checked=true}try{f.requestSubmit()}catch{}n++;await new Promise(r=>setTimeout(r,250))}return n})()`).catch(() => "the page navigated away");
  await sleep(600); const url = await js("location.href").catch(() => ""); add("forms send nothing", [...one.actions.map(a => "form action " + a), ...sent, ...(url.startsWith("file:") ? [] : ["submitting left the mock"]), ...(typeof forms === "string" ? [forms] : [])]);
  add("no script errors", errors); ws.close();
  const failed = results.filter(r => r.result === "fail").length; writeFileSync(join(dir, "review-auto.json"), JSON.stringify({ mockVersion: version, checked: new Date().toISOString().slice(0, 16), result: failed ? "FAIL" : "PASS", forms, checks: results, imageOrigins: origin }, null, 1));
  for (const r of results) { console.log(`${r.result.toUpperCase().padEnd(5)} ${r.check}`); for (const d of r.details.slice(0, 8)) console.log("        " + d); if (r.details.length > 8) console.log(`        and ${r.details.length - 8} more in review-auto.json`); }
  console.log(`\n${failed ? "FAIL" : "PASS"}  mock version ${version}`); process.exitCode = failed ? 1 : 0;
} finally { spawnSync("taskkill", ["/T", "/F", "/PID", String(br.pid)]); await sleep(300); try { rmSync(prof, { recursive: true, force: true }); } catch {} }

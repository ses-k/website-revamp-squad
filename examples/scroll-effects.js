"use strict";
// Motion layer. The page is complete without it; it only runs when the visitor has not asked for reduced motion.
if (document.documentElement.classList.contains("fx")) {
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v)), mix = (a, b, t) => a + (b - a) * t;
const ease = (v, a, b) => { const t = clamp((v - a) / (b - a)); return t * t * (3 - 2 * t); };
const touch = matchMedia("(hover: none)");

/* one frame loop for everything; it stops when nothing moves */
const jobs = new Set(); let raf = 0;
const wake = () => { if (!raf) raf = requestAnimationFrame(tick); };
function tick(t) { raf = 0; let busy = false; for (const j of jobs) busy = j(t) || busy; if (busy) wake(); }
addEventListener("scroll", wake, { passive: true }); addEventListener("resize", wake);

/* 1. Opening: daylight turns to dusk and the camera goes in through the door */
{
  const hero = $(".hero"), stage = $(".stage"), cam = $(".cam"), day = cam.children[0], night = cam.children[1], text = $(".hero-text"), dim = $(".dim"), enter = $(".enter");
  const RATIO = 2820 / 3952, DOOR = [.565, .6];
  let last = "";
  const place = (el, w, x, y) => { el.style.transform = `translate3d(${x}px,${y}px,0) scale(${w / 1000})`; };
  jobs.add(() => {
    const W = stage.clientWidth, H = stage.clientHeight, top = hero.getBoundingClientRect().top - 64; // 64px header
    const p = .72 * clamp(-top / Math.max(1, hero.offsetHeight - 1.75 * H)), key = `${p.toFixed(4)},${W},${H},${text.offsetHeight}`;
    if (key === last) return false; last = key;
    const tall = W <= 720, px = tall ? 0 : W * .52, py = tall ? Math.min(text.offsetHeight, H * .72) : 0, q = ease(p, 0, .72), open = clamp(q * 2.4);
    const w0 = Math.max(W - px, (H - py) * RATIO), w1 = Math.max(W * 2.4, H / .36 * RATIO * 1.08), w = w0 * (w1 / w0) ** q, h = w / RATIO;
    const left = Math.max(px * (1 - open), W - w), up = Math.max(py * (1 - open), H - h), cx = mix((px + W) / 2, W / 2, open), cy = mix((py + H) / 2, H / 2, open);
    const x = clamp(cx - mix(.52, DOOR[0], q) * w, W - w, left), y = clamp(cy - mix(tall ? .33 : .47, DOOR[1], q) * h, H - h, up);
    place(day, w, x, y); place(night, w, x, y);
    cam.style.clipPath = `inset(${up}px 0 0 ${left}px)`;
    night.style.opacity = ease(p, .1, .4);
    const gone = ease(p, .02, .2); text.style.opacity = 1 - gone; text.style.transform = `translateY(${-gone * 60}px)`; text.style.visibility = gone > .98 ? "hidden" : "";
    const word = ease(p, .4, .5) * (1 - ease(p, .6, .68)); enter.style.opacity = word; enter.style.transform = `scale(${mix(.86, 1.12, ease(p, .4, .68))})`;
    dim.style.opacity = word * .5;
    document.body.classList.toggle("past-hero", p >= .7);
    return false;
  });
}

/* 2. Close-ups that follow the pointer, a finger, or on phones the scroll */
const looks = new Map();
function look(frame, zoom, tilt) {
  const s = { x: .5, y: .5, tx: .5, ty: .5, on: 0, to: 0, zoom, tilt }; looks.set(frame, s);
  const aim = e => { const r = frame.getBoundingClientRect(); s.tx = clamp((e.clientX - r.left) / r.width); s.ty = clamp((e.clientY - r.top) / r.height); wake(); };
  let from = null, slid = false;
  frame.addEventListener("pointerenter", e => { if (e.pointerType !== "touch") { aim(e); if (!s.on) { s.x = s.tx; s.y = s.ty; } s.to = 1; } });
  frame.addEventListener("pointerdown", e => { if (e.pointerType === "touch") { from = e.clientX; slid = false; } });
  frame.addEventListener("pointermove", e => {
    if (e.pointerType !== "touch") { s.to = 1; return aim(e); }
    if (from !== null && Math.abs(e.clientX - from) > 8) { slid = true; s.held = true; s.to = 1; aim(e); }
  });
  const end = () => { from = null; s.held = false; s.to = 0; wake(); };
  ["pointerleave", "pointercancel", "pointerup"].forEach(n => frame.addEventListener(n, e => { if (n !== "pointerup" || e.pointerType === "touch") end(); }));
  frame.addEventListener("click", e => { if (slid) { e.preventDefault(); e.stopPropagation(); slid = false; } }, true);
}
jobs.add(() => {
  let busy = false;
  for (const [f, s] of looks) {
    if (!f.isConnected) { looks.delete(f); continue; }
    if (touch.matches && !s.held && s.row !== undefined) { // each phone card opens in turn as it crosses the middle of the screen
      const r = f.getBoundingClientRect(), c = (r.top + r.height / 2) / innerHeight, a = s.row ? .34 : .5; s.to = c > a && c < a + .16 ? 1 : 0;
      if (s.to) { s.tx = clamp(1 - (c - a) / .16); s.ty = .5; }
    }
    const moving = Math.abs(s.to - s.on) > .003 || s.on > .003 && (Math.abs(s.tx - s.x) > .0008 || Math.abs(s.ty - s.y) > .0008);
    if (!moving) { if (s.on !== s.to) { s.on = s.to; } else continue; }
    s.x = mix(s.x, s.tx, .13); s.y = mix(s.y, s.ty, .13); s.on = mix(s.on, s.to, .14); if (moving) busy = true;
    const near = f.querySelector(".near"), img = near || f.firstElementChild, z = mix(near ? s.zoom * .82 : 1, s.zoom, s.on);
    img.style.transform = `translate3d(${(.5 - s.x) * (z - 1) * 100}%,${(.5 - s.y) * (z - 1) * 100}%,0) scale(${z})`;
    if (near) near.style.opacity = clamp(s.on * 1.6);
    if (s.tilt) f.style.transform = `perspective(900px) rotateX(${(.5 - s.y) * s.tilt * s.on}deg) rotateY(${(s.x - .5) * s.tilt * s.on}deg)`;
    f.style.setProperty("--lx", s.x * 100 + "%"); f.style.setProperty("--ly", s.y * 100 + "%"); f.style.setProperty("--lo", s.on);
  }
  return busy;
});
const cards = () => { $$("#items .frame").forEach((f, i) => { if (!looks.has(f)) { look(f, 1.75, 9); looks.get(f).row = i % 2; } }); wake(); };
addEventListener("redraw", cards); cards(); look($("#g-frame"), 2.1, 0);

/* 3. Leather: grain made in the graphics card, lit by the pointer */
{
  const c = $("#leather"), box = c.parentElement, gl = c.getContext("webgl", { antialias: false, alpha: false });
  const VS = "attribute vec2 a;void main(){gl_Position=vec4(a,0,1);}";
  const GRAIN = `precision highp float;const float N=46.;
    vec2 h(vec2 p){p=mod(p,N);return fract(sin(vec2(dot(p,vec2(127.1,311.7)),dot(p,vec2(269.5,183.3))))*43758.5453);}
    float cell(vec2 p){vec2 i=floor(p),f=fract(p);float a=9.,b=9.;for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++){vec2 g=vec2(x,y),r=g+h(i+g)*.9-f;float d=dot(r,r);if(d<a){b=a;a=d;}else if(d<b)b=d;}return smoothstep(.0,.32,sqrt(b)-sqrt(a));}
    float H(vec2 u){vec2 p=u*N;return cell(p)*.8+h(floor(u*1024.)).x*.05;}
    void main(){vec2 u=gl_FragCoord.xy/1024.;float e=1.5/1024.,a=H(u);gl_FragColor=vec4(.5+(a-H(u+vec2(e,0)))*.9,.5+(a-H(u+vec2(0,e)))*.9,a,1);}`;
  const LIT = `precision highp float;uniform sampler2D t;uniform vec2 s,l;uniform vec3 c;uniform float d;
    void main(){vec2 p=gl_FragCoord.xy/d;vec3 g=texture2D(t,p/330.).xyz;vec2 q=p/300.;
    vec2 fold=vec2(cos(q.x*1.3+sin(q.y*.9)*1.6),sin(q.y*1.1+cos(q.x*.7)*1.8))*.13;
    vec3 n=normalize(vec3((g.xy-.5)*1.15+fold,1.));vec2 v=(l-p)/520.;vec3 L=normalize(vec3(v,.62));float fall=1./(1.+dot(v,v)*1.1);
    float dif=max(dot(n,L),0.),sp=pow(max(dot(n,normalize(L+vec3(0,0,1))),0.),26.);
    vec3 o=c*(.5+.62*dif*fall)*(.8+.2*g.z)+(c*.35+.1)*sp*fall*.75;gl_FragColor=vec4(o,1);}`;
  const prog = f => { const p = gl.createProgram(); [[gl.VERTEX_SHADER, VS], [gl.FRAGMENT_SHADER, f]].forEach(([k, s]) => { const o = gl.createShader(k); gl.shaderSource(o, s); gl.compileShader(o); gl.attachShader(p, o); }); gl.bindAttribLocation(p, 0, "a"); gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(p) || "shader"); return p; };
  const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255);
  try {
    if (!gl) throw Error("no WebGL");
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    const tex = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, tex); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1024, 1024, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    const fb = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, fb); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
    gl.viewport(0, 0, 1024, 1024); gl.useProgram(prog(GRAIN)); gl.drawArrays(gl.TRIANGLES, 0, 3); gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.generateMipmap(gl.TEXTURE_2D); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    const p = prog(LIT); gl.useProgram(p); const U = n => gl.getUniformLocation(p, n), u = { l: U("l"), c: U("c"), d: U("d") };
    let col = rgb("#4b2a86"), want = [...col], x = .7, y = .3, tx = .7, ty = .3, seen = false, size = "", lean = 0, dirty = true;
    addEventListener("tone", e => { want = rgb(e.detail); wake(); });
    box.addEventListener("pointermove", e => { const r = box.getBoundingClientRect(); tx = (e.clientX - r.left) / r.width; ty = (e.clientY - r.top) / r.height; wake(); });
    addEventListener("deviceorientation", e => { if (e.gamma === null || !seen) return; lean = clamp(e.gamma / 35, -1, 1); wake(); });
    new IntersectionObserver(e => { seen = e.at(-1).isIntersecting; wake(); }).observe(box);
    c.addEventListener("webglcontextlost", () => { c.style.display = "none"; seen = false; });
    jobs.add(() => {
      if (!seen) return false;
      const r = box.getBoundingClientRect(), d = Math.min(devicePixelRatio || 1, r.width < 800 ? 1.5 : 1.25), k = `${r.width | 0}x${r.height | 0}`;
      if (k !== size) { size = k; c.width = r.width * d; c.height = r.height * d; gl.viewport(0, 0, c.width, c.height); dirty = true; }
      if (touch.matches) { const s = clamp((innerHeight - r.top) / (innerHeight + r.height)); tx = clamp(.15 + s * .7 + lean * .5); ty = s; }
      const go = Math.abs(tx - x) + Math.abs(ty - y) > .001 || col.some((v, i) => Math.abs(v - want[i]) > .002);
      if (!go && !dirty) return false; dirty = false;
      x = mix(x, tx, .09); y = mix(y, ty, .09); col = col.map((v, i) => mix(v, want[i], .08));
      gl.uniform2f(u.l, x * r.width, (1 - y) * r.height); gl.uniform3fv(u.c, col); gl.uniform1f(u.d, d); gl.drawArrays(gl.TRIANGLES, 0, 3); return go;
    });
  } catch (e) { c.style.display = "none"; console.info("Leather effect off:", e.message); }
}

/* 4. Scroll details: stitched seam, street photo, words lighting up, shop photos opening */
{
  let words = [];
  const split = () => { words = []; $$(".story p").forEach(p => { p.innerHTML = p.textContent.split(/\s+/).map(w => `<span>${w.replace(/&/g, "&amp;").replace(/</g, "&lt;")}</span>`).join(" "); words.push(...p.children); }); wake(); };
  addEventListener("redraw", split); split();
  const story = $(".story"), pic = $(".pic"), seam = $(".seam");
  const through = (r, a, b) => clamp((innerHeight * a - r.top) / (innerHeight * (a - b) + r.height));
  jobs.add(() => {
    const s = story.getBoundingClientRect(), k = through(s, .8, .75) * words.length * 1.08; if (s.top < innerHeight && s.bottom > 0) words.forEach((w, i) => w.classList.toggle("lit", i < k));
    const v = pic.getBoundingClientRect(); if (v.top < innerHeight && v.bottom > 0) pic.firstElementChild.style.transform = `translate3d(0,${mix(-9, 9, through(v, 1, 0))}%,0) scale(1.2)`;
    seam.style.setProperty("--sewn", clamp((innerHeight * .95 - seam.getBoundingClientRect().top) / (innerHeight * .45)));
    $$(".shots button").forEach((b, i) => { const r = b.getBoundingClientRect(); if (r.top < innerHeight && r.bottom > 0) b.style.setProperty("--in", ease((innerHeight - r.top) / innerHeight, .02 + i % 2 * .06, .55)); });
    return false;
  });
}

/* 5. Buttons catch the light; the phone shortcut bar steps aside for the form */
document.addEventListener("pointermove", e => { const b = e.target.closest?.(".btn"); if (b) { const r = b.getBoundingClientRect(); b.style.setProperty("--mx", e.clientX - r.left + "px"); b.style.setProperty("--my", e.clientY - r.top + "px"); } }, { passive: true });
wake();
}
{ const io = new IntersectionObserver(es => es.forEach(e => { e.target.dataset.seen = e.isIntersecting ? 1 : ""; document.getElementById("quick").classList.toggle("away", !!document.querySelector("[data-seen='1']")); })); ["informacoes", "contactos"].forEach(i => io.observe(document.getElementById(i))); }

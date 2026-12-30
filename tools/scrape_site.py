"""Collect everything public on a website: pages, images, video, audio, documents, CSS, JS, fonts.

Usage: python -I tools/scrape_site.py URL OUT_DIR [--max-seconds 1800] [--workers 4] [--max-files 20000]
                                      [--no-archive] [--no-subdomains] [--max-mb 1000]
Also covers subdomains, sitemaps, media on other hosts (CDNs), full-size versions of thumbnails, and
files the site has lost but the Wayback Machine still has. Run it again to continue: finished files are kept.
Run long jobs in the background. Writes OUT_DIR/manifest.json, including emails, phones, social links and
embedded videos found in the pages.

It goes as fast as the server allows. On 429, 503, 522 and similar replies, or time-outs, it waits and slows down, because pushing on loses files.
It never logs in, submits forms, or works around a block: if the site refuses everything, it stops.
On a network that blocks archive.org the Wayback step reports it and is skipped.
robots.txt is used to find pages, not to skip them; what it disallows is listed in the manifest.
Downloaded files are untrusted data: view them, never execute them.
"""
import argparse, gzip, hashlib, html, ipaddress, json, os, re, socket, threading, time
import urllib.error, urllib.parse as up, urllib.request as ur, urllib.robotparser as rp
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path

UA = "Mozilla/5.0 (compatible; site-revamp-research)"
MEDIA = r"jpe?g|png|gif|webp|avif|svg|ico|bmp|tiff?|pdf|docx?|xlsx?|pptx?|zip|mp4|webm|mov|m4v|avi|wmv|flv|swf|mpe?g|mp3|wav|ogg|wma|m4a|ra|ram|mid|css|js|woff2?|ttf|otf|eot"
IS_MEDIA = re.compile(rf"\.(?:{MEDIA})$", re.I)
ATTR = re.compile(r"""(?:href|src|background|poster|data|data-[\w-]+|content|value)\s*=\s*(?:"([^"<>]+)"|'([^'<>]+)'|([^\s"'<>]+))""", re.I)
SRCSET = re.compile(r"""srcset\s*=\s*["']([^"']+)["']""", re.I)
CSSURL = re.compile(r"""url\(\s*["']?([^"')]+)|@import\s+["']([^"']+)""", re.I)
# paths that only appear inside scripts (menus, rollovers, lightboxes, JSON)
QUOTED = re.compile(rf"""["']([^"'\s<>]+\.(?:{MEDIA}|html?|php|aspx?)(?:\?[^"'\s<>]*)?)["']""", re.I)
BASE = re.compile(r"""<base[^>]+href=["']([^"']+)""", re.I)
EMBED = re.compile(r"""(?:https?:)?//(?:www\.)?(?:youtube(?:-nocookie)?\.com/(?:embed/|watch\?v=|v/)|youtu\.be/|player\.vimeo\.com/video/|vimeo\.com/\d|dailymotion\.com/(?:embed/)?video/|facebook\.com/plugins/video)[^"'\s<>\\]*""", re.I)
SOCIAL = re.compile(r"""https?://(?:[\w-]+\.)?(?:facebook|instagram|linkedin|twitter|x|tiktok|pinterest|youtube|tripadvisor)\.(?:com|pt|es|fr|co\.uk)/[^"'\s<>\\]+""", re.I)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}", re.I)
PHONE = re.compile(r"""tel:([+\d][\d\s().-]{6,})""", re.I)
AVOID = re.compile(r"(?:log-?out|sign-?out|add-to-cart|add_to_cart|unsubscribe|[?&](?:delete|remove)[=_])", re.I)
FILTERED = re.compile(r"<title>\s*(?:Website Filtered|Web ?(?:site|page) Blocked|Access Blocked|Blocked by)", re.I)  # company firewalls answer 200 with their own page
RESERVED = re.compile(r"^(?:con|prn|aux|nul|com\d|lpt\d)(?:\.|$)", re.I)


BUSY = (429, 502, 503, 504, 508, 520, 521, 522, 523, 524)  # the server, or Cloudflare in front of it, cannot cope


class Pace:
    """Shared speed control per host: back off together, then speed up again."""
    def __init__(self, workers): self.max = workers; self.limit = workers; self.until = 0; self.good = 0; self.refused = 0; self.active = 0; self.cv = threading.Condition()
    def enter(self):
        with self.cv:
            while True:
                left = self.until - time.time()
                if left <= 0 and self.active < self.limit: break
                self.cv.wait(min(max(left, .05), 1))
            self.active += 1
    def leave(self):
        with self.cv: self.active -= 1; self.cv.notify_all()
    def slow(self, seconds):
        with self.cv: self.until = max(self.until, time.time() + seconds); self.limit = max(1, self.limit // 2); self.good = 0
    def ok(self):
        with self.cv:
            self.refused = 0; self.good += 1
            if self.good >= 25 and self.limit < self.max: self.limit += 1; self.good = 0


def main():
    a = argparse.ArgumentParser()
    a.add_argument("url"); a.add_argument("out")
    a.add_argument("--max-seconds", type=float, default=1800)
    a.add_argument("--workers", type=int, default=4)
    a.add_argument("--max-files", type=int, default=20000)
    a.add_argument("--max-mb", type=int, default=1000, help="largest single file")
    a.add_argument("--archive-url", default="https://web.archive.org", help=argparse.SUPPRESS)
    a.add_argument("--no-archive", action="store_true"); a.add_argument("--no-subdomains", action="store_true")
    a = a.parse_args()
    if "//" not in a.url: a.url = "https://" + a.url
    out = os.path.abspath(a.out); os.makedirs(out, exist_ok=True)
    host = lambda u: (up.urlsplit(u).hostname or "").lower().removeprefix("www.")
    home = host(a.url); start = time.time(); lock = threading.Lock()
    paces, private = {}, {}
    found = {"emails": set(), "phones": set(), "social": set(), "embedded_videos": set()}
    manifest = Path(out) / "manifest.json"
    old = json.loads(manifest.read_text("utf-8")) if manifest.exists() else {}
    key = lambda u: re.sub(r"^https?://(www\.)?", "", u)  # http/https and www are the same file
    have = {key(f["url"]): f for f in old.get("files", []) if (Path(out) / f["file"]).exists()}

    def ours(u):
        h = host(u); return h == home or (not a.no_subdomains and h.endswith("." + home))

    def public(h):  # a page must not be able to point us at this computer or the local network
        if h in (home, host(a.archive_url)): return True
        if h not in private:
            try: private[h] = all(ipaddress.ip_address(i[4][0].split("%")[0]).is_global for i in socket.getaddrinfo(h, None))
            except OSError: private[h] = False
        return private[h]

    def pace(u):
        with lock: return paces.setdefault(host(u), Pace(a.workers))

    def norm(u, base):
        if "/cdn-cgi/" in u: return None  # Cloudflare scripts, not content
        u = html.unescape(u.strip()).replace("\\/", "/")
        if not u or len(u) > 1500 or u.startswith("#") or re.match(r"(?!https?:)[a-z][a-z0-9+.-]*:", u, re.I): return None
        try:
            p = up.urlsplit(up.urljoin(base, u))
            if p.scheme not in ("http", "https") or not p.hostname: return None
            path = up.quote(re.sub("/{2,}", "/", p.path) or "/", safe="/%:@!$&'()*+,;=~-._")
            v = up.urlunsplit((p.scheme, p.netloc, path, up.quote(p.query, safe="=&%/:+,;@!$'()*~-._[]?"), ""))
        except ValueError: return None
        if AVOID.search(v): return None
        return v if ours(v) or IS_MEDIA.search(p.path) else None

    def target(u, ctype):
        p = up.urlsplit(u); path = up.unquote(p.path)
        clean = lambda s: ("_" + s if RESERVED.match(s) else s).rstrip(". ") or "_"
        if "html" in ctype:
            name = "pages/" + clean(re.sub(r"[^\w.-]+", "_", path.strip("/")) or "index")
            if not name.lower().endswith((".html", ".htm")): name += ".html"
        else:
            kind = next((k for k, r in (("images", "image/"), ("video", "video/|flash"), ("audio", "audio/"), ("code", "css|javascript|ecmascript"), ("fonts", "font")) if re.search(r, ctype)), "other")
            name = kind + "/" + "/".join(clean(re.sub(r"[^\w. ()-]+", "_", s)) for s in path.split("/") if s not in ("", ".", ".."))
            if name.endswith("/"): name += "index"
        if host(u) != home: name = "hosts/" + re.sub(r"[^\w.-]", "_", host(u)) + "/" + name
        stem, ext = os.path.splitext(name)
        if p.query: stem += "_" + hashlib.md5(p.query.encode()).hexdigest()[:6]
        if len(out) + len(stem) + len(ext) > 235: stem = stem[:max(20, 220 - len(out) - len(ext))].rstrip("/. ") + "_" + hashlib.md5(u.encode()).hexdigest()[:8]
        t = os.path.normpath(os.path.join(out, stem + ext))
        if os.path.commonpath([out, t]) != out: raise ValueError("path escapes output folder")
        return t

    def place(t, u):
        """Make room for t; a site can use one name both as a file and as a folder."""
        with lock:
            try: os.makedirs(os.path.dirname(t), exist_ok=True)
            except (FileExistsError, NotADirectoryError):
                t = os.path.join(out, "other", "clash_" + hashlib.md5(u.encode()).hexdigest()[:10] + os.path.splitext(t)[1]); os.makedirs(os.path.dirname(t), exist_ok=True)
            return os.path.join(t, "_index") if os.path.isdir(t) else t

    def text_of(body, header):
        m = re.search(rb"""charset\s*=\s*["']?([\w-]+)""", body[:4000], re.I)
        for enc in (header, m and m[1].decode("ascii", "ignore"), "utf-8", "windows-1252"):
            try: return body.decode(enc)
            except (LookupError, UnicodeDecodeError, TypeError): pass
        return body.decode("latin-1")

    def bigger(u):
        """Addresses where the original of a thumbnail usually lives."""
        p = up.urlsplit(u); res = []
        if re.search(r"\.(?:jpe?g|png|gif|webp)$", p.path, re.I):
            for pat, rep in ((r"-\d{2,4}x\d{2,4}(\.\w+)$", r"\1"), (r"-scaled(\.\w+)$", r"\1"), (r"/thumbs?/", "/"), (r"/(?:thumb|tn|small|mini|peq)_([^/]+)$", r"/\1"), (r"[_-](?:thumb|small|mini|tn)(\.\w+)$", r"\1")):
                q = re.sub(pat, rep, p.path, flags=re.I)
                if q != p.path: res.append(up.urlunsplit(p._replace(path=q, query="")))
            if p.query and re.search(r"(?:^|&)(?:w|h|width|height|size|resize|fit|quality)=", p.query, re.I): res.append(up.urlunsplit(p._replace(query="")))
        return res

    def links_in(s, u, ctype):
        b = BASE.search(s) if "html" in ctype else None
        base = up.urljoin(u, html.unescape(b[1])) if b else u
        raw = [x or y for x, y in CSSURL.findall(s)] + QUOTED.findall(s.replace("\\/", "/"))
        if "html" in ctype:
            attrs = [x or y or z for x, y, z in ATTR.findall(s)]
            # free-text attributes only count when they look like a path
            raw += [m for m in attrs if not re.search(r"\s", m.strip()) and not re.fullmatch(r"[\w%-]+", m) and "@" not in m] + re.findall(r"""(?:href|src)\s*=\s*["']([^"'<>]+)["']""", s, re.I)
            for x in SRCSET.findall(s): raw += [c.split()[0] for c in re.split(r",\s+", x) if c.split()]
            raw += re.findall(r"https?://[^\s\"'<>\\]+\.(?:" + MEDIA + r")\b", s, re.I)
            with lock:
                found["emails"].update(e.lower() for e in EMAIL.findall(html.unescape(s)) if not IS_MEDIA.search(e)); found["phones"].update(re.sub(r"\s+", " ", x).strip() for x in PHONE.findall(up.unquote(s)))
                found["social"].update(SOCIAL.findall(s)); found["embedded_videos"].update(re.sub("^//", "https://", x) for x in EMBED.findall(s.replace("\\/", "/")))
        if "xml" in ctype: raw += [html.unescape(x) for x in re.findall(r"<(?:\w+:)?loc>\s*([^<]+?)\s*</", s)]
        bases = [base, a.url] if "javascript" in ctype else [base]  # menu scripts often write paths relative to the page
        res = [n for n in (norm(x, bb) for bb in bases for x in raw) if n]
        return list(dict.fromkeys(res + [g for r in res for g in bigger(r)]))

    def fetch(u, via=None):
        """via: Wayback address to read instead of the live one."""
        real = via or u; pc = pace(real)
        if not public(host(real)): return {"url": u, "error": "not a public address"}, []
        attempt = busy = 0
        while attempt < 3 and busy < 12:
            if time.time() - start > a.max_seconds: return {"url": u, "error": "out of time"}, []
            if pc.refused >= 30: return {"url": u, "error": "site is refusing requests"}, []
            pc.enter(); tmp = None
            try:
                with ur.urlopen(ur.Request(real, headers={"User-Agent": UA, "Accept": "*/*", "Accept-Language": "pt,en;q=0.8"}), timeout=30) as r:
                    ctype = r.headers.get_content_type(); final = r.url; charset = r.headers.get_content_charset()
                    if not via and not (ours(final) or IS_MEDIA.search(up.urlsplit(u).path)): return {"url": u, "error": "redirected off site"}, []
                    if not public(host(final)): return {"url": u, "error": "not a public address"}, []
                    if "html" in ctype and not ours(final) and not via: return {"url": u, "error": "not media"}, []
                    if "html" in ctype and IS_MEDIA.search(up.urlsplit(u).path): return {"url": u, "error": "page returned instead of the file"}, []
                    t = place(target(u, ctype), u); tmp = f"{t}.{threading.get_ident()}.part"
                    size = 0; keep = bytearray(); is_text = re.search("html|css|javascript|xml|json", ctype)
                    with open(tmp, "wb") as f:
                        while chunk := r.read(1 << 18):
                            size += len(chunk)
                            if size > a.max_mb * 1e6: raise ValueError("too large")
                            f.write(chunk)
                            if is_text and size < 2e7: keep += chunk
                    expect = r.headers.get("Content-Length")
                    if expect and expect.isdigit() and size < int(expect): raise ConnectionError("cut short")
                if "html" in ctype and FILTERED.search(keep[:20000].decode("latin-1")): return {"url": u, "error": "blocked by this network's web filter"}, []
                os.replace(tmp, t); tmp = None; pc.ok()
                rec = {"url": u, "file": os.path.relpath(t, out).replace("\\", "/"), "type": ctype, "bytes": size}
                if via: rec["archived"] = via
                return rec, links_in(text_of(bytes(keep), charset), u, ctype) if is_text else []
            except urllib.error.HTTPError as e:
                if e.code in BUSY:
                    ra = e.headers.get("Retry-After", ""); pc.slow(min(int(ra) if ra.isdigit() else (2 if e.code in (429, 503) else 30) * 2 ** min(busy, 5), 120))
                    err = f"HTTP {e.code}"; busy += 1; continue
                if e.code in (401, 403):
                    with pc.cv: pc.refused += 1
                else: pc.refused = 0
                return {"url": u, "error": f"HTTP {e.code}"}, []
            except ValueError as e: return {"url": u, "error": str(e)[:120]}, []
            except (OSError, ur.http.client.HTTPException) as e:
                err = str(e)[:120] or type(e).__name__
                attempt += 1
                if "timed out" in err: pc.slow(10 * attempt)
                if attempt >= 3 or "getaddrinfo" in err: return {"url": u, "error": err}, []
                time.sleep(attempt)
            finally:
                pc.leave()
                if tmp and os.path.exists(tmp): os.remove(tmp)
        return {"url": u, "error": err}, []

    def small(u, timeout=20):
        try:
            with ur.urlopen(ur.Request(u, headers={"User-Agent": UA}), timeout=timeout) as r: b = r.read(60_000_000)
            return (gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b).decode("utf-8", "replace")
        except Exception: return ""

    done, seen = {}, set(); queue = []
    def add(u):
        k = key(u)
        if k not in seen: seen.add(k); queue.append(u)

    def crawl(get):
        with ThreadPoolExecutor(a.workers) as ex:
            run = {}
            while queue or run:
                late = time.time() - start > a.max_seconds or len(done) >= a.max_files
                while queue and len(run) < a.workers * 2 and not late:
                    u = queue.pop(0); prev = have.get(key(u))
                    if prev and not re.search("html|xml", prev["type"]):  # media already here; code still needs its links read
                        done[key(u)] = prev
                        if re.search("css|javascript", prev["type"]):
                            for l in links_in(text_of((Path(out) / prev["file"]).read_bytes(), None), u, prev["type"]): add(l)
                        continue
                    run[ex.submit(get, u)] = u
                if not run: break
                for f in wait(run, return_when=FIRST_COMPLETED)[0]:
                    u = run.pop(f); rec, links = f.result(); done[key(u)] = rec
                    for l in links: add(l)
                    if len(done) % 200 == 0: print(f"  {len(done)} done, {len(queue)} waiting, {time.time()-start:.0f}s", flush=True)

    # starting points: the page itself, robots.txt, sitemaps
    robots_txt = small(up.urljoin(a.url, "/robots.txt")); robots = rp.RobotFileParser(); robots.parse(robots_txt.splitlines())
    add(norm(a.url, a.url)); maps = re.findall(r"(?im)^\s*sitemap:\s*(\S+)", robots_txt) or [up.urljoin(a.url, x) for x in ("/sitemap.xml", "/sitemap_index.xml")]
    for _ in range(500):
        if not maps: break
        s = small(maps.pop(0))
        for loc in re.findall(r"<(?:\w+:)?loc>\s*([^<]+?)\s*</", s):
            if re.search(r"\.xml(?:\.gz)?$", loc) and ours(loc): maps.append(html.unescape(loc))
            elif n := norm(loc, a.url): add(n)
    crawl(fetch); live = len(done)

    # what the site has lost, or no longer links to, may still be in the Wayback Machine
    archived_known, archive_note = {}, "skipped"
    if not a.no_archive and time.time() - start < a.max_seconds:
        q = {"url": home, "matchType": "host" if a.no_subdomains else "domain", "output": "json", "fl": "timestamp,original,mimetype", "filter": "statuscode:200", "collapse": "urlkey", "limit": 20000}
        txt = small(a.archive_url + "/cdx/search/cdx?" + up.urlencode(q), 90)
        try:
            for ts, orig, _ in json.loads(txt)[1:]:
                n = norm(re.sub(r":80(?=/|$)", "", orig), a.url)
                if n: archived_known[key(n)] = (n, f"{a.archive_url}/web/{ts}id_/{orig}")
            archive_note = f"{len(archived_known)} addresses known"
        except (ValueError, IndexError): archive_note = "BLOCKED by this network's web filter" if FILTERED.search(txt) else "no answer from archive.org"
        want = {k: v for k, v in archived_known.items() if "file" not in done.get(k, {}) and k not in have}
        for k in want: seen.discard(k)
        queue[:] = []
        with lock: paces[host(a.archive_url)] = Pace(4)  # archive.org bans fast clients
        for n, _ in want.values(): add(n)
        failed = {k: v for k, v in done.items() if "error" in v}
        def old_copy(u):
            hit = archived_known.get(key(u))
            return fetch(u, hit[1]) if hit else (failed.get(key(u)) or fetch(u))
        crawl(old_copy)
        for k, v in failed.items():
            if "file" not in done.get(k, {}): done[k] = v

    files = {**{k: v for k, v in have.items()}, **{k: v for k, v in done.items() if "file" in v}}
    errors = [v for k, v in done.items() if "error" in v and k not in files]
    for f, v in found.items(): v.update(old.get("found", {}).get(f, []))
    disallowed = [v["url"] for v in files.values() if ours(v["url"]) and not robots.can_fetch(UA, v["url"])]
    manifest.write_text(json.dumps({"site": a.url, "fetched": time.strftime("%Y-%m-%d"), "files": sorted(files.values(), key=lambda d: d["file"]), "found": {k: sorted(v) for k, v in found.items()},
        "errors": errors, "disallowed_by_robots": disallowed, "archive": archive_note, "not_reached": queue}, indent=1, ensure_ascii=False), encoding="utf-8")
    kinds = {}
    for f in files.values(): k = f["type"].split("/")[0] if not re.search("html|css|script", f["type"]) else "html" if "html" in f["type"] else "code"; kinds[k] = kinds.get(k, 0) + 1
    print(f"{len(files)} files, {sum(f['bytes'] for f in files.values())/1e6:.1f} MB  {kinds}")
    print(f"{sum('archived' in f for f in files.values())} from the Wayback Machine ({archive_note}), {len(errors)} errors, {len(queue)} not reached, {time.time()-start:.0f}s")
    if any(p.refused >= 30 for h, p in paces.items() if h == home): print("STOPPED: the site is refusing requests. Do not work around it; ask the user.")
    if queue: print("Run the same command again to continue.")


main()

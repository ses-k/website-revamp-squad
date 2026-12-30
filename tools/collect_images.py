"""Download the large images shown on specific public web pages, recording where each came from.

Usage: python -I tools/collect_images.py PAGES.txt OUT_DIR --match "word,otherword" [--min 400]
PAGES.txt: one URL per line; a line starting with "all " keeps every large image on that page,
otherwise only images whose URL, alt text or og:image position ties them to --match.
Everything is REFERENCE ONLY until a licence is confirmed. Writes OUT_DIR/sources.json.
"""
import argparse, hashlib, html, io, json, re, time, urllib.error, urllib.parse as up, urllib.request as ur
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) site-revamp-research"


def get(u, ref=None, cap=80_000_000):
    h = {"User-Agent": UA, "Accept-Language": "en,pt"}
    if ref: h["Referer"] = ref
    for wait in (3, 10, None):  # a busy server gets time to recover; a refusal (403) is final
        try:
            with ur.urlopen(ur.Request(u, headers=h), timeout=25) as r: return r.read(cap)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or wait is None: raise
            ra = e.headers.get("Retry-After", ""); time.sleep(min(int(ra), 60) if ra.isdigit() else wait)


def attrs(tag):
    return {k.lower(): html.unescape(v) for k, _, v in re.findall(r"""([\w:-]+)\s*=\s*(["'])(.*?)\2""", tag, re.S)}


def candidates(line, words):
    keep_all = line.startswith("all "); page = line.removeprefix("all ").strip()
    try: s = get(page).decode("utf-8", "replace")
    except Exception as e: return page, [], str(e)[:100]
    title = html.unescape((re.search(r"<title[^>]*>(.*?)</title>", s, re.S | re.I) or [0, ""])[1]).strip()
    on_topic = any(w in (title + page).lower() for w in words); res = {}
    for t in re.findall(r"<meta\b[^>]+>", s, re.I):
        d = attrs(t)
        if d.get("property", d.get("name")) in ("og:image", "twitter:image") and (on_topic or keep_all): res[d.get("content", "")] = "share image"
    for t in re.findall(r"<(?:img|source)\b[^>]+>", s, re.I):
        d = attrs(t); srcs = [d.get(k) for k in ("src", "data-src", "data-lazy-src", "data-original", "data-full", "data-large_image", "data-zoom-image")]
        for k in ("srcset", "data-srcset"):
            sizes = re.findall(r"(\S+)\s+(\d+)w", d.get(k, ""))
            if sizes: srcs = [max(sizes, key=lambda x: int(x[1]))[0].lstrip(",")]
        for x in filter(None, srcs):
            if keep_all or any(w in (x + d.get("alt", "")).lower() for w in words): res[x] = d.get("alt", "")
    if on_topic or keep_all:  # full-size files that galleries link to
        for u in re.findall(r"""href=["']([^"']+\.(?:jpe?g|png|webp))["']""", s, re.I): res.setdefault(html.unescape(u), "")
    for u, alt in list(res.items()):  # WordPress thumbnails: also try the original
        if re.search(r"-\d{2,4}x\d{2,4}\.\w+$", u or ""): res.setdefault(re.sub(r"-\d{2,4}x\d{2,4}(\.\w+)$", r"\1", u), alt)
    return page, [(up.urljoin(page, u), alt, title) for u, alt in res.items() if u and not u.startswith("data:")][:300], None


def main():
    a = argparse.ArgumentParser(); a.add_argument("pages"); a.add_argument("out"); a.add_argument("--match", required=True); a.add_argument("--min", type=int, default=400)
    a = a.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    words = [w.strip().lower() for w in a.match.split(",")]
    lines = [l.strip() for l in open(a.pages, encoding="utf-8") if l.strip() and not l.startswith("#")]
    with ThreadPoolExecutor(16) as ex: pages = list(ex.map(lambda l: candidates(l, words), lines))
    jobs = {u: (p, alt, t) for p, c, _ in pages for u, alt, t in c}

    def save(item):
        u, (page, alt, title) = item
        try:
            b = get(u, page); im = Image.open(io.BytesIO(b)); im.load()
            if max(im.size) < a.min or min(im.size) < a.min * .4: return None
            name = re.sub(r"\W+", "-", (up.urlsplit(page).hostname or "").removeprefix("www.")) + "_" + hashlib.sha1(b).hexdigest()[:10] + "." + (im.format or "img").lower().replace("jpeg", "jpg")
            (out / name).write_bytes(b)
            return {"file": name, "width": im.width, "height": im.height, "page": page, "page_title": title, "image_url": u, "alt": alt, "licence": "unconfirmed - reference only"}
        except Exception: return None

    with ThreadPoolExecutor(16) as ex: got = [g for g in ex.map(save, jobs.items()) if g]
    f = out / "sources.json"; old = json.loads(f.read_text("utf-8")) if f.exists() else []
    merged = {g["file"]: g for g in old + got}
    f.write_text(json.dumps(list(merged.values()), indent=1, ensure_ascii=False), encoding="utf-8")
    for p, c, e in pages: print(f"{len(c):3} candidates, {sum(g['page']==p for g in got):3} saved  {p}  {e or ''}")
    print(len(merged), "images in", out)


main()

"""Download openly licensed files from Wikimedia Commons, with licence and author.
Usage: python -I tools/commons_category.py "Category:Name" OUT_DIR [--depth 1] [--limit 500]
       python -I tools/commons_category.py "search words" OUT_DIR       (finds photos outside a category)
Follows subcategories to --depth. Files without a reusable licence are skipped and listed. Adds to sources.json."""
import argparse, json, re, time, urllib.error, urllib.parse as up, urllib.request as ur
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
a = argparse.ArgumentParser(); a.add_argument("what"); a.add_argument("out"); a.add_argument("--depth", type=int, default=1); a.add_argument("--limit", type=int, default=500); a = a.parse_args()
out = Path(a.out); out.mkdir(parents=True, exist_ok=True); H = {"User-Agent": "site-revamp-research/1.0"}
OPEN = re.compile(r"^(CC0|CC[ -]BY(-SA)?([ -]|$)|public domain|PD|no restrictions|FAL|OGL|attribution)", re.I)  # NC and ND are not usable in a business mock


def get(u):
    for w in (3, 10, 30, 60):
        try:
            with ur.urlopen(ur.Request(u, headers=H), timeout=60) as r: return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503): raise
            ask = e.headers.get("Retry-After") or ""; w = max(w, min(int(ask), 300) if ask.isdigit() else 0)
        except OSError: pass
        time.sleep(w)
    raise OSError("no answer")


def api(**q):
    q = {"action": "query", "format": "json", **q}; go = {}; busy = 0
    while True:
        d = json.loads(get("https://commons.wikimedia.org/w/api.php?" + up.urlencode({**q, **go})))
        if "error" in d:  # Commons reports "busy" inside a normal answer: wait, and never pass it off as an empty result
            busy += 1
            if busy > 5: raise SystemExit(f"Commons did not answer, result unknown (not zero files): {d['error'].get('info')}")
            time.sleep(30); continue
        yield d.get("query", {})
        if "continue" not in d: return
        go = d["continue"]


# 1920 is a size Commons serves ready-made; others are refused or fall back to the original
INFO = dict(prop="imageinfo", iiprop="url|size|mime|extmetadata", iiurlwidth=1920, gcmlimit=50)
pages = {}


def add(q):
    for k, v in q.get("pages", {}).items(): pages.setdefault(k, {}).update(v)  # details can arrive in a later part of the answer


if a.what.lower().startswith("category:"):
    level, seen = [a.what], {a.what}
    for d in range(a.depth + 1):
        nxt = []
        for c in level:
            for q in api(generator="categorymembers", gcmtitle=c, gcmtype="file", **INFO):
                add(q)
                if len(pages) >= a.limit and all("imageinfo" in p for p in pages.values()): break
            if d < a.depth:
                for q in api(list="categorymembers", cmtitle=c, cmtype="subcat", cmlimit=200): nxt += [m["title"] for m in q.get("categorymembers", []) if m["title"] not in seen]
        seen.update(nxt); level = nxt
else:
    info = {k: v for k, v in INFO.items() if k != "gcmlimit"}
    for q in api(generator="search", gsrsearch=a.what, gsrnamespace=6, gsrlimit=50, **info):
        add(q)
        if len(pages) >= a.limit and all("imageinfo" in p for p in pages.values()): break

skipped = []


def save(p):
    if not p.get("imageinfo"): skipped.append((p.get("title"), "Commons gave no file details")); return None
    i = p["imageinfo"][0]; m = lambda k: re.sub("<[^>]+>", "", str(i.get("extmetadata", {}).get(k, {}).get("value", ""))).strip()
    if not OPEN.match(m("LicenseShortName")): skipped.append((p["title"], m("LicenseShortName") or "none given")); return None
    n = re.sub(r"[^\w.-]+", "_", p["title"].removeprefix("File:"))[-120:]
    if not (out / n).exists():
        still = i.get("mime", "").startswith("image/")
        try: (out / n).write_bytes(get(i.get("thumburl") if still and i.get("thumburl") else i["url"]))
        except Exception as e: skipped.append((p["title"], str(e)[:80])); return None
    return dict(file=n, page=i["descriptionurl"], licence=m("LicenseShortName"), licence_url=m("LicenseUrl"), author=m("Artist"), width=i["width"], height=i["height"])


with ThreadPoolExecutor(1) as ex: rec = [r for r in ex.map(save, list(pages.values())[:a.limit]) if r]
f = out / "sources.json"; old = json.loads(f.read_text("utf-8")) if f.exists() else []
merged = {r["file"]: r for r in old + rec}; f.write_text(json.dumps(list(merged.values()), indent=1, ensure_ascii=False), encoding="utf-8")
for t, why in skipped: print("skipped", t, "-", why)
print(f"{len(rec)} files this time, {len(merged)} in {out}")

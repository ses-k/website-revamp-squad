"""Score how dated websites look from their homepage code.
Usage: python -I tools/scout.py DOMAINS.txt   (one domain per line)
A high score is a hint, not proof: open the site before recommending it."""
import re, sys, urllib.request as ur
from concurrent.futures import ThreadPoolExecutor
SIGNS = [(3, "no mobile viewport", lambda s: not re.search(r"name=.?viewport", s, re.I)), (2, "table layout", lambda s: len(re.findall(r"<table", s, re.I)) > 2),
         (2, "font tags", lambda s: re.search(r"<font", s, re.I)), (3, "frameset", lambda s: re.search(r"<frameset", s, re.I)), (3, "Flash", lambda s: re.search(r"\.swf", s, re.I)),
         (1, "old charset", lambda s: re.search(r"charset=.?(windows-125|iso-8859)", s, re.I)), (2, "IE-only code", lambda s: re.search(r"DXImageTransform|<bgsound|<marquee", s, re.I))]

def check(d):
    for u in (f"https://www.{d}", f"http://www.{d}", f"http://{d}"):
        try:
            with ur.urlopen(ur.Request(u, headers={"User-Agent": "Mozilla/5.0 (compatible; site-revamp-research)"}), timeout=8) as r: s = r.read(2_000_000).decode("utf-8", "replace"); url = r.url
        except Exception: continue
        if len(s) < 1500: return -1, d, url, ["parked, redirect or almost empty"], ""
        hits = [(p, n) for p, n, f in SIGNS if f(s)]; mail = re.search(r"[\w.-]+@[\w-]+\.[a-z.]{2,}", s, re.I)
        return sum(p for p, _ in hits), d, url, [n for _, n in hits], mail[0] if mail else "check contact page"
    return -2, d, "", ["unreachable"], ""

domains = sorted({l.strip().removeprefix("www.") for l in open(sys.argv[1], encoding="utf-8") if l.strip()})
with ThreadPoolExecutor(16) as ex:
    for score, d, url, why, mail in sorted(ex.map(check, domains), reverse=True): print(f"{score:3}  {d:32} {', '.join(why)}  {mail}")

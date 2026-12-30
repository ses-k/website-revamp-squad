"""Check that an outreach email is ready for the owner. make_draft.py runs this and refuses to build a draft when it fails.
Usage: python -I tools/check_email.py projects/<slug> [--test] [--links-opened]
--test          a copy for the user's own inbox: length, recipient, review and contact log are not enforced
--links-opened  the user, or you in a signed-out browser, saw every claude.ai link open. Never pass it on a guess."""
import hashlib, re, subprocess, sys, urllib.request as ur
from pathlib import Path
d = Path(sys.argv[1]).resolve(); test = "--test" in sys.argv; opened = "--links-opened" in sys.argv; bad, warn = [], []
head, _, body = (d / "email/email.md").read_text("utf-8").partition("\n\n"); h = {k.strip().lower(): v.strip() for k, _, v in (l.partition(":") for l in head.splitlines())}
to, brief = h.get("to", "").lower(), (d / "brief.md").read_text("utf-8").lower() if (d / "brief.md").exists() else ""
if not re.fullmatch(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", to): bad.append(f"To: needs exactly one address, has '{to}'")
if not h.get("subject"): bad.append("Subject: is empty")
if set(h) - {"to", "subject"}: bad.append("only To: and Subject: are allowed in the header, found " + ", ".join(set(h) - {"to", "subject"}))
if left := re.findall(r"\[[^\]\n]{2,60}\](?!\()", h.get("subject", "") + body): bad.append("placeholders to fill: " + ", ".join(left))
n = len(re.sub(r"https?://\S+", "", body).split())
if n > 200: (warn if test else bad).append(f"{n} words; the limit is 200")
if not re.search(r"n[ãa]o oficial|unofficial|not (the|an) official|no oficial|non officiel|proposta|proposal|propuesta|proposition", body, re.I): bad.append("does not say the mock is an unofficial proposal")
if not re.search(r"n[ãa]o volt\w+ a contactar|n[ãa]o (vos |o |a )?contact|not (contact|write|email)|won't (contact|write|email)|no (volver|contactar)|ne (vous )?(re)?contacter", body, re.I): bad.append("does not say they can ask not to be contacted again")
if x := re.findall(r"\d+ ?% [^.\n]{0,40}(?:client|customer|venda|sale|visit)", body, re.I): warn.append("percentage claim, is it sourced? " + "; ".join(x))
if re.search(r"€|\bEUR\b|\$\d|£", body): warn.append("mentions a price: only if the user gave one")
if "web-references" in body: bad.append("points to web-references")
for u in re.findall(r"https?://[^\s)>\]]+", body):
    u = u.rstrip(".,;")
    if re.search(r"localhost|127\.0\.0\.1", u): bad.append(f"{u} only opens on this computer"); continue
    if "claude.ai" in u:  # answers the same whether shared or not, so a request proves nothing
        if not opened: (warn if test else bad).append(f"{u}: artifacts start private. Share it, open it signed out, then pass --links-opened")
        continue
    try:
        with ur.urlopen(ur.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=15): pass
    except Exception as e: bad.append(f"{u} does not open: {str(e)[:60]}")
if not test:
    if to and not re.search(r"(?<![\w.+-])" + re.escape(to) + r"(?![\w-])", brief): bad.append(f"{to} is not in brief.md; use the address published on the business's own site")
    r = subprocess.run([sys.executable, "-I", str(Path(__file__).with_name("contacts.py")), "check", to], capture_output=True, text=True)
    if r.returncode: bad.append("contact log: " + (r.stdout.strip() or r.stderr.strip()[-200:]))
    mock, s = d / "mock", hashlib.sha256()  # same recipe as check_mock.mjs
    for name, p in sorted(((p.relative_to(mock).as_posix(), p) for p in mock.rglob("*") if p.is_file()), key=lambda x: x[0].encode("utf-16-be")): s.update(name.encode() + b"\0" + p.read_bytes())
    version = s.hexdigest()[:16]; f = d / "review.md"
    if not f.exists(): bad.append("no review.md: the mock has not been reviewed")
    else:
        t = f.read_text("utf-8"); res = re.search(r"^Result:\s*(\w+)", t, re.M); v = re.search(r"^Mock version:\s*(\w+)", t, re.M)
        if not res or res[1] != "PASS": bad.append("review.md does not say 'Result: PASS'")
        if not v or v[1] != version: bad.append(f"the mock changed after the review (now {version}, reviewed {v[1] if v else 'unknown'}); review it again")
for w in warn: print("LOOK ", w)
for b in bad: print("FAIL ", b)
print("FAIL" if bad else "PASS", f"({n} words, to {to}{', test copy' if test else ''})"); sys.exit(bool(bad))

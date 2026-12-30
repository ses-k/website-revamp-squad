"""Look for credentials, bank details and files that do not belong in Git, before a commit or push.
Usage: python -I tools/check_secrets.py [REPO] [--history]      exit code 1 when something is found
Reads every file Git tracks or would add. --history also reads every version ever committed. Values are never printed in full.
PDF text is read with pdftotext when it is installed; pictures, video and sound are not read."""
import os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
PATTERNS = {k: re.compile(v) for k, v in {
    "AWS key": rb"\bAKIA[0-9A-Z]{16}\b", "Google key": rb"\bAIza[0-9A-Za-z_-]{35}", "Google login": rb"\bya29\.[\w-]{20,}|GOCSPX-[\w-]{20,}", "GitHub token": rb"\bgh[pousr]_[A-Za-z0-9]{36}|github_pat_\w{40,}",
    "AI service key": rb"\bsk-(?:ant|proj)-[\w-]{20,}|\bsk-[A-Za-z0-9]{40,}\b", "Slack": rb"\bxox[abprs]-[\w-]{10,}|hooks\.slack\.com/services/\w+", "Stripe": rb"\b[spr]k_(?:live|test)_\w{10,}", "private key": rb"-----BEGIN [A-Z ]*PRIVATE KEY",
    "login token": rb"\beyJ[\w-]{15,}\.eyJ[\w-]{10,}\.[\w-]{5,}", "SendGrid": rb"\bSG\.[\w-]{16,}\.[\w-]{16,}", "Telegram": rb"\b\d{8,10}:AA[\w-]{32,}", "Mapbox": rb"\b[sp]k\.eyJ[\w-]{20,}",
    "password or key": rb"(?i)\b(?:password|passwd|pwd|client_?secret|api_?key|access_?token|auth_?token|secret_?key)\b[\"']?\s*[:=]\s*[\"'][^\"'\s<>{}$()]{8,}[\"']", "login in address": rb"(?i)\b(?:https?|ftp|mysql|postgres|mongodb(?:\+srv)?)://[^\s/:@\"'<>]{2,40}:[^\s/@\"'<>]{3,60}@[\w.-]+",
    "bank account": rb"\bPT ?50(?:[ .]?\d){21}\b|(?i:\bNIB\b)\D{0,12}(?:\d[ .]?){21}", "payment card": rb"\b(?:4\d{3}|5[1-5]\d{2})[ -]\d{4}[ -]\d{4}[ -]\d{4}\b"}.items()}
NAMES = re.compile(r"(^|/)(\.env(\..+)?|id_(rsa|ed25519|ecdsa)|credentials[^/]*\.json|settings\.local\.json)$|\.(pem|key|pfx|p12|kdbx|eml|msg|pst|har|sql|sqlite)$", re.I)
SKIP = re.compile(r"\.(jpe?g|png|gif|webp|avif|tiff?|mpo|ico|mp[34]|webm|wav|ogg|woff2?|ttf|otf)$", re.I)
PDF = shutil.which("pdftotext")


def text(name, b):
    if not (PDF and b[:5] == b"%PDF-"): return b
    with tempfile.TemporaryDirectory() as t: p = Path(t) / "a.pdf"; p.write_bytes(b); return subprocess.run([PDF, "-q", str(p), "-"], capture_output=True).stdout


def hits(name, b):
    return [f"{name}: {k}, starts {m[0][:6].decode('latin-1')!r}" for b in [text(name, b)] for k, r in PATTERNS.items() for m in list(r.finditer(b))[:3]]


def files(a): root, names = a; return [h for n in names for h in hits(n, (Path(root) / n).read_bytes())]


def blobs(a):
    root, items = a; r = subprocess.run(["git", "-C", root, "cat-file", "--batch"], input="\n".join(i for i, _ in items).encode(), capture_output=True).stdout; out = []; at = 0
    for _, n in items:
        e = r.index(b"\n", at); size = int(r[at:e].split()[2]); out += hits("history: " + n, r[e + 1:e + 1 + size]); at = e + 2 + size
    return out


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--history"]; root = str(Path(args[0] if args else ".").resolve()); W = min(os.cpu_count() or 4, 8)
    git = lambda *a: subprocess.run(["git", "-C", root, *a], capture_output=True, check=True).stdout.decode("utf8")
    names = sorted({n for n in git("ls-files", "-z", "-co", "--exclude-standard").split("\0") if n and (Path(root) / n).is_file()})
    found = [f"{n}: this kind of file does not belong in Git" for n in names if NAMES.search(n)] + [f"{n}: {s / 1e6:.0f} MB, GitHub refuses files over 100 MB" for n in names if (s := (Path(root) / n).stat().st_size) > 95e6]
    read = [n for n in names if not SKIP.search(n)]; jobs = [(files, (root, read[i::W])) for i in range(W)]; versions = 0
    if "--history" in sys.argv:
        seen = dict(l.split(" ", 1) for l in git("rev-list", "--objects", "--all").splitlines() if " " in l)
        kinds = subprocess.run(["git", "-C", root, "cat-file", "--batch-check"], input="\n".join(seen).encode(), capture_output=True).stdout.decode().splitlines()
        old = [(k.split()[0], seen[k.split()[0]]) for k in kinds if " blob " in k]; found += [f"history: {n}: this kind of file does not belong in Git" for _, n in old if NAMES.search(n)]
        old = [x for x in old if not SKIP.search(x[1])]; versions = len(old); jobs += [(blobs, (root, old[i::W])) for i in range(W) if old[i::W]]
    with ProcessPoolExecutor(W) as ex: found += [h for f in [ex.submit(fn, a) for fn, a in jobs] for h in f.result()]
    for f in sorted(set(found)): print("FOUND ", f)
    pdfs = sum(n.lower().endswith(".pdf") for n in read); print(f"{'FAIL' if found else 'PASS'}  {len(names)} files listed, {len(read)} read" + (f", {versions} earlier versions read" if versions else "") + (f"; {pdfs} PDFs NOT read (pdftotext missing)" if pdfs and not PDF else "")); sys.exit(bool(found))

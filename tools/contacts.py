"""Who we wrote to, and who asked us not to. Each site keeps its own contacts.csv; in the studio this reads all of them together.
Usage: python -I tools/contacts.py list
       python -I tools/contacts.py check EMAIL                      exit code 1 when we must not write
       python -I tools/contacts.py log EMAIL SLUG STATUS ["note"]    STATUS: drafted sent replied interested declined bounced
"declined" is final and covers the whole domain, unless it is a shared provider such as gmail.com.
Log "sent" only when the user says they sent it."""
import csv, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; STUDIO = (ROOT / "site-kit").is_dir(); COLS = ["date", "email", "project", "status", "note"]
STATUS = {"drafted", "sent", "replied", "interested", "declined", "bounced"}
SHARED = {"gmail.com", "hotmail.com", "outlook.com", "outlook.pt", "live.com", "yahoo.com", "icloud.com", "sapo.pt", "mail.telepac.pt", "iol.pt", "clix.pt", "netcabo.pt", "aol.com", "gmx.com", "proton.me", "protonmail.com", "live.com.pt", "hotmail.es", "yahoo.es", "msn.com"}
LOGS = [f for f in (ROOT / "contacts.csv", *(sorted(ROOT.glob("projects/*/contacts.csv")) if STUDIO else ())) if f.exists()]
rows = sorted({tuple(r[c] or "" for c in COLS): r for f in LOGS for r in csv.DictReader(f.open(encoding="utf-8", newline=""))}.values(), key=lambda r: r["date"])  # same row in two logs counts once
domain = lambda e: e.split("@")[-1]


def why_not(e):
    e = e.strip().lower(); same = [r for r in rows if r["email"] == e]
    no = [r for r in rows if r["status"] == "declined" and (r["email"] == e or domain(e) not in SHARED and domain(r["email"]) == domain(e))]
    if no: return f"declined on {no[-1]['date']} ({no[-1]['email']}). Do not write again."
    if any(r["status"] == "bounced" for r in same): return "this address bounced"
    if any(r["status"] in ("replied", "interested") for r in same): return None  # a conversation they are part of
    sent = [r for r in same if r["status"] == "sent"]
    return f"already written to on {sent[-1]['date']}, no reply logged. We write once." if sent else None


cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
if cmd == "list":
    for r in rows: print("  ".join(r[c] or "" for c in COLS))
    print(len(rows), "entries")
elif cmd == "check" and len(sys.argv) == 3:
    if not LOGS: sys.exit("NO: there is no contact log here, so nobody knows who was written to. Clone the site repositories into projects/ first.")
    w = why_not(sys.argv[2]); print(("NO: " + w) if w else "OK to write"); sys.exit(bool(w))
elif cmd == "log" and len(sys.argv) >= 5 and sys.argv[4] in STATUS and "@" in sys.argv[2]:
    F = ROOT / "projects" / sys.argv[3] / "contacts.csv" if STUDIO and (ROOT / "projects" / sys.argv[3]).is_dir() else ROOT / "contacts.csv"; new = not F.exists()
    with F.open("a", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        if new: w.writerow(COLS)
        w.writerow([time.strftime("%Y-%m-%d"), sys.argv[2].strip().lower(), sys.argv[3], sys.argv[4], " ".join(sys.argv[5:])])
    print("logged", *sys.argv[2:5])
else: sys.exit(__doc__)

"""Turn a project's email.md into an unsent draft (.eml) with attachments. This tool cannot send email.
Usage: python -I tools/make_draft.py projects/<slug> FILE [FILE...] [--test] [--links-opened]
Runs check_email.py first and stops if it fails. Writes email/draft.eml, or email/draft-test.eml with --test,
which marks the subject [TEST]. A real draft is added to the contact log as "drafted".
email.md starts with "To:" and "Subject:" lines, then a blank line, then plain text."""
import mimetypes, subprocess, sys
from email.message import EmailMessage
from email.policy import SMTP
from pathlib import Path
flags = [a for a in sys.argv[1:] if a.startswith("--")]; args = [a for a in sys.argv[1:] if not a.startswith("--")]; test = "--test" in flags
if not args or set(flags) - {"--test", "--links-opened"}: sys.exit(__doc__)
d = Path(args[0]); here = Path(__file__).resolve().parent; run = lambda tool, *a: subprocess.run([sys.executable, "-I", str(here / tool), *a]).returncode
if any("web-references" in Path(f).resolve().as_posix() for f in args[1:]): sys.exit("web-references files may not be attached")
if run("check_email.py", str(d), *flags): sys.exit("No draft made. Fix the points above.")
head, body = (d / "email/email.md").read_text("utf-8").split("\n\n", 1); m = EmailMessage(policy=SMTP)
for l in head.splitlines(): k, v = l.split(":", 1); m[k.strip()] = ("[TEST] " if test and k.strip().lower() == "subject" else "") + v.strip()
m["X-Unsent"] = "1"  # Outlook desktop opens it as an editable draft
m.set_content(body)
for f in map(Path, args[1:]):
    t = (mimetypes.guess_type(f.name)[0] or "application/octet-stream").split("/"); m.add_attachment(f.read_bytes(), maintype=t[0], subtype=t[1], filename=f.name)
out = d / "email" / ("draft-test.eml" if test else "draft.eml"); out.write_bytes(m.as_bytes()); mb = out.stat().st_size / 1e6
if not test: run("contacts.py", "log", m["To"], d.resolve().name, "drafted")
print(f"{out} {mb:.1f} MB, not sent" + ("  WARNING: many inboxes reject this size" if mb > 10 else ""))

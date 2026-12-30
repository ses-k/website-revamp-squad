"""Make or refresh the standalone Git repository of a website, so it can be worked on without the studio.
Usage: python -I tools/site_repo.py [--commit "message"] projects/<slug> [projects/<slug> ...]
Copies the site kit into the project: instructions, the agents and skills a finished proposal needs, and their tools. Then stages the
project's files, plus the source photos its mock uses, and runs check_secrets.py. With --commit it commits when that passes.
It never pushes. The name, address and public page come from sites.json, which stays out of Git; add the site there first:
{"<slug>": {"name": "...", "url": "https://...", "artifact": "https://claude.ai/artifact/...", "repo": "site-<slug>"}}
Extra files from assets/ that must be in Git, such as pages a test reads, are listed in PROJECT/keep-assets.txt."""
import csv, json, re, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; SITES = json.loads(f.read_text("utf8")) if (f := ROOT / "sites.json").exists() else {}; SQUAD = "website-revamp-squad"
AGENTS = ["mock-designer", "mock-reviewer", "outreach-writer"]; SKILLS = ["build-mock", "review-mock", "follow-up", "hand-over"]
TOOLS = ["check_mock.mjs", "check_secrets.py", "film.mjs", "screenshot.py", "contact_sheet.py", "align_photos.py", "cutout.py", "contacts.py", "artifact/build.py", "artifact/serve.py", "artifact/test.mjs", "artifact/keep-text.html"]
SAME = [".gitattributes", ".claude/hooks/guard.py", *(f".claude/agents/{a}.md" for a in AGENTS), *(f".claude/skills/{s}/SKILL.md" for s in SKILLS), *("tools/" + t for t in TOOLS)]
KIT = {"CLAUDE.md": "CLAUDE.md", "README.md": "README.md", "gitignore": ".gitignore", "settings.json": ".claude/settings.json", "launch.json": ".claude/launch.json"}


def local(t):
    """The studio's text, reworded for a repository that is the project itself."""
    t = "".join(l for l in t.splitlines(True) if "examples/" not in l and l.strip() != "- draft-outreach")
    for a, b in (("Writes the email to the business owner and packages the mock as an unsent draft. Use after the mock passes review, or to answer an owner's reply.", "Drafts answers to the business owner and logs what happened. Use when the owner replies."), ("Follow the `draft-outreach` skill, or `follow-up` once the email was sent, and", "Follow the `follow-up` skill and"), ("Work only inside the project folder you are given. Read `brief.md` first if it exists.", "Work only inside this repository. Read `brief.md` first."), ("projects/<slug>/", ""), ("projects/<slug>", ".")): t = t.replace(a, b)
    return t


def make(p, message):
    slug = p.name; site = SITES.get(slug)
    if not site: return f"FAIL {slug}: add it to sites.json first"
    git = lambda *a, ok=True: subprocess.run(["git", "-C", str(p), *a], capture_output=True, text=True, encoding="utf8", check=ok)
    if (p / ".git").exists() and not git("rev-parse", "-q", "--verify", "HEAD", ok=False).returncode and (dirty := git("status", "--porcelain", "--", *SAME, *KIT.values()).stdout.split()[1::2]): return f"FAIL {slug}: commit or undo these first, nothing done: " + " ".join(dirty)
    files = {f: (ROOT / f).read_text("utf8") for f in SAME} | {to: (ROOT / "site-kit" / f).read_text("utf8") for f, to in KIT.items()}
    for f, t in files.items():
        if f in KIT.values():
            for k, v in {**site, "squad": SQUAD}.items(): t = t.replace("{" + k + "}", v)
        t = local(t) if f != "CLAUDE.md" else t; (p / f).parent.mkdir(parents=True, exist_ok=True); (p / f).write_text(t, "utf8", newline="\n")
    log = ROOT / "contacts.csv"
    if not (p / "contacts.csv").exists() and log.exists():
        rows = [r for r in csv.DictReader(log.open(encoding="utf8", newline="")) if r["project"] == slug]
        with (p / "contacts.csv").open("w", encoding="utf8", newline="") as f: w = csv.DictWriter(f, ["date", "email", "project", "status", "note"], lineterminator="\n"); w.writeheader(); w.writerows(rows)
    if not (p / ".git").exists(): git("init", "-q", "-b", "main")
    origins = json.loads((p / "review-auto.json").read_text("utf8"))["imageOrigins"].values(); declared = json.loads((p / "image-sources.json").read_text("utf8")).values()
    extra = (p / "keep-assets.txt").read_text("utf8").split("\n") if (p / "keep-assets.txt").exists() else []
    used = sorted({x for x in [*origins, *(d.get("from", "") for d in declared), *(l.strip() for l in extra)] if x.startswith("assets/") and "web-references" not in x})
    missing = [u for u in used if not (p / u).is_file() and not git("ls-files", "--", u).stdout]; used = [u for u in used if (p / u).is_file()]
    git("add", "-A"); [git("add", "-f", "--", *used[i:i + 60]) for i in range(0, len(used), 60)]
    check = subprocess.run([sys.executable, "-I", str(ROOT / "tools/check_secrets.py"), str(p)], capture_output=True, text=True, encoding="utf8"); note = f"{slug}: {len(used)} source photos" + (f", MISSING {missing}" if missing else "")
    if check.returncode: return f"FAIL {note}\n  staged, NOT committed:\n{check.stdout}{check.stderr}"
    if message and git("diff", "--cached", "--quiet", ok=False).returncode: git("commit", "-q", "-m", message); note += ", committed"
    return f"{note}; {check.stdout.strip()}"


if __name__ == "__main__":
    a = sys.argv[1:]; message = a.pop(a.index("--commit") + 1) if "--commit" in a else None; a = [x for x in a if x != "--commit"]
    if not a: sys.exit(__doc__)
    done = [make(Path(x).resolve(), message) for x in a]; print("\n".join(done)); sys.exit(any(d.startswith("FAIL") for d in done))

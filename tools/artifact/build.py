"""Make the copy of a mock that is published as a Claude artifact.
Usage: python -I tools/artifact/build.py OUT_DIR PROJECT [PROJECT ...]     replaces OUT_DIR/<name>, writes OUT_DIR/<name>.json with the file list
PROJECT/artifact/description.txt  the search description (required)
PROJECT/artifact/patch.py         optional: patch(d, project) changes the copy, for things artifacts block (other servers, downloads, PDFs, embedded maps)
Publishing the copy needs the user's approval."""
import json, re, runpy, shutil, sys
from pathlib import Path
if len(sys.argv) < 3: sys.exit(__doc__)
out = Path(sys.argv[1]); keep = Path(__file__).with_name("keep-text.html").read_text("utf8")  # keeps typed form text when the page reloads
for project in map(Path, sys.argv[2:]):
    project = project.resolve(); s = project.name; d = out / s; note = project / "artifact/description.txt"
    if not note.exists(): sys.exit(f"{s}: write artifact/description.txt first")
    if d.exists(): shutil.rmtree(d)
    shutil.copytree(project / "mock", d); f = d / "index.html"
    if (project / "artifact/patch.py").exists(): runpy.run_path(str(project / "artifact/patch.py"))["patch"](d, project)
    h = f.read_text("utf8")
    if 'name="claude:search"' not in h:
        h, n = re.subn(r"</title>", lambda m: m[0] + f'\n<meta name="claude:search" content="{note.read_text("utf8").strip()}">', h, count=1); assert n == 1, "no </title>"
    if keep not in h: h, n = re.subn(r"</body>", lambda m: keep + "\n</body>", h); assert n == 1, "no single </body>"
    ids = re.findall(r'\sid="([^"]+)"', h); assert len(ids) == len(set(ids)), [i for i in ids if ids.count(i) > 1]
    f.write_text(h, "utf8", newline="\n")
    for g in d.glob("*.html"):
        t = g.read_text("utf8")
        if g != f and keep not in t and re.search(r"<(input|select|textarea)", t): g.write_text(t.replace("</body>", keep + "\n</body>"), "utf8", newline="\n")
    files = [{"as": p.relative_to(d).as_posix(), "path": p.as_posix()} for p in sorted(d.rglob("*")) if p.is_file()]
    (out / (s + ".json")).write_text(json.dumps(files, separators=(",", ":"))); print(s, len(files), "files", round(sum(p.stat().st_size for p in d.rglob("*") if p.is_file()) / 1e6, 1), "MB")

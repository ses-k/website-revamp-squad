"""Pack a mock folder into one HTML file that opens anywhere (Gmail blocks zips containing .js).
Usage: python -I tools/bundle_mock.py MOCK_DIR OUT.html
Images named in templates inside the JS must go through the A("img/...") helper, see examples/scroll-effects.js."""
import base64, json, mimetypes, re, sys
from pathlib import Path
d, out = Path(sys.argv[1]), Path(sys.argv[2]); s = (d / "index.html").read_text("utf-8")
mimetypes.add_type("image/webp", ".webp"); mimetypes.add_type("font/woff2", ".woff2")
uri = lambda p: f"data:{mimetypes.guess_type(p)[0]};base64," + base64.b64encode((d / p).read_bytes()).decode()
s = re.sub(r'<link rel="preload"[^>]*>\n?', "", s)
def biggest(m):  # keep only the largest srcset image
    best = max(re.findall(r"(\S+) (\d+)w", m[2]), key=lambda x: int(x[1]))[0]; return f'src="{best}"'
s = re.sub(r'src="([^"]+)" srcset="([^"]+)" sizes="[^"]+"', biggest, s)
s = re.sub(r'<link rel="stylesheet" href="([^"]+)">', lambda m: "<style>" + re.sub(r"url\((fonts/[^)]+)\)", lambda f: f"url({uri(f[1])})", (d / m[1]).read_text("utf-8")) + "</style>", s)
inline = set(re.findall(r'src="(img/[^"]+)"', s)); s = re.sub(r'src="(img/[^"]+)"', lambda m: f'src="{uri(m[1])}"', s)
stems = {re.sub(r"-\d+$", "", Path(p).stem) for p in inline}
rest = {f"img/{f.name}": uri(f"img/{f.name}") for f in sorted((d / "img").iterdir()) if f"img/{f.name}" not in inline and re.sub(r"-\d+$", "", f.stem) not in stems}
js = lambda m: "<script>" + (d / m[1]).read_text("utf-8").replace("</script", "<\\/script") + "</script>"
s = re.sub(r'<script src="([^"]+)"></script>', js, s); s = s.replace("</title>", "</title>\n<script>window.ASSETS=" + json.dumps(rest) + "</script>", 1)
out.write_text(s, encoding="utf-8"); print(out, round(out.stat().st_size / 1e6, 1), "MB")

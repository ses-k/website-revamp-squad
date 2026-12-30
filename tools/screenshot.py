"""Screenshot a page with installed Edge/Chrome in headless mode (no extra install).
Usage: python -I tools/screenshot.py URL OUT.png WIDTH HEIGHT
Asks for reduced motion, so pages show their still version. For motion use tools/film.mjs."""
import subprocess, sys, tempfile, time
from pathlib import Path
exe = next((p for p in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Google\Chrome\Application\chrome.exe") if Path(p).exists()), None)
if not exe: sys.exit("No Edge or Chrome found")
url, out, w, h = sys.argv[1:]; out = Path(out).resolve()
out.unlink(missing_ok=True)  # never leave a stale image behind
for attempt in (1, 2):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        p = subprocess.Popen([exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--force-prefers-reduced-motion", f"--user-data-dir={t}", f"--window-size={w},{h}", "--virtual-time-budget=4000", f"--screenshot={out}", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        end = time.time() + 15; size = -1
        while time.time() < end:
            time.sleep(.4); now = out.stat().st_size if out.exists() else 0
            if now and now == size: break
            size = now
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)  # only the browser started here
    if out.exists(): break
if not out.exists(): sys.exit(f"FAILED: no screenshot of {url}")
print(out)

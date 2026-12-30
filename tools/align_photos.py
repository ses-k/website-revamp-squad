"""Align two photos of the same facade so one can dissolve into the other.
Usage: python tools/align_photos.py BASE.jpg OTHER.jpg OUT_DIR [width]
Warps BASE onto OTHER, crops both to the shared area, writes base.webp, other.webp and a check image.
Needs: python -m pip install --user opencv-python-headless"""
import sys, cv2, numpy as np
from pathlib import Path
b, o, out = cv2.imread(sys.argv[1]), cv2.imread(sys.argv[2]), Path(sys.argv[3]); W = int(sys.argv[4]) if len(sys.argv) > 4 else 2400
if b is None or o is None: sys.exit("cannot read input")
out.mkdir(parents=True, exist_ok=True); fit = lambda i, w: cv2.resize(i, (w, round(i.shape[0] * w / i.shape[1])), interpolation=cv2.INTER_AREA if w < i.shape[1] else cv2.INTER_CUBIC)
sb, so = fit(b, 1000), fit(o, 1000); cl = cv2.createCLAHE(4, (8, 8)); g = lambda i: cl.apply(cv2.cvtColor(i, cv2.COLOR_BGR2GRAY)); sf = cv2.SIFT_create(12000)
kb, db = sf.detectAndCompute(g(sb), None); ko, do = sf.detectAndCompute(g(so), None)
m = [x for x, y in cv2.BFMatcher().knnMatch(db, do, k=2) if x.distance < .8 * y.distance]
H, k = cv2.findHomography(np.float32([kb[x.queryIdx].pt for x in m]), np.float32([ko[x.trainIdx].pt for x in m]), cv2.RANSAC, 6)
if H is None or k.sum() < 40: sys.exit("not enough matching points")
s = W / 1000; big = fit(o, W); H2 = np.diag([s, s, 1]) @ H @ np.diag([1000 / b.shape[1]] * 2 + [1])
w = cv2.warpPerspective(b, H2, (big.shape[1], big.shape[0]), flags=cv2.INTER_LANCZOS4)
mask = cv2.warpPerspective(np.full(b.shape[:2], 255, np.uint8), H2, (big.shape[1], big.shape[0])) == 255
y0, y1, x0, x1 = 0, big.shape[0], 0, W  # shrink the side with most empty pixels until none remain
while not (mask[y0:y1, x0:x1].all()):
    e = {"t": (~mask[y0, x0:x1]).mean(), "b": (~mask[y1 - 1, x0:x1]).mean(), "l": (~mask[y0:y1, x0]).mean(), "r": (~mask[y0:y1, x1 - 1]).mean()}
    q = max(e, key=e.get); n = 4
    if q == "t": y0 += n
    elif q == "b": y1 -= n
    elif q == "l": x0 += n
    else: x1 -= n
w, big = w[y0:y1, x0:x1], big[y0:y1, x0:x1]
for n, i in (("base", w), ("other", big)): cv2.imwrite(str(out / f"{n}.webp"), i, [cv2.IMWRITE_WEBP_QUALITY, 90])
cv2.imwrite(str(out / "check.jpg"), fit(np.hstack([w, cv2.addWeighted(w, .5, big, .5, 0), big]), 1500)); print("matches", int(k.sum()), "size", w.shape[1], w.shape[0])

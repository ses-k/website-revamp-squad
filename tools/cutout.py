"""Cut a product out of a plain pale background.
Usage: python tools/cutout.py IN OUT.webp [scale] [shadow]      Always look at the result.
"shadow" also removes large grey shadows trapped between parts; it can eat white product areas."""
import sys, cv2, numpy as np
im = cv2.imread(sys.argv[1]); s = float(sys.argv[3]) if len(sys.argv) > 3 else 2
im = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_LANCZOS4); h, w = im.shape[:2]
lab = cv2.cvtColor(im, cv2.COLOR_BGR2LAB).astype(np.float32); b = max(6, w // 60)
yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); A = lambda x, y: np.stack([np.ones_like(x), x, y, x * x, y * y, x * y], -1)
edge = np.zeros((h, w), bool); edge[:b] = edge[-b:] = True; edge[:, :b] = edge[:, -b:] = True
# smooth background model fitted to the border, so soft shading does not count as product
X = A(xx / w, yy / h); c = np.linalg.lstsq(X[edge], lab[edge], rcond=None)[0]; d = np.linalg.norm((lab - X @ c) * [.8, 1.6, 1.6], axis=2)
m = np.full((h, w), cv2.GC_PR_BGD, np.uint8); m[d > 30] = cv2.GC_PR_FGD; m[cv2.erode((d > 62).astype(np.uint8), np.ones((5, 5))) > 0] = cv2.GC_FGD; m[d < 9] = cv2.GC_PR_BGD; m[edge] = cv2.GC_BGD
cv2.grabCut(im, m, None, np.zeros((1, 65)), np.zeros((1, 65)), 4, cv2.GC_INIT_WITH_MASK)
f = ((m == 1) | (m == 3)).astype(np.uint8); n, l, st, _ = cv2.connectedComponentsWithStats(f); f = np.isin(l, [i for i in range(1, n) if st[i, 4] > .01 * h * w]).astype(np.uint8)
holes, l, st, _ = cv2.connectedComponentsWithStats(1 - f)  # refill small pale details inside the product
for i in range(1, holes):
    if st[i, 4] < .0025 * h * w: f[l == i] = 1
grey = np.hypot(lab[..., 1] - (X @ c)[..., 1], lab[..., 2] - (X @ c)[..., 2]) < 12
left = ((d < 24) | grey & (lab[..., 0] > (X @ c)[..., 0] - 125) & (lab[..., 0] < (X @ c)[..., 0] - 2)) & ("shadow" in sys.argv)
n, l, st, _ = cv2.connectedComponentsWithStats(cv2.morphologyEx((left & (f > 0)).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3))))
for i in range(1, n):
    if st[i, 4] > .0004 * h * w: f[cv2.dilate((l == i).astype(np.uint8), np.ones((5, 5))) > 0] = 0
a = cv2.GaussianBlur(cv2.erode(f * 255, np.ones((3, 3))), (0, 0), 1.3)
ys, xs = np.where(a > 8); p = 12; y0, y1, x0, x1 = max(ys.min() - p, 0), ys.max() + p, max(xs.min() - p, 0), xs.max() + p
cv2.imwrite(sys.argv[2], np.dstack([im, a])[y0:y1, x0:x1], [cv2.IMWRITE_WEBP_QUALITY, 86]); print(sys.argv[2], x1 - x0, y1 - y0)

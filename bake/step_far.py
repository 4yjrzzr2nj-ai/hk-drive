from common import *
import imagecodecs
URL = 'https://tiles.arcgis.com/tiles/6j1KwZfY2fZrfNMR/arcgis/rest/services/HK_DTM/ImageServer/tile/{z}/{y}/{x}'
def run():
    z = 13; n = 2 ** z; xs = np.arange(-26000, 26001, 100.0); zs = np.arange(-20000, 22001, 100.0); X, Z = np.meshgrid(xs, zs); la, lo = to_ll(X, Z)
    fx = (lo + 180) / 360 * n; r = np.radians(la); fy = (1 - np.arcsinh(np.tan(r)) / np.pi) / 2 * n; G = np.zeros(X.shape, np.float32); got = 0
    for ty in range(int(fy.min()), int(fy.max()) + 1):
        for tx in range(int(fx.min()), int(fx.max()) + 1):
            m = (fx >= tx) & (fx < tx + 1) & (fy >= ty) & (fy < ty + 1)
            if not m.any(): continue
            try:
                b = get(URL.format(z=z, y=ty, x=tx)); a = np.asarray(imagecodecs.lerc_decode(b), np.float32).squeeze(); a = np.where(np.abs(a) > 3000, 0, a); got += 1
            except Exception as e: log('   tile', tx, ty, str(e)[:120]); continue
            h, w = a.shape; px, py = (fx[m] - tx) * (w - 1), (fy[m] - ty) * (h - 1); i, j = np.clip(px.astype(int), 0, w - 2), np.clip(py.astype(int), 0, h - 2); u, v = px - i, py - j
            G[m] = (a[j, i] * (1 - u) + a[j, i + 1] * u) * (1 - v) + (a[j + 1, i] * (1 - u) + a[j + 1, i + 1] * u) * v
    g = np.clip(np.round(np.nan_to_num(G) * 10), -100, 32000).astype('<i2'); open(os.path.join(OUT, 'far.i16.gz'), 'wb').write(gzip.compress(np.diff(g, axis=1, prepend=0).astype('<i2').tobytes(), 9)); log('  far relief', g.shape, 'tiles', got, 'max', G.max(), os.path.getsize(os.path.join(OUT, 'far.i16.gz')) / 1e6, 'MB')

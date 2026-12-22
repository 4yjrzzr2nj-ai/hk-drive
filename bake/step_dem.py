from step_far import *
def grid(z, xs, zs):
    n = 2 ** z; X, Z = np.meshgrid(xs, zs); la, lo = to_ll(X, Z); fx = (lo + 180) / 360 * n; r = np.radians(la); fy = (1 - np.arcsinh(np.tan(r)) / np.pi) / 2 * n; G = np.full(X.shape, np.nan, np.float32); jobs = [(tx, ty) for ty in range(int(fy.min()), int(fy.max()) + 1) for tx in range(int(fx.min()), int(fx.max()) + 1)]
    def one(j):
        try: a = np.asarray(imagecodecs.lerc_decode(get(URL.format(z=z, y=j[1], x=j[0]))), np.float32).squeeze(); return j, np.where(np.abs(a) > 3000, np.nan, a)
        except Exception as e: return j, None
    got = 0
    with ThreadPoolExecutor(4) as ex:
        for (tx, ty), a in ex.map(one, jobs):
            if a is None: continue
            got += 1; m = (fx >= tx) & (fx < tx + 1) & (fy >= ty) & (fy < ty + 1); h, w = a.shape; px, py = (fx[m] - tx) * (w - 1), (fy[m] - ty) * (h - 1); i, k = np.clip(px.astype(int), 0, w - 2), np.clip(py.astype(int), 0, h - 2); u, v = px - i, py - k
            G[m] = (a[k, i] * (1 - u) + a[k, i + 1] * u) * (1 - v) + (a[k + 1, i] * (1 - u) + a[k + 1, i + 1] * u) * v
    log('  dem z', z, 'tiles', got, '/', len(jobs), 'valid', float(np.isfinite(G).mean()), 'max', float(np.nanmax(G))); return G
def put(G, name):
    g = np.where(np.isfinite(G), np.clip(np.round(G * 20), -2000, 32000), -32768).astype('<i2'); open(os.path.join(OUT, name), 'wb').write(gzip.compress(np.diff(g, axis=1, prepend=0).astype('<i2').tobytes(), 9)); log('  ', name, g.shape, os.path.getsize(os.path.join(OUT, name)) / 1e6, 'MB (unit 5 cm)')
def run():
    put(grid(15, np.arange(-7200, 6881, 4.0), np.arange(-4600, 4361, 4.0)), 'dem4.i16.gz'); put(grid(13, np.arange(-26000, 26001, 100.0), np.arange(-20000, 22001, 100.0)), 'far.i16.gz')

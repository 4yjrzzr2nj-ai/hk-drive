from step_lidar import *
def run():
    dtm = mosaic(0, 'dtm'); w = np.isfinite(dtm).astype(np.float32); a = nd.uniform_filter(np.nan_to_num(dtm, nan=0.0), 3); b = nd.uniform_filter(w, 3); f = np.where(b > 0.1, a / np.maximum(b, 1e-3), np.nan).astype(np.float32); del a, b, w
    xs = np.arange(-7200, 6801, 2.0); zs = np.arange(-4600, 4201, 2.0); out = np.empty((len(zs), len(xs)), '<i2')
    for i in range(0, len(zs), 200):
        X, Z = np.meshgrid(xs, zs[i:i + 200]); e, n = xz_en(X, Z); G = samp(f, e, n); out[i:i + 200] = np.where(np.isfinite(G), np.clip(np.round(G * 25), -30000, 32000), -32768)
    d = np.diff(out, axis=1, prepend=0).astype('<i2'); raw = d.view(np.uint8).reshape(-1, 2); import lzma
    open(os.path.join(OUT, 'dtm2.i16.xz'), 'wb').write(lzma.compress(raw[:, 0].tobytes() + raw[:, 1].tobytes(), preset=6)); log('  dtm2', out.shape, os.path.getsize(os.path.join(OUT, 'dtm2.i16.xz')) / 1e6, 'MB (unit 4 cm, row delta, low bytes then high bytes)')
    # roof heights: DSM at 4 m for the skyline check and roof furniture
    dsm = mosaic(1, 'dsm'); xs, zs = np.arange(-7200, 6801, 4.0), np.arange(-4600, 4201, 4.0); X, Z = np.meshgrid(xs, zs); e, n = xz_en(X, Z); G = samp(dsm, e, n); g = np.where(np.isfinite(G), np.clip(np.round(G * 10), -30000, 32000), -32768).astype('<i2')
    open(os.path.join(OUT, 'dsm4.i16.xz'), 'wb').write(lzma.compress(np.diff(g, axis=1, prepend=0).astype('<i2').tobytes(), preset=6)); log('  dsm4', os.path.getsize(os.path.join(OUT, 'dsm4.i16.xz')) / 1e6, 'MB')

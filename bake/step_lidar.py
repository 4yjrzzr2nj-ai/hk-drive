from common import *
from pyproj import Transformer
from PIL import Image, ImageDraw
from scipy import ndimage as nd
import tifffile
FS = 'https://portal.csdi.gov.hk/server/rest/services/common/cedd_rcd_1629267205233_87895/FeatureServer/'
E0, N0_, E1, N1 = 829500, 815700, 843900, 824700; W, H = E1 - E0, N1 - N0_           # 1 m rasters, row 0 = north
T = Transformer.from_crs(4326, 2326, always_xy=True)
def en(lon, lat): e, n = T.transform(np.asarray(lon, float), np.asarray(lat, float)); return np.asarray(e), np.asarray(n)
def xz_en(x, z): la, lo = to_ll(x, z); return en(lo, la)
def sheets(layer):
    e, n = en([p[1] for p in KOWLOON], [p[0] for p in KOWLOON]); P = Polygon(list(zip(e, n))).buffer(450); out, off = [], 0
    while True:
        u = f'{FS}{layer}/query?where=1%3D1&geometry={E0},{N0_},{E1},{N1}&geometryType=esriGeometryEnvelope&inSR=2326&spatialRel=esriSpatialRelIntersects&outSR=2326&outFields=TILE_NAME,URL&returnGeometry=true&orderByFields=TILE_NAME&resultOffset={off}&f=json'
        j = json.loads(get(u)); fs = j.get('features', [])
        for f in fs:
            r = np.array(f['geometry']['rings'][0]); b = box(r[:, 0].min(), r[:, 1].min(), r[:, 0].max(), r[:, 1].max())
            if b.intersects(P): out.append((f['attributes']['TILE_NAME'], f['attributes']['URL']))
        off += len(fs)
        if not fs or not j.get('exceededTransferLimit'): break
    return out
def mosaic(layer, tag):
    p = os.path.join(CACHE, f'mosaic_{tag}.npy')
    if os.path.exists(p): return np.load(p)
    sh = sheets(layer); log(f'  {tag}: {len(sh)} sheets, e.g. {sh[0]}'); A = np.full((H, W), np.nan, np.float32); done = [0, 0]
    def one(s):
        b = get(s[1], None, timeout=240); z = zipfile.ZipFile(io.BytesIO(b)); nm = [n for n in z.namelist() if n.lower().endswith(('.tif', '.tiff'))][0]
        with tifffile.TiffFile(io.BytesIO(z.read(nm))) as t:
            pg = t.pages[0]; a = pg.asarray().astype(np.float32); sx = pg.tags['ModelPixelScaleTag'].value[0]; tp = pg.tags['ModelTiepointTag'].value; ox, oy = tp[3] - tp[0] * sx, tp[4] + tp[1] * sx
        a[a < -900] = np.nan; k = int(round(1 / sx)); h, w = a.shape[0] // k * k, a.shape[1] // k * k; a = a[:h, :w].reshape(h // k, k, w // k, k)
        with np.errstate(all='ignore'):
            import warnings; warnings.simplefilter('ignore'); a = np.nanmean(a, axis=(1, 3))
        c0, r0 = int(round(ox - E0)), int(round(N1 - oy)); r1, c1 = max(r0, 0), max(c0, 0); r2, c2 = min(r0 + a.shape[0], H), min(c0 + a.shape[1], W)
        if r2 > r1 and c2 > c1: s2 = a[r1 - r0:r2 - r0, c1 - c0:c2 - c0]; q = A[r1:r2, c1:c2]; m = ~np.isnan(s2); q[m] = s2[m]
        done[0] += 1; done[1] += len(b)
        if done[0] % 40 == 0: log(f'    {tag} {done[0]}/{len(sh)} {done[1]/1e6:.0f} MB')
    with ThreadPoolExecutor(4) as ex: list(ex.map(one, sh))
    np.save(p, A); log(f'  {tag} valid {np.isfinite(A).mean():.2f} range {np.nanmin(A):.1f}..{np.nanmax(A):.1f}'); return A
def samp(A, e, n):
    c, r = np.asarray(e) - E0 - 0.5, N1 - np.asarray(n) - 0.5; c0, r0 = np.floor(c).astype(int), np.floor(r).astype(int); fc, fr = c - c0, r - r0; ok = (c0 >= 0) & (r0 >= 0) & (c0 < W - 1) & (r0 < H - 1)
    c0, r0 = np.clip(c0, 0, W - 2), np.clip(r0, 0, H - 2); v = (A[r0, c0] * (1 - fc) + A[r0, c0 + 1] * fc) * (1 - fr) + (A[r0 + 1, c0] * (1 - fc) + A[r0 + 1, c0 + 1] * fc) * fr; return np.where(ok, v, np.nan)
def raster(polys, lines=(), dtype='L'):
    im = Image.new('L', (W, H), 0); d = ImageDraw.Draw(im)
    for e, n in polys: d.polygon([(float(a - E0), float(N1 - b)) for a, b in zip(e, n)], fill=1)
    for (e, n), w in lines: d.line([(float(a - E0), float(N1 - b)) for a, b in zip(e, n)], fill=1, width=int(w), joint='curve')
    return np.asarray(im, bool)
def load(name): return json.loads(gzip.decompress(open(os.path.join(OUT, name + '.json.gz'), 'rb').read()))
def run():
    dtm, dsm = mosaic(0, 'dtm'), mosaic(1, 'dsm')
    for nm, la, lo in (('mongkok', 22.319, 114.1695), ('kowloonbay', 22.3229, 114.2122), ('hkcc', 22.3143, 114.166), ('kwuntong', 22.3121, 114.2256), ('homantin', 22.316, 114.183), ('lokfu', 22.338, 114.187)): e, n = en(lo, la); log(f'   {nm}: dtm {float(samp(dtm, e, n)):.2f} dsm {float(samp(dsm, e, n)):.2f}')
    # terrain on the game's own grid
    xs, zs = np.arange(-7200, 6801, 4.0), np.arange(-4600, 4201, 4.0); X, Z = np.meshgrid(xs, zs); e, n = xz_en(X, Z)
    fill = nd.uniform_filter(np.nan_to_num(dtm, nan=0.0), 3) / np.maximum(nd.uniform_filter(np.isfinite(dtm).astype(np.float32), 3), 1e-3); fill[nd.uniform_filter(np.isfinite(dtm).astype(np.float32), 3) < 0.1] = np.nan
    G = samp(fill, e, n); g = np.where(np.isfinite(G), np.clip(np.round(G * 50), -30000, 32000), -32768).astype('<i2'); open(os.path.join(OUT, 'dtm4.i16.gz'), 'wb').write(gzip.compress(np.diff(g, axis=1, prepend=0).astype('<i2').tobytes(), 9)); log('  dtm4', g.shape, os.path.getsize(os.path.join(OUT, 'dtm4.i16.gz')) / 1e6, 'MB (unit 2 cm, row-delta)')
    # heights along road lines, every 4 m
    def profile(lines):
        out = []
        for l in lines:
            p = np.array(l, float).reshape(-1, 2); d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; L = d[-1]; k = max(1, int(np.ceil(L / 4))); s = np.linspace(0, L, k + 1); x, z = np.interp(s, d, p[:, 0]), np.interp(s, d, p[:, 1])
            tx, tz = np.gradient(x) if k > 0 else np.zeros(1), np.gradient(z) if k > 0 else np.zeros(1); q = np.hypot(tx, tz) + 1e-9; nx, nz = -tz / q, tx / q
            e, n = xz_en(x, z); g0 = samp(dtm, e, n); S5 = []
            for o in (-3.0, -1.5, 0.0, 1.5, 3.0): e2, n2 = xz_en(x + nx * o, z + nz * o); S5.append(samp(dsm, e2, n2))
            with np.errstate(all='ignore'): m = np.nanmedian(np.array(S5), axis=0)
            out.append([[None if not np.isfinite(v) else int(round(float(v) * 10)) for v in g0], [None if not np.isfinite(v) else int(round(float(v) * 10)) for v in m]])
        return out
    td = load('td_roads'); save('td_prof', [profile(r['p']) for r in td])
    ow = [w for w in load('osm_ways') if w[1]['highway'] not in ('service', 'footway', 'steps', 'pedestrian', 'cycleway') or w[1].get('bridge') or w[1].get('tunnel')]; save('osm_prof', [[w[0], *profile([w[3]])[0]] for w in ow])
    # trees from the canopy height model
    chm = dsm - dtm; chm[~np.isfinite(chm)] = 0
    B = load('buildings'); bp = []
    for r in B:
        for poly in r[6]:
            p = np.array(poly[0]).reshape(-1, 2)
            if -7000 < p[0, 0] < 6700 and -4500 < p[0, 1] < 4100: bp.append(xz_en(p[:, 0], p[:, 1]))
    bm = nd.binary_dilation(raster(bp), iterations=2); log('  buildings in raster', len(bp))
    el = [(xz_en(np.array(l)[0::2], np.array(l)[1::2]), 17) for r in td if str(r['l']) not in ('0', '0.0', 'None') for l in r['p']] + [(xz_en(np.array(w[3])[0::2], np.array(w[3])[1::2]), 9) for w in ow if w[1].get('bridge')]
    em = raster([], el); c = np.where(bm | em, 0, chm); rough = nd.generic_gradient_magnitude(c, nd.sobel); g1 = nd.gaussian_filter(c, 0.8); mx = nd.maximum_filter(g1, 5); cov = nd.uniform_filter((c > 2.2).astype(np.float32), 5); rr = nd.uniform_filter(rough, 5)
    pk = (g1 == mx) & (g1 > 3.0) & (g1 < 34) & (cov > 0.35) & (rr > 1.2); ry, rx = np.nonzero(pk); hh = g1[ry, rx]; log('  tree candidates', len(hh))
    o = np.argsort(-hh); taken = np.zeros((H // 2 + 2, W // 2 + 2), bool); T_ = []
    for i in o:
        h = float(hh[i]); r = 0.8 + 0.2 * h; k = int(max(1, r)); a, b = ry[i] // 2, rx[i] // 2; s = slice(max(0, a - k // 1), a + k + 1), slice(max(0, b - k), b + k + 1)
        if taken[a, b]: continue
        taken[s] = True; T_.append((rx[i], ry[i], h, cov[ry[i], rx[i]]))
    t = np.array(T_); e, n = t[:, 0] + E0 + 0.5, N1 - t[:, 1] - 0.5; inv = Transformer.from_crs(2326, 4326, always_xy=True); lo, la = inv.transform(e, n); x, z = to_xz(la, lo)
    a = np.stack([np.round(x * 5), np.round(z * 5), np.round(t[:, 2] * 10), np.round(t[:, 3] * 100)], 1).astype('<i4'); a = a[np.lexsort((a[:, 0], a[:, 1] // 500))]; open(os.path.join(OUT, 'trees.i32.gz'), 'wb').write(gzip.compress(a.tobytes(), 9)); log('  trees', len(a), os.path.getsize(os.path.join(OUT, 'trees.i32.gz')) / 1e6, 'MB')
    q = nd.zoom(np.nan_to_num(dsm, nan=0)[::4, ::4], 0.5, order=1); gy, gx = np.gradient(q, 8); sh = np.clip(160 + 60 * (gx * -1 + gy), 0, 255).astype(np.uint8); Image.fromarray(sh).save(os.path.join(OUT, 'dsm_shade.png'))

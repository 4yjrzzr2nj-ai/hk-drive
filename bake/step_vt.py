from common import *
HOST = ['https://mapapi.hkmapservice.gov.hk/gs/api/v1.0.0/vt/basemap/WGS84/tile/', 'https://mapapi.geodata.gov.hk/gs/api/v1.0.0/vt/basemap/WGS84/tile/']
def fetch(z, x, y):
    for h in HOST:
        for k in range(3):
            try:
                r = S.get(f'{h}{z}/{y}/{x}.pbf', timeout=40)
                if r.status_code == 200 and r.content: return r.content
                if r.status_code in (200, 204, 404): return None
            except Exception: pass
            time.sleep(1 + k)
    raise RuntimeError(f'vt {z}/{x}/{y}')
def varint(b, i):
    r = s = 0
    while True:
        c = b[i]; i += 1; r |= (c & 127) << s; s += 7
        if c < 128: return r, i
def decode(b, want):
    out = {}; i = 0
    while i < len(b):
        t, i = varint(b, i); n, i = varint(b, i); L = b[i:i + n]; i += n
        if t != 26: continue
        j = 0; name = ''; feats = []; keys = []; vals = []; ext = 4096
        while j < len(L):
            t, j = varint(L, j); w = t & 7
            if w == 0: v, j = varint(L, j); ext = v if t >> 3 == 5 else ext; continue
            n, j = varint(L, j); q = L[j:j + n]; j += n; f = t >> 3
            if f == 1: name = q.decode()
            elif f == 2: feats.append(q)
            elif f == 3: keys.append(q.decode())
            elif f == 4:
                tt, k = varint(q, 0); f2 = tt >> 3
                if f2 == 1: m, k = varint(q, k); vals.append(q[k:k + m].decode())
                elif f2 in (4, 5): vals.append(varint(q, k)[0])
                elif f2 == 6: v = varint(q, k)[0]; vals.append((v >> 1) ^ -(v & 1))
                else: vals.append(None)
        if not want(name): out[name] = len(feats); continue
        R = []
        for q in feats:
            k = 0; typ = 0; props = {}; parts = []
            while k < len(q):
                t, k = varint(q, k)
                if t & 7 == 0: v, k = varint(q, k); typ = v if t >> 3 == 3 else typ; continue
                n, k = varint(q, k); e = k + n
                if t >> 3 == 2:
                    while k < e: a1, k = varint(q, k); b1, k = varint(q, k); props[keys[a1]] = vals[b1]
                elif t >> 3 == 4:
                    x = y = 0; cur = None
                    while k < e:
                        c, k = varint(q, k); op, cnt = c & 7, c >> 3
                        if op == 7: cur.append(cur[0]); continue
                        for _ in range(cnt):
                            dx, k = varint(q, k); dy, k = varint(q, k); x += (dx >> 1) ^ -(dx & 1); y += (dy >> 1) ^ -(dy & 1)
                            if op == 1: cur = [(x, y)]; parts.append(cur)
                            else: cur.append((x, y))
                k = e
            R.append((typ, props, parts))
        out[name] = (ext, R)
    return out
def tile(lat, lon, z):
    n = 2 ** z; return int((lon + 180) / 360 * n), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)
def tbox(z, x, y):
    n = 2 ** z; f = lambda v: math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * v / n)))); return x / n * 360 - 180, f(y + 1), (x + 1) / n * 360 - 180, f(y)
def run():
    for z in range(10, 20):
        x, y = tile(22.3190, 114.1695, z); b = fetch(z, x, y); d = decode(b, lambda n: False) if b else {}
        log(f'  z{z} {len(b) if b else None} bytes; layers', dict(sorted(d.items(), key=lambda k: -k[1])[:60]))
    want = lambda n: bool(re.search('RoadPoly|RoadLine|CartoTrans|CartoPed|PedNBike|RailPoly', n))
    leaves = {}
    def walk(z, x, y, b):
        if z < 19:
            kids = [(2 * x + i, 2 * y + j) for i in (0, 1) for j in (0, 1) if box(*tbox(z + 1, 2 * x + i, 2 * y + j)).intersects(POLY_B)]
            got = list(EX.map(lambda k: fetch(z + 1, *k), kids)) if kids else []
            if any(got):
                for k, c in zip(kids, got):
                    if c: walk(z + 1, *k, c)
                return
        leaves[(z, x, y)] = b
    EX = ThreadPoolExecutor(6); x0, y0 = tile(22.36, 114.11, 14); x1, y1 = tile(22.28, 114.25, 14)
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            if box(*tbox(14, x, y)).intersects(POLY_B):
                b = fetch(14, x, y)
                if b: walk(14, x, y, b)
    log('  leaves by zoom', {z: sum(1 for k in leaves if k[0] == z) for z in range(14, 20)})
    out, stat = {}, {}
    for (z, x, y), b in leaves.items():
        w, s, e, n = tbox(z, x, y)
        for name, v in decode(b, want).items():
            if isinstance(v, int): continue
            ext, R = v
            for typ, props, parts in R:
                sym = props.get('_symbol'); key = name; stat[(name, sym, typ)] = stat.get((name, sym, typ), 0) + 1; P = []
                for p in parts:
                    c = [(w + px / ext * (e - w), py / ext) for px, py in p]
                    n2 = 2 ** z; ll = [(lo, math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + v2) / n2))))) for lo, v2 in c]; P.append(xzl(ll))
                out.setdefault(key, []).append([sym, typ, P])
    for k in sorted(stat, key=str): log('   ', k, stat[k])
    for name, rows in out.items(): save('vt_' + re.sub('[^A-Za-z0-9]+', '_', name).strip('_'), rows)

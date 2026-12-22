import gzip, json, math, os, sys, time, io, zipfile, re
import numpy as np, requests
from concurrent.futures import ThreadPoolExecutor
CACHE, OUT = 'cache', 'out'
LAT0, LON0, R = 22.318, 114.185, 6371000.0
KOWLOON = [[22.349, 114.125], [22.357, 114.165], [22.357, 114.215], [22.347, 114.232], [22.33, 114.243], [22.312, 114.247], [22.285, 114.246], [22.2845, 114.233], [22.294, 114.2225], [22.303, 114.201], [22.292, 114.186], [22.29, 114.164], [22.305, 114.148], [22.315, 114.125], [22.335, 114.118]]
T0 = time.time()
def log(*a): print(f'[{time.time()-T0:6.0f}s]', *a, flush=True)
S = requests.Session(); S.headers['User-Agent'] = 'hk-drive data bake (github.com/4yjrzzr2nj-ai/hk-drive)'
def get(url, name=None, tries=4, timeout=180, **kw):
    p = os.path.join(CACHE, name) if name else None
    if p and os.path.exists(p): return open(p, 'rb').read()
    err = None
    for k in range(tries):
        try:
            r = S.get(url, timeout=timeout, **kw)
            if r.status_code == 200:
                if p: os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'wb').write(r.content)
                return r.content
            err = f'HTTP {r.status_code}'
            if r.status_code in (204, 404): return None
        except Exception as e: err = repr(e)[:200]
        time.sleep(2 * (k + 1))
    raise RuntimeError(f'{url[:120]}: {err}')
def save(name, obj):
    b = json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode(); g = gzip.compress(b, 9)
    open(os.path.join(OUT, name + '.json.gz'), 'wb').write(g); log(f'  {name}: {len(b)/1e6:.2f} MB -> {len(g)/1e6:.2f} MB')
# WGS84 <-> local tangent plane (x east, z south, metres), same formulas as the game
a, e2 = 6378137.0, 0.00669437999014
s0, c0 = math.sin(math.radians(LAT0)), math.cos(math.radians(LAT0)); N0 = a / math.sqrt(1 - e2 * s0 * s0); X0, Z0 = N0 * c0, N0 * (1 - e2) * s0; M = a * (1 - e2) / (1 - e2 * s0 * s0) ** 1.5
def to_xz(lat, lon):
    lat, lon = np.radians(np.asarray(lat, float)), np.radians(np.asarray(lon, float) - LON0); s, c = np.sin(lat), np.cos(lat); N = a / np.sqrt(1 - e2 * s * s)
    dx, dz = N * c * np.cos(lon) - X0, N * (1 - e2) * s - Z0
    return N * c * np.sin(lon), s0 * dx - c0 * dz
def to_ll(x, z):
    x, z = np.asarray(x, float), np.asarray(z, float); lat, lon = LAT0 - np.degrees(z / M), LON0 + np.degrees(x / (N0 * c0))
    for _ in range(3): qx, qz = to_xz(lat, lon); lat = lat + np.degrees((qz - z) / M); lon = lon + np.degrees((x - qx) / (N0 * np.cos(np.radians(lat))))
    return lat, lon
from shapely.geometry import Polygon, box
import shapely
POLY = Polygon([(p[1], p[0]) for p in KOWLOON]); POLY_B = POLY.buffer(0.0035)
def xzl(coords): # [[lon, lat]...] -> flat [x, z, ...] in decimetre-free metres, 2 decimals
    c = np.asarray(coords, float); x, z = to_xz(c[:, 1], c[:, 0]); return [round(float(v), 2) for p in zip(x, z) for v in p]

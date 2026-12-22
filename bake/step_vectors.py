from common import *
import pyarrow.parquet as pq
HF = 'https://huggingface.co/datasets/milleleaf/'
def table(url, name, bounds=POLY_B):
    t = pq.read_table(io.BytesIO(get(url, name))); d = {c: t.column(c).to_pylist() for c in t.column_names if c != 'geometry'}
    g = shapely.from_wkb(np.array(t.column('geometry').to_pylist(), dtype=object)); ok = shapely.intersects(g, bounds) & ~shapely.is_missing(g)
    idx = np.nonzero(ok)[0]; log(f'  {name}: {len(g)} rows, {len(idx)} kept, columns {list(d)}')
    return d, g, idx
def lines(g):
    return [list(p.coords) for p in (g.geoms if hasattr(g, 'geoms') else [g]) if p.geom_type == 'LineString']
def uniq(v, n=40):
    from collections import Counter; return Counter(map(str, v)).most_common(n)
def run(light=False):
    # Transport Department road centrelines
    d, g, idx = table(HF + 'hk-roads/resolve/main/centerline.parquet', 'td/centerline.parquet')
    for k in ('ELEVATION', 'TRAVEL_DIRECTION', 'ROUTE_NUM'): log('   ', k, uniq([d[k][i] for i in idx], 14))
    save('td_roads', [{'id': i.item() if hasattr(i, 'item') else i, 'c': d['STREET_CNAME'][i], 'e': d['STREET_ENAME'][i], 'ac': d.get('ALIAS_CNAME', {i: None})[i] if 'ALIAS_CNAME' in d else None, 'l': d['ELEVATION'][i], 'd': d['TRAVEL_DIRECTION'][i], 'r': d['ROUTE_NUM'][i], 'p': [xzl(l) for l in lines(g[i])]} for i in idx])
    for f in ('speed_limit', 'traffic_features', 'bus_only_lane', 'pedestrian_zone', 'turn', 'intersection'):
        try:
            d, g, idx = table(HF + f'hk-roads/resolve/main/{f}.parquet', f'td/{f}.parquet'); keep = [k for k in d if not re.search('DATE|OBJECTID|REMARKS|SHAPE', k, re.I)]
            save('td_' + f, [{**{k: d[k][i] for k in keep if d[k][i] not in (None, '')}, 'g': g[i].geom_type, 'p': [xzl(list(p.coords)) for p in (g[i].geoms if hasattr(g[i], 'geoms') else [g[i]]) if p.geom_type in ('LineString', 'Point')] if 'Polygon' not in g[i].geom_type else [xzl(list(p.exterior.coords)) for p in (g[i].geoms if hasattr(g[i], 'geoms') else [g[i]])]} for i in idx])
        except Exception as e: log('   !', f, repr(e)[:200])
    # Traffic Aids Drawings
    tree = json.loads(get('https://huggingface.co/api/datasets/milleleaf/hk-roads/tree/main/traffic-aids', 'td/aids_tree.json')); log('  aids files', [(t['path'].split('/')[-1], round(t['size'] / 1e6, 1)) for t in tree])
    want = ('crossing_line', 'drop_kerb_line', 'rd_mark_line', 'rd_mark_line_c', 'rd_mark_sym_pt', 'rd_mark_sym_line', 'rd_mark_anno', 'rst_zone_line', 'yl_box_line', 'yl_box_poly', 'railing_line', 'traffic_light_pt', 'ts_pole_pt', 'ts_abv_pt', 'ped_refuge_line', 'tw_strip_line', 'ds_pole_pt', 'ds_plate_line', 'ds_misc_line', 'ds_filled', 'ts_plate_line', 'ts_misc_line', 'lv21_line', 'lv22_line', 'ty_bar_line', 'run_in_out_line', 'rd_al_line')
    for t in tree:
        name = t['path'].split('/')[-1].replace('.parquet', ''); short = name.replace('dtad_', '')
        if short not in want or light: continue
        try:
            d, g, idx = table(HF + 'hk-roads/resolve/main/' + t['path'], 'td/aids_' + name + '.parquet', POLY)
            keep = [k for k in ('REFNAME', 'LINETYPE', 'COLOR', 'ANGLE', 'ELEVATION', 'SIGNID', 'POLEID', 'GG_NAME', 'TextString', 'Angle', 'FontSize', 'YELLOWBOX_TYPE', 'SCALE_X', 'SCALE_Y', 'SIZE', 'WIDTH', 'HEIGHT', 'RULEID', 'POSITION_1', 'POSITION_2', 'OVERRIDE_1', 'OVERRIDE_2', 'PATTERN', 'OFFSET', 'LENGTH') if k in d]
            for k in ('REFNAME', 'LINETYPE', 'COLOR', 'ELEVATION', 'TextString', 'YELLOWBOX_TYPE', 'RULEID', 'POSITION_1'):
                if k in d: log('     ', short, k, uniq([d[k][i] for i in idx], 45))
            rows = []
            for i in idx:
                q = g[i]; parts = q.geoms if hasattr(q, 'geoms') else [q]
                rows.append([[d[k][i] for k in keep], [xzl(list(p.exterior.coords) if p.geom_type == 'Polygon' else list(p.coords)) for p in parts]])
            save('aids_' + short, {'keys': keep, 'rows': rows})
        except Exception as e: log('   !', name, repr(e)[:300])
    # Lands Department buildings (wider box: the island skyline across the harbour too)
    d, g, idx = table(HF + 'hk-buildings/resolve/main/buildings.parquet', 'ld/buildings.parquet', box(114.095, 22.262, 114.262, 22.37))
    log('    type', uniq([d['BuildingBlockType'][i] for i in idx])); rows = []
    for i in idx:
        q = g[i]; polys = q.geoms if hasattr(q, 'geoms') else [q]
        rows.append([d['BaseHeight'][i], d['TopHeight'][i], (d['BuildingBlockType'][i] or '?')[0], d['Storeys'][i], d['BuildingNameTC'][i], d['BuildingNameEN'][i], [[xzl(list(p.exterior.coords)[:-1])] + [xzl(list(h.coords)[:-1]) for h in p.interiors] for p in polys]])
    save('buildings', rows)

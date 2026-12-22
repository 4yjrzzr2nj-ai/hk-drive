from common import *
import osmium
def run():
    p = os.path.join(CACHE, 'hk.osm.pbf')
    get('https://download.geofabrik.de/asia/china/hong-kong-latest.osm.pbf', 'hk.osm.pbf', timeout=600); log('  pbf', os.path.getsize(p) / 1e6, 'MB')
    from shapely.prepared import prep; P = prep(POLY_B); from shapely.geometry import Point
    ways, nodes, areas = [], [], []
    HW = re.compile('^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|living_street|service|pedestrian|footway|steps|cycleway)(_link)?$')
    KEEP = ('highway', 'name', 'name:zh', 'name:en', 'oneway', 'lanes', 'width', 'maxspeed', 'bridge', 'tunnel', 'layer', 'junction', 'access', 'service', 'covered', 'surface', 'sidewalk', 'area', 'indoor', 'busway:left', 'lanes:psv', 'level')
    AK = ('leisure', 'landuse', 'natural', 'amenity', 'water', 'waterway', 'man_made', 'railway', 'sport', 'building', 'aeroway')
    class H(osmium.SimpleHandler):
        def node(self, n):
            t = n.tags
            if ('highway' in t or 'amenity' in t or 'natural' in t or 'railway' in t or 'place' in t or 'tourism' in t or 'shop' in t) and n.location.valid() and P.contains(Point(n.location.lon, n.location.lat)):
                k = {q: t[q] for q in ('highway', 'amenity', 'natural', 'railway', 'place', 'tourism', 'shop', 'name', 'name:zh', 'name:en', 'crossing', 'traffic_signals', 'traffic_signals:direction', 'height', 'direction', 'ref', 'network') if q in t}
                x, z = to_xz(n.location.lat, n.location.lon); nodes.append([n.id, round(float(x), 2), round(float(z), 2), k])
        def way(self, w):
            t = w.tags
            try: c = [(q.lon, q.lat) for q in w.nodes]
            except osmium.InvalidLocationError: return
            if len(c) < 2: return
            if 'highway' in t and HW.match(t['highway']):
                if any(P.contains(Point(*q)) for q in c[::max(1, len(c) // 4)] + [c[-1]]): ways.append([w.id, {k: t[k] for k in KEEP if k in t}, [q.ref for q in w.nodes], xzl(c)])
            elif 'railway' in t and t['railway'] in ('rail', 'light_rail', 'subway'):
                if P.contains(Point(*c[0])) or P.contains(Point(*c[-1])): areas.append([w.id, {k: t[k] for k in KEEP + AK if k in t}, [xzl(c)]])
            elif t.get('natural') in ('coastline', 'cliff') or t.get('barrier') in ('retaining_wall',) or t.get('man_made') in ('pier', 'breakwater'):
                if P.contains(Point(*c[0])): areas.append([w.id, {k: t[k] for k in AK + ('barrier',) if k in t}, [xzl(c)]])
        def area(self, ar):
            t = ar.tags
            if t.get('leisure') in ('park', 'pitch', 'garden', 'track', 'swimming_pool', 'playground', 'golf_course', 'nature_reserve') or t.get('natural') in ('wood', 'grassland', 'scrub', 'water', 'sand', 'beach', 'bare_rock', 'shrubbery', 'heath') or t.get('landuse') in ('grass', 'forest', 'cemetery', 'construction', 'recreation_ground', 'village_green', 'railway', 'industrial', 'commercial', 'retail', 'residential') or t.get('amenity') in ('fuel', 'bus_station', 'school', 'parking', 'ferry_terminal') or 'aeroway' in t:
                for o in ar.outer_rings():
                    c = [(q.lon, q.lat) for q in o]
                    if len(c) > 3 and P.intersects(Polygon(c)): areas.append([ar.orig_id(), {k: t[k] for k in AK + ('name', 'name:zh') if k in t}, [xzl(c)] + [xzl([(q.lon, q.lat) for q in i]) for i in ar.inner_rings(o)]])
    H().apply_file(p, locations=True); log(f'  ways {len(ways)} nodes {len(nodes)} areas {len(areas)}')
    save('osm_ways', ways); save('osm_nodes', nodes); save('osm_areas', areas)

"""
Extract every food-related POI from the Geofabrik Nepal OSM extract.

Scope = "places where you can buy food and eat it", per the product brief:
  amenity: restaurant, fast_food, cafe, bar, pub, food_court, ice_cream,
           biergarten, juice_bar, marketplace
  shop:    bakery, pastry, confectionery, greengrocer, fruit, fruits, sweet

Runs on the GitHub Actions runner (see .github/workflows/build-food-data.yml)
because the pbf download needs open internet. Output: data/food_raw.json,
same row shape as data/osm_raw.json: [osm_id, osm_type, lat, lon, tags].
"""
import osmium, json
from collections import Counter

AMENITY = {'restaurant', 'fast_food', 'cafe', 'bar', 'pub', 'food_court',
           'ice_cream', 'biergarten', 'juice_bar', 'marketplace'}
SHOP = {'bakery', 'pastry', 'confectionery', 'greengrocer', 'fruit', 'fruits', 'sweet'}

TAGS = ('name', 'name:en', 'name:ne', 'cuisine', 'amenity', 'shop',
        'phone', 'contact:phone', 'mobile', 'contact:mobile',
        'email', 'contact:email', 'website', 'contact:website',
        'contact:facebook', 'facebook', 'contact:instagram', 'instagram',
        'opening_hours', 'takeaway', 'delivery', 'drive_through', 'outdoor_seating',
        'internet_access', 'wheelchair', 'diet:vegetarian', 'diet:vegan',
        'operator', 'brand', 'branch', 'description', 'organic', 'capacity',
        'addr:full', 'addr:street', 'addr:housenumber', 'addr:city',
        'addr:district', 'addr:province', 'addr:postcode',
        'image', 'wikidata', 'wikipedia', 'check_date', 'level', 'payment:cash')

rows = []
tagcount = Counter()

def food_type(tags):
    a, s = tags.get('amenity', ''), tags.get('shop', '')
    if a == 'restaurant': return 'restaurant'
    if a == 'fast_food': return 'fast_food'
    if a == 'cafe': return 'cafe'
    if a in ('bar', 'pub', 'biergarten'): return 'bar_pub'
    if a == 'food_court': return 'food_court'
    if a in ('ice_cream', 'juice_bar'): return 'icecream_juice'
    if a == 'marketplace' or s == 'marketplace': return 'marketplace'
    if s in ('bakery', 'pastry', 'confectionery', 'sweet'): return 'bakery_sweets'
    if s in ('greengrocer', 'fruit', 'fruits'): return 'fruit_veg'
    return 'other'

class H(osmium.SimpleHandler):
    def _emit(self, o, lat, lon):
        t = o.tags
        if t.get('amenity') not in AMENITY and t.get('shop') not in SHOP:
            return
        keep = {k: t[k] for k in TAGS if t.get(k)}
        keep['food_type'] = food_type(t)
        rows.append([o.id, 'way' if o.__class__.__name__.startswith('Way') else 'node',
                     round(lat, 7), round(lon, 7), keep])
        for k in keep:
            tagcount[k] += 1
    def node(self, n):
        if n.tags.get('amenity') in AMENITY or n.tags.get('shop') in SHOP:
            self._emit(n, n.location.lat, n.location.lon)
    def way(self, w):
        if w.tags.get('amenity') in AMENITY or w.tags.get('shop') in SHOP:
            try:
                lats = [nd.location.lat for nd in w.nodes if nd.location.valid()]
                lons = [nd.location.lon for nd in w.nodes if nd.location.valid()]
                if lats:
                    self._emit(w, sum(lats) / len(lats), sum(lons) / len(lons))
            except Exception:
                pass

h = H()
h.apply_file('nepal-latest.osm.pbf', locations=True)

stats = []
stats.append(f"total food POIs: {len(rows)}")
stats.append(str(Counter(r[4]['food_type'] for r in rows).most_common()))
stats.append("tag completeness:")
for k, v in tagcount.most_common():
    stats.append(f"  {k:22s} {v}")
print('\n'.join(stats))
json.dump(rows, open('data/food_raw.json', 'w'), ensure_ascii=False)
open('data/food_extract_stats.txt', 'w').write('\n'.join(stats) + '\n')

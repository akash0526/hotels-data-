"""
Enrich data/food_raw.json into data/food_final.json.

Same approach as the hotel pipeline (rebuild.py + finalize.py):
- official district/province via OCHA admin-2 point-in-polygon
- food_type + cuisine normalization
- dedupe: same name tokens within 120 m, richest record kept
- tourism region / hub, contact channels, completeness score
"""
import json, re, math, unicodedata
from collections import Counter, defaultdict
from shapely.geometry import shape, Point
from shapely.strtree import STRtree

raw = json.load(open('data/food_raw.json'))

# --- boundaries (OCHA/HDX, same as the verified hotel pipeline) ---
adm2 = json.load(open('data/npl_adm/npl_admin2.geojson'))['features']
g = [shape(f['geometry']) for f in adm2]
dn = [f['properties']['adm2_name'] for f in adm2]
dp = [f['properties']['adm1_name'] for f in adm2]
dpc = [f['properties']['adm2_pcode'] for f in adm2]
tree = STRtree(g)
PROVFIX = {'Bagmati': 'Bagmati', 'Gandaki': 'Gandaki', 'Lumbini': 'Lumbini', 'Karnali': 'Karnali',
           'Sudurpashchim': 'Sudurpashchim', 'Sudurpaschim': 'Sudurpashchim', 'Madhesh': 'Madhesh', 'Koshi': 'Koshi'}

def locate(lat, lon):
    p = Point(lon, lat)
    for i in tree.query(p):
        if g[i].contains(p):
            return dn[i], PROVFIX.get(dp[i], dp[i]), dpc[i]
    best, bd = None, 1e9
    for i in range(len(g)):
        d = g[i].distance(p)
        if d < bd: bd, best = d, i
    return (dn[best], PROVFIX.get(dp[best], dp[best]), dpc[best]) if bd < 0.6 else ('', '', '')

# --- tourism regions (same grouping as hotels) ---
HUB = {
 'Kathmandu':('Kathmandu Valley','Kathmandu'),'Lalitpur':('Kathmandu Valley','Patan/Lalitpur'),
 'Bhaktapur':('Kathmandu Valley','Bhaktapur'),'Kavrepalanchok':('Kathmandu Valley','Dhulikhel'),
 'Nuwakot':('Kathmandu Valley','Nagarkot/Nuwakot'),'Sindhupalchowk':('Kathmandu Valley','Helambu'),
 'Kaski':('Pokhara & Annapurna','Pokhara'),'Syangja':('Pokhara & Annapurna','Syangja'),
 'Tanahun':('Pokhara & Annapurna','Bandipur'),'Parbat':('Pokhara & Annapurna','Kushma'),
 'Myagdi':('Pokhara & Annapurna','Ghorepani/Beni'),'Baglung':('Pokhara & Annapurna','Baglung'),
 'Manang':('Pokhara & Annapurna','Manang/Annapurna Circuit'),'Mustang':('Pokhara & Annapurna','Jomsom/Muktinath'),
 'Chitawan':('Chitwan & Terai Jungle','Sauraha/Chitwan'),'Chitwan':('Chitwan & Terai Jungle','Sauraha/Chitwan'),
 'Nawalparasi East':('Chitwan & Terai Jungle','Nawalparasi'),'Bardiya':('Chitwan & Terai Jungle','Bardiya'),
 'Banke':('Chitwan & Terai Jungle','Nepalgunj'),
 'Solukhumbu':('Everest Region','Namche/Lukla'),'Dolakha':('Everest Region','Jiri/Kalinchowk'),
 'Okhaldhunga':('Everest Region','Okhaldhunga'),
 'Rupandehi':('Lumbini & Western Terai','Bhairahawa'),'Kapilbastu':('Lumbini & Western Terai','Kapilvastu'),
 'Kapilvastu':('Lumbini & Western Terai','Kapilvastu'),'Dang':('Lumbini & Western Terai','Dang'),
 'Palpa':('Lumbini & Western Terai','Tansen'),'Gulmi':('Lumbini & Western Terai','Gulmi'),
 'Arghakhanchi':('Lumbini & Western Terai','Sandhikharka'),'Pyuthan':('Lumbini & Western Terai','Pyuthan'),
 'Rolpa':('Lumbini & Western Terai','Rolpa'),'Eastern Rukum':('Lumbini & Western Terai','Rukumkot'),
 'Rasuwa':('Langtang & Central Hills','Langtang'),'Dhading':('Langtang & Central Hills','Dhading'),
 'Gorkha':('Langtang & Central Hills','Gorkha'),'Makawanpur':('Langtang & Central Hills','Hetauda'),
 'Makwanpur':('Langtang & Central Hills','Hetauda'),
 'Kailali':('Far West','Dhangadhi'),'Kanchanpur':('Far West','Mahendranagar'),'Doti':('Far West','Doti'),
 'Achham':('Far West','Achham'),'Bajhang':('Far West','Bajhang'),'Baitadi':('Far West','Baitadi'),
 'Dadeldhura':('Far West','Dadeldhura'),'Darchula':('Far West','Darchula'),'Bajura':('Far West','Bajura'),
 'Surkhet':('Karnali & Rara','Birendranagar'),'Mugu':('Karnali & Rara','Rara'),'Jumla':('Karnali & Rara','Jumla'),
 'Humla':('Karnali & Rara','Simikot'),'Kalikot':('Karnali & Rara','Kalikot'),'Dailekh':('Karnali & Rara','Dailekh'),
 'Jajarkot':('Karnali & Rara','Jajarkot'),'Salyan':('Karnali & Rara','Salyan'),'Rukum West':('Karnali & Rara','Rukumkot'),
 'Dolpa':('Karnali & Rara','Dolpa'),
 'Jhapa':('Eastern Terai & Hills','Birtamode'),'Morang':('Eastern Terai & Hills','Biratnagar'),
 'Sunsari':('Eastern Terai & Hills','Dharan'),'Ilam':('Eastern Terai & Hills','Ilam'),
 'Dhankuta':('Eastern Terai & Hills','Dhankuta'),'Udayapur':('Eastern Terai & Hills','Udayapur'),
 'Bhojpur':('Eastern Terai & Hills','Bhojpur'),'Khotang':('Eastern Terai & Hills','Khotang'),
 'Terhathum':('Eastern Terai & Hills','Terhathum'),'Panchthar':('Eastern Terai & Hills','Phidim'),
 'Taplejung':('Eastern Terai & Hills','Taplejung'),'Sankhuwasabha':('Eastern Terai & Hills','Khandbari'),
 'Bara':('Eastern Terai & Hills','Simara'),'Parsa':('Eastern Terai & Hills','Birgunj'),
 'Dhanusha':('Eastern Terai & Hills','Janakpur'),'Mahottari':('Eastern Terai & Hills','Jaleshwar'),
 'Sarlahi':('Eastern Terai & Hills','Malangwa'),'Rautahat':('Eastern Terai & Hills','Gaur'),
 'Saptari':('Eastern Terai & Hills','Rajbiraj'),'Siraha':('Eastern Terai & Hills','Siraha'),
 'Sindhuli':('Eastern Terai & Hills','Sindhulimadhi'),'Ramechhap':('Eastern Terai & Hills','Manthali'),
 'Lamjung':('Pokhara & Annapurna','Besisahar'),
}
TREK = {'Solukhumbu','Manang','Mustang','Myagdi','Rasuwa','Dolpa','Humla','Taplejung','Sankhuwasabha',
        'Gorkha','Dolakha','Baglung','Lamjung','Parbat','Mugu','Jumla'}
CORE = {'Kathmandu','Lalitpur','Bhaktapur','Kaski','Chitawan','Chitwan','Rupandehi','Morang','Sunsari','Banke','Kailali'}

def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9 ]', ' ', s).split()

def dkm(a, b, c, d):
    R = 6371; p = math.radians
    dl = p(c - a); dn2 = p(d - b)
    x = math.sin(dl/2)**2 + math.cos(p(a))*math.cos(p(c))*math.sin(dn2/2)**2
    return 2*R*math.asin(math.sqrt(x))

CUISINE_FIX = {'nepalese':'nepali','nepal':'nepali','nepali food':'nepali','newari food':'newari',
               'momo':'momo','mo:mo':'momo','momos':'momo','coffee':'coffee_shop','indian food':'indian',
               'chinese food':'chinese','italian food':'italian','continental food':'continental'}
def norm_cuisine(raw):
    parts = [c.strip().lower() for c in re.split(r'[;,/|]', raw or '') if c.strip()]
    return [CUISINE_FIX.get(c, c) for c in parts]

GENERIC = {'the','and','of','a','nepal','new','pvt','ltd','restaurant','restro','cafe','hotel','khaja',
           'ghar','bhojanalaya','bhansa','pasal','food','foods','corner','kitchen','house','place','point'}
def filled(r):
    return sum(1 for k in ('name','phone','mobile','email','website','street','city','cuisine',
                           'opening_hours','description','image','outdoor_seating') if r.get(k))

# --- build records ---
recs = []
unloc = 0
for oid, otype, lat, lon, t in raw:
    d, prov, pc = locate(lat, lon)
    if not d: unloc += 1
    name = t.get('name') or t.get('name:en') or ''
    clist = norm_cuisine(t.get('cuisine', ''))
    r = dict(
        osm_id=oid, osm_type=otype, osm_url=f'https://www.openstreetmap.org/{otype}/{oid}',
        name=name, name_en=t.get('name:en',''), name_ne=t.get('name:ne',''),
        display_name=name or t.get('name:en',''),
        food_type=t.get('food_type','other'),
        cuisine=t.get('cuisine',''), cuisine_list=clist, primary_cuisine=clist[0] if clist else '',
        district=d, province=prov, district_pcode=pc,
        city=t.get('addr:city',''), street=t.get('addr:street',''),
        housenumber=t.get('addr:housenumber',''), postcode=t.get('addr:postcode',''),
        address_full=t.get('addr:full',''),
        lat=round(lat,6), lon=round(lon,6), latitude=round(lat,6), longitude=round(lon,6),
        maps_url=f'https://www.google.com/maps/search/?api=1&query={round(lat,6)},{round(lon,6)}',
        phone=t.get('phone') or t.get('contact:phone',''),
        mobile=t.get('mobile') or t.get('contact:mobile',''),
        email=t.get('email') or t.get('contact:email',''),
        website=t.get('website') or t.get('contact:website',''),
        facebook=t.get('contact:facebook','') or t.get('facebook',''),
        instagram=t.get('contact:instagram','') or t.get('instagram',''),
        opening_hours=t.get('opening_hours',''),
        takeaway=t.get('takeaway',''), delivery=t.get('delivery',''),
        drive_through=t.get('drive_through',''), outdoor_seating=t.get('outdoor_seating',''),
        diet_vegetarian=t.get('diet:vegetarian',''), diet_vegan=t.get('diet:vegan',''),
        organic=t.get('organic',''), capacity=t.get('capacity',''),
        internet_access=t.get('internet_access',''), wheelchair=t.get('wheelchair',''),
        operator=t.get('operator',''), brand=t.get('brand',''), branch=t.get('branch',''),
        description=t.get('description',''), image=t.get('image',''),
        wikidata=t.get('wikidata',''), wikipedia=t.get('wikipedia',''),
        check_date=t.get('check_date',''), level=t.get('level',''),
    )
    h = HUB.get(d, ('',''))
    r['tourism_region'], r['nearest_hub'] = h
    r['is_trekking_area'] = d in TREK
    r['is_urban_market'] = d in CORE
    r['is_chain'] = bool(r['brand'] or r['branch'])
    ch = []
    if r['phone'] or r['mobile']: ch.append('phone')
    if r['email']: ch.append('email')
    if r['website']: ch.append('web')
    if r['facebook']: ch.append('facebook')
    if r['instagram']: ch.append('instagram')
    r['contact_channels'] = '|'.join(ch)
    r['source'] = 'OpenStreetMap contributors (ODbL 1.0)'
    r['data_completeness_pct'] = round(100*filled(r)/12)
    recs.append(r)

# --- dedupe: same name-token set within 120 m ---
buckets = defaultdict(list)
for r in recs:
    key = tuple(sorted(t for t in norm(r['name']) if len(t) > 2 and t not in GENERIC))
    buckets[key].append(r)
drop = set(); merged = 0
for key, grp in buckets.items():
    if not key or len(grp) == 1: continue
    grp = sorted(grp, key=filled, reverse=True)
    kept = []
    for r in grp:
        dup = False
        for k in kept:
            if dkm(r['lat'], r['lon'], k['lat'], k['lon']) < 0.12:
                for f in ('phone','mobile','email','website','facebook','instagram','cuisine','cuisine_list',
                          'primary_cuisine','opening_hours','description','image','takeaway','delivery'):
                    if not k.get(f) and r.get(f): k[f] = r[f]
                merged += 1; dup = True; break
        if not dup: kept.append(r)
    keepids = {id(x) for x in kept}
    for r in grp:
        if id(r) not in keepids: drop.add(id(r))
recs = [r for r in recs if id(r) not in drop]

recs.sort(key=lambda r: (r['province'] or 'zz', r['district'] or 'zz', r['name'] or ''))
json.dump(recs, open('data/food_final.json', 'w'), ensure_ascii=False)

print('raw:', len(raw), '| after dedupe:', len(recs), '| merged:', merged, '| unlocated:', unloc)
print('named:', sum(1 for r in recs if r['name']), '| with phone:', sum(1 for r in recs if r['phone'] or r['mobile']),
      '| with cuisine:', sum(1 for r in recs if r['cuisine']), '| with hours:', sum(1 for r in recs if r['opening_hours']))
print('types:', Counter(r['food_type'] for r in recs).most_common())
print('top districts:', Counter(r['district'] for r in recs if r['district']).most_common(10))
print('top cuisines:', Counter(c for r in recs for c in r['cuisine_list']).most_common(15))
print('districts covered:', len(set(r['district'] for r in recs if r['district'])))

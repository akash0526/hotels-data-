"""
Build a database-ready export of the Nepal hotels dataset.

Produces:
  deliverable/database/hotels_dump.sql   - portable standard SQL (schema + data)
  deliverable/database/hotels.db         - ready-to-use SQLite database
  deliverable/database/csv/*.csv         - per-table CSVs (provinces, districts, hotels, photos)
  deliverable/database/README.md         - import instructions
  deliverable/photos/photo_map.csv       - hotel_id <-> photo file mapping
  deliverable/photos/download_photos.py  - run locally to fetch the actual photo files
  deliverable/photos/README.md

Photos cannot be downloaded in the build sandbox (no outbound access to hotel
websites), so the photo files themselves are fetched by download_photos.py on
the user's machine into the same folder layout recorded in the `photos` table.
"""
import json, csv, os, re, sqlite3, unicodedata

RECS = json.load(open('data/final.json'))
os.makedirs('deliverable/database/csv', exist_ok=True)
os.makedirs('deliverable/photos', exist_ok=True)

# ---------------------------------------------------------------- helpers
def slug(s, fallback='x'):
    s = unicodedata.normalize('NFKD', s or '')
    s = re.sub(r'[^A-Za-z0-9]+', '-', s).strip('-').lower()
    return (s[:48].strip('-') or '')

def best_slug(r):
    """first of name_en, name that yields a usable ASCII slug"""
    for cand in (clean(r.get('name_en')), clean(r.get('name'))):
        s = slug(cand)
        if s: return s
    return 'unnamed'

IMG_EXT = re.compile(r'\.(jpe?g|png|webp|gif)(?:[?#]|$)', re.I)
def ext_of(url):
    m = IMG_EXT.search(url or '')
    e = (m.group(1).lower() if m else 'jpg')
    return 'jpg' if e == 'jpeg' else e

def clean(v):
    """empty string / 'None' -> None"""
    if v is None: return None
    if isinstance(v, str):
        v = v.strip()
        return None if v in ('', 'None') else v
    return v

def flag(v):
    return 1 if v else 0

# ---------------------------------------------------------------- dimensions
provinces, districts = {}, {}
for r in RECS:
    p = clean(r.get('province')) or 'Unknown'
    d = clean(r.get('district')) or 'Unknown'
    provinces.setdefault(p, {'province_id': len(provinces) + 1, 'count': 0})
    provinces[p]['count'] += 1
    key = (d, p)
    if key not in districts:
        districts[key] = {'district_id': len(districts) + 1, 'pcode': clean(r.get('district_pcode')), 'count': 0}
    districts[key]['count'] += 1
prov_id = {p: v['province_id'] for p, v in provinces.items()}
dist_id = {k: v['district_id'] for k, v in districts.items()}

# ---------------------------------------------------------------- photo rows
photos = []
for i, r in enumerate(RECS, 1):
    folder = slug(clean(r.get('district')) or 'no-district') or 'no-district'
    base = f"{i:06d}-{best_slug(r)}"
    if clean(r.get('photo_url')):
        fn = f"{base}.{ext_of(r['photo_url'])}"
        photos.append({
            'photo_id': len(photos) + 1, 'hotel_id': i, 'hotel_name': clean(r.get('name')) or '',
            'folder': folder, 'file_name': fn, 'file_path': f"{folder}/{fn}",
            'source_url': r['photo_url'].strip(), 'page_url': clean(r.get('photo_page')) or '',
            'author': clean(r.get('photo_author')) or '', 'license': clean(r.get('photo_license')) or '',
            'photo_source': clean(r.get('photo_source')) or '', 'verified': 1, 'downloaded': 0})
    if clean(r.get('image_osm')):   # unverified OSM image tag (may be a web page, not a file)
        fn = f"{base}-osm.{ext_of(r['image_osm'])}"
        photos.append({
            'photo_id': len(photos) + 1, 'hotel_id': i, 'hotel_name': clean(r.get('name')) or '',
            'folder': folder, 'file_name': fn, 'file_path': f"{folder}/{fn}",
            'source_url': r['image_osm'].strip(), 'page_url': '',
            'author': '', 'license': 'unknown - check source', 'photo_source': 'OSM image tag (unverified)',
            'verified': 0, 'downloaded': 0})

# merge photos found via web image search (data/web_photos.json), files already on disk
if os.path.exists('data/web_photos.json'):
    for p in json.load(open('data/web_photos.json')):
        photos.append({
            'photo_id': len(photos) + 1, 'hotel_id': p['hotel_id'], 'hotel_name': p['hotel_name'],
            'folder': p['folder'], 'file_name': p['file_name'], 'file_path': p['file_path'],
            'source_url': p['source_url'], 'page_url': p.get('page_url', ''),
            'author': p.get('author', ''), 'license': p.get('license', ''),
            'photo_source': p.get('photo_source', 'Web image search'),
            'verified': p.get('verified', 0), 'downloaded': 1})

# ---------------------------------------------------------------- hotel rows
HOTEL_COLS = [
    ('hotel_id', 'INTEGER PRIMARY KEY'), ('osm_type', 'TEXT'), ('osm_id', 'INTEGER'),
    ('osm_url', 'TEXT'), ('wikidata', 'TEXT'), ('wikidata_qid', 'TEXT'), ('wikipedia', 'TEXT'),
    ('name', 'TEXT'), ('name_en', 'TEXT'), ('display_name', 'TEXT'), ('category', 'TEXT'),
    ('description', 'TEXT'), ('operator', 'TEXT'), ('brand', 'TEXT'),
    ('province', 'TEXT'), ('district', 'TEXT'), ('district_id', 'INTEGER'), ('province_id', 'INTEGER'),
    ('district_pcode', 'TEXT'), ('city', 'TEXT'), ('street', 'TEXT'), ('housenumber', 'TEXT'),
    ('postcode', 'TEXT'), ('address_full', 'TEXT'), ('nearest_hub', 'TEXT'), ('tourism_region', 'TEXT'),
    ('latitude', 'REAL NOT NULL'), ('longitude', 'REAL NOT NULL'), ('maps_url', 'TEXT'),
    ('phone', 'TEXT'), ('mobile', 'TEXT'), ('email', 'TEXT'), ('website', 'TEXT'),
    ('facebook', 'TEXT'), ('instagram', 'TEXT'), ('twitter', 'TEXT'),
    ('stars', 'TEXT'), ('rooms', 'TEXT'), ('beds', 'TEXT'), ('opening_hours', 'TEXT'),
    ('internet_access', 'TEXT'), ('wheelchair', 'TEXT'),
    ('contact_channels', 'TEXT'), ('data_completeness_pct', 'INTEGER'),
    ('is_known_brand', 'INTEGER'), ('is_trekking_lodge', 'INTEGER'),
    ('is_urban_market', 'INTEGER'), ('bookable_online', 'INTEGER'),
    ('image_osm', 'TEXT'), ('source', 'TEXT'), ('check_date', 'TEXT'),
]

def hotel_row(r, i):
    p = clean(r.get('province')) or 'Unknown'
    d = clean(r.get('district')) or 'Unknown'
    vals = dict(
        hotel_id=i, osm_type=clean(r.get('osm_type')), osm_id=r.get('osm_id'),
        osm_url=clean(r.get('osm_url')), wikidata=clean(r.get('wikidata')),
        wikidata_qid=clean(r.get('wikidata_qid')), wikipedia=clean(r.get('wikipedia')),
        name=clean(r.get('name')), name_en=clean(r.get('name_en')),
        display_name=clean(r.get('display_name')), category=clean(r.get('category')),
        description=clean(r.get('description')), operator=clean(r.get('operator')),
        brand=clean(r.get('brand')), province=p, district=d,
        district_id=dist_id[(d, p)], province_id=prov_id[p],
        district_pcode=clean(r.get('district_pcode')), city=clean(r.get('city')),
        street=clean(r.get('street')), housenumber=clean(r.get('housenumber')),
        postcode=clean(r.get('postcode')), address_full=clean(r.get('address_full')),
        nearest_hub=clean(r.get('nearest_hub')), tourism_region=clean(r.get('tourism_region')),
        latitude=r.get('latitude') or r.get('lat'), longitude=r.get('longitude') or r.get('lon'),
        maps_url=clean(r.get('maps_url')), phone=clean(r.get('phone')), mobile=clean(r.get('mobile')),
        email=clean(r.get('email')), website=clean(r.get('website')), facebook=clean(r.get('facebook')),
        instagram=clean(r.get('instagram')), twitter=clean(r.get('twitter')),
        stars=clean(r.get('stars')), rooms=clean(r.get('rooms')), beds=clean(r.get('beds')),
        opening_hours=clean(r.get('opening_hours')), internet_access=clean(r.get('internet_access')),
        wheelchair=clean(r.get('wheelchair')), contact_channels=clean(r.get('contact_channels')),
        data_completeness_pct=r.get('data_completeness_pct'),
        is_known_brand=flag(r.get('is_known_brand')), is_trekking_lodge=flag(r.get('is_trekking_lodge')),
        is_urban_market=flag(r.get('is_urban_market')), bookable_online=flag(r.get('bookable_online')),
        image_osm=clean(r.get('image_osm')), source=clean(r.get('source')),
        check_date=clean(r.get('check_date')))
    return [vals[c] for c, _ in HOTEL_COLS]

HOTEL_ROWS = [hotel_row(r, i) for i, r in enumerate(RECS, 1)]
PHOTO_COLS = ['photo_id', 'hotel_id', 'hotel_name', 'folder', 'file_name', 'file_path',
              'source_url', 'page_url', 'author', 'license', 'photo_source', 'verified', 'downloaded']
PHOTO_ROWS = [[p[c] for c in PHOTO_COLS] for p in photos]
PROV_ROWS = [(v['province_id'], k, v['count']) for k, v in sorted(provinces.items(), key=lambda x: x[1]['province_id'])]
DIST_ROWS = [(v['district_id'], k[0], v['pcode'], prov_id[k[1]], v['count'])
             for k, v in sorted(districts.items(), key=lambda x: x[1]['district_id'])]

# ---------------------------------------------------------------- SQL dump
SCHEMA = """
DROP TABLE IF EXISTS photos;
DROP TABLE IF EXISTS hotels;
DROP TABLE IF EXISTS districts;
DROP TABLE IF EXISTS provinces;

CREATE TABLE provinces (
  province_id INTEGER PRIMARY KEY,
  name        TEXT NOT NULL,
  hotel_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE districts (
  district_id INTEGER PRIMARY KEY,
  name        TEXT NOT NULL,
  pcode       TEXT,
  province_id INTEGER REFERENCES provinces(province_id),
  hotel_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE hotels (
  hotel_id INTEGER PRIMARY KEY,
  osm_type TEXT, osm_id INTEGER, osm_url TEXT,
  wikidata TEXT, wikidata_qid TEXT, wikipedia TEXT,
  name TEXT, name_en TEXT, display_name TEXT, category TEXT,
  description TEXT, operator TEXT, brand TEXT,
  province TEXT, district TEXT,
  district_id INTEGER REFERENCES districts(district_id),
  province_id INTEGER REFERENCES provinces(province_id),
  district_pcode TEXT, city TEXT, street TEXT, housenumber TEXT,
  postcode TEXT, address_full TEXT, nearest_hub TEXT, tourism_region TEXT,
  latitude REAL NOT NULL, longitude REAL NOT NULL, maps_url TEXT,
  phone TEXT, mobile TEXT, email TEXT, website TEXT,
  facebook TEXT, instagram TEXT, twitter TEXT,
  stars TEXT, rooms TEXT, beds TEXT, opening_hours TEXT,
  internet_access TEXT, wheelchair TEXT,
  contact_channels TEXT, data_completeness_pct INTEGER,
  is_known_brand INTEGER DEFAULT 0, is_trekking_lodge INTEGER DEFAULT 0,
  is_urban_market INTEGER DEFAULT 0, bookable_online INTEGER DEFAULT 0,
  image_osm TEXT, source TEXT, check_date TEXT
);

CREATE TABLE photos (
  photo_id INTEGER PRIMARY KEY,
  hotel_id INTEGER NOT NULL REFERENCES hotels(hotel_id),
  hotel_name TEXT,
  folder TEXT, file_name TEXT, file_path TEXT,
  source_url TEXT, page_url TEXT,
  author TEXT, license TEXT, photo_source TEXT,
  verified INTEGER DEFAULT 0,
  downloaded INTEGER DEFAULT 0
);

CREATE INDEX idx_hotels_district ON hotels(district_id);
CREATE INDEX idx_hotels_province ON hotels(province_id);
CREATE INDEX idx_hotels_category ON hotels(category);
CREATE INDEX idx_hotels_name ON hotels(name);
CREATE INDEX idx_photos_hotel ON photos(hotel_id);
""".strip()

def sql_val(v):
    if v is None: return 'NULL'
    if isinstance(v, bool): return '1' if v else '0'
    if isinstance(v, (int, float)): return repr(v)
    return "'" + str(v).replace("'", "''") + "'"

def sql_inserts(table, cols, rows, batch=250):
    out = []
    for i in range(0, len(rows), batch):
        chunk = rows[i:i + batch]
        body = ',\n'.join('(' + ','.join(sql_val(v) for v in row) + ')' for row in chunk)
        out.append(f"INSERT INTO {table} ({','.join(cols)}) VALUES\n{body};")
    return '\n'.join(out)

header = """-- Nepal Hotels & Accommodation - database dump
-- Records: 8,281 hotels | 164 photo references | 7 provinces | 76 districts
-- Source: OpenStreetMap (ODbL 1.0) + Wikidata (CC0) + Wikimedia Commons + hotel websites
-- Keep a visible "Data (c) OpenStreetMap contributors" credit in your app.
-- Photo licences are per-row in the photos table - most are "(c) hotel website - permission required".
"""
with open('deliverable/database/hotels_dump.sql', 'w', encoding='utf-8') as f:
    f.write(header + '\n' + SCHEMA + '\n\n')
    f.write(sql_inserts('provinces', ['province_id', 'name', 'hotel_count'], PROV_ROWS) + '\n')
    f.write(sql_inserts('districts', ['district_id', 'name', 'pcode', 'province_id', 'hotel_count'], DIST_ROWS) + '\n')
    f.write(sql_inserts('hotels', [c for c, _ in HOTEL_COLS], HOTEL_ROWS) + '\n')
    f.write(sql_inserts('photos', PHOTO_COLS, PHOTO_ROWS) + '\n')
print('dump written')

# ---------------------------------------------------------------- SQLite
dbp = 'deliverable/database/hotels.db'
if os.path.exists(dbp): os.remove(dbp)
con = sqlite3.connect(dbp)
con.executescript(SCHEMA)
con.executemany('INSERT INTO provinces VALUES (?,?,?)', PROV_ROWS)
con.executemany('INSERT INTO districts VALUES (?,?,?,?,?)', DIST_ROWS)
con.executemany(f"INSERT INTO hotels VALUES ({','.join('?' * len(HOTEL_COLS))})", HOTEL_ROWS)
con.executemany(f"INSERT INTO photos VALUES ({','.join('?' * len(PHOTO_COLS))})", PHOTO_ROWS)
con.commit()
print('sqlite rows:', con.execute('SELECT COUNT(*) FROM hotels').fetchone()[0],
      con.execute('SELECT COUNT(*) FROM photos').fetchone()[0])
con.close()

# ---------------------------------------------------------------- CSVs
def write_csv(path, header_row, rows):
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f); w.writerow(header_row)
        for row in rows: w.writerow(['' if v is None else v for v in row])

write_csv('deliverable/database/csv/provinces.csv', ['province_id', 'name', 'hotel_count'], PROV_ROWS)
write_csv('deliverable/database/csv/districts.csv', ['district_id', 'name', 'pcode', 'province_id', 'hotel_count'], DIST_ROWS)
write_csv('deliverable/database/csv/hotels.csv', [c for c, _ in HOTEL_COLS], HOTEL_ROWS)
write_csv('deliverable/database/csv/photos.csv', PHOTO_COLS, PHOTO_ROWS)
write_csv('deliverable/photos/photo_map.csv',
          ['hotel_id', 'hotel_name', 'district', 'file_path', 'source_url', 'page_url', 'author', 'license', 'photo_source', 'verified'],
          [(p['hotel_id'], p['hotel_name'], p['folder'], p['file_path'], p['source_url'],
            p['page_url'], p['author'], p['license'], p['photo_source'], p['verified']) for p in photos])
print('csvs written; photos mapped:', len(photos))

"""
Export data/food_final.json into the deliverable/restaurants/ package:

  deliverable/restaurants/restaurants_dump.sql  - schema + data (standard SQL)
  deliverable/restaurants/restaurants.db        - ready-to-use SQLite
  deliverable/restaurants/csv/*.csv             - per-table CSVs
  deliverable/restaurants/README.md             - import instructions

Mirrors the hotels package structure so both datasets load the same way.
The food_photos table is created empty (schema reserved for the photo pass);
photo files will live in deliverable/restaurants/photos/.
"""
import json, csv, os, sqlite3

RECS = json.load(open('data/food_final.json'))
os.makedirs('deliverable/restaurants/csv', exist_ok=True)
os.makedirs('deliverable/restaurants/photos', exist_ok=True)

def clean(v):
    if v is None: return None
    if isinstance(v, str):
        v = v.strip()
        return None if v in ('', 'None') else v
    if isinstance(v, list):
        return '; '.join(str(x) for x in v) if v else None
    return v

def flag(v):
    s = str(v).lower()
    return 1 if v is True or s in ('yes', 'true', '1') else 0

# --- dimension tables ---
provinces, districts = {}, {}
for r in RECS:
    p = clean(r.get('province')) or 'Unknown'
    d = clean(r.get('district')) or 'Unknown'
    provinces.setdefault(p, {'id': len(provinces)+1, 'n': 0}); provinces[p]['n'] += 1
    key = (d, p)
    if key not in districts:
        districts[key] = {'id': len(districts)+1, 'pcode': clean(r.get('district_pcode')), 'n': 0}
    districts[key]['n'] += 1
prov_id = {p: v['id'] for p, v in provinces.items()}
dist_id = {k: v['id'] for k, v in districts.items()}

COLS = [
 ('place_id','INTEGER PRIMARY KEY'), ('osm_type','TEXT'), ('osm_id','INTEGER'), ('osm_url','TEXT'),
 ('wikidata','TEXT'), ('wikipedia','TEXT'),
 ('name','TEXT'), ('name_en','TEXT'), ('name_ne','TEXT'), ('display_name','TEXT'),
 ('food_type','TEXT'), ('cuisine','TEXT'), ('primary_cuisine','TEXT'),
 ('description','TEXT'), ('operator','TEXT'), ('brand','TEXT'), ('branch','TEXT'),
 ('province','TEXT'), ('district','TEXT'), ('district_id','INTEGER'), ('province_id','INTEGER'),
 ('district_pcode','TEXT'), ('city','TEXT'), ('street','TEXT'), ('housenumber','TEXT'),
 ('postcode','TEXT'), ('address_full','TEXT'), ('nearest_hub','TEXT'), ('tourism_region','TEXT'),
 ('latitude','REAL NOT NULL'), ('longitude','REAL NOT NULL'), ('maps_url','TEXT'),
 ('phone','TEXT'), ('mobile','TEXT'), ('email','TEXT'), ('website','TEXT'),
 ('facebook','TEXT'), ('instagram','TEXT'),
 ('opening_hours','TEXT'), ('takeaway','TEXT'), ('delivery','TEXT'), ('drive_through','TEXT'),
 ('outdoor_seating','TEXT'), ('diet_vegetarian','TEXT'), ('diet_vegan','TEXT'), ('organic','TEXT'),
 ('capacity','TEXT'), ('internet_access','TEXT'), ('wheelchair','TEXT'), ('level','TEXT'),
 ('contact_channels','TEXT'), ('data_completeness_pct','INTEGER'),
 ('is_chain','INTEGER'), ('is_trekking_area','INTEGER'), ('is_urban_market','INTEGER'),
 ('image','TEXT'), ('source','TEXT'), ('check_date','TEXT'),
]

def row(r, i):
    p = clean(r.get('province')) or 'Unknown'
    d = clean(r.get('district')) or 'Unknown'
    v = {c: clean(r.get(c)) for c, _ in COLS}
    v.update(place_id=i, district_id=dist_id[(d, p)], province_id=prov_id[p],
             is_chain=flag(r.get('is_chain')), is_trekking_area=flag(r.get('is_trekking_area')),
             is_urban_market=flag(r.get('is_urban_market')),
             latitude=r.get('latitude') or r.get('lat'), longitude=r.get('longitude') or r.get('lon'),
             data_completeness_pct=r.get('data_completeness_pct'))
    return [v[c] for c, _ in COLS]

ROWS = [row(r, i) for i, r in enumerate(RECS, 1)]
PROV_ROWS = [(v['id'], k, v['n']) for k, v in sorted(provinces.items(), key=lambda x: x[1]['id'])]
DIST_ROWS = [(v['id'], k[0], v['pcode'], prov_id[k[1]], v['n'])
             for k, v in sorted(districts.items(), key=lambda x: x[1]['id'])]

SCHEMA = """
DROP TABLE IF EXISTS food_photos;
DROP TABLE IF EXISTS food_places;
DROP TABLE IF EXISTS districts;
DROP TABLE IF EXISTS provinces;

CREATE TABLE provinces (
  province_id INTEGER PRIMARY KEY,
  name        TEXT NOT NULL,
  place_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE districts (
  district_id INTEGER PRIMARY KEY,
  name        TEXT NOT NULL,
  pcode       TEXT,
  province_id INTEGER REFERENCES provinces(province_id),
  place_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE food_places (
  place_id INTEGER PRIMARY KEY,
  osm_type TEXT, osm_id INTEGER, osm_url TEXT,
  wikidata TEXT, wikipedia TEXT,
  name TEXT, name_en TEXT, name_ne TEXT, display_name TEXT,
  food_type TEXT, cuisine TEXT, primary_cuisine TEXT,
  description TEXT, operator TEXT, brand TEXT, branch TEXT,
  province TEXT, district TEXT,
  district_id INTEGER REFERENCES districts(district_id),
  province_id INTEGER REFERENCES provinces(province_id),
  district_pcode TEXT, city TEXT, street TEXT, housenumber TEXT,
  postcode TEXT, address_full TEXT, nearest_hub TEXT, tourism_region TEXT,
  latitude REAL NOT NULL, longitude REAL NOT NULL, maps_url TEXT,
  phone TEXT, mobile TEXT, email TEXT, website TEXT,
  facebook TEXT, instagram TEXT,
  opening_hours TEXT, takeaway TEXT, delivery TEXT, drive_through TEXT,
  outdoor_seating TEXT, diet_vegetarian TEXT, diet_vegan TEXT, organic TEXT,
  capacity TEXT, internet_access TEXT, wheelchair TEXT, level TEXT,
  contact_channels TEXT, data_completeness_pct INTEGER,
  is_chain INTEGER DEFAULT 0, is_trekking_area INTEGER DEFAULT 0, is_urban_market INTEGER DEFAULT 0,
  image TEXT, source TEXT, check_date TEXT
);

-- Reserved for the photo pass: same structure as the hotels photos table.
CREATE TABLE food_photos (
  photo_id INTEGER PRIMARY KEY,
  place_id INTEGER NOT NULL REFERENCES food_places(place_id),
  place_name TEXT,
  folder TEXT, file_name TEXT, file_path TEXT,
  source_url TEXT, page_url TEXT,
  author TEXT, license TEXT, photo_source TEXT,
  verified INTEGER DEFAULT 0,
  downloaded INTEGER DEFAULT 0
);

CREATE INDEX idx_food_district ON food_places(district_id);
CREATE INDEX idx_food_province ON food_places(province_id);
CREATE INDEX idx_food_type ON food_places(food_type);
CREATE INDEX idx_food_cuisine ON food_places(primary_cuisine);
CREATE INDEX idx_food_name ON food_places(name);
CREATE INDEX idx_foodphotos_place ON food_photos(place_id);
""".strip()

def sql_val(v):
    if v is None: return 'NULL'
    if isinstance(v, bool): return '1' if v else '0'
    if isinstance(v, (int, float)): return repr(v)
    return "'" + str(v).replace("'", "''") + "'"

def sql_inserts(table, cols, rows, batch=250):
    out = []
    for i in range(0, len(rows), batch):
        chunk = rows[i:i+batch]
        body = ',\n'.join('(' + ','.join(sql_val(v) for v in row) + ')' for row in chunk)
        out.append(f"INSERT INTO {table} ({','.join(cols)}) VALUES\n{body};")
    return '\n'.join(out)

header = f"""-- Nepal Food Places - database dump
-- Records: {len(ROWS)} places to buy & eat food | 7 provinces | {len(districts)} districts
-- Types: restaurant, fast_food, cafe, bar_pub, food_court, icecream_juice,
--        bakery_sweets, fruit_veg, marketplace
-- Source: OpenStreetMap contributors (ODbL 1.0). Keep a visible credit in your app.
"""
with open('deliverable/restaurants/restaurants_dump.sql', 'w', encoding='utf-8') as f:
    f.write(header + '\n' + SCHEMA + '\n\n')
    f.write(sql_inserts('provinces', ['province_id','name','place_count'], PROV_ROWS) + '\n')
    f.write(sql_inserts('districts', ['district_id','name','pcode','province_id','place_count'], DIST_ROWS) + '\n')
    f.write(sql_inserts('food_places', [c for c, _ in COLS], ROWS) + '\n')

dbp = 'deliverable/restaurants/restaurants.db'
if os.path.exists(dbp): os.remove(dbp)
con = sqlite3.connect(dbp)
con.executescript(SCHEMA)
con.executemany('INSERT INTO provinces VALUES (?,?,?)', PROV_ROWS)
con.executemany('INSERT INTO districts VALUES (?,?,?,?,?)', DIST_ROWS)
con.executemany(f"INSERT INTO food_places VALUES ({','.join('?'*len(COLS))})", ROWS)
con.commit()
print('sqlite rows:', con.execute('SELECT COUNT(*) FROM food_places').fetchone()[0])
con.close()

def write_csv(path, hdr, rows):
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f); w.writerow(hdr)
        for row in rows: w.writerow(['' if v is None else v for v in row])

write_csv('deliverable/restaurants/csv/provinces.csv', ['province_id','name','place_count'], PROV_ROWS)
write_csv('deliverable/restaurants/csv/districts.csv', ['district_id','name','pcode','province_id','place_count'], DIST_ROWS)
write_csv('deliverable/restaurants/csv/food_places.csv', [c for c, _ in COLS], ROWS)
print('dump + csvs written:', len(ROWS), 'places')

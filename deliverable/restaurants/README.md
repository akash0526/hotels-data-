# Nepal Food Places — database export

**13,098 places to buy & eat food across Nepal** — all 77 districts, every record with GPS.
Extracted from OpenStreetMap (Geofabrik Nepal, December 2026), enriched with official
OCHA district/province boundaries, deduplicated, same schema style as the hotels package.

## Files

| File | Use it for |
|---|---|
| `restaurants_dump.sql` | MySQL / MariaDB / PostgreSQL — schema + all data in one file |
| `restaurants.db` | SQLite — zero setup |
| `csv/food_places.csv` | 13,098 rows, one per place |
| `csv/districts.csv`, `csv/provinces.csv` | Lookup tables with per-area place counts |
| `photos/` | Reserved for the photo pass (same layout as the hotels photos) |

## What's inside

| Food type | Count |
|---|---|
| restaurant | 7,691 |
| cafe | 2,044 |
| fast_food | 1,256 |
| bakery_sweets | 891 |
| fruit_veg | 483 |
| marketplace | 358 |
| bar_pub | 250 |
| food_court | 89 |
| icecream_juice | 36 |

Coverage: named 11,626 (89%) · phone/mobile 2,208 · cuisine tagged 1,238 · opening hours 1,079.
Top cuisines: regional, coffee_shop, local, asian, indian, burger, chicken, tea, chinese,
breakfast, pizza, sandwich, noodles, curry, cake. Diet tags: `diet_vegetarian` / `diet_vegan`.

## Schema (4 tables)

```
provinces    (province_id PK, name, place_count)
districts    (district_id PK, name, pcode, province_id FK, place_count)
food_places  (place_id PK 1..13098, ... 55 columns ..., district_id FK, province_id FK)
food_photos  (empty for now — reserved; same shape as the hotels photos table)
```

Join on `food_places.place_id`; filter by `food_type`, `primary_cuisine`,
`is_urban_market`, `is_trekking_area`, `takeaway`, `delivery`, `outdoor_seating`.

## Import

```bash
mysql --default-character-set=utf8mb4 -u USER -p YOURDB < restaurants_dump.sql   # MySQL/MariaDB
psql -d YOURDB -f restaurants_dump.sql                                            # PostgreSQL
sqlite3 restaurants.db "SELECT name, phone FROM food_places WHERE district='Kaski' LIMIT 5;"
```

## Example queries

```sql
-- vegetarian-friendly restaurants in Kathmandu
SELECT name, cuisine, phone FROM food_places
WHERE district='Kathmandu' AND diet_vegetarian IN ('yes','only');

-- fruit & veg sellers and markets in the Eastern Terai
SELECT name, food_type, nearest_hub FROM food_places
WHERE food_type IN ('fruit_veg','marketplace') AND tourism_region='Eastern Terai & Hills';

-- cafes with wifi
SELECT name, district FROM food_places WHERE food_type='cafe' AND internet_access IS NOT NULL;
```

## Honest gaps

- **Cuisine is tagged on only ~9%** — treat `primary_cuisine` as a bonus, not a filter you can rely on.
- Phones exist for ~17%. The claim-your-listing flow matters here too.
- Individual fruit *carts* are barely mapped in OSM; what you get are permanent greengrocers
  and marketplaces (Asan, Kalimati, etc.).
- Some OSM `restaurant` POIs in Nepal are named "... Hotel" but are eateries, not hotels —
  that's local usage, not a data error.

## Attribution

Data © OpenStreetMap contributors, ODbL 1.0. Boundaries: OCHA/HDX (public domain).
Keep a visible "Data © OpenStreetMap contributors" credit in your app.

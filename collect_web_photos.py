#!/usr/bin/env python3
"""
File web-search photo picks into deliverable/photos/ and record them in
data/web_photos.json. Usage:

    python3 collect_web_photos.py picks.json

picks.json: [{"osm_id": "...", "file_path": "image-search/xxx.jpg",
              "source_url": "https://page-where-found", "title": "..."}]

The image file is copied to deliverable/photos/<district>/<hotelid>-<slug>.<ext>,
matching the naming convention used by the original photo set.
"""
import json, os, shutil, sys

IDX = json.load(open('data/hotel_index.json'))
OUT = 'deliverable/photos'
DB = 'data/web_photos.json'

picks = json.load(open(sys.argv[1]))
web = json.load(open(DB)) if os.path.exists(DB) else []
seen_osm = {str(p['osm_id']) for p in web}

added = skipped = 0
for p in picks:
    osm_id = str(p['osm_id'])
    if osm_id in seen_osm:
        skipped += 1
        continue
    meta = IDX.get(osm_id)
    if not meta:
        print(f'  !! unknown osm_id {osm_id}'); continue
    src = p['file_path']
    if not os.path.exists(src):
        print(f'  !! missing file {src}'); continue
    ext = os.path.splitext(src)[1].lower() or '.jpg'
    if ext not in ('.jpg', '.jpeg', '.png', '.webp'): ext = '.jpg'
    fn = f"{meta['hotel_id']:06d}-{meta['slug']}{ext}"
    rel = f"{meta['folder']}/{fn}"
    dest = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.copyfile(src, dest)
    web.append({
        'osm_id': osm_id, 'hotel_id': meta['hotel_id'], 'hotel_name': meta['name'],
        'folder': meta['folder'], 'file_name': fn, 'file_path': rel,
        'source_url': p.get('source_url', ''), 'page_url': p.get('source_url', ''),
        'author': '', 'license': 'unknown - verify before publishing',
        'photo_source': 'Web image search', 'verified': 0, 'downloaded': 1,
        'title': p.get('title', '')})
    seen_osm.add(osm_id)
    added += 1
    print(f"  + {rel}  <- {p.get('source_url','')[:60]}")

json.dump(web, open(DB, 'w'), ensure_ascii=False, indent=1)
print(f'added={added} skipped_dupes={skipped} total_web_photos={len(web)}')

# Photos — how to get the actual image files

The database export references **164 photos** (158 verified hotel photos + 6 unverified
OSM image links). The image files themselves are NOT in this folder yet — the build
environment has no outbound access to hotel websites, so download them on your machine:

```bash
cd photos
python3 download_photos.py            # downloads everything (a few minutes)
python3 download_photos.py --limit 5  # optional: test run with 5 files first
```

No dependencies — standard Python 3 only.

## What you get

```
photos/
├── photo_map.csv              ← hotel_id ↔ file ↔ source URL ↔ licence (master mapping)
├── download_photos.py         ← the downloader (resume-safe, re-runnable)
├── download_report.csv        ← created after a run: ok/failed per photo
├── kathmandu/
│   ├── 000001-shangri-la-boutique-hotel.jpg
│   └── ...
├── kaski/
│   └── 000003-hotel-crown-himalayas.jpg
└── ... one folder per district
```

File names are `HOTELID-hotel-name-slug.ext`, so every file maps 1:1 to
`photos.hotel_id` / `hotels.hotel_id` in the database export, and `file_path`
(relative path like `kathmandu/000001-shangri-la-boutique-hotel.jpg`) is exactly
what's stored in the `photos` table.

## Moving them to a different location

Upload the district folders anywhere (your server, S3, CDN…). Then either:

- store a base URL in your app config and serve `BASE_URL + file_path`, or
- run one UPDATE: `UPDATE photos SET file_path = 'https://cdn.example.com/photos/' || file_path;`
  (MySQL: use `CONCAT()` instead of `||`.)

## Notes

- The downloader verifies each response is a real image (Content-Type + size check),
  skips files already downloaded, and retries failed ones once.
- Expect a handful of failures — hotel websites die or change. `photo_map.csv` has a
  `page_url` column (the page the image came from) for manual grabs.
- **Licences**: see the `license` column. Most are `© hotel website – permission required`
  — get written consent (or use a link-back agreement) before showing them publicly.
  The 5 Wikimedia Commons photos carry free licences with their attribution in
  `author` / `license`.
- Only 164 of 8,281 hotels have photos — that's all that exists in open data. The
  `output/README.md` in the repo root lists options for closing that gap
  (claim-your-listing flow, Google Places, etc.).

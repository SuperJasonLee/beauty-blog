# Weight-Loss + Medical-Aesthetics News Pipeline

A Python pipeline that uses `ego-browser` to crawl the latest weight-loss + medical-aesthetics news,
downloads license-permitted images, and emits bilingual (zh-cn + en) deep-analysis posts into
`content/{zh-cn,en}/posts/weight-loss-aesthetics-deep-analysis-*.md`.

This pipeline mirrors the structure of `scripts/crawl-eye-surgery-news/` and is **not** wired
into `scripts/daily-publish/daily-publish.sh` — invoke it manually:

```bash
cd scripts/crawl-weight-loss-aesthetics-news
python3 run.py
# or from project root:
npm run crawl:weight-loss-aesthetics
```

## Stages

1. **crawler.py** — calls `ego-browser` against three sources (PubMed, Zhihu, Google web) and saves
   the merged article list to `data/crawled/weight-loss-aesthetics-news/articles-YYYYMMDD_HHMMSS.json`.
2. **image_downloader.py** — picks 3–5 images, enforces the permitted-license whitelist
   (CC0/CC-BY/CC-BY-SA/Unsplash/Pexels/Pixabay), falls back to `ego-browser` search
   when source candidates are rejected, resizes to ≤ 1600 px longest
   edge and ≤ 300 KB, and appends a row to `static/images/CREDITS.md`.
3. **post_generator.py** — emits the deep-analysis zh-cn and en posts in
   `content/{zh-cn,en}/posts/weight-loss-aesthetics-deep-analysis-2026-06.md` with
   `draft: true`. Editor reviews and flips to `draft: false` after audit.

## Output paths

- Crawled data: `data/crawled/weight-loss-aesthetics-news/articles-*.json`
- Dedup file: `data/crawled/weight-loss-aesthetics-news/crawled_urls.json`
- Images: `static/images/posts/weight-loss-aesthetics-2026-06/`
- Posts: `content/zh-cn/posts/weight-loss-aesthetics-deep-analysis-2026-06.md`
- Posts: `content/en/posts/weight-loss-aesthetics-deep-analysis-2026-06.md`

## Deps

```
pip install -r requirements.txt
```

## Notes

- The pipeline **never** overrides an existing `featuredImage` or silently copies a sibling
  cover. The image downloader enforces the licensed-source whitelist; if no candidate passes,
  the run aborts with a clear error rather than fabricating attribution.
- For SEO + GEO meta pattern applied to the generated posts, see `docs/seo-geo-meta.md`.
- After the post is published (`draft: false`), the JSON-LD `Article` + `FAQPage` payload is
  injected automatically by the `layouts/partials/seo-geo-schema.html` partial wired in via
  `layouts/_default/single.html`.

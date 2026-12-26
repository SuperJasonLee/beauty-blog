---
name: medical-aesthetics-deep-analysis
description: "Use when the user asks to create a deep-analysis bilingual (zh-cn + en) Hugo post with crawled news, curated images, and SEO/GEO schema for ANY medical-aesthetics topic. The user specifies the category (e.g. weight loss, eye surgery, injectables). Requires a Hugo PaperMod project with audit scripts at scripts/audit-posts.py and a docs/seo-geo-meta.md pattern."
---

# Medical-Aesthetics Deep Analysis Publish Pipeline

A 3-stage Python pipeline that crawls latest news via `ego-browser`, downloads license-permitted images, and generates a bilingual (zh-cn + en) Hugo post with the SEO+GEO pattern — for ANY medical-aesthetics category the user specifies.

## When to Use

User says: "写一篇关于 [X] 的深度分析文章" or "create a deep-analysis post about [topic]"
- [X] = any medical-aesthetics category: weight loss, eye surgery, injectables, rhinoplasty, breast augmentation, etc.
- Output: bilingual post with footnoted academic + community + industry sources
- Pipeline: crawl → download → generate → audit

## When NOT to Use

- Daily news roundup → use `scripts/daily-publish/` instead
- User just wants a simple article without crawling → write directly
- User provides all data already → skip crawl stage

## Workflow

### Step 0: Ask user for the category

```
Topic: [what the user wants to write about]
Slug: [kebab-case topic name, e.g. weight-loss-aesthetics-deep-analysis-2026-06]
Image dir: [e.g. weight-loss-aesthetics-2026-06]
```

### Step 1: Adapt the crawler

Copy `scripts/crawler.py` from this skill to the project as `scripts/crawl-<topic>-news/crawler.py`. Update:

- `SOURCES` — replace search queries with topic-specific ones for PubMed, Zhihu, Google
- `DATA_DIR` — `data/crawled/<topic>-news/`
- `DEDUP_FILE` — same path

```python
# Example adaptation for "injectables" topic:
SOURCES = [
    {"name": "pubmed", "url": "https://pubmed.ncbi.nlm.nih.gov/?term=botox+facial+aesthetics+2026"},
    {"name": "zhihu",  "url": "https://www.zhihu.com/search?type=content&q=注射+医美+肉毒素+玻尿酸+2026"},
    {"name": "google", "url": "https://www.google.com/search?q=injectable+aesthetic+medicine+news+2026&num=15"},
]
```

Run `python3 scripts/crawl-<topic>-news/crawler.py` to verify it fetches results. Results saved to `data/crawled/<topic>-news/`.

### Step 2: Curate & download images

Copy `scripts/image_downloader.py` from this skill. Update:

- `IMAGES_DIR` — `static/images/posts/<image-dir>/`
- `CURATED_CANDIDATES` — replace with Pexels search results for the topic (get them via `ego-browser` browsing `https://www.pexels.com/search/<keywords>/`)
- `PERMITTED_LICENSE_MARKERS` — keep as-is (whitelist applies to all topics)

Run `python3 scripts/crawl-<topic>-news/image_downloader.py` to verify.

**Image curation best practice:** Select 5 visually diverse images — avoid candidates with similar themes, colors, or compositions (e.g. two black-and-white torso shots). Each image should map to a distinct article section. Verify diversity by comparing thumbnails side-by-side before downloading.

### Step 3: Write & generate the post

Copy `scripts/post_generator.py`. This is where you write the actual article content. Update:

- `SLUG` — topic-specific kebab-case slug
- `DATE_STR` / `LASTMOD` — **use `datetime.now().strftime("%Y-%m-%d")` or hardcode today's date** (e.g. `"2026-06-16"`); do NOT copy the template's old date
- `ZH_DESCRIPTION` / `EN_DESCRIPTION` — <=160 chars, SEO-optimized
- `build_zh_post()` / `build_en_post()` — 4 themed `## H2` sections, FAQ, takeaways
- `categorize_articles()` — keyword mapping for the topic
- Frontmatter `categories` and `tags`

### Step 4: Run the pipeline

Run `python3 scripts/crawl-<topic>-news/run.py` to execute all 3 stages (crawl → images → generate).

Verify outputs exist:
```bash
# Check posts
ls content/zh-cn/posts/<slug>.md content/en/posts/<slug>.md
# Check images
ls static/images/posts/<image-dir>/
# Check crawled data
ls data/crawled/<topic>-news/
```

### Step 5: Clean up scripts

After successful generation, remove the pipeline scripts — only the generated posts and assets remain:

```bash
rm -rf scripts/crawl-<topic>-news/
rm -rf data/crawled/<topic>-news/
```

Keep only:
- `content/zh-cn/posts/<slug>.md`
- `content/en/posts/<slug>.md`
- `static/images/posts/<image-dir>/` (downloaded images)
- `static/images/CREDITS.md` (updated with image attribution)

### Step 6: Audit & publish

```bash
python3 scripts/audit-posts.py --strict   # verify footnotes, FAQ, featuredImage
hugo server -D                            # preview
# Set draft: false, then:
hugo --minify                             # build
```

## Pitfalls

### Hugo YAML parse error with Chinese double quotes in shortcode titles

If a `{{< figure >}}` shortcode `title` attribute contains Chinese double quotes (`"`),
the outer YAML double-quote boundary breaks. Always use **single quotes** for the
`title` attribute when the title contains any `"` character:

```markdown
<!-- WRONG — YAML parser sees the inner `"` as a positional parameter -->
{{< figure src="/images/foo.jpg" title="私密整形正在从"小众话题"转变为…" >}}

<!-- CORRECT — single quotes wrap the entire title -->
{{< figure src="/images/foo.jpg" title='私密整形正在从"小众话题"转变为…' >}}
```

This applies to any language that uses `"` inside prose (Chinese, Japanese, etc.).
The same rule applies to YAML front-matter fields: prefer single quotes when the
value contains double quotes.

### featuredImage 与正文 figure 不要重复引用同一张图

`featuredImage` 会被 Hugo 主题自动渲染为首图，因此正文第一个 `{{< figure >}}`
**必须从 `image-2.jpg` 开始**，跳过 `image-1.jpg`：

```yaml
# frontmatter
featuredImage: "/images/posts/<slug>/image-1.jpg"   # 首图由主题自动展示
```
```markdown
# 正文从 image-2 开始，不要重复 image-1
{{< figure src="/images/posts/<slug>/image-2.jpg" title="..." >}}
{{< figure src="/images/posts/<slug>/image-3.jpg" title="..." >}}
```

如果只有 3 张图且 `featuredImage` 用了 `image-1.jpg`，正文最多用 `image-2.jpg`
和 `image-3.jpg`，仍满足 "≥ 3 figure shortcodes" 的要求。

### 每个 figure 必须引用不同的图片

正文中的每个 `{{< figure >}}` shortcode **必须引用不同的图片文件**，避免重复：

```markdown
<!-- WRONG — image-2.jpg 出现两次 -->
{{< figure src="/images/posts/<slug>/image-2.jpg" title="第一张图" >}}
{{< figure src="/images/posts/<slug>/image-2.jpg" title="第二张图" >}}  ← 重复！

<!-- CORRECT — 每张图唯一 -->
{{< figure src="/images/posts/<slug>/image-2.jpg" title="第一张图" >}}
{{< figure src="/images/posts/<slug>/image-3.jpg" title="第二张图" >}}
{{< figure src="/images/posts/<slug>/image-4.jpg" title="第三张图" >}}
```

推荐的 4 图 article 结构：`image-2` → `image-3` → `image-4` → `image-5`（`image-1` 保留给 `featuredImage`）。

## Reference

The `scripts/` directory in this skill has the working weight-loss aesthetics pipeline (June 2026). Use it as a template — search/replace the topic-specific strings.

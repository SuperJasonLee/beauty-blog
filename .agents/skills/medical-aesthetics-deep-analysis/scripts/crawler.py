"""Crawler module: uses ego-browser to search and extract weight-loss + medical-aesthetics news."""

import json
import logging
import subprocess
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "crawled" / "weight-loss-aesthetics-news"
DEDUP_FILE = DATA_DIR / "crawled_urls.json"

SOURCES = [
    {
        "name": "pubmed",
        "query": "GLP-1 body contouring OR panniculectomy OR massive weight loss surgery",
    },
    {
        "name": "zhihu",
        "url": "https://www.zhihu.com/search?type=content&q=GLP-1%20%E5%87%8F%E9%87%8D%20%E5%8C%BB%E7%BE%8E",
    },
    {
        "name": "google",
        "url": "https://www.google.com/search?q=GLP-1+weight+loss+aesthetic+medicine+news+2026&num=15",
    },
]

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", handlers=[logging.StreamHandler(sys.stdout)])
logger = logging.getLogger(__name__)


def load_crawled_urls() -> set:
    if DEDUP_FILE.exists():
        try:
            return set(json.loads(DEDUP_FILE.read_text(encoding="utf-8")))
        except Exception:
            return set()
    return set()


def save_crawled_urls(urls: set):
    DEDUP_FILE.parent.mkdir(parents=True, exist_ok=True)
    DEDUP_FILE.write_text(json.dumps(sorted(urls), ensure_ascii=False, indent=2), encoding="utf-8")


def run_ego_browser_task(script: str, timeout: int = 60) -> Optional[object]:
    tmp_mjs = Path(__file__).parent / f"_tmp_crawl_{int(datetime.now().timestamp() * 1000)}.mjs"
    try:
        tmp_mjs.write_text(script, encoding="utf-8")
        result = subprocess.run(
            f'cmd /c "type \\"{tmp_mjs}\\" | ego-browser nodejs"',
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="ignore",
        )
        if result.returncode != 0:
            logger.warning(f"ego-browser returned non-zero: {result.stderr[:200]}")
            return None
        out = result.stdout.strip()
        candidates = [pos for pos in (out.find("["), out.find("{")) if pos != -1]
        json_start = min(candidates) if candidates else -1
        if json_start >= 0:
            return json.loads(out[json_start:])
        return json.loads(out)
    except Exception as e:
        logger.warning(f"Error running ego-browser: {e}")
        return None
    finally:
        if tmp_mjs.exists():
            try:
                tmp_mjs.unlink()
            except Exception:
                pass


def fetch_pubmed_articles(query: str, limit: int = 10) -> list[dict]:
    try:
        encoded = urllib.parse.quote(query)
        esearch_url = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&term={encoded}&retmode=json&retmax={limit}"
        req = urllib.request.Request(esearch_url, headers={"User-Agent": "MedicalNewsCrawler/1.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        id_list = data.get("esearchresult", {}).get("idlist", [])
        if not id_list:
            return []
        
        esummary_url = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&id={','.join(id_list)}&retmode=json"
        req_sum = urllib.request.Request(esummary_url, headers={"User-Agent": "MedicalNewsCrawler/1.0"})
        with urllib.request.urlopen(req_sum, timeout=15) as resp:
            sum_data = json.loads(resp.read().decode("utf-8")).get("result", {})
            
        articles = []
        for pmid in id_list:
            item = sum_data.get(pmid, {})
            articles.append({
                "source_url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                "source_name": "PubMed",
                "title": item.get("title", ""),
                "date": item.get("pubdate", "")[:4],
                "content_markdown": (
                    f"**Source:** {item.get('source', '')}\n"
                    f"**Authors:** {', '.join([a.get('name', '') for a in item.get('authors', [])])}\n"
                    f"**DOI:** {item.get('articleids', [{}])[0].get('value', '') if item.get('articleids') else ''}"
                ),
                "image_urls": [],
                "crawled_at": datetime.now(timezone.utc).isoformat(),
            })
        return articles
    except Exception as e:
        logger.warning(f"Error fetching PubMed via E-utilities: {e}")
        return []


def crawl_via_ego_browser(url: str, source_name: str) -> list[dict]:
    script = f"""
const task = await taskSpace("crawl-{source_name}");
const page = task.page("p1");
await page.goto("{url}", {{ timeout: 30000 }});
const results = await page.evaluate(() => {{
  const items = [];
  const links = document.querySelectorAll('a[href^="http"]');
  for (const a of links) {{
    const title = (a.innerText || a.textContent || '').trim();
    if (title.length > 15 && !items.some(x => x.url === a.href)) {{
      items.push({{
        url: a.href,
        title: title.slice(0, 120),
        snippet: title
      }});
      if (items.length >= 10) break;
    }}
  }}
  return items;
}});
console.log(JSON.stringify(results));
await task.finish({{ keep: [] }});
"""
    raw_items = run_ego_browser_task(script) or []
    articles = []
    for item in raw_items:
        articles.append({
            "source_url": item.get("url", ""),
            "source_name": source_name,
            "title": item.get("title", ""),
            "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "content_markdown": item.get("snippet", ""),
            "image_urls": [],
            "crawled_at": datetime.now(timezone.utc).isoformat(),
        })
    return articles


def crawl_source(source: dict, crawled_urls: set) -> list[dict]:
    name = source["name"]
    logger.info(f"Crawling {name}...")
    if name == "pubmed":
        articles = fetch_pubmed_articles(source.get("query", ""))
    else:
        articles = crawl_via_ego_browser(source.get("url", ""), name)

    new_articles = []
    for a in articles:
        url = a.get("source_url")
        if not url:
            continue
        if url in crawled_urls:
            logger.info(f"Skipping duplicate: {url}")
            continue
        crawled_urls.add(url)
        new_articles.append(a)

    logger.info(f"  {name}: {len(new_articles)} new articles")
    return new_articles


def crawl_all() -> list[dict]:
    crawled_urls = load_crawled_urls()
    all_articles: list[dict] = []

    for source in SOURCES:
        try:
            articles = crawl_source(source, crawled_urls)
            all_articles.extend(articles)
        except Exception as e:
            logger.error(f"Failed crawling {source['name']}: {e}")

    save_crawled_urls(crawled_urls)
    return all_articles


def save_results(articles: list[dict]) -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_file = DATA_DIR / f"weight_loss_aesthetics_news_{ts}.json"
    out_file.write_text(json.dumps(articles, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.info(f"Saved {len(articles)} articles to {out_file}")
    return out_file


def main():
    articles = crawl_all()
    if not articles:
        logger.warning("No articles crawled.")
        return None
    return save_results(articles)


if __name__ == "__main__":
    main()

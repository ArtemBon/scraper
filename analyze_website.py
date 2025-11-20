#!/usr/bin/env python3
import os
import json
import re
import requests
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Settings
MAX_DEPTH = int(os.getenv("MAX_DEPTH"))
BASE_URL = os.getenv("BASE_URL")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Response schema for page analysis
schema = {
  "type": "object",
  "properties": {
    "single_article": {
      "type": "object",
      "nullable": True,
      "properties": {
        "title": { "type": "string" },
        "author": { "type": "string", "nullable": True },
        "url": { "type": "string" },
        "selectors": {
          "type": "object",
          "properties": {
            "title_selector": { "type": "string" },
            "author_selector": { "type": "string", "nullable": True }
          },
          "required": ["title_selector"]
        }
      },
      "required": ["title", "url", "selectors"]
    },
    "articles_list": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "title": { "type": "string" },
          "author": { "type": "string", "nullable": True },
          "url": { "type": "string" },
          "selectors": {
            "type": "object",
            "properties": {
              "title_selector": { "type": "string" },
              "author_selector": { "type": "string", "nullable": True },
              "content_selector": { "type": "string" }
            },
            "required": ["title_selector"]
          }
        },
        "required": ["title", "url", "selectors"]
      }
    },
    "navigation_candidates": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "url": { "type": "string" }
        },
        "required": ["url"]
      }
    },
    "pagination_info": {
      "type": "object",
      "nullable": True,
      "properties": {
        "pattern": { "type": "string" },
        "start_page": { "type": "integer" },
        "last_known_page": { "type": "integer", "nullable": True },
        "sample_urls": {
          "type": "array",
          "items": { "type": "string" }
        }
      },
      "required": ["pattern", "start_page", "sample_urls"]
    }
  },
  "required": [
    "single_article",
    "articles_list",
    "navigation_candidates",
    "pagination_info"
  ]
}

def fetch_html(url):
  response = requests.get(url)
  html = response.text

  # Extract only body tag
  body_match = re.search(r'<body[^>]*>(.*?)</body>', html, re.DOTALL | re.IGNORECASE)
  if body_match:
    body = body_match.group(1)
  else:
    body = html

  # Remove script and style tags
  body = re.sub(r'<script[^>]*>.*?</script>', '', body, flags=re.DOTALL | re.IGNORECASE)
  body = re.sub(r'<style[^>]*>.*?</style>', '', body, flags=re.DOTALL | re.IGNORECASE)

  return body

def analyze_page(html_content, queued_urls=None):
  queued_urls_text = ""
  if queued_urls:
    queued_urls_text = f"\n\nURLs already queued for processing:\n" + "\n".join([f"- {url}" for url in queued_urls])

  prompt = f"""Analyze this HTML page and extract information about articles and navigation.

Your task:
1. Single Article Check: Look for a main article on the page. If found, extract title, author, URL, and provide CSS selectors for scraping.

2. List of Articles Check: Independently check if there's a list of article links. For each, extract title, author, URL, and selectors.

3. Pagination Detection: If the page has pagination (page 1, 2, 3... or next/prev buttons):
   - Extract the URL pattern (e.g., "/blog?page={{page}}" or "/blog/page/{{page}}/")
   - Provide 2-3 sample URLs from the pagination
   - Indicate start_page (usually 1)
   - If you can determine the last page number, include it (otherwise null)

   Use {{page}} as placeholder in the pattern. If no pagination found, set pagination_info to null.

4. Navigation Analysis: Return TOP 10 links that are most likely to contain MANY NEW articles (like category pages, archive pages, blog sections).

   CRITICAL RULES FOR SKIPPING LINKS:

   a) ALWAYS skip these:
      - Pagination links (already handled in pagination_info)
      - Language/locale switchers (en/, ru/, de/, fr/, etc.)
      - Individual article links (already in articles_list)
      - Utility pages (privacy, terms, about, contact, login, signup, 404, sitemap)

   b) Check URLs already queued (listed below). For EACH queued URL, apply these rules:

      Rule 1: EXACT MATCH - Skip if URL is exactly the same
      Rule 2: SUBPATH - Skip if new URL is a subpath of queued URL
              Example: "/blog" queued → skip "/blog/ai", "/blog/category/tech", "/blog/2024"

      Rule 3: QUERY PARAMETER FILTER - Skip if new URL is same path with added query params
              Example: "/blog" queued → skip "/blog?category=ai", "/blog?author=john", "/blog?tag=tech"

      Rule 4: CATEGORY/FILTER PATTERN - Skip if URL contains filtering keywords after queued path
              Keywords: /categories/, /category/, /tag/, /author/, /archive/, /year/, /month/, /filter/
              Example: "/blog" queued → skip "/blog/categories/ai", "/blog/tag/ml", "/blog/author/john"

   c) ONLY ADD if the URL leads to a DIFFERENT section with potentially NEW articles not covered by queued URLs.
      Good examples:
      - "/blog" queued, "/news" is OK (different section)
      - "/blog" queued, "/resources" is OK (different section)

   THINK: "Will this URL give me articles I can't get from already queued URLs?"
   If answer is NO or UNCERTAIN → DO NOT ADD IT.

URLs already queued for processing:
{queued_urls_text}

Note: A page can have both a main article AND a list of articles (e.g., "Related articles" section).

HTML:
{html_content}
"""

  try:
    response = requests.post(
      "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-pro:generateContent",
      headers={"Content-Type": "application/json"},
      params={"key": GEMINI_API_KEY},
      json={
        "contents": [
          {
            "role": "user",
            "parts": [
              {
                "text": prompt
              }
            ]
          }
        ],
        "generationConfig": {
          "responseMimeType": "application/json",
          "responseSchema": schema
        }
      },
      timeout=200
    )
    data = response.json()
    text = data["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(text)
  except:
    return None

def normalize_url(url, base_url):
  # Remove anchor (#section)
  url = url.split("#")[0]
  if not url:
    return None
  if url.startswith("http"):
    return url
  if url.startswith("/"):
    return base_url.rstrip("/") + url
  return base_url.rstrip("/") + "/" + url

def crawl_site(start_url):
  all_articles = []
  visited = set()
  article_urls = set()
  pagination_patterns = []
  pages_with_article_lists = {}
  errors = 0

  queue = [(start_url, 0)]
  processed = 0

  while queue:
    url, depth = queue.pop(0)

    if depth > MAX_DEPTH:
      continue
    if url in visited:
      continue
    if url in article_urls:
      continue

    visited.add(url)
    processed += 1
    total = processed + len(queue)
    print(f"[Depth {depth}] ({processed}/{total}) Crawling: {url}")

    html = fetch_html(url)
    # Pass list of queued URLs to analysis
    queued_urls = [u for u, _ in queue]
    result = analyze_page(html, queued_urls)

    if result is None:
      errors += 1
      print(f"  Error: invalid response format")
      continue

    # Collect articles
    if result.get("single_article"):
      article = result["single_article"]
      article_url = normalize_url(article["url"], start_url)
      if article_url:
        article_urls.add(article_url)
      all_articles.append(article)
      print(f"  Found single article: {article['title']}")

    articles_list = result.get("articles_list", [])
    for article in articles_list:
      article_url = normalize_url(article["url"], start_url)
      if article_url:
        article_urls.add(article_url)
      all_articles.append(article)
      print(f"  Found article in list: {article['title']}")

    # Save information about page with article list
    if articles_list:
      pages_with_article_lists[url] = {
        "articles": articles_list,
        "pagination": result.get("pagination_info")
      }

    # Process pagination
    if result.get("pagination_info"):
      pagination = result["pagination_info"]
      pagination_patterns.append({
        "url": url,
        "pagination": pagination
      })
      print(f"  Found pagination: {pagination['pattern']}")
      if pagination.get("last_known_page"):
        print(f"    Pages: {pagination['start_page']} to {pagination['last_known_page']}")
      else:
        print(f"    Start page: {pagination['start_page']} (end unknown)")

    # Add navigation_candidates to queue (only if URL is not an article and contains base URL)
    for nav in result.get("navigation_candidates", []):
      nav_url = normalize_url(nav["url"], start_url)
      if nav_url and nav_url.startswith(start_url) and nav_url not in article_urls and nav_url not in visited:
        queue.append((nav_url, depth + 1))

  return all_articles, pagination_patterns, pages_with_article_lists, errors

def build_scraper_config(base_url, all_articles, pages_with_article_lists, errors):
  """Creates final configuration for the scraper"""

  tasks = []
  task_id = 1

  # Collect single articles (those not in lists)
  articles_in_lists = set()
  for page_info in pages_with_article_lists.values():
    for article in page_info["articles"]:
      articles_in_lists.add(article["url"])

  single_articles = [a for a in all_articles if a["url"] not in articles_in_lists]

  # Tasks for single articles
  for article in single_articles:
    tasks.append({
      "id": task_id,
      "type": "scrape_single_article",
      "url": article["url"],
      "selectors": article["selectors"]
    })
    task_id += 1

  # Tasks for pages with article lists
  for page_url, page_info in pages_with_article_lists.items():
    pagination = page_info.get("pagination")

    # Extract selectors from first article in list
    article_detail_selectors = {}

    if page_info["articles"]:
      first_article = page_info["articles"][0]
      article_detail_selectors = first_article.get("selectors", {})

    if pagination:
      # List with pagination
      tasks.append({
        "id": task_id,
        "type": "scrape_list_with_pagination",
        "base_url": page_url,
        "pagination": {
          "url_pattern": pagination["pattern"],
          "start": pagination["start_page"],
          "end": pagination.get("last_known_page"),
          "sample_urls": pagination.get("sample_urls", [])
        },
        "extract_article_links": True,
        "follow_links": True,
        "article_detail_selectors": article_detail_selectors
      })
    else:
      # List without pagination
      tasks.append({
        "id": task_id,
        "type": "scrape_list_no_pagination",
        "url": page_url,
        "extract_article_links": True,
        "follow_links": True,
        "article_detail_selectors": article_detail_selectors
      })

    task_id += 1

  config = {
    "version": "1.0",
    "site": {
      "base_url": base_url,
      "crawled_at": None
    },
    "tasks": tasks,
    "stats": {
      "pages_analyzed": len(pages_with_article_lists) + len(single_articles),
      "articles_discovered": len(all_articles),
      "errors": errors
    }
  }

  return config

# Run the crawler
if __name__ == "__main__":
  articles, pagination_patterns, pages_with_article_lists, errors = crawl_site(BASE_URL)

  print("\n" + "="*50)
  print(f"Total articles found: {len(articles)}")
  print(f"Pagination patterns found: {len(pagination_patterns)}")
  print(f"Errors (invalid responses): {errors}")
  print("="*50)

  # Generate configuration for scraper
  scraper_config = build_scraper_config(BASE_URL, articles, pages_with_article_lists, errors)

  # Save rules to file
  os.makedirs("scrapers/rules", exist_ok=True)

  # Extract site name from URL
  site_name = BASE_URL.replace("https://", "").replace("http://", "").replace("/", "_").rstrip("_")
  rules_path = f"scrapers/rules/{site_name}.json"

  with open(rules_path, "w", encoding="utf-8") as f:
    json.dump(scraper_config, f, indent=2, ensure_ascii=False)

  print("\n" + "="*50)
  print("SCRAPER CONFIGURATION SAVED")
  print("="*50)
  print(f"Rules saved to: {rules_path}")
  print(json.dumps(scraper_config, indent=2, ensure_ascii=False))

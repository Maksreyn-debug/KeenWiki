import html
import json
import os
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path


API_URL = "https://ru.wikipedia.org/w/api.php"
ARTICLE_COUNT = 15
MAX_ARTICLE_CHARS = 8000
MAX_PAGE_BYTES = 18 * 1024
OUTPUT_DIR = Path("site")

REPOSITORY = os.environ.get("GITHUB_REPOSITORY", "local/esp32-wiki-text")
USER_AGENT = (
    f"ESP32WikiText/1.0 (https://github.com/{REPOSITORY}; GitHub Actions)"
)


def api_get(params):
    query = urllib.parse.urlencode(params)
    for attempt in range(3):
        request = urllib.request.Request(
            f"{API_URL}?{query}",
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except Exception:
            if attempt == 2:
                raise
            time.sleep(2 * (attempt + 1))


def fetch_random_page_ids(count):
    page_ids = []
    seen = set()

    for _ in range(10):
        remaining = count - len(page_ids)
        if remaining <= 0:
            break

        data = api_get(
            {
                "action": "query",
                "generator": "random",
                "grnnamespace": 0,
                "grnlimit": min(10, remaining),
                "prop": "info",
                "format": "json",
                "formatversion": 2,
            }
        )

        pages = data.get("query", {}).get("pages", [])
        for page in pages:
            page_id = page.get("pageid")
            if page_id is not None and page_id not in seen:
                seen.add(page_id)
                page_ids.append(page_id)
                if len(page_ids) == count:
                    break

    if len(page_ids) < count:
        raise RuntimeError(
            f"API вернуло только {len(page_ids)} уникальных статей из {count}"
        )

    return page_ids


def fetch_articles(page_ids):
    articles = []
    for page_id in page_ids:
        data = api_get(
            {
                "action": "query",
                "pageids": str(page_id),
                "prop": "extracts",
                "explaintext": 1,
                "exchars": MAX_ARTICLE_CHARS,
                "format": "json",
                "formatversion": 2,
            }
        )

        pages = data.get("query", {}).get("pages", [])
        if not pages:
            continue

        page = pages[0]
        extract = page.get("extract", "").strip()
        articles.append(
            {
                "title": page.get("title", "Без названия"),
                "text": extract[:MAX_ARTICLE_CHARS],
            }
        )

    if len(articles) != len(page_ids):
        raise RuntimeError(
            f"API вернуло текст для {len(articles)} статей из {len(page_ids)}"
        )

    return articles


def make_page(title, body):
    safe_title = html.escape(title, quote=True)
    return (
        "<!doctype html>\n"
        "<html>\n"
        "<head>\n"
        f"<title>{safe_title}</title>\n"
        "</head>\n"
        "<body>\n"
        f"{body}\n"
        "</body>\n"
        "</html>\n"
    )


def article_body(title, text, char_limit):
    safe_title = html.escape(title, quote=True)
    parts = [
        f"<h1>{safe_title}</h1>",
        '<p><a href="index.html">На главную</a></p>',
        "<hr>",
    ]

    clipped = text[:char_limit].strip()
    blocks = re.split(r"\n\s*\n", clipped) if clipped else []
    for block in blocks:
        paragraph = " ".join(
            line.strip() for line in block.splitlines() if line.strip()
        )
        if paragraph:
            parts.append(f"<p>{html.escape(paragraph)}</p>")

    if not clipped:
        parts.append("<p>Текст статьи не получен.</p>")

    return "\n".join(parts)


def render_article(title, text):
    text = text[:MAX_ARTICLE_CHARS]

    low = 0
    high = len(text)
    best = make_page(title, article_body(title, text, 0))

    while low <= high:
        middle = (low + high) // 2
        page = make_page(title, article_body(title, text, middle))

        if len(page.encode("utf-8")) <= MAX_PAGE_BYTES:
            best = page
            low = middle + 1
        else:
            high = middle - 1

    return best


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    page_ids = fetch_random_page_ids(ARTICLE_COUNT)
    articles = fetch_articles(page_ids)

    index_items = []
    for number, article in enumerate(articles):
        filename = f"art_{number}.html"
        title = article["title"]

        (OUTPUT_DIR / filename).write_text(
            render_article(title, article["text"]),
            encoding="utf-8",
        )
        index_items.append(
            f'<li><a href="{filename}">{html.escape(title)}</a></li>'
        )

    index_body = "\n".join(
        [
            "<h1>Текстовая Википедия</h1>",
            f"<p>Статей: {len(articles)}</p>",
            "<ul>",
            *index_items,
            "</ul>",
        ]
    )
    (OUTPUT_DIR / "index.html").write_text(
        make_page("Текстовая Википедия", index_body),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()

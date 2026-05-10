from dataclasses import dataclass
import feedparser
import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; EventCollector/1.0)"
}
TIMEOUT = 20
WEB_FALLBACK_THRESHOLD = 200  # web取得テキストがこの文字数未満ならjsにフォールバック


@dataclass
class RawContent:
    source_name: str
    source_url: str
    source_type: str
    entries: list[dict]


def collect(source: dict) -> RawContent | None:
    url: str = source.get("URL", "").strip()
    name: str = source.get("名称", url)
    source_type: str = source.get("タイプ", "web").lower().strip()

    print(f"[collector] {name}: タイプ={source_type}")

    try:
        if source_type == "rss":
            result = _collect_rss(url, name)
            if result.entries:
                return result
            print(f"[collector] RSS エントリ0件のためwebにフォールバック: {name}")
            return _collect_web(url, name)
        elif source_type == "js":
            return _collect_js(url, name)
        else:
            result = _collect_web(url, name)
            text = result.entries[0].get("text", "") if result.entries else ""
            if len(text) < WEB_FALLBACK_THRESHOLD:
                print(f"[collector] webの取得文字数が少ないためjsにフォールバック: {name} ({len(text)}文字)")
                return _collect_js(url, name)
            return result
    except Exception as e:
        print(f"[collector] ERROR {name}: {e}")
        return None


def _collect_rss(url: str, name: str) -> RawContent:
    feed = feedparser.parse(url)
    if feed.bozo and not feed.entries:
        print(f"[collector] RSS解析失敗 ({feed.bozo_exception}): {name}")
    entries = []
    for entry in feed.entries:
        entries.append({
            "title": entry.get("title", ""),
            "summary": entry.get("summary", ""),
            "link": entry.get("link", ""),
            "published": entry.get("published", ""),
        })
    return RawContent(source_name=name, source_url=url, source_type="rss", entries=entries)


def _collect_web(url: str, name: str) -> RawContent:
    resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    resp.raise_for_status()
    resp.encoding = resp.apparent_encoding

    soup = BeautifulSoup(resp.text, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()

    text = soup.get_text(separator="\n", strip=True)
    lines = [line for line in text.splitlines() if line.strip()]
    cleaned = "\n".join(lines[:600])

    return RawContent(
        source_name=name,
        source_url=url,
        source_type="web",
        entries=[{"text": cleaned, "link": url}],
    )


def _collect_js(url: str, name: str) -> RawContent:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(url, wait_until="networkidle", timeout=30000)
        html = page.content()
        browser.close()

    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()

    text = soup.get_text(separator="\n", strip=True)
    lines = [line for line in text.splitlines() if line.strip()]
    cleaned = "\n".join(lines[:600])

    return RawContent(
        source_name=name,
        source_url=url,
        source_type="js",
        entries=[{"text": cleaned, "link": url}],
    )

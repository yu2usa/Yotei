from dataclasses import dataclass
import feedparser
import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; EventCollector/1.0)"
}
TIMEOUT = 15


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

    try:
        if source_type == "rss":
            return _collect_rss(url, name)
        else:
            return _collect_web(url, name)
    except Exception as e:
        print(f"[collector] ERROR {name}: {e}")
        return None


def _collect_rss(url: str, name: str) -> RawContent:
    feed = feedparser.parse(url)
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
    cleaned = "\n".join(lines[:300])

    return RawContent(
        source_name=name,
        source_url=url,
        source_type="web",
        entries=[{"text": cleaned, "link": url}],
    )

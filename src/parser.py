import hashlib
import json
import time
from dataclasses import dataclass

from google import genai

from .collector import RawContent

GEMINI_MODEL = "gemini-2.5-flash"
RATE_LIMIT_SLEEP = 4  # 無料枠: 10 req/min → 4秒待機


@dataclass
class Event:
    event_id: str
    title: str
    start_datetime: str
    end_datetime: str | None
    location: str
    description: str
    url: str
    source_name: str


EXTRACT_PROMPT = """以下のテキストから、イベント・説明会・セミナー・ワークショップ・コンテスト等の予定情報を全て抽出してください。

【出力形式】JSON配列のみを返してください（前後の説明文は不要）。
[
  {{
    "title": "イベントタイトル",
    "start_datetime": "YYYY-MM-DDTHH:MM:SS+09:00（不明な場合は日付のみYYYY-MM-DD）",
    "end_datetime": "YYYY-MM-DDTHH:MM:SS+09:00（不明な場合はnull）",
    "location": "場所（不明な場合はnull）",
    "description": "概要（100文字以内）",
    "url": "詳細URL（不明な場合はnull）"
  }}
]

【ルール】
- 今後開催される予定のイベントのみ抽出（今日は{year}年{month}月{day}日）
- イベントが見つからない場合は空配列 [] を返す
- 日時が全く不明なものは除外
- start_datetimeの年が不明な場合は{year}年と判断

【テキスト】
{text}"""


def parse(raw: RawContent, api_key: str, current_year: int) -> list[Event]:
    from datetime import date
    today = date.today()

    client = genai.Client(api_key=api_key)
    all_events: list[Event] = []

    for entry in raw.entries:
        text = _entry_to_text(entry)
        if not text.strip():
            continue

        prompt = EXTRACT_PROMPT.format(
            text=text[:8000],
            year=today.year,
            month=today.month,
            day=today.day,
        )

        print(f"[parser] Geminiに渡すテキスト(先頭500文字):\n{text[:500]}\n---")
        try:
            response = client.models.generate_content(model=GEMINI_MODEL, contents=prompt)
            print(f"[parser] Geminiレスポンス:\n{response.text}\n---")
            events = _parse_response(response.text, raw.source_name, entry.get("link", raw.source_url))
            all_events.extend(events)
        except Exception as e:
            print(f"[parser] ERROR {raw.source_name}: {e}")

        time.sleep(RATE_LIMIT_SLEEP)

    return all_events


def _entry_to_text(entry: dict) -> str:
    if "text" in entry:
        return entry["text"]
    parts = [
        entry.get("title", ""),
        entry.get("published", ""),
        entry.get("summary", ""),
        entry.get("link", ""),
    ]
    return "\n".join(filter(None, parts))


def _parse_response(text: str, source_name: str, fallback_url: str) -> list[Event]:
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])

    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        print(f"[parser] JSON parse failed: {text[:200]}")
        return []

    events = []
    for item in data:
        title = (item.get("title") or "").strip()
        start = (item.get("start_datetime") or "").strip()
        if not title or not start:
            continue

        event_id = _make_id(source_name, title, start)
        events.append(Event(
            event_id=event_id,
            title=title,
            start_datetime=start,
            end_datetime=item.get("end_datetime"),
            location=item.get("location") or "",
            description=item.get("description") or "",
            url=item.get("url") or fallback_url,
            source_name=source_name,
        ))
    return events


def _make_id(source_name: str, title: str, start: str) -> str:
    raw = f"{source_name}|{title}|{start[:10]}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]

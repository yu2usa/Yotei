import json
import os
import sys
from datetime import datetime

from dotenv import load_dotenv

from .calendar_sync import get_service, register_event
from .collector import collect
from .notifier import notify_events
from .parser import Event, parse
from .sheets import SheetsManager

load_dotenv()


def main():
    gemini_api_key = _require_env("GEMINI_API_KEY").strip()
    spreadsheet_id = _require_env("SPREADSHEET_ID").strip()
    calendar_id = _require_env("CALENDAR_ID").strip()
    discord_bot_token = os.environ.get("DISCORD_BOT_TOKEN", "").strip()
    discord_channel_id = os.environ.get("DISCORD_CHANNEL_ID", "").strip()
    service_account_info = _load_service_account()

    sheets = SheetsManager(service_account_info, spreadsheet_id)
    cal_service = get_service(service_account_info)
    current_year = datetime.now().year

    sources = sheets.get_sources()
    if not sources:
        print("[main] Sourcesシートにデータがありません。処理を終了します。")
        return

    cached_ids = sheets.get_cached_event_ids()
    print(f"[main] {len(sources)} ソース処理開始 / キャッシュ済み: {len(cached_ids)} 件")

    for source in sources:
        source_name = source.get("名称", source.get("URL", "unknown"))
        print(f"\n[main] --- {source_name} ---")

        raw = collect(source)
        if raw is None:
            sheets.add_log(source_name, 0, 0, 0, "ERROR", "収集失敗")
            continue

        print(f"[main] 取得エントリ数: {len(raw.entries)}")
        events = parse(raw, gemini_api_key, current_year)
        print(f"[main] Gemini抽出: {len(events)} 件")

        registered = 0
        skipped = 0
        newly_registered: list[Event] = []

        for event in events:
            if event.event_id in cached_ids:
                skipped += 1
                continue

            calendar_event_id = register_event(cal_service, calendar_id, event)
            if calendar_event_id:
                sheets.add_cache_entry(
                    event.event_id,
                    event.title,
                    event.start_datetime[:10],
                    event.source_name,
                    calendar_event_id,
                )
                cached_ids.add(event.event_id)
                newly_registered.append(event)
                registered += 1
                print(f"[main] 登録: {event.title} ({event.start_datetime[:10]})")
            else:
                skipped += 1

        if newly_registered and discord_bot_token and discord_channel_id:
            notify_events(discord_bot_token, discord_channel_id, newly_registered)

        sheets.add_log(source_name, len(events), registered, skipped, "OK")
        print(f"[main] 完了: 登録={registered} スキップ={skipped}")

    print("\n[main] 全ソース処理完了")


def _require_env(key: str) -> str:
    value = os.environ.get(key, "")
    if not value:
        print(f"[main] ERROR: 環境変数 {key} が設定されていません")
        sys.exit(1)
    return value


def _load_service_account() -> dict:
    raw = _require_env("GOOGLE_SERVICE_ACCOUNT_JSON")
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        print("[main] ERROR: GOOGLE_SERVICE_ACCOUNT_JSON のJSONが不正です")
        sys.exit(1)


if __name__ == "__main__":
    main()

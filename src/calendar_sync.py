from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build

from .parser import Event

SCOPES = ["https://www.googleapis.com/auth/calendar"]


def get_service(service_account_info: dict):
    creds = Credentials.from_service_account_info(service_account_info, scopes=SCOPES)
    return build("calendar", "v3", credentials=creds)


def diagnose(service):
    try:
        result = service.calendarList().list().execute()
        items = result.get("items", [])
        print(f"[calendar_sync] サービスアカウントがアクセスできるカレンダー一覧 ({len(items)}件):")
        for item in items:
            print(f"  - {item.get('summary', '(no title)')} | {item.get('id')}")
    except Exception as e:
        print(f"[calendar_sync] カレンダー一覧取得エラー: {e}")


def register_event(service, calendar_id: str, event: Event) -> str | None:
    print(f"[calendar_sync] 使用するcalendar_id: '{calendar_id}'")
    body = _build_event_body(event)
    try:
        result = service.events().insert(calendarId=calendar_id, body=body).execute()
        return result.get("id")
    except Exception as e:
        print(f"[calendar_sync] ERROR inserting '{event.title}': {e}")
        return None


def _build_event_body(event: Event) -> dict:
    start = _build_datetime_field(event.start_datetime)
    end = _build_datetime_field(event.end_datetime) if event.end_datetime else _infer_end(start)

    description_parts = []
    if event.description:
        description_parts.append(event.description)
    if event.url:
        description_parts.append(f"詳細: {event.url}")
    description_parts.append(f"ソース: {event.source_name}")

    body: dict = {
        "summary": event.title,
        "description": "\n".join(description_parts),
        "start": start,
        "end": end,
        "extendedProperties": {
            "private": {"event_id": event.event_id}
        },
    }
    if event.location:
        body["location"] = event.location

    return body


def _build_datetime_field(dt_str: str) -> dict:
    if not dt_str:
        return {}
    if "T" in dt_str:
        return {"dateTime": dt_str, "timeZone": "Asia/Tokyo"}
    return {"date": dt_str[:10]}


def _infer_end(start: dict) -> dict:
    if "dateTime" in start:
        from datetime import datetime, timedelta
        dt = datetime.fromisoformat(start["dateTime"])
        end_dt = dt + timedelta(hours=1)
        return {"dateTime": end_dt.isoformat(), "timeZone": "Asia/Tokyo"}
    if "date" in start:
        from datetime import date, timedelta
        d = date.fromisoformat(start["date"])
        return {"date": (d + timedelta(days=1)).isoformat()}
    return start

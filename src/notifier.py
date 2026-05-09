import requests

from .parser import Event

DISCORD_API = "https://discord.com/api/v10"


def notify_events(bot_token: str, channel_id: str, events: list[Event]):
    if not events:
        return

    headers = {
        "Authorization": f"Bot {bot_token}",
        "Content-Type": "application/json",
    }

    for event in events:
        payload = _build_payload(event)
        try:
            resp = requests.post(
                f"{DISCORD_API}/channels/{channel_id}/messages",
                json=payload,
                headers=headers,
                timeout=10,
            )
            resp.raise_for_status()
            print(f"[notifier] Discord通知送信: {event.title}")
        except Exception as e:
            print(f"[notifier] ERROR {event.title}: {e}")


def _build_payload(event: Event) -> dict:
    date_str = event.start_datetime[:10]
    time_str = ""
    if "T" in event.start_datetime:
        time_str = " " + event.start_datetime[11:16]

    fields = [
        {"name": "📅 日時", "value": f"{date_str}{time_str}", "inline": True},
    ]
    if event.location:
        fields.append({"name": "📍 場所", "value": event.location, "inline": True})
    if event.url:
        fields.append({"name": "🔗 詳細", "value": event.url, "inline": False})

    description = event.description or ""
    if event.source_name:
        description += f"\n*ソース: {event.source_name}*"

    return {
        "embeds": [{
            "title": event.title,
            "description": description.strip(),
            "color": 0x5865F2,
            "fields": fields,
        }]
    }

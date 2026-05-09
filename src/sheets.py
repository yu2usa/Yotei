from datetime import datetime
import gspread
from google.oauth2.service_account import Credentials

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive.readonly",
]

SOURCES_SHEET = "Sources"
CACHE_SHEET = "Cache"
LOGS_SHEET = "Logs"

SOURCES_HEADERS = ["名称", "URL", "タイプ", "有効"]
CACHE_HEADERS = ["event_id", "title", "start_date", "source_name", "calendar_event_id", "registered_at"]
LOGS_HEADERS = ["実行日時", "ソース名", "取得件数", "登録件数", "スキップ件数", "ステータス", "メッセージ"]


class SheetsManager:
    def __init__(self, service_account_info: dict, spreadsheet_id: str):
        creds = Credentials.from_service_account_info(service_account_info, scopes=SCOPES)
        client = gspread.authorize(creds)
        self.spreadsheet = client.open_by_key(spreadsheet_id)
        self._ensure_worksheets()

    def _ensure_worksheets(self):
        existing = {ws.title for ws in self.spreadsheet.worksheets()}
        for title, headers in [
            (SOURCES_SHEET, SOURCES_HEADERS),
            (CACHE_SHEET, CACHE_HEADERS),
            (LOGS_SHEET, LOGS_HEADERS),
        ]:
            if title not in existing:
                ws = self.spreadsheet.add_worksheet(title=title, rows=1000, cols=len(headers))
                ws.append_row(headers)

    def get_sources(self) -> list[dict]:
        ws = self.spreadsheet.worksheet(SOURCES_SHEET)
        records = ws.get_all_records()
        return [r for r in records if str(r.get("有効", "")).upper() == "TRUE"]

    def get_cached_event_ids(self) -> set[str]:
        ws = self.spreadsheet.worksheet(CACHE_SHEET)
        ids = ws.col_values(1)[1:]
        return set(filter(None, ids))

    def add_cache_entry(self, event_id: str, title: str, start_date: str, source_name: str, calendar_event_id: str):
        ws = self.spreadsheet.worksheet(CACHE_SHEET)
        ws.append_row([event_id, title, start_date, source_name, calendar_event_id, datetime.now().isoformat()])

    def add_log(self, source_name: str, fetched: int, registered: int, skipped: int, status: str, message: str = ""):
        ws = self.spreadsheet.worksheet(LOGS_SHEET)
        ws.insert_row([
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            source_name,
            fetched,
            registered,
            skipped,
            status,
            message,
        ], index=2)

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path


@dataclass(frozen=True)
class PlanningContext:
    guild_id: int
    channel_id: int


@dataclass(frozen=True)
class Entry:
    id: int
    guild_id: int
    channel_id: int
    kind: str
    title: str
    starts_at: datetime
    timezone: str
    status: str
    reminder_sent_at: datetime | None
    created_at: datetime


class PlanningStore:
    def __init__(self, path: str | Path):
        self.path = str(path)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS entries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id TEXT NOT NULL,
                    channel_id TEXT NOT NULL,
                    kind TEXT NOT NULL CHECK (kind IN ('appointment', 'task')),
                    title TEXT NOT NULL,
                    starts_at TEXT NOT NULL,
                    timezone TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'scheduled' CHECK (status IN ('scheduled', 'done', 'cancelled')),
                    reminder_sent_at TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_entries_context
                    ON entries(guild_id, channel_id, status, starts_at);
                """
            )

    def add_entry(
        self,
        context: PlanningContext,
        kind: str,
        title: str,
        starts_at: datetime,
        timezone_name: str,
    ) -> Entry:
        created_at = datetime.now(UTC)
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO entries (
                    guild_id, channel_id, kind, title, starts_at, timezone, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(context.guild_id),
                    str(context.channel_id),
                    kind,
                    title,
                    _format_datetime(starts_at),
                    timezone_name,
                    _format_datetime(created_at),
                ),
            )
            entry_id = cursor.lastrowid
        entry = self.get_entry(context, entry_id)
        if entry is None:
            raise RuntimeError("Impossible de relire l’élément créé.")
        return entry

    def get_entry(self, context: PlanningContext, entry_id: int) -> Entry | None:
        scope, params = _scope(context)
        with self._connect() as connection:
            row = connection.execute(
                f"SELECT * FROM entries WHERE id = ? AND {scope}",
                (entry_id, *params),
            ).fetchone()
        return _row_to_entry(row) if row is not None else None

    def list_entries(self, context: PlanningContext) -> list[Entry]:
        scope, params = _scope(context)
        with self._connect() as connection:
            rows = connection.execute(
                f"""
                SELECT * FROM entries
                WHERE {scope} AND status != 'cancelled'
                ORDER BY starts_at, id
                """,
                params,
            ).fetchall()
        return [_row_to_entry(row) for row in rows]

    def set_status(
        self,
        context: PlanningContext,
        entry_id: int,
        status: str,
    ) -> Entry | None:
        if status not in {"done", "cancelled"}:
            raise ValueError("Statut invalide.")
        scope, params = _scope(context)
        with self._connect() as connection:
            cursor = connection.execute(
                f"""
                UPDATE entries SET status = ?
                WHERE id = ? AND {scope} AND status = 'scheduled'
                """,
                (status, entry_id, *params),
            )
            if cursor.rowcount == 0:
                return None
        return self.get_entry(context, entry_id)

    def due_for_reminder(
        self,
        context: PlanningContext,
        now: datetime,
        lead_minutes: int,
    ) -> list[Entry]:
        now_utc = now.astimezone(UTC)
        threshold = now_utc + timedelta(minutes=lead_minutes)
        scope, params = _scope(context)
        with self._connect() as connection:
            rows = connection.execute(
                f"""
                SELECT * FROM entries
                WHERE {scope}
                  AND status = 'scheduled'
                  AND reminder_sent_at IS NULL
                  AND starts_at > ?
                  AND starts_at <= ?
                ORDER BY starts_at, id
                """,
                (*params, _format_datetime(now_utc), _format_datetime(threshold)),
            ).fetchall()
        return [_row_to_entry(row) for row in rows]

    def mark_reminder_sent(
        self,
        context: PlanningContext,
        entry_id: int,
        sent_at: datetime,
    ) -> None:
        scope, params = _scope(context)
        with self._connect() as connection:
            connection.execute(
                f"""
                UPDATE entries SET reminder_sent_at = ?
                WHERE id = ? AND {scope} AND reminder_sent_at IS NULL
                """,
                (_format_datetime(sent_at), entry_id, *params),
            )


def _scope(context: PlanningContext) -> tuple[str, tuple[str, str]]:
    return "guild_id = ? AND channel_id = ?", (str(context.guild_id), str(context.channel_id))


def _format_datetime(value: datetime) -> str:
    return value.astimezone(UTC).isoformat(timespec="microseconds")


def _parse_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _row_to_entry(row: sqlite3.Row) -> Entry:
    return Entry(
        id=row["id"],
        guild_id=int(row["guild_id"]),
        channel_id=int(row["channel_id"]),
        kind=row["kind"],
        title=row["title"],
        starts_at=_parse_datetime(row["starts_at"]),
        timezone=row["timezone"],
        status=row["status"],
        reminder_sent_at=_parse_datetime(row["reminder_sent_at"]) if row["reminder_sent_at"] else None,
        created_at=_parse_datetime(row["created_at"]),
    )

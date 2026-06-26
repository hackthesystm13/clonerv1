"""
Read iMessage data from sms.db.

Designed to be defensive: we inspect the schema at connection time and adapt
to missing columns that vary across iOS versions.
"""

import logging
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

from .models import Attachment, Conversation, Message
from .utils import apple_timestamp_to_datetime

logger = logging.getLogger(__name__)


class SMSDatabase:
    """Wraps an open sms.db connection with schema-adaptive queries."""

    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self._conn: Optional[sqlite3.Connection] = None
        self._schema: dict[str, set[str]] = {}  # table -> set of column names

    # ------------------------------------------------------------------
    # Connection management
    # ------------------------------------------------------------------

    def open(self) -> None:
        """Open the database in read-only mode and inspect schema."""
        uri = f"file:{self.db_path}?mode=ro"
        try:
            self._conn = sqlite3.connect(uri, uri=True)
            self._conn.row_factory = sqlite3.Row
            self._load_schema()
            logger.info("Opened database: %s", self.db_path)
            logger.debug("Tables found: %s", list(self._schema.keys()))
        except sqlite3.OperationalError as e:
            raise RuntimeError(f"Cannot open database: {e}") from e

    def close(self) -> None:
        if self._conn:
            self._conn.close()
            self._conn = None

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, *_):
        self.close()

    # ------------------------------------------------------------------
    # Schema inspection
    # ------------------------------------------------------------------

    def _load_schema(self) -> None:
        assert self._conn
        cur = self._conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
        for row in cur.fetchall():
            table = row[0]
            col_cur = self._conn.execute(f"PRAGMA table_info({table})")
            cols = {r["name"].lower() for r in col_cur.fetchall()}
            self._schema[table.lower()] = cols

    def has_table(self, table: str) -> bool:
        return table.lower() in self._schema

    def has_column(self, table: str, column: str) -> bool:
        return column.lower() in self._schema.get(table.lower(), set())

    def get_schema_report(self) -> str:
        """Human-readable schema dump for error messages."""
        lines = ["Database schema:"]
        for table, cols in sorted(self._schema.items()):
            lines.append(f"  {table}: {', '.join(sorted(cols))}")
        return "\n".join(lines)

    def validate_required_tables(self) -> None:
        """Raise a clear error if the minimum required tables are absent."""
        required = {"message", "handle"}
        missing = required - set(self._schema.keys())
        if missing:
            raise RuntimeError(
                f"Required tables not found: {missing}\n\n{self.get_schema_report()}\n\n"
                "This does not appear to be an iMessage sms.db file."
            )

    # ------------------------------------------------------------------
    # Conversations
    # ------------------------------------------------------------------

    def load_conversations(self) -> list[Conversation]:
        """Return all conversations with message counts and date ranges."""
        assert self._conn

        if not self.has_table("chat"):
            logger.warning("No 'chat' table; falling back to handle-based conversations")
            return self._load_conversations_from_handles()

        # Build query adapting to available columns
        display_name_col = (
            "c.display_name" if self.has_column("chat", "display_name") else "NULL"
        )
        service_col = (
            "c.service_name" if self.has_column("chat", "service_name") else "'unknown'"
        )

        # Determine date column in message table
        date_col = self._best_date_column()

        sql = f"""
            SELECT
                c.ROWID            AS rowid,
                c.chat_identifier  AS chat_identifier,
                {display_name_col} AS display_name,
                {service_col}      AS service_name,
                COUNT(m.ROWID)     AS message_count,
                MIN(m.{date_col})  AS first_date,
                MAX(m.{date_col})  AS last_date
            FROM chat c
            LEFT JOIN chat_message_join cmj ON cmj.chat_id = c.ROWID
            LEFT JOIN message m ON m.ROWID = cmj.message_id
            GROUP BY c.ROWID
            ORDER BY last_date DESC
        """
        try:
            rows = self._conn.execute(sql).fetchall()
        except sqlite3.OperationalError as e:
            logger.error("Query failed: %s\nSQL:\n%s", e, sql)
            raise RuntimeError(f"Failed to load conversations: {e}") from e

        conversations = []
        for row in rows:
            conv = Conversation(
                rowid=row["rowid"],
                chat_identifier=row["chat_identifier"] or "",
                display_name=row["display_name"] or "",
                service_name=row["service_name"] or "",
                message_count=row["message_count"] or 0,
                first_date=apple_timestamp_to_datetime(row["first_date"]),
                last_date=apple_timestamp_to_datetime(row["last_date"]),
            )
            conversations.append(conv)

        logger.info("Loaded %d conversations", len(conversations))
        return conversations

    def _load_conversations_from_handles(self) -> list[Conversation]:
        """Fallback when 'chat' table is absent — build pseudo-conversations from handles."""
        assert self._conn
        date_col = self._best_date_column()
        sql = f"""
            SELECT
                h.ROWID      AS rowid,
                h.id         AS chat_identifier,
                h.service    AS service_name,
                COUNT(m.ROWID) AS message_count,
                MIN(m.{date_col}) AS first_date,
                MAX(m.{date_col}) AS last_date
            FROM handle h
            LEFT JOIN message m ON m.handle_id = h.ROWID
            GROUP BY h.ROWID
            ORDER BY last_date DESC
        """
        rows = self._conn.execute(sql).fetchall()
        return [
            Conversation(
                rowid=row["rowid"],
                chat_identifier=row["chat_identifier"] or "",
                display_name="",
                service_name=row["service_name"] or "",
                message_count=row["message_count"] or 0,
                first_date=apple_timestamp_to_datetime(row["first_date"]),
                last_date=apple_timestamp_to_datetime(row["last_date"]),
            )
            for row in rows
        ]

    # ------------------------------------------------------------------
    # Messages
    # ------------------------------------------------------------------

    def _best_date_column(self) -> str:
        """Return the best available date column name in the message table."""
        for col in ("date", "date_delivered", "date_read"):
            if self.has_column("message", col):
                return col
        return "ROWID"  # last resort — won't give real dates but won't crash

    def load_messages(
        self,
        conversation: Conversation,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> list[Message]:
        """Load all messages for a conversation, optionally filtered by date."""
        assert self._conn

        date_col = self._best_date_column()

        # Build column list defensively
        text_col = "m.text" if self.has_column("message", "text") else "NULL"
        is_from_me_col = (
            "m.is_from_me" if self.has_column("message", "is_from_me") else "0"
        )
        handle_id_col = (
            "m.handle_id" if self.has_column("message", "handle_id") else "NULL"
        )
        service_col = (
            "m.service" if self.has_column("message", "service") else "'unknown'"
        )

        # Decide join strategy based on available tables
        if self.has_table("chat") and self.has_table("chat_message_join"):
            join_clause = """
                JOIN chat_message_join cmj ON cmj.message_id = m.ROWID
                JOIN chat c ON c.ROWID = cmj.chat_id
            """
            where_clause = "c.ROWID = ?"
            params: list = [conversation.rowid]
        else:
            # Fallback: filter by handle_id
            join_clause = ""
            where_clause = "m.handle_id = ?"
            params = [conversation.rowid]

        date_filter = ""
        if start_date:
            # Convert local datetime back to Apple timestamp (nanoseconds for safety)
            apple_ts = _datetime_to_apple_ns(start_date)
            date_filter += f" AND m.{date_col} >= ?"
            params.append(apple_ts)
        if end_date:
            apple_ts = _datetime_to_apple_ns(end_date)
            date_filter += f" AND m.{date_col} <= ?"
            params.append(apple_ts)

        sql = f"""
            SELECT
                m.ROWID          AS rowid,
                {text_col}       AS text,
                m.{date_col}     AS date,
                {is_from_me_col} AS is_from_me,
                {handle_id_col}  AS handle_id,
                {service_col}    AS service,
                h.id             AS handle_str
            FROM message m
            {join_clause}
            LEFT JOIN handle h ON h.ROWID = m.handle_id
            WHERE {where_clause} {date_filter}
            ORDER BY m.{date_col} ASC
        """

        try:
            rows = self._conn.execute(sql, params).fetchall()
        except sqlite3.OperationalError as e:
            logger.error("Message query failed: %s", e)
            raise RuntimeError(f"Failed to load messages: {e}") from e

        messages = []
        for row in rows:
            dt = apple_timestamp_to_datetime(row["date"])
            msg = Message(
                rowid=row["rowid"],
                text=row["text"],
                date=dt or datetime.now(),
                is_from_me=bool(row["is_from_me"]),
                handle_id=row["handle_id"],
                handle_str=row["handle_str"] or conversation.chat_identifier,
                service=row["service"] or "unknown",
            )
            messages.append(msg)

        logger.info("Loaded %d messages for conversation %s", len(messages), conversation.label)
        return messages

    # ------------------------------------------------------------------
    # Attachments
    # ------------------------------------------------------------------

    def load_attachments_for_message(self, message_rowid: int) -> list[Attachment]:
        """Return all attachments linked to a single message row."""
        assert self._conn

        if not self.has_table("attachment") or not self.has_table("message_attachment_join"):
            return []

        filename_col = (
            "a.filename" if self.has_column("attachment", "filename") else "NULL"
        )
        transfer_name_col = (
            "a.transfer_name" if self.has_column("attachment", "transfer_name") else "NULL"
        )
        mime_col = (
            "a.mime_type" if self.has_column("attachment", "mime_type") else "NULL"
        )
        size_col = (
            "a.total_bytes" if self.has_column("attachment", "total_bytes") else "0"
        )

        sql = f"""
            SELECT
                a.ROWID          AS rowid,
                {filename_col}   AS filename,
                {transfer_name_col} AS transfer_name,
                {mime_col}       AS mime_type,
                {size_col}       AS total_bytes
            FROM attachment a
            JOIN message_attachment_join maj ON maj.attachment_id = a.ROWID
            WHERE maj.message_id = ?
        """
        try:
            rows = self._conn.execute(sql, [message_rowid]).fetchall()
        except sqlite3.OperationalError:
            return []

        return [
            Attachment(
                rowid=row["rowid"],
                filename=row["filename"] or "",
                transfer_name=row["transfer_name"] or "",
                mime_type=row["mime_type"] or "application/octet-stream",
                total_bytes=row["total_bytes"] or 0,
            )
            for row in rows
        ]

    def attach_all_attachments(self, messages: list[Message]) -> None:
        """Populate the .attachments list on each message in-place."""
        for msg in messages:
            msg.attachments = self.load_attachments_for_message(msg.rowid)


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

def _datetime_to_apple_ns(dt: datetime) -> int:
    """Convert a local datetime to Apple nanosecond timestamp for query filtering."""
    from .utils import APPLE_EPOCH
    utc = dt.astimezone(APPLE_EPOCH.tzinfo)
    delta = utc - APPLE_EPOCH
    return int(delta.total_seconds() * 1_000_000_000)

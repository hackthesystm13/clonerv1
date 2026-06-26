"""
Data models for Message Thread Exporter.
Using dataclasses for clean, typed representations of iMessage data.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional


@dataclass
class Attachment:
    """Represents a file attachment linked to a message."""
    rowid: int
    filename: str          # original path inside the backup
    transfer_name: str     # display name
    mime_type: str
    total_bytes: int
    # Resolved local path after backup lookup (may be None if file not found)
    local_path: Optional[Path] = None

    @property
    def display_name(self) -> str:
        return self.transfer_name or Path(self.filename or "attachment").name


@dataclass
class Message:
    """Represents a single iMessage/SMS message."""
    rowid: int
    text: str              # may be empty/None for some message types
    date: datetime
    is_from_me: bool
    handle_id: Optional[int]
    handle_str: str        # phone/email string, e.g. "+15551234567"
    service: str           # "iMessage" or "SMS"
    attachments: list[Attachment] = field(default_factory=list)

    @property
    def sender_label(self) -> str:
        return "Me" if self.is_from_me else (self.handle_str or "Unknown")

    @property
    def safe_text(self) -> str:
        """Return display text; mark blank/None bodies explicitly."""
        if self.text is None or self.text.strip() == "":
            return "[blank or unsupported message body]"
        return self.text


@dataclass
class Conversation:
    """Represents an iMessage chat thread."""
    rowid: int
    chat_identifier: str   # the canonical thread ID (phone/email or group ID)
    display_name: str      # may be empty for 1-on-1 threads
    service_name: str
    message_count: int = 0
    first_date: Optional[datetime] = None
    last_date: Optional[datetime] = None
    # Resolved contact name from address book (future feature)
    contact_name: Optional[str] = None

    @property
    def label(self) -> str:
        """Best human-readable label for this conversation."""
        return self.display_name or self.contact_name or self.chat_identifier

    @property
    def first_date_str(self) -> str:
        return self.first_date.strftime("%Y-%m-%d") if self.first_date else "—"

    @property
    def last_date_str(self) -> str:
        return self.last_date.strftime("%Y-%m-%d") if self.last_date else "—"


@dataclass
class ExportOptions:
    """All settings chosen by the user before export."""
    conversation: Conversation
    start_date: Optional[datetime]
    end_date: Optional[datetime]
    include_attachments: bool
    export_pdf: bool
    export_csv: bool
    export_html: bool
    export_json: bool
    output_dir: Path
    db_path: Path

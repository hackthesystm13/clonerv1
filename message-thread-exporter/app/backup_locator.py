"""
Locate the Messages SQLite database inside a local iPhone backup folder.

iTunes/Finder backups store files hashed by SHA-1 of their domain+path. The
Messages DB lives at:
  AppDomain-com.apple.MobileSMS / Library/SMS/sms.db

Its SHA-1 hash is: 3d0d7e5fb2ce288813306e4d4636395e047a3d28
(This is stable across iOS versions because the path string is fixed.)

If that file is not found, we fall back to scanning all .db files in the
backup and checking whether they have the 'message' and 'handle' tables.
"""

import hashlib
import logging
import sqlite3
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# SHA-1 of "AppDomain-com.apple.MobileSMS-Library/SMS/sms.db"
SMS_DB_HASH = "3d0d7e5fb2ce288813306e4d4636395e047a3d28"

# Older iOS versions used a different domain path
CANDIDATE_HASHES = [
    "3d0d7e5fb2ce288813306e4d4636395e047a3d28",  # standard
    "94836c26c5c8c97e4ed2c39e2ddbd9cc6bac8af7",  # sometimes seen on older backups
]


def _is_valid_sms_db(path: Path) -> bool:
    """Return True if the SQLite file has the tables we need."""
    try:
        with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as conn:
            cur = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
            tables = {row[0].lower() for row in cur.fetchall()}
            required = {"message", "handle"}
            return required.issubset(tables)
    except Exception:
        return False


def locate_sms_db_in_backup(backup_folder: Path) -> Optional[Path]:
    """
    Try to find sms.db inside an iTunes/Finder backup folder.

    Returns the Path if found, or None if not found or encrypted.
    Raises RuntimeError with a helpful message for encrypted backups.
    """
    backup_folder = Path(backup_folder)

    if not backup_folder.is_dir():
        raise ValueError(f"Not a directory: {backup_folder}")

    # Encrypted backups have a Manifest.plist that declares isEncrypted=True
    manifest = backup_folder / "Manifest.plist"
    if manifest.exists():
        content = manifest.read_bytes()
        # Quick text search — plist keys are ASCII even in binary plists
        if b"isEncrypted" in content:
            # Binary plist: the boolean True is encoded as 0x09 after the key
            idx = content.find(b"isEncrypted")
            if idx != -1:
                nearby = content[idx : idx + 30]
                if b"\x09" in nearby or b"<true/>" in nearby:
                    raise RuntimeError(
                        "ENCRYPTED_BACKUP",
                    )

    # Primary: look for the known-hash file path
    for h in CANDIDATE_HASHES:
        # Backups store files in subdirectories named by first 2 chars of hash
        candidate = backup_folder / h[:2] / h
        if candidate.exists():
            logger.info("Found sms.db via known hash at %s", candidate)
            return candidate

    # Fallback: scan all files and validate schema
    logger.info("Hash-based lookup failed; scanning backup folder for SMS database…")
    for path in backup_folder.rglob("*"):
        if path.is_file() and path.suffix in ("", ".db"):
            if _is_valid_sms_db(path):
                logger.info("Found candidate sms.db via schema scan: %s", path)
                return path

    return None


def resolve_attachment_path(
    backup_folder: Optional[Path],
    original_filename: str,
) -> Optional[Path]:
    """
    Given the original filename from the attachment table (e.g.,
    ~/Library/SMS/Attachments/…/image.jpg), try to locate the actual file
    in the backup folder.

    Returns a Path if found, else None.
    """
    if not backup_folder or not original_filename:
        return None

    # Strip the ~/ prefix and compute the backup hash
    clean = original_filename.lstrip("~/")
    domain_path = f"MediaDomain-{clean}"
    sha1 = hashlib.sha1(domain_path.encode("utf-8")).hexdigest()

    candidate = backup_folder / sha1[:2] / sha1
    if candidate.exists():
        return candidate

    # Also try AppDomain
    domain_path2 = f"AppDomain-com.apple.MobileSMS-{clean}"
    sha1b = hashlib.sha1(domain_path2.encode("utf-8")).hexdigest()
    candidate2 = backup_folder / sha1b[:2] / sha1b
    if candidate2.exists():
        return candidate2

    return None

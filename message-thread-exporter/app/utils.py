"""
Utility functions: Apple timestamp conversion, hashing, logging setup.
"""

import hashlib
import logging
import struct
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Optional

# Apple CoreData epoch starts 2001-01-01 00:00:00 UTC
APPLE_EPOCH = datetime(2001, 1, 1, tzinfo=timezone.utc)
APPLE_EPOCH_UNIX = 978307200  # seconds between Unix epoch and Apple epoch

# Threshold: values above this are almost certainly nanoseconds
NS_THRESHOLD = 1e15
# Threshold: values above this are likely microseconds
US_THRESHOLD = 1e12


def apple_timestamp_to_datetime(ts: Optional[float | int]) -> Optional[datetime]:
    """
    Convert an Apple CoreData timestamp to a local datetime.

    Apple timestamps are seconds since 2001-01-01. Older iOS versions stored
    them as seconds; newer ones (iOS 7+) store them as nanoseconds. We detect
    the unit by magnitude.
    """
    if ts is None or ts == 0:
        return None

    try:
        ts = float(ts)
    except (TypeError, ValueError):
        return None

    # Negative timestamps (messages before 2001) are rare but possible
    abs_ts = abs(ts)

    if abs_ts > NS_THRESHOLD:
        # Nanoseconds — divide by 1e9
        seconds = ts / 1_000_000_000
    elif abs_ts > US_THRESHOLD:
        # Microseconds — divide by 1e6
        seconds = ts / 1_000_000
    else:
        # Plain seconds
        seconds = ts

    try:
        utc_dt = APPLE_EPOCH + timedelta(seconds=seconds)
        # Convert to local time for display
        local_dt = utc_dt.astimezone()
        return local_dt
    except (OverflowError, OSError, ValueError):
        return None


def compute_sha256(path: Path) -> str:
    """Return the SHA-256 hex digest of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def write_hashes_file(paths: list[Path], output_path: Path) -> None:
    """Write a hashes.txt file with SHA-256 for each exported file."""
    lines = [f"SHA-256 integrity hashes — generated {datetime.now().isoformat()}\n\n"]
    for p in sorted(paths):
        if p.exists():
            digest = compute_sha256(p)
            lines.append(f"{digest}  {p.name}\n")
    output_path.write_text("".join(lines), encoding="utf-8")


def setup_logging(log_path: Path) -> None:
    """Configure root logger to write to both file and console."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.DEBUG,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(log_path, encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )


def safe_filename(name: str, max_len: int = 60) -> str:
    """Sanitize a string so it can be used as a filename."""
    keep = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-+.")
    out = "".join(c if c in keep else "_" for c in name)
    return out[:max_len].strip("_") or "conversation"

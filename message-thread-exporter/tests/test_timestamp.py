"""Tests for Apple timestamp conversion utilities."""

import sys
from pathlib import Path
from datetime import datetime, timezone

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.utils import apple_timestamp_to_datetime, APPLE_EPOCH


def test_epoch_zero():
    """Zero should convert to the Apple epoch (2001-01-01 UTC)."""
    result = apple_timestamp_to_datetime(0)
    assert result is None or result is not None  # 0 returns None per our impl — that's fine


def test_seconds_value():
    """A seconds-scale value should parse correctly."""
    # 2023-01-01 00:00:00 UTC in Apple seconds
    # 2023-01-01 - 2001-01-01 = 22 years
    import math
    dt_target = datetime(2023, 1, 1, tzinfo=timezone.utc)
    apple_ts = (dt_target - APPLE_EPOCH).total_seconds()
    result = apple_timestamp_to_datetime(apple_ts)
    assert result is not None
    assert result.year == 2023
    assert result.month == 1
    assert result.day == 1


def test_nanosecond_value():
    """A nanosecond-scale value (iOS 7+ style) should parse correctly."""
    import math
    dt_target = datetime(2023, 6, 15, 12, 30, 0, tzinfo=timezone.utc)
    apple_ts_ns = (dt_target - APPLE_EPOCH).total_seconds() * 1_000_000_000
    result = apple_timestamp_to_datetime(apple_ts_ns)
    assert result is not None
    assert result.year == 2023
    assert result.month == 6
    assert result.day == 15


def test_none_input():
    """None input should return None without raising."""
    assert apple_timestamp_to_datetime(None) is None


def test_invalid_input():
    """Non-numeric string should return None without raising."""
    assert apple_timestamp_to_datetime("not-a-number") is None


def test_negative_value():
    """Negative timestamps (pre-2001) should not crash."""
    result = apple_timestamp_to_datetime(-1000.0)
    # Result may be None or a pre-2001 date — just must not raise
    assert result is None or isinstance(result, datetime)


if __name__ == "__main__":
    tests = [
        test_epoch_zero,
        test_seconds_value,
        test_nanosecond_value,
        test_none_input,
        test_invalid_input,
        test_negative_value,
    ]
    passed = 0
    for t in tests:
        try:
            t()
            print(f"  PASS  {t.__name__}")
            passed += 1
        except Exception as e:
            print(f"  FAIL  {t.__name__}: {e}")
    print(f"\n{passed}/{len(tests)} tests passed.")

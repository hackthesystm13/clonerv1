"""Tests for CSV and JSON exporters using in-memory data."""

import json
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.models import Attachment, Conversation, ExportOptions, Message
from app.exporters import export_csv, export_json, export_html


def _make_messages() -> list[Message]:
    return [
        Message(
            rowid=1,
            text="Hey, how are you?",
            date=datetime(2023, 3, 10, 9, 0, 0),
            is_from_me=False,
            handle_id=1,
            handle_str="+15559876543",
            service="iMessage",
        ),
        Message(
            rowid=2,
            text="I'm doing great, thanks!",
            date=datetime(2023, 3, 10, 9, 1, 0),
            is_from_me=True,
            handle_id=None,
            handle_str="+15559876543",
            service="iMessage",
        ),
        Message(
            rowid=3,
            text=None,  # blank message — should display placeholder
            date=datetime(2023, 3, 10, 9, 2, 0),
            is_from_me=False,
            handle_id=1,
            handle_str="+15559876543",
            service="iMessage",
        ),
    ]


def _make_options(tmp_dir: Path) -> ExportOptions:
    conv = Conversation(
        rowid=1,
        chat_identifier="+15559876543",
        display_name="Test Contact",
        service_name="iMessage",
        message_count=3,
    )
    return ExportOptions(
        conversation=conv,
        start_date=datetime(2023, 1, 1),
        end_date=datetime(2023, 12, 31),
        include_attachments=False,
        export_pdf=False,
        export_csv=True,
        export_html=True,
        export_json=True,
        output_dir=tmp_dir,
        db_path=Path("sample_data/sms.db"),
    )


def test_csv_export():
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        msgs = _make_messages()
        opts = _make_options(tmp_path)
        out = export_csv(msgs, opts, tmp_path / "conversation.csv")
        assert out.exists()
        content = out.read_text(encoding="utf-8")
        assert "rowid" in content          # header present
        assert "how are you" in content    # message text present
        assert "[blank or unsupported" in content  # placeholder for None text
        lines = content.strip().splitlines()
        assert len(lines) == 4            # header + 3 messages


def test_json_export():
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        msgs = _make_messages()
        opts = _make_options(tmp_path)
        out = export_json(msgs, opts, tmp_path / "conversation.json")
        assert out.exists()
        data = json.loads(out.read_text(encoding="utf-8"))
        assert len(data) == 3
        assert data[0]["text"] == "Hey, how are you?"
        assert data[2]["text"] == "[blank or unsupported message body]"
        # chronological order
        dates = [d["date"] for d in data]
        assert dates == sorted(dates)


def test_html_export():
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        msgs = _make_messages()
        opts = _make_options(tmp_path)
        out = export_html(msgs, opts, tmp_path / "conversation.html")
        assert out.exists()
        html = out.read_text(encoding="utf-8")
        assert "Message Thread Export" in html
        assert "+15559876543" in html or "Test Contact" in html
        assert "how are you" in html
        assert "blank or unsupported" in html


def test_message_order():
    """Messages must be in chronological order."""
    msgs = _make_messages()
    dates = [m.date for m in msgs]
    assert dates == sorted(dates), "Messages are not in chronological order"


def test_sender_labels():
    msgs = _make_messages()
    assert msgs[0].sender_label == "+15559876543"
    assert msgs[1].sender_label == "Me"


if __name__ == "__main__":
    tests = [
        test_csv_export,
        test_json_export,
        test_html_export,
        test_message_order,
        test_sender_labels,
    ]
    passed = 0
    for t in tests:
        try:
            t()
            print(f"  PASS  {t.__name__}")
            passed += 1
        except Exception as e:
            import traceback
            print(f"  FAIL  {t.__name__}: {e}")
            traceback.print_exc()
    print(f"\n{passed}/{len(tests)} tests passed.")

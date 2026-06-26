#!/usr/bin/env python3
"""
Generate a fake sms.db with realistic iMessage/SMS data for testing.

Usage:
    python sample_data/create_sample_sms_db.py

Creates sample_data/sms.db — safe to open in the Message Thread Exporter
without using any real phone data.
"""

import sqlite3
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

# Add project root to path so we can import utils
sys.path.insert(0, str(Path(__file__).parent.parent))
from app.utils import APPLE_EPOCH


# Convert a datetime to Apple nanosecond timestamp
def to_apple_ns(dt: datetime) -> int:
    utc = dt.astimezone(timezone.utc)
    delta = utc - APPLE_EPOCH
    return int(delta.total_seconds() * 1_000_000_000)


OUTPUT_PATH = Path(__file__).parent / "sms.db"


def create_sample_db():
    if OUTPUT_PATH.exists():
        OUTPUT_PATH.unlink()

    conn = sqlite3.connect(OUTPUT_PATH)
    c = conn.cursor()

    # -----------------------------------------------------------------
    # Schema (mirrors real sms.db structure)
    # -----------------------------------------------------------------
    c.executescript("""
        CREATE TABLE handle (
            ROWID        INTEGER PRIMARY KEY AUTOINCREMENT,
            id           TEXT NOT NULL,
            service      TEXT NOT NULL DEFAULT 'iMessage',
            uncanonicalized_id TEXT
        );

        CREATE TABLE chat (
            ROWID            INTEGER PRIMARY KEY AUTOINCREMENT,
            guid             TEXT UNIQUE,
            style            INTEGER DEFAULT 45,
            state            INTEGER DEFAULT 0,
            account          TEXT,
            properties       BLOB,
            chat_identifier  TEXT,
            service_name     TEXT DEFAULT 'iMessage',
            room_name        TEXT,
            account_login    TEXT,
            is_archived      INTEGER DEFAULT 0,
            last_addressed_handle TEXT,
            display_name     TEXT,
            group_id         TEXT,
            is_filtered      INTEGER DEFAULT 0,
            successful_query INTEGER DEFAULT 0
        );

        CREATE TABLE message (
            ROWID              INTEGER PRIMARY KEY AUTOINCREMENT,
            guid               TEXT UNIQUE,
            text               TEXT,
            replace            INTEGER DEFAULT 0,
            service_center     TEXT,
            handle_id          INTEGER DEFAULT 0,
            subject            TEXT,
            country            TEXT,
            attributedBody     BLOB,
            version            INTEGER DEFAULT 0,
            type               INTEGER DEFAULT 0,
            service            TEXT,
            account            TEXT,
            account_guid       TEXT,
            error              INTEGER DEFAULT 0,
            date               INTEGER,
            date_read          INTEGER,
            date_delivered     INTEGER,
            is_delivered       INTEGER DEFAULT 0,
            is_finished        INTEGER DEFAULT 0,
            is_emote           INTEGER DEFAULT 0,
            is_from_me         INTEGER DEFAULT 0,
            is_empty           INTEGER DEFAULT 0,
            is_delayed         INTEGER DEFAULT 0,
            is_auto_reply      INTEGER DEFAULT 0,
            is_prepared        INTEGER DEFAULT 0,
            is_read            INTEGER DEFAULT 0,
            is_system_message  INTEGER DEFAULT 0,
            is_sent            INTEGER DEFAULT 1,
            has_dd_results     INTEGER DEFAULT 0,
            is_service_message INTEGER DEFAULT 0,
            is_forward         INTEGER DEFAULT 0,
            was_downgraded     INTEGER DEFAULT 0,
            is_archive         INTEGER DEFAULT 0,
            cache_has_attachments INTEGER DEFAULT 0,
            cache_roomnames    TEXT,
            was_data_detected  INTEGER DEFAULT 0,
            was_deduplicated   INTEGER DEFAULT 0,
            is_audio_message   INTEGER DEFAULT 0,
            is_played          INTEGER DEFAULT 0,
            item_type          INTEGER DEFAULT 0,
            other_handle       INTEGER DEFAULT -1,
            group_title        TEXT,
            group_action_type  INTEGER DEFAULT 0,
            share_status       INTEGER DEFAULT 0,
            share_direction    INTEGER DEFAULT 0,
            is_expirable       INTEGER DEFAULT 0,
            expire_state       INTEGER DEFAULT 0,
            message_action_type INTEGER DEFAULT 0,
            message_source     INTEGER DEFAULT 0,
            balloon_bundle_id  TEXT,
            associated_message_guid TEXT,
            associated_message_type INTEGER DEFAULT 0,
            expressive_send_style_id TEXT,
            associated_message_range_location INTEGER DEFAULT 0,
            associated_message_range_length INTEGER DEFAULT 0,
            time_expressive_send_played INTEGER DEFAULT 0,
            message_summary_info BLOB,
            ck_sync_state      INTEGER DEFAULT 0,
            ck_record_id       TEXT,
            ck_record_change_tag TEXT,
            destination_caller_id TEXT,
            sr_ck_sync_state   INTEGER DEFAULT 0,
            sr_ck_record_id    TEXT,
            sr_ck_record_change_tag TEXT,
            is_corrupt         INTEGER DEFAULT 0,
            reply_to_guid      TEXT,
            sort_id            INTEGER DEFAULT 0,
            is_spam            INTEGER DEFAULT 0,
            has_unseen_mention  INTEGER DEFAULT 0,
            thread_originator_guid TEXT,
            thread_originator_part TEXT,
            syndication_ranges TEXT,
            was_delivered_quietly INTEGER DEFAULT 0,
            did_notify_recipient  INTEGER DEFAULT 0
        );

        CREATE TABLE chat_message_join (
            chat_id    INTEGER,
            message_id INTEGER,
            message_date INTEGER DEFAULT 0,
            PRIMARY KEY (chat_id, message_id)
        );

        CREATE TABLE attachment (
            ROWID          INTEGER PRIMARY KEY AUTOINCREMENT,
            guid           TEXT UNIQUE,
            created_date   INTEGER DEFAULT 0,
            start_date     INTEGER DEFAULT 0,
            filename       TEXT,
            uti            TEXT,
            mime_type      TEXT,
            transfer_state INTEGER DEFAULT 0,
            is_outgoing    INTEGER DEFAULT 0,
            user_info      BLOB,
            transfer_name  TEXT,
            total_bytes    INTEGER DEFAULT 0,
            is_sticker     INTEGER DEFAULT 0,
            sticker_user_info BLOB,
            convo_id       TEXT,
            hide_attachment INTEGER DEFAULT 0,
            ck_sync_state  INTEGER DEFAULT 0,
            ck_record_id   TEXT,
            ck_record_change_tag TEXT,
            original_guid  TEXT,
            is_commsafety_sensitive INTEGER DEFAULT 0
        );

        CREATE TABLE message_attachment_join (
            message_id    INTEGER,
            attachment_id INTEGER,
            PRIMARY KEY (message_id, attachment_id)
        );

        CREATE TABLE chat_handle_join (
            chat_id   INTEGER,
            handle_id INTEGER,
            PRIMARY KEY (chat_id, handle_id)
        );
    """)

    # -----------------------------------------------------------------
    # Handles (contacts)
    # -----------------------------------------------------------------
    handles = [
        (1, "+15551234567", "iMessage"),
        (2, "+15559876543", "SMS"),
        (3, "alice@example.com", "iMessage"),
    ]
    c.executemany("INSERT INTO handle VALUES (?,?,?,NULL)", handles)

    # -----------------------------------------------------------------
    # Chats
    # -----------------------------------------------------------------
    chats = [
        (1, "chat001", "+15551234567", "iMessage", "Mom"),
        (2, "chat002", "+15559876543", "SMS", ""),
        (3, "chat003", "alice@example.com", "iMessage", "Work Chat"),
    ]
    c.execute("INSERT INTO chat(ROWID,guid,chat_identifier,service_name,display_name) VALUES (?,?,?,?,?)", (1,"chat001","+15551234567","iMessage","Mom"))
    c.execute("INSERT INTO chat(ROWID,guid,chat_identifier,service_name,display_name) VALUES (?,?,?,?,?)", (2,"chat002","+15559876543","SMS",""))
    c.execute("INSERT INTO chat(ROWID,guid,chat_identifier,service_name,display_name) VALUES (?,?,?,?,?)", (3,"chat003","alice@example.com","iMessage","Work Chat"))

    c.execute("INSERT INTO chat_handle_join VALUES (1, 1)")
    c.execute("INSERT INTO chat_handle_join VALUES (2, 2)")
    c.execute("INSERT INTO chat_handle_join VALUES (3, 3)")

    # -----------------------------------------------------------------
    # Messages: generate a realistic conversation for each chat
    # -----------------------------------------------------------------
    base_time = datetime(2023, 3, 10, 9, 0, 0, tzinfo=timezone.utc)

    def insert_msg(rowid, chat_id, handle_id, is_from_me, text, offset_minutes, service="iMessage"):
        ts = to_apple_ns(base_time + timedelta(minutes=offset_minutes))
        guid = f"msg-{rowid:04d}"
        c.execute(
            "INSERT INTO message(ROWID,guid,text,handle_id,is_from_me,date,service,is_finished,is_sent) "
            "VALUES (?,?,?,?,?,?,?,1,1)",
            (rowid, guid, text, handle_id, is_from_me, ts, service),
        )
        c.execute(
            "INSERT INTO chat_message_join(chat_id,message_id,message_date) VALUES (?,?,?)",
            (chat_id, rowid, ts),
        )

    # Chat 1: Mom — iMessage
    conv1 = [
        (1, 1, 1, 0, "Hi honey, how are you doing?", 0),
        (2, 1, 0, 1, "I'm great Mom! Just got home from work.", 2),
        (3, 1, 1, 0, "Are you eating well? 🍎", 5),
        (4, 1, 0, 1, "Yes Mom, I promise. I made pasta tonight.", 7),
        (5, 1, 1, 0, "That's good. Don't forget to call Grandma.", 10),
        (6, 1, 0, 1, "I will! Talk soon ❤️", 12),
        (7, 1, 1, 0, "Love you. Goodnight!", 15),
        (8, 1, 0, 1, "Love you too Mom. Night! 😘", 17),
    ]
    for args in conv1:
        insert_msg(*args)

    # Chat 2: Unknown contact — SMS
    base_time2 = datetime(2023, 4, 5, 14, 0, 0, tzinfo=timezone.utc)
    def insert_msg2(rowid, chat_id, handle_id, is_from_me, text, offset_minutes, service="SMS"):
        ts = to_apple_ns(base_time2 + timedelta(minutes=offset_minutes))
        guid = f"msg-{rowid:04d}"
        c.execute(
            "INSERT INTO message(ROWID,guid,text,handle_id,is_from_me,date,service,is_finished,is_sent) "
            "VALUES (?,?,?,?,?,?,?,1,1)",
            (rowid, guid, text, handle_id, is_from_me, ts, service),
        )
        c.execute(
            "INSERT INTO chat_message_join(chat_id,message_id,message_date) VALUES (?,?,?)",
            (chat_id, rowid, ts),
        )

    conv2 = [
        (20, 2, 2, 0, "Your package has been delivered.", 0, "SMS"),
        (21, 2, 0, 1, "Great, thanks!", 3, "SMS"),
        (22, 2, 2, 0, "Please rate your delivery experience.", 60, "SMS"),
        (23, 2, 0, 1, "", 61, "SMS"),   # blank message
        (24, 2, 2, 0, "Is there anything else I can help with?", 120, "SMS"),
    ]
    for args in conv2:
        insert_msg2(*args)

    # Chat 3: Alice — work iMessage
    base_time3 = datetime(2023, 5, 22, 9, 30, 0, tzinfo=timezone.utc)
    def insert_msg3(rowid, chat_id, handle_id, is_from_me, text, offset_minutes, service="iMessage"):
        ts = to_apple_ns(base_time3 + timedelta(minutes=offset_minutes))
        guid = f"msg-{rowid:04d}"
        c.execute(
            "INSERT INTO message(ROWID,guid,text,handle_id,is_from_me,date,service,is_finished,is_sent) "
            "VALUES (?,?,?,?,?,?,?,1,1)",
            (rowid, guid, text, handle_id, is_from_me, ts, service),
        )
        c.execute(
            "INSERT INTO chat_message_join(chat_id,message_id,message_date) VALUES (?,?,?)",
            (chat_id, rowid, ts),
        )

    conv3 = [
        (40, 3, 3, 0, "Hey, did you get a chance to review the proposal?", 0),
        (41, 3, 0, 1, "Yes! Looks really good. I left a few comments.", 5),
        (42, 3, 3, 0, "Perfect. The client meeting is at 3pm.", 8),
        (43, 3, 0, 1, "Got it. Should I bring the prototype?", 10),
        (44, 3, 3, 0, "Definitely! They'll love it.", 12),
        (45, 3, 0, 1, "Great, see you there 👍", 14),
        (46, 3, 3, 0, "Also, can you send me the updated slide deck?", 30),
        (47, 3, 0, 1, "Sending now. Check your email.", 32),
        (48, 3, 3, 0, "Got it. Thanks!", 35),
        (49, 3, 0, 1, "No problem! See you at 3.", 37),
    ]
    for args in conv3:
        insert_msg3(*args)

    # -----------------------------------------------------------------
    # Sample attachment (no actual file, just metadata)
    # -----------------------------------------------------------------
    att_ts = to_apple_ns(base_time + timedelta(minutes=5))
    c.execute(
        "INSERT INTO attachment(ROWID,guid,filename,mime_type,transfer_name,total_bytes,created_date) "
        "VALUES (?,?,?,?,?,?,?)",
        (
            1,
            "att-0001",
            "~/Library/SMS/Attachments/ab/00/image.jpg",
            "image/jpeg",
            "image.jpg",
            204800,
            att_ts,
        ),
    )
    # Link attachment to message 3 (one of Mom's messages)
    c.execute("INSERT INTO message_attachment_join VALUES (3, 1)")

    conn.commit()
    conn.close()
    print(f"Sample database created: {OUTPUT_PATH}")
    print(f"  3 conversations, ~23 messages, 1 attachment record")
    print(f"\nNow open Message Thread Exporter and load this file:")
    print(f"  {OUTPUT_PATH.resolve()}")


if __name__ == "__main__":
    create_sample_db()

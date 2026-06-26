# Message Thread Exporter

A local desktop app for exporting iPhone iMessage and SMS threads from a local iPhone backup or extracted `sms.db` file. Everything runs on your machine — no data is sent anywhere.

> **Privacy warning:** Exported message threads may contain private, sensitive, or legally significant information. Store exported files securely and handle them with care.

---

## What it does

- Opens an iPhone Messages database (`sms.db`) or a local iTunes/Finder backup folder
- Lists all conversations with contact names, message counts, and date ranges
- Lets you filter by name, phone number, or email
- Exports the selected conversation as **HTML, PDF, CSV, and/or JSON**
- Copies attachments into an `attachments/` folder
- Writes `metadata.json` (export details) and `hashes.txt` (SHA-256 file integrity)

---

## Requirements

- **Python 3.11 or later** — https://www.python.org/downloads/
- A local (unencrypted) iPhone backup or an extracted `sms.db` file
- Optional: system libraries for WeasyPrint PDF export (see below)

---

## Installation

### macOS / Linux

```bash
# 1. Clone or download this project
cd message-thread-exporter

# 2. Create a virtual environment
python3 -m venv .venv

# 3. Activate it
source .venv/bin/activate

# 4. Install dependencies
pip install -r requirements.txt
```

### Windows

```cmd
cd message-thread-exporter

python -m venv .venv

.venv\Scripts\activate

pip install -r requirements.txt
```

---

## PDF export — system library setup

WeasyPrint requires system libraries. If PDF export fails, install these first:

### macOS (Homebrew)
```bash
brew install pango gdk-pixbuf libffi cairo
```

### Ubuntu / Debian
```bash
sudo apt-get install libpango-1.0-0 libpangoft2-1.0-0 libgdk-pixbuf-2.0-0 libcairo2
```

### Windows
WeasyPrint on Windows needs GTK3. The easiest path:
```
pip install weasyprint
```
If it still fails, use the Playwright fallback:
```bash
pip install playwright
playwright install chromium
```

If neither PDF engine is available, HTML, CSV, and JSON export still work.

---

## Generate the sample/demo database

Creates a fake `sms.db` with 3 conversations and ~23 messages so you can test the app without using real phone data.

### macOS / Linux
```bash
python sample_data/create_sample_sms_db.py
```

### Windows
```cmd
python sample_data\create_sample_sms_db.py
```

---

## Run the app

### macOS / Linux
```bash
python main.py
```

### Windows
```cmd
python main.py
```

---

## How to use

1. **Run the app** (`python main.py`)
2. Click **"Select sms.db File…"** and choose `sample_data/sms.db` (or your real sms.db)
   — *or* click **"Select iPhone Backup Folder…"** to point at an iTunes/Finder backup
3. The **Conversations** table populates on the left
4. Click a conversation to select it
5. (Optional) Set a **date range** and adjust **Export Formats**
6. Click **"Browse…"** under Output Folder to choose where to save
7. Click **"Export Selected Thread"**
8. The export folder opens when complete

### Output folder structure

```
Message_Thread_Export_2024-01-15_14-30-00/
  conversation.html
  conversation.pdf
  conversation.csv
  conversation.json
  metadata.json
  hashes.txt
  attachments/
    image.jpg
    ...
```

---

## How to select your real sms.db

**Option 1 — From an unencrypted iTunes/Finder backup:**
1. Connect your iPhone to your Mac or Windows PC
2. Open Finder (Mac) or iTunes (Windows)
3. Select your device → click **Back Up Now**
4. Make sure **"Encrypt local backup"** is **unchecked** (or decrypt it first)
5. Use **"Select iPhone Backup Folder…"** and point to the backup directory:
   - **macOS:** `~/Library/Application Support/MobileSync/Backup/<device-id>/`
   - **Windows:** `%APPDATA%\Apple Computer\MobileSync\Backup\<device-id>\`

**Option 2 — Extracted sms.db:**
If you already have an `sms.db` file from a previous extraction, use
**"Select sms.db File…"** and open it directly.

---

## Run tests

```bash
python tests/test_timestamp.py
python tests/test_exporters.py
```

Or with pytest:
```bash
pytest tests/
```

---

## Version 1 — Limitations

- **Encrypted backups not supported.** The app detects encrypted backups and shows a helpful message, but cannot decrypt them. Use an unencrypted backup.
- **Contact name lookup not implemented.** The app shows the phone number or email. A future version will read the contacts database.
- **Reactions and Tapbacks** (like ❤️ on a message) appear as raw iMessage objects with `[blank or unsupported message body]` — the original reaction text is embedded in `attributedBody` BLOB, which is not decoded in v1.
- **Group chats** are listed but display names may be empty for some group threads.
- **Attachment previews** in HTML/PDF are limited to linked filenames — inline image rendering requires the backup folder to be selected (not just a bare sms.db).
- **PDF export** requires WeasyPrint or Playwright to be installed (see setup above).

---

## Planned version 2 features

1. Encrypted backup decryption (with user-supplied password)
2. Contact name resolution from AddressBook database in the backup
3. Inline image rendering in HTML/PDF for image attachments
4. `attributedBody` BLOB decoder for reactions and rich text
5. Bulk export (all conversations at once)
6. Search inside conversations
7. Dark mode UI
8. Windows/macOS packaged .exe / .app bundles

---

## Project structure

```
message-thread-exporter/
  main.py                          # Entry point
  requirements.txt
  README.md
  app/
    __init__.py
    models.py                      # Dataclasses: Message, Conversation, etc.
    db_reader.py                   # SQLite reader with schema-adaptive queries
    exporters.py                   # HTML, PDF, CSV, JSON export logic
    backup_locator.py              # Find sms.db inside an iPhone backup
    utils.py                       # Timestamp conversion, hashing, logging
    ui.py                          # PySide6 desktop interface
  tests/
    test_timestamp.py
    test_exporters.py
  sample_data/
    create_sample_sms_db.py        # Generates a fake sms.db for testing
```

---

## Privacy and security

- All processing is **local only** — no network calls are made.
- No message content is sent to any API, cloud service, or third party.
- The app does not modify the source database (opened read-only).
- Exported files are plain HTML/CSV/JSON/PDF stored only in the folder you choose.

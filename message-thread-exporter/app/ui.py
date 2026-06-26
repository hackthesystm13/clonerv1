"""
Main PySide6 desktop UI for Message Thread Exporter.
"""

import logging
import traceback
from datetime import datetime
from pathlib import Path
from typing import Optional

from PySide6.QtCore import (
    QDate,
    QObject,
    QRunnable,
    Qt,
    QThreadPool,
    Signal,
    Slot,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QDateEdit,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSplitter,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .backup_locator import locate_sms_db_in_backup
from .db_reader import SMSDatabase
from .exporters import run_export
from .models import Conversation, ExportOptions
from .utils import safe_filename

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Background worker (keeps UI responsive during export)
# ---------------------------------------------------------------------------

class _WorkerSignals(QObject):
    progress = Signal(str)
    finished = Signal(dict)
    error = Signal(str)


class _ExportWorker(QRunnable):
    """Runs the export in a thread pool so the UI stays responsive."""

    def __init__(self, messages, options):
        super().__init__()
        self.messages = messages
        self.options = options
        self.signals = _WorkerSignals()

    @Slot()
    def run(self):
        try:
            result = run_export(
                self.messages,
                self.options,
                progress_callback=lambda s: self.signals.progress.emit(s),
            )
            self.signals.finished.emit(result)
        except Exception as e:
            logger.exception("Export worker error")
            self.signals.error.emit(f"{type(e).__name__}: {e}\n\n{traceback.format_exc()}")


# ---------------------------------------------------------------------------
# Main Window
# ---------------------------------------------------------------------------

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Message Thread Exporter")
        self.resize(1100, 750)

        self._db: Optional[SMSDatabase] = None
        self._conversations: list[Conversation] = []
        self._filtered_conversations: list[Conversation] = []
        self._db_path: Optional[Path] = None
        self._backup_folder: Optional[Path] = None

        self._build_ui()
        self._log("Ready. Open an sms.db file or an iPhone backup folder to begin.")

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)
        root_layout.setSpacing(8)
        root_layout.setContentsMargins(12, 12, 12, 12)

        # Top bar: file pickers
        root_layout.addWidget(self._build_source_panel())

        # Splitter: left = conversation list, right = export options
        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(self._build_conversation_panel())
        splitter.addWidget(self._build_export_panel())
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        root_layout.addWidget(splitter, stretch=1)

        # Log / status area
        root_layout.addWidget(self._build_log_panel())

        # Status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("No database loaded.")

    def _build_source_panel(self) -> QGroupBox:
        box = QGroupBox("Data Source")
        layout = QHBoxLayout(box)

        self._btn_open_db = QPushButton("Select sms.db File…")
        self._btn_open_db.setToolTip("Browse to an extracted sms.db Messages database")
        self._btn_open_db.clicked.connect(self._on_open_db)

        self._btn_open_backup = QPushButton("Select iPhone Backup Folder…")
        self._btn_open_backup.setToolTip("Browse to a local iTunes/Finder backup folder")
        self._btn_open_backup.clicked.connect(self._on_open_backup)

        self._source_label = QLabel("No source selected.")
        self._source_label.setWordWrap(True)

        layout.addWidget(self._btn_open_db)
        layout.addWidget(self._btn_open_backup)
        layout.addWidget(self._source_label, stretch=1)
        return box

    def _build_conversation_panel(self) -> QGroupBox:
        box = QGroupBox("Conversations")
        layout = QVBoxLayout(box)

        # Search bar
        search_row = QHBoxLayout()
        search_row.addWidget(QLabel("Filter:"))
        self._search_box = QLineEdit()
        self._search_box.setPlaceholderText("Name, phone, email…")
        self._search_box.textChanged.connect(self._apply_filter)
        search_row.addWidget(self._search_box)
        layout.addLayout(search_row)

        # Table
        self._conv_table = QTableWidget(0, 5)
        self._conv_table.setHorizontalHeaderLabels(
            ["Contact / Thread ID", "Service", "Messages", "First", "Last"]
        )
        self._conv_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self._conv_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self._conv_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self._conv_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self._conv_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self._conv_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self._conv_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self._conv_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self._conv_table.verticalHeader().setVisible(False)
        self._conv_table.itemSelectionChanged.connect(self._on_conversation_selected)
        layout.addWidget(self._conv_table)

        self._conv_count_label = QLabel("0 conversations loaded.")
        layout.addWidget(self._conv_count_label)
        return box

    def _build_export_panel(self) -> QGroupBox:
        box = QGroupBox("Export Options")
        layout = QVBoxLayout(box)
        layout.setSpacing(10)

        # Selected conversation display
        self._selected_label = QLabel("No conversation selected.")
        self._selected_label.setWordWrap(True)
        layout.addWidget(self._selected_label)

        # Date range
        date_box = QGroupBox("Date Range")
        date_layout = QVBoxLayout(date_box)
        start_row = QHBoxLayout()
        start_row.addWidget(QLabel("Start:"))
        self._start_date = QDateEdit()
        self._start_date.setCalendarPopup(True)
        self._start_date.setDate(QDate(2010, 1, 1))
        self._start_date.setToolTip("Leave at 2010-01-01 to include all early messages")
        start_row.addWidget(self._start_date)
        date_layout.addLayout(start_row)

        end_row = QHBoxLayout()
        end_row.addWidget(QLabel("  End:"))
        self._end_date = QDateEdit()
        self._end_date.setCalendarPopup(True)
        self._end_date.setDate(QDate.currentDate())
        end_row.addWidget(self._end_date)
        date_layout.addLayout(end_row)
        layout.addWidget(date_box)

        # Format checkboxes
        fmt_box = QGroupBox("Export Formats")
        fmt_layout = QVBoxLayout(fmt_box)
        self._chk_html = QCheckBox("HTML (always generated)")
        self._chk_html.setChecked(True)
        self._chk_pdf = QCheckBox("PDF")
        self._chk_pdf.setChecked(True)
        self._chk_csv = QCheckBox("CSV")
        self._chk_csv.setChecked(True)
        self._chk_json = QCheckBox("JSON")
        self._chk_json.setChecked(True)
        for chk in (self._chk_html, self._chk_pdf, self._chk_csv, self._chk_json):
            fmt_layout.addWidget(chk)
        layout.addWidget(fmt_box)

        # Attachments
        self._chk_attachments = QCheckBox("Include Attachments")
        self._chk_attachments.setChecked(True)
        layout.addWidget(self._chk_attachments)

        # Output folder
        out_box = QGroupBox("Output Folder")
        out_layout = QHBoxLayout(out_box)
        self._output_label = QLabel(str(Path.home() / "Desktop"))
        self._output_label.setWordWrap(True)
        self._btn_output = QPushButton("Browse…")
        self._btn_output.clicked.connect(self._on_choose_output)
        out_layout.addWidget(self._output_label, stretch=1)
        out_layout.addWidget(self._btn_output)
        layout.addWidget(out_box)

        # Export button + progress
        self._btn_export = QPushButton("Export Selected Thread")
        self._btn_export.setEnabled(False)
        self._btn_export.setStyleSheet(
            "QPushButton { background: #007AFF; color: white; font-weight: bold; "
            "padding: 8px; border-radius: 6px; }"
            "QPushButton:disabled { background: #aaa; }"
        )
        self._btn_export.clicked.connect(self._on_export)
        layout.addWidget(self._btn_export)

        self._progress_bar = QProgressBar()
        self._progress_bar.setRange(0, 0)  # indeterminate
        self._progress_bar.setVisible(False)
        layout.addWidget(self._progress_bar)

        layout.addStretch()
        return box

    def _build_log_panel(self) -> QGroupBox:
        box = QGroupBox("Status / Log")
        layout = QVBoxLayout(box)
        box.setMaximumHeight(180)
        self._log_area = QTextEdit()
        self._log_area.setReadOnly(True)
        self._log_area.setMaximumHeight(150)
        layout.addWidget(self._log_area)
        return box

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    def _on_open_db(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select sms.db", str(Path.home()), "SQLite DB (*.db);;All files (*)"
        )
        if not path:
            return
        self._load_db(Path(path), backup_folder=None)

    def _on_open_backup(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Select iPhone Backup Folder", str(Path.home())
        )
        if not folder:
            return
        backup_path = Path(folder)
        self._log(f"Locating sms.db inside backup: {backup_path}")
        try:
            db_path = locate_sms_db_in_backup(backup_path)
        except RuntimeError as e:
            msg = str(e)
            if "ENCRYPTED_BACKUP" in msg:
                QMessageBox.warning(
                    self,
                    "Encrypted Backup",
                    "Encrypted backup parsing is not implemented yet.\n\n"
                    "For version 1, please provide an extracted sms.db file.\n\n"
                    "To extract: connect your iPhone, open iTunes/Finder, "
                    "make an UNENCRYPTED backup, then select the backup folder here.\n\n"
                    "Alternatively, copy sms.db directly from a jailbroken device "
                    "or use a third-party extractor.",
                )
            else:
                QMessageBox.critical(self, "Backup Error", msg)
            return

        if db_path is None:
            QMessageBox.warning(
                self,
                "Not Found",
                "Could not locate sms.db inside the selected backup folder.\n\n"
                "Make sure you selected the correct backup directory "
                "(it should contain a Manifest.plist file).",
            )
            return

        self._log(f"Found sms.db at: {db_path}")
        self._load_db(db_path, backup_folder=backup_path)

    def _load_db(self, db_path: Path, backup_folder: Optional[Path]):
        """Open the database and populate the conversation list."""
        if self._db:
            self._db.close()

        self._db_path = db_path
        self._backup_folder = backup_folder

        try:
            self._db = SMSDatabase(db_path)
            self._db.open()
            self._db.validate_required_tables()
        except RuntimeError as e:
            QMessageBox.critical(self, "Database Error", str(e))
            self._db = None
            return

        self._log(f"Opened: {db_path}")
        self._source_label.setText(f"Database: {db_path}")
        self.status_bar.showMessage(f"Loaded: {db_path}")

        try:
            self._conversations = self._db.load_conversations()
        except RuntimeError as e:
            QMessageBox.critical(self, "Load Error", str(e))
            return

        self._apply_filter()
        self._log(f"Loaded {len(self._conversations)} conversation(s).")

    def _apply_filter(self):
        query = self._search_box.text().strip().lower()
        if query:
            self._filtered_conversations = [
                c for c in self._conversations
                if query in c.label.lower() or query in c.chat_identifier.lower()
            ]
        else:
            self._filtered_conversations = list(self._conversations)

        self._populate_table(self._filtered_conversations)
        self._conv_count_label.setText(
            f"{len(self._filtered_conversations)} of {len(self._conversations)} conversations"
        )

    def _populate_table(self, conversations: list[Conversation]):
        self._conv_table.setRowCount(0)
        for conv in conversations:
            row = self._conv_table.rowCount()
            self._conv_table.insertRow(row)
            self._conv_table.setItem(row, 0, QTableWidgetItem(conv.label))
            self._conv_table.setItem(row, 1, QTableWidgetItem(conv.service_name))
            self._conv_table.setItem(row, 2, QTableWidgetItem(str(conv.message_count)))
            self._conv_table.setItem(row, 3, QTableWidgetItem(conv.first_date_str))
            self._conv_table.setItem(row, 4, QTableWidgetItem(conv.last_date_str))

    def _on_conversation_selected(self):
        rows = self._conv_table.selectedItems()
        if not rows:
            self._btn_export.setEnabled(False)
            self._selected_label.setText("No conversation selected.")
            return
        idx = self._conv_table.currentRow()
        if idx < 0 or idx >= len(self._filtered_conversations):
            return
        conv = self._filtered_conversations[idx]
        self._selected_label.setText(
            f"Selected: {conv.label}\n"
            f"Thread ID: {conv.chat_identifier}\n"
            f"Messages: {conv.message_count}"
        )
        self._btn_export.setEnabled(True)

    def _on_choose_output(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Select Output Folder", self._output_label.text()
        )
        if folder:
            self._output_label.setText(folder)

    def _on_export(self):
        idx = self._conv_table.currentRow()
        if idx < 0 or self._db is None:
            return

        conv = self._filtered_conversations[idx]

        # Build timestamped output subfolder
        ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        base_out = Path(self._output_label.text())
        output_dir = base_out / f"Message_Thread_Export_{ts}"

        start_qdate = self._start_date.date()
        end_qdate = self._end_date.date()
        start_dt = datetime(start_qdate.year(), start_qdate.month(), start_qdate.day(), 0, 0, 0)
        end_dt = datetime(end_qdate.year(), end_qdate.month(), end_qdate.day(), 23, 59, 59)

        options = ExportOptions(
            conversation=conv,
            start_date=start_dt,
            end_date=end_dt,
            include_attachments=self._chk_attachments.isChecked(),
            export_pdf=self._chk_pdf.isChecked(),
            export_csv=self._chk_csv.isChecked(),
            export_html=self._chk_html.isChecked(),
            export_json=self._chk_json.isChecked(),
            output_dir=output_dir,
            db_path=self._db_path,
        )

        # Load messages
        self._log(f"Loading messages for: {conv.label}")
        try:
            messages = self._db.load_messages(conv, start_dt, end_dt)
        except RuntimeError as e:
            QMessageBox.critical(self, "Load Error", str(e))
            return

        if not messages:
            QMessageBox.information(
                self, "No Messages",
                "No messages found for the selected conversation and date range.\n"
                "Try widening the date range."
            )
            return

        # Attach attachment metadata (file lookups happen during copy)
        if options.include_attachments:
            self._db.attach_all_attachments(messages)
            if self._backup_folder:
                from .backup_locator import resolve_attachment_path
                for msg in messages:
                    for att in msg.attachments:
                        att.local_path = resolve_attachment_path(
                            self._backup_folder, att.filename
                        )

        self._log(f"Exporting {len(messages)} messages to: {output_dir}")
        self._btn_export.setEnabled(False)
        self._progress_bar.setVisible(True)

        # Run in background thread
        worker = _ExportWorker(messages, options)
        worker.signals.progress.connect(self._log)
        worker.signals.finished.connect(self._on_export_done)
        worker.signals.error.connect(self._on_export_error)
        QThreadPool.globalInstance().start(worker)

    @Slot(dict)
    def _on_export_done(self, result: dict):
        self._progress_bar.setVisible(False)
        self._btn_export.setEnabled(True)

        out_dir = result["output_dir"]
        files = result["exported_files"]
        errors = result["errors"]

        summary = (
            f"Export complete!\n\n"
            f"Output folder: {out_dir}\n"
            f"Files written: {len(files)}\n"
            f"Attachments: {result['attachment_count']}\n"
        )
        if errors:
            summary += f"\nWarnings / non-fatal errors:\n" + "\n".join(f"  • {e}" for e in errors)

        self._log(summary)
        QMessageBox.information(self, "Export Complete", summary)
        self.status_bar.showMessage(f"Exported to {out_dir}")

    @Slot(str)
    def _on_export_error(self, error_msg: str):
        self._progress_bar.setVisible(False)
        self._btn_export.setEnabled(True)
        self._log(f"ERROR: {error_msg}")
        QMessageBox.critical(self, "Export Failed", error_msg)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _log(self, message: str):
        ts = datetime.now().strftime("%H:%M:%S")
        self._log_area.append(f"[{ts}] {message}")
        logger.info(message)

    def closeEvent(self, event):
        if self._db:
            self._db.close()
        super().closeEvent(event)

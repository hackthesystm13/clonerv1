#!/usr/bin/env python3
"""
Message Thread Exporter — entry point.

Usage:
    python main.py

Requires Python 3.11+ and the packages listed in requirements.txt.
"""

import sys
from pathlib import Path

# Ensure the project root is on the path (needed when running as a script)
sys.path.insert(0, str(Path(__file__).parent))

from app.utils import setup_logging

LOG_PATH = Path(__file__).parent / "app.log"


def main():
    setup_logging(LOG_PATH)

    try:
        from PySide6.QtWidgets import QApplication
    except ImportError:
        print(
            "ERROR: PySide6 is not installed.\n"
            "Run:  pip install PySide6\n"
            "  or:  pip install -r requirements.txt"
        )
        sys.exit(1)

    app = QApplication(sys.argv)
    app.setApplicationName("Message Thread Exporter")
    app.setOrganizationName("Local")

    from app.ui import MainWindow
    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()

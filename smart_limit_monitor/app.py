# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import sys

from PyQt5.QtWidgets import QApplication


def main() -> int:
    from .meta import __app_name__, __package_name__

    application = QApplication.instance() or QApplication(sys.argv)
    application.setApplicationName(__app_name__)
    application.setApplicationDisplayName(__app_name__)
    application.setOrganizationName(__package_name__)
    application.setQuitOnLastWindowClosed(False)

    from .run import run

    return run(application, sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())

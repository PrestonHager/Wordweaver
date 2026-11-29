# test/__init__.py

import unittest

from PyQt6.QtCore import QCoreApplication, QEvent
from PyQt6.QtWidgets import QApplication

# The UI tests call deleteLater() on their windows, but no event loop runs between tests,
# so nothing was ever freed. Every later theme.apply() then restyled thousands of old widgets,
# and the suite got slower with each new UI test. After each test's cleanups, delete every
# top-level widget it left behind. Deleting (not closing) skips closeEvent, so no "save
# changes?" prompt can open. Tests don't share widgets between tests, so this is safe.
_do_cleanups = unittest.TestCase.doCleanups

def _do_cleanups_and_free_widgets(self: unittest.TestCase):
    _do_cleanups(self)
    app = QApplication.instance()
    if isinstance(app, QApplication):
        for widget in app.topLevelWidgets():
            widget.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)

unittest.TestCase.doCleanups = _do_cleanups_and_free_widgets

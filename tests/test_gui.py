import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QEventLoop, QTimer
from PyQt6.QtWidgets import QApplication

import gui
import licensing


class GuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.env = patch.dict(
            os.environ,
            {
                "PULSECORE_CONFIG_DIR": self.temp.name,
                "XDG_CONFIG_HOME": self.temp.name,
                "PULSECORE_LICENSE_SECRET": "gui-test-secret",
            },
        )
        self.env.start()
        self.addCleanup(self.env.stop)
        self.window = gui.MainWindow()

    def tearDown(self) -> None:
        self.window.force_quit = True
        self.window.close()

    def test_navigation_and_license_gate(self) -> None:
        self.assertEqual(self.window.stack.count(), 6)
        self.assertEqual(self.window.title_bar.status_chip.text(), "FREE")
        self.assertFalse(self.window.games.apply_button.isEnabled())
        key = licensing.issue_key("pro")
        self.window.license_page.key_input.setText(key)
        self.window.license_page.activate()
        self.assertEqual(self.window.title_bar.status_chip.text(), "PRO")
        self.assertTrue(self.window.games.apply_button.isEnabled())
        self.assertTrue(self.window.downloads.sort_button.isEnabled())
        self.window.license_page.deactivate()
        self.assertEqual(self.window.title_bar.status_chip.text(), "FREE")
        self.assertFalse(self.window.games.apply_button.isEnabled())

    def test_background_task_completes(self) -> None:
        result = []
        loop = QEventLoop()
        button = self.window.cleaner.scan_button
        self.window.run_task(
            lambda: 42,
            on_done=lambda value: (result.append(value), loop.quit()),
            busy=(button,),
        )
        self.assertFalse(button.isEnabled())
        QTimer.singleShot(3000, loop.quit)
        loop.exec()
        self.assertEqual(result, [42])
        self.assertTrue(button.isEnabled())

    def test_pages_render_without_errors(self) -> None:
        for index in range(self.window.stack.count()):
            self.window.show_page(index)
            self.app.processEvents()
        self.window.overview.refresh()
        self.assertIsNotNone(self.window.overview.metrics["cpu"][0].text())


if __name__ == "__main__":
    unittest.main()

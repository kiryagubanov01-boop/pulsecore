import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from core import JunkPreview, JunkTarget, ProcessInfo, SystemCore


class CoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.env = patch.dict(os.environ, {"PULSECORE_CONFIG_DIR": str(self.root / "config")})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.core = SystemCore()

    def test_scan_skips_recent_files_and_symlinks(self) -> None:
        cache = self.root / "cache"
        cache.mkdir()
        old = cache / "old.tmp"
        recent = cache / "recent.tmp"
        old.write_bytes(b"12345")
        recent.write_bytes(b"67890")
        past = time.time() - 7200
        os.utime(old, (past, past))
        link = cache / "link.tmp"
        try:
            link.symlink_to(old)
        except OSError:
            self.skipTest("Symlinks unavailable")
        with patch.object(self.core, "get_junk_targets", return_value=[JunkTarget("cache", "Cache", cache)]):
            previews = self.core.scan_junk(older_than_hours=1)
        self.assertEqual(previews["cache"].count, 1)
        self.assertEqual(previews["cache"].files[0], old)
        self.assertEqual(previews["cache"].size, 5)

    def test_clean_only_selected_previews(self) -> None:
        first = self.root / "first"
        second = self.root / "second"
        for folder in (first, second):
            folder.mkdir()
            target = folder / "item.tmp"
            target.write_bytes(b"x" * 1024)
            past = time.time() - 7200
            os.utime(target, (past, past))
        previews = {
            "first": JunkPreview(JunkTarget("first", "First", first), files=[first / "item.tmp"]),
            "second": JunkPreview(JunkTarget("second", "Second", second), files=[]),
        }
        result = self.core.clean_junk(previews)
        self.assertEqual(result.deleted_items, 1)
        self.assertFalse((first / "item.tmp").exists())
        self.assertTrue((second / "item.tmp").exists())
        self.assertEqual(result.as_dict()["freed_mb"], 0.0)

    def test_sort_downloads_and_undo(self) -> None:
        downloads = self.root / "Downloads"
        downloads.mkdir()
        (downloads / "photo.JPG").write_bytes(b"image")
        (downloads / "notes.pdf").write_bytes(b"text")
        (downloads / "readme.bin").write_bytes(b"keep")
        with patch.object(self.core, "downloads_path", return_value=downloads):
            plan = self.core.plan_downloads()
            self.assertEqual(plan.moved, 2)
            result = self.core.sort_downloads()
            self.assertEqual(result.moved, 2)
            self.assertTrue((downloads / "Images" / "photo.JPG").exists())
            self.assertTrue((downloads / "Documents" / "notes.pdf").exists())
            self.assertTrue((downloads / "readme.bin").exists())
            self.assertTrue(self.core.can_undo_sort())
            undone, errors = self.core.undo_last_sort()
            self.assertEqual(errors, [])
            self.assertEqual(undone, 2)
            self.assertFalse(self.core.can_undo_sort())

    def test_sort_avoids_overwriting_existing_file(self) -> None:
        downloads = self.root / "Downloads"
        images = downloads / "Images"
        images.mkdir(parents=True)
        (downloads / "picture.png").write_bytes(b"new")
        (images / "picture.png").write_bytes(b"old")
        with patch.object(self.core, "downloads_path", return_value=downloads):
            result = self.core.sort_downloads()
        self.assertEqual(result.moved, 1)
        self.assertEqual(result.moves[0].destination.name, "picture_1.png")
        self.assertEqual((images / "picture.png").read_bytes(), b"old")

    def test_game_mode_dry_run_does_not_terminate(self) -> None:
        processes = [ProcessInfo(4242, "chrome", 128.0)]
        with patch.object(self.core, "find_heavy_processes", return_value=processes):
            result = self.core.activate_game_mode(dry_run=True)
        self.assertEqual(result.closed_apps, 0)
        self.assertEqual(result.processes[0].pid, 4242)
        self.assertEqual(result.as_dict()["freed_ram_mb"], 128.0)

    def test_system_stats_shape(self) -> None:
        stats = self.core.get_system_stats()
        for key in ("cpu", "ram_percent", "disk_free_gb", "disk_total_gb", "os"):
            self.assertIn(key, stats)
        self.assertGreaterEqual(stats["ram_percent"], 0)


if __name__ == "__main__":
    unittest.main()

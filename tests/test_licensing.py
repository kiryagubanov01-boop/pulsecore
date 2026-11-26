import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import licensing


class LicenseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.env = patch.dict(
            os.environ,
            {
                "PULSECORE_CONFIG_DIR": self.temp.name,
                "PULSECORE_LICENSE_SECRET": "test-secret",
            },
            clear=False,
        )
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_lifetime_key_roundtrip(self) -> None:
        key = licensing.issue_key("pro")
        license_info = licensing.verify_key(key)
        self.assertIsNotNone(license_info)
        self.assertTrue(license_info.is_pro)
        self.assertTrue(license_info.is_valid)
        self.assertEqual(license_info.expires_at, 0)

    def test_expired_key_rejected(self) -> None:
        key = licensing.issue_key("pro", int(time.time()) + 3600)
        with patch.object(licensing.time, "time", return_value=time.time() + 86400 * 3):
            self.assertIsNone(licensing.verify_key(key))

    def test_tampered_key_rejected(self) -> None:
        key = licensing.issue_key("pro")
        parts = key.split("-")
        tampered = f"{parts[0]}-{parts[1][:-1]}{'A' if parts[1][-1] != 'A' else 'B'}-{parts[2]}"
        self.assertIsNone(licensing.verify_key(tampered))

    def test_wrong_secret_rejected(self) -> None:
        key = licensing.issue_key("pro")
        with patch.dict(os.environ, {"PULSECORE_LICENSE_SECRET": "other-secret"}):
            self.assertIsNone(licensing.verify_key(key))

    def test_activation_lifecycle(self) -> None:
        key = licensing.issue_key("pro")
        self.assertTrue(licensing.activate(key))
        loaded = licensing.load_activation()
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.key, key)
        self.assertTrue(licensing.deactivate())
        self.assertIsNone(licensing.load_activation())

    def test_activation_file_permissions(self) -> None:
        licensing.activate(licensing.issue_key())
        path = Path(licensing.activation_path())
        self.assertTrue(path.exists())
        if os.name != "nt":
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_legacy_keys_are_opt_in(self) -> None:
        legacy = "PULSE-PK14-1792"
        self.assertIsNone(licensing.verify_key(legacy))
        with patch.dict(os.environ, {"PULSECORE_ALLOW_LEGACY_KEYS": "1"}):
            license_info = licensing.verify_key(legacy)
            self.assertIsNotNone(license_info)
            self.assertTrue(license_info.legacy)

    def test_mask_key_hides_middle(self) -> None:
        key = licensing.issue_key()
        masked = licensing.mask_key(key)
        self.assertIn("...", masked)
        self.assertNotIn(key[10:-4], masked)


if __name__ == "__main__":
    unittest.main()

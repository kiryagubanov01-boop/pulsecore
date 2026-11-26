import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import bot
import licensing


class BotTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.env = patch.dict(
            os.environ,
            {
                "PULSECORE_BOT_TOKEN": "123456:TEST_TOKEN",
                "PULSECORE_ADMIN_IDS": "100",
                "PULSECORE_KEYS_FILE": str(Path(self.temp.name) / "issued.json"),
                "PULSECORE_PAYMENT_LINK": "https://example.invalid/pay",
                "PULSECORE_DOWNLOAD_URL": "https://example.invalid/download",
                "PULSECORE_LICENSE_SECRET": "bot-test-secret",
            },
        )
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_config_from_env(self) -> None:
        config = bot.Config.from_env()
        self.assertEqual(config.admin_ids, frozenset({100}))
        self.assertEqual(config.payment_link, "https://example.invalid/pay")

    def test_keystore_roundtrip(self) -> None:
        store = bot.KeyStore(bot.Config.from_env().store_path)
        store.add("PULSE-TEST", 555, "tester")
        self.assertEqual(store.keys_for(555), ["PULSE-TEST"])
        self.assertEqual(store.keys_for(556), [])

    def test_payment_flow_issues_verified_key(self) -> None:
        sales = bot.SalesBot(bot.Config.from_env())
        sales.bot = MagicMock()
        call = SimpleNamespace(
            id=1,
            data="check_payment",
            from_user=SimpleNamespace(id=555, username="tester"),
            message=SimpleNamespace(
                chat=SimpleNamespace(id=555),
                message_id=10,
            ),
        )
        sales.handle_callback(call)
        self.assertTrue(sales.bot.send_message.called)
        admin_call = SimpleNamespace(
            id=2,
            data=next(iter(sales.pending)),
            from_user=SimpleNamespace(id=100, username="admin"),
            message=SimpleNamespace(
                chat=SimpleNamespace(id=100),
                message_id=11,
            ),
        )
        admin_call.data = f"approve:{admin_call.data}:555"
        sales.handle_callback(admin_call)
        keys = sales.store.keys_for(555)
        self.assertEqual(len(keys), 1)
        self.assertIsNotNone(licensing.verify_key(keys[0]))

    def test_non_admin_cannot_approve(self) -> None:
        sales = bot.SalesBot(bot.Config.from_env())
        sales.bot = MagicMock()
        call = SimpleNamespace(
            id=3,
            data="approve:deadbeef:555",
            from_user=SimpleNamespace(id=999, username="intruder"),
            message=SimpleNamespace(
                chat=SimpleNamespace(id=999),
                message_id=12,
            ),
        )
        sales.handle_callback(call)
        self.assertEqual(sales.store.keys_for(555), [])
        sales.bot.send_message.assert_called_with(
            999, "Недостаточно прав для выдачи ключа"
        )


if __name__ == "__main__":
    unittest.main()

"""Notification isolation regression. Never contacts an external service."""

import unittest
from unittest.mock import AsyncMock, Mock, patch

from baijiaan.adapters.feishu import FeishuNotifier, is_verification_user
from baijiaan.schemas.models import ActiveAlert


class NotificationTests(unittest.IsolatedAsyncioTestCase):
    async def test_no_network_for_verification(self):
        notifier = FeishuNotifier("https://example.invalid/")
        uid = "verify_" + "a" * 32
        with patch("baijiaan.adapters.feishu.httpx.AsyncClient") as client:
            for category in ("morning_anomaly", "emergency", "sos", "scam_risk"):
                a = ActiveAlert(user_id=uid, title="test", status="TEST", category=category, level=4)
                result = await notifier.notify(a)
                self.assertFalse(result["sent"])
                self.assertIn("card", result)
            client.assert_not_called()
            self.assertEqual(notifier.suppressed, 4)

    async def test_regular_channel_remains_configured(self):
        self.assertFalse(is_verification_user("verify_family"))
        notifier = FeishuNotifier("https://example.invalid/")
        with patch("baijiaan.adapters.feishu.httpx.AsyncClient") as client:
            post = AsyncMock(return_value=Mock(is_success=True, status_code=200, json=lambda: {"code": 0}))
            client.return_value.__aenter__.return_value.post = post
            result = await notifier.notify(ActiveAlert(title="test", status="TEST"))
            post.assert_awaited_once()
            self.assertTrue(result["sent"])
            self.assertEqual(notifier.suppressed, 0)


if __name__ == "__main__":
    unittest.main()

import hashlib
import hmac
import json
import os
import unittest
from unittest.mock import patch

import hub
import job_report


class HubSecurityTests(unittest.TestCase):
    def test_no_hardcoded_hub_url(self):
        with patch.dict(os.environ, {"HUB_URL": "", "OPSHUB_URL": ""}, clear=False):
            self.assertEqual(hub._base(), "")

    def test_unsigned_legacy_fallback_is_disabled(self):
        with patch.dict(os.environ, {
            "HUB_URL": "https://opshub.example",
            "HUB_WEBHOOK_SECRET": "",
            "OPSHUB_SECRET": "",
        }, clear=False), patch.object(hub, "_post") as send:
            self.assertFalse(hub.emit("content.episode_ready", series_id="test", episode_number=1))
            send.assert_not_called()

    def test_hub_events_use_signed_ingest_only(self):
        with patch.dict(os.environ, {
            "HUB_URL": "https://opshub.example/",
            "HUB_WEBHOOK_SECRET": "test-secret",
        }, clear=False), patch.object(hub, "_post", return_value=(202, "accepted")) as send:
            self.assertTrue(hub.emit("content.episode_ready", series_id="test", episode_number=1))
            self.assertEqual(send.call_count, 1)
            url, body, secret = send.call_args.args
            self.assertEqual(url, "https://opshub.example/ingest")
            self.assertEqual(secret, "test-secret")
            self.assertEqual(json.loads(body)["source"], "studio")

    def test_job_report_is_signed_and_uses_job_contract(self):
        calls = []
        def transport(method, url, headers, body):
            calls.append((method, url, headers, body))
            return 202, "accepted"
        env = {
            "OPSHUB_JOB_ID": "job-123",
            "OPSHUB_STUDIO": "studio-test",
            "HUB_URL": "https://opshub.example",
            "HUB_WEBHOOK_SECRET": "test-secret",
        }
        result = job_report.report("running", "research", 5, "starting", env=env, transport=transport)
        self.assertEqual(result, {"status": 202})
        method, url, headers, body = calls[0]
        self.assertEqual(method, "POST")
        self.assertEqual(url, "https://opshub.example/jobs/job-123/status")
        expected = "sha256=" + hmac.new(b"test-secret", body, hashlib.sha256).hexdigest()
        self.assertEqual(headers["x-hub-signature-256"], expected)
        payload = json.loads(body)
        self.assertEqual(payload["job_id"], "job-123")
        self.assertEqual(payload["studio"], "studio-test")

    def test_job_report_without_job_id_is_a_safe_noop(self):
        calls = []
        result = job_report.report("running", "research", env={}, transport=lambda *args: calls.append(args))
        self.assertEqual(result, {"skipped": "no job id"})
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()

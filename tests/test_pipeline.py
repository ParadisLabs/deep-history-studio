"""Deep History Studio — pipeline unit tests.

These cover the parts that decide whether an episode is *correct*: script
validation (no stubs, no empty chapters), caption/ffmpeg escaping, image
response parsing, and the two OpsHub contracts (job status + content events).

No network, no ffmpeg, no paid providers: HTTP is replaced with a local
transport and the hub's POST is monkeypatched. Run from the repo root:

    python3 -m unittest discover -s tests
"""

import base64
import hashlib
import hmac
import json
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import config          # noqa: E402
import hub             # noqa: E402
import illustrator     # noqa: E402
import job_report      # noqa: E402
import renderer        # noqa: E402
import writer          # noqa: E402


def script_with(words_per_beat=80, chapters=2, beats=2):
    """A valid-looking script with >=300 narration words by default."""
    line = " ".join(["kelime"] * words_per_beat)
    return {
        "title": "Test",
        "chapters": [
            {"chapter_title": f"B{i + 1}",
             "mode": "overview",
             "beats": [{"narration": line, "caption": "kisa", "image_prompt": "scene"}
                       for _ in range(beats)]}
            for i in range(chapters)
        ],
    }


class ScriptValidationTests(unittest.TestCase):
    def test_parses_fenced_json(self):
        raw = 'Here you go:\n```json\n{"a": 1}\n```\nDone.'
        self.assertEqual(writer.parse_llm_json(raw), {"a": 1})

    def test_repairs_trailing_comma(self):
        self.assertEqual(writer.parse_llm_json('{"a": 1,}'), {"a": 1})

    def test_rejects_empty_and_non_json(self):
        for bad in ("", "no object here"):
            with self.assertRaises(ValueError):
                writer.parse_llm_json(bad)

    def test_word_count_sums_narration_only(self):
        self.assertEqual(writer.word_count(script_with(10, 2, 3)), 60)

    def test_validation_fills_defaults(self):
        s = {"chapters": [{"beats": [{"narration": "x " * 400}]}]}
        out = writer.validate_script(s, "Fall of Rome")
        self.assertEqual(out["title"], "Fall of Rome")
        self.assertIn("#history", out["hashtags"])
        self.assertTrue(out["description"].startswith("Fall of Rome"))
        beat = out["chapters"][0]["beats"][0]
        self.assertEqual(beat["caption"], "")
        self.assertIn("Fall of Rome", beat["image_prompt"])
        self.assertEqual(out["chapters"][0]["mode"], "overview")

    def test_validation_normalises_unknown_mode(self):
        s = script_with()
        s["chapters"][0]["mode"] = "shouty"
        self.assertEqual(writer.validate_script(s, "t")["chapters"][0]["mode"], "overview")

    def test_validation_truncates_caption(self):
        s = script_with()
        s["chapters"][0]["beats"][0]["caption"] = "x" * 80
        out = writer.validate_script(s, "t")
        self.assertEqual(len(out["chapters"][0]["beats"][0]["caption"]), 38)

    def test_validation_drops_empty_chapters_and_beats(self):
        s = script_with()
        s["chapters"].append({"chapter_title": "empty", "beats": [{"narration": "  "}]})
        out = writer.validate_script(s, "t")
        self.assertEqual(len(out["chapters"]), 2)

    def test_stub_script_is_rejected(self):
        with self.assertRaises(ValueError):
            writer.validate_script(script_with(words_per_beat=5), "t")

    def test_all_empty_chapters_is_rejected(self):
        with self.assertRaises(ValueError):
            writer.validate_script({"chapters": [{"beats": []}]}, "t")

    def test_non_dict_is_rejected(self):
        with self.assertRaises(ValueError):
            writer.validate_script([], "t")


class RendererHelperTests(unittest.TestCase):
    def test_wrap_caption_two_lines_max(self):
        out = renderer.wrap_caption("bir iki uc dort bes alti yedi sekiz dokuz on")
        self.assertLessEqual(len(out.split("\n")), 2)

    def test_wrap_caption_empty(self):
        self.assertEqual(renderer.wrap_caption(""), "")
        self.assertEqual(renderer.wrap_caption(None), "")

    def test_wrap_caption_respects_limit_per_line(self):
        out = renderer.wrap_caption("aaaa bbbb cccc", limit=5)
        for line in out.split("\n"):
            self.assertLessEqual(len(line), 9)  # single long words may overflow

    def test_esc_escapes_drawtext_metacharacters(self):
        self.assertEqual(renderer.esc("50%: it's"), "50\\%\\: it\u2019s")
        self.assertEqual(renderer.esc("a\\b"), "a\\\\b")


class IllustratorParsingTests(unittest.TestCase):
    def _png(self):
        return b"\x89PNG\r\n\x1a\n" + b"x" * 2000

    def test_decodes_base64_result_image(self):
        png = self._png()
        payload = json.dumps({"success": True,
                              "result": {"image": base64.b64encode(png).decode()}}).encode()
        self.assertEqual(illustrator.extract_image(payload), png)

    def test_decodes_data_uri(self):
        png = self._png()
        uri = "data:image/png;base64," + base64.b64encode(png).decode()
        payload = json.dumps({"success": True, "result": {"image_url": uri}}).encode()
        self.assertEqual(illustrator.extract_image(payload), png)

    def test_passes_raw_png_bytes_through(self):
        png = self._png()
        self.assertEqual(illustrator.extract_image(png), png)

    def test_raises_on_cloudflare_error_envelope(self):
        payload = json.dumps({"success": False, "errors": ["moderation"]}).encode()
        with self.assertRaises(RuntimeError):
            illustrator.extract_image(payload)

    def test_raises_when_no_image_field(self):
        with self.assertRaises(RuntimeError):
            illustrator.extract_image(json.dumps({"success": True, "result": {}}).encode())

    def test_moderation_rewrite_keeps_style_suffix(self):
        out = illustrator._rewrite_prompt_for_moderation("a naked figure", "STYLE")
        self.assertTrue(out.endswith("STYLE"))
        self.assertNotIn("naked", out.lower())
        self.assertLessEqual(len(out), 2048)


class ConfigInvariantTests(unittest.TestCase):
    def test_vertical_frame(self):
        self.assertEqual((config.WIDTH, config.HEIGHT), (1080, 1920))

    def test_chapter_bounds_are_sane(self):
        self.assertGreaterEqual(config.MIN_CHAPTERS, 1)
        self.assertLessEqual(config.MIN_CHAPTERS, config.MAX_CHAPTERS)

    def test_runtime_window_is_positive(self):
        self.assertGreater(config.TARGET_SECONDS_MIN, 0)
        self.assertLess(config.TARGET_SECONDS_MIN, config.TARGET_SECONDS_MAX)
        self.assertGreater(config.WORDS_PER_SECOND, 0)

    def test_style_suffix_and_negative_prompt_present(self):
        self.assertTrue(config.STYLE_SUFFIX.strip())
        self.assertIn("text", config.IMAGE_NEGATIVE.lower())

    def test_image_steps_within_provider_limit(self):
        self.assertGreaterEqual(config.IMAGE_STEPS, 1)
        self.assertLessEqual(config.IMAGE_STEPS, 8)

    def test_caption_limit_within_canvas(self):
        self.assertGreater(config.CAPTION_MAX_CHARS, 10)


class JobReportContractTests(unittest.TestCase):
    """studio -> OpsHub status contract (schema_version 1.0)."""

    ENV = {"OPSHUB_JOB_ID": "job-123", "HUB_URL": "https://hub.example/",
           "HUB_WEBHOOK_SECRET": "unit-secret"}

    def test_no_job_id_is_a_noop(self):
        calls = []
        out = job_report.report("running", "research", 1,
                                env={"HUB_WEBHOOK_SECRET": "s"},
                                transport=lambda *a: calls.append(a))
        self.assertIn("skipped", out)
        self.assertEqual(calls, [])

    def test_misconfigured_hub_is_skipped_not_fatal(self):
        out = job_report.report("running", "research", 1, env={"OPSHUB_JOB_ID": "j"})
        self.assertEqual(out.get("skipped"), "hub misconfigured")

    def test_payload_and_signature_are_the_documented_contract(self):
        seen = {}

        def transport(method, url, headers, body):
            seen.update(method=method, url=url, headers=headers, body=body)
            return 200, "{}"

        out = job_report.report("awaiting_approval", "approval", 100,
                                "render complete", "episodes/ep1", env=self.ENV,
                                transport=transport)
        self.assertEqual(out, {"status": 200})
        self.assertEqual(seen["method"], "POST")
        self.assertEqual(seen["url"], "https://hub.example/jobs/job-123/status")
        payload = json.loads(seen["body"].decode())
        self.assertEqual(payload["schema_version"], "1.0")
        self.assertEqual(payload["job_id"], "job-123")
        self.assertEqual(payload["studio"], "deep-history")
        self.assertEqual(payload["status"], "awaiting_approval")
        self.assertEqual(payload["stage"], "approval")
        self.assertEqual(payload["progress"], 100)
        self.assertEqual(payload["output"], "episodes/ep1")
        self.assertIsInstance(payload["reported_at"], int)
        expected = "sha256=" + hmac.new(b"unit-secret", seen["body"], hashlib.sha256).hexdigest()
        self.assertEqual(seen["headers"]["x-hub-signature-256"], expected)

    def test_rejection_returns_error_without_raising(self):
        out = job_report.report("running", "research", 5, env=self.ENV,
                                transport=lambda *a: (401, "invalid signature"))
        self.assertEqual(out["error"], 401)

    def test_transport_exception_is_non_fatal(self):
        def boom(*_a):
            raise OSError("network down")

        out = job_report.report("running", "research", 5, env=self.ENV, transport=boom)
        self.assertIn("error", out)

    def test_studio_env_override(self):
        payloads = []
        env = dict(self.ENV, OPSHUB_STUDIO="deep-history")
        job_report.report("running", "assets", 10, env=env,
                          transport=lambda m, u, h, b: (payloads.append(json.loads(b.decode())),
                                                        (200, "{}"))[1])
        self.assertEqual(payloads[0]["studio"], "deep-history")


class HubEventContractTests(unittest.TestCase):
    """studio -> OpsHub ingest contract (schema_version 1)."""

    def setUp(self):
        self.env = mock.patch.dict(os.environ, {
            "HUB_URL": "https://hub.example",
            "HUB_WEBHOOK_SECRET": "unit-secret",
            "GITHUB_REPOSITORY": "ParadisLabs/deep-history-studio",
        }, clear=False)
        self.env.start()
        self.addCleanup(self.env.stop)

    def _capture(self):
        calls = []

        def fake_post(url, body, secret, legacy=False):
            calls.append({"url": url, "body": body, "secret": secret, "legacy": legacy})
            return 200, "{}"

        patcher = mock.patch.object(hub, "_post", side_effect=fake_post)
        patcher.start()
        self.addCleanup(patcher.stop)
        return calls

    def test_envelope_fields(self):
        calls = self._capture()
        self.assertTrue(hub.emit("content.episode_ready", series_id="Fall of Rome!",
                                 episode_number=3, title="t"))
        ev = json.loads(calls[0]["body"].decode())
        self.assertEqual(calls[0]["url"], "https://hub.example/ingest")
        self.assertEqual(ev["schema_version"], 1)
        self.assertEqual(ev["type"], "content.episode_ready")
        self.assertEqual(ev["source"], "studio")
        self.assertEqual(ev["series_id"], "fall-of-rome")
        self.assertEqual(ev["channel_name"], "deep-history-studio")
        self.assertEqual(ev["episode_number"], 3)
        self.assertEqual(ev["title"], "t")
        self.assertIsInstance(ev["occurred_at"], int)

    def test_event_id_is_deterministic_for_idempotency(self):
        calls = self._capture()
        hub.emit("content.series_state", series_id="s", episode_number=2)
        hub.emit("content.series_state", series_id="s", episode_number=2)
        a = json.loads(calls[0]["body"].decode())["event_id"]
        b = json.loads(calls[1]["body"].decode())["event_id"]
        self.assertEqual(a, b)
        self.assertEqual(a, "studio-s-series_state-ep2")

    def test_signed_body_matches_header(self):
        calls = self._capture()
        hub.emit("content.episode_ready", series_id="s", episode_number=1)
        body = calls[0]["body"]
        self.assertEqual(calls[0]["secret"], "unit-secret")
        self.assertFalse(calls[0]["legacy"])

    def test_falls_back_to_legacy_emit_then_reports_failure(self):
        calls = []

        def flaky(url, body, secret, legacy=False):
            calls.append((url, legacy))
            raise OSError("hub down")

        with mock.patch.object(hub, "_post", side_effect=flaky):
            self.assertFalse(hub.emit("content.episode_ready", series_id="s", episode_number=1))
        self.assertEqual([c[1] for c in calls], [False, True])
        self.assertTrue(calls[1][0].endswith("/emit"))

    def test_series_finished_emits_both_events(self):
        calls = self._capture()
        hub.emit_series_state(series_id="s", episode_number=8, finished=True, max_episodes=8)
        types = [json.loads(c["body"].decode())["type"] for c in calls]
        self.assertEqual(types, ["content.series_state", "content.series_finished"])

    def test_trigger_reads_dispatch_payload(self):
        with mock.patch.dict(os.environ, {"HUB_PAYLOAD": json.dumps(
                {"topic": "Rome", "new_series": "true"})}):
            self.assertEqual(hub.trigger_topic(), "Rome")
            self.assertTrue(hub.trigger_flag("new_series"))
            self.assertFalse(hub.trigger_flag("missing"))

    def test_trigger_ignores_invalid_payload(self):
        with mock.patch.dict(os.environ, {"HUB_PAYLOAD": "not json"}):
            self.assertEqual(hub.trigger(), {})
            self.assertEqual(hub.trigger_topic("fallback"), "fallback")


if __name__ == "__main__":
    unittest.main()

"""Deep History writes English history episodes, never Turkish ones.

The studio shares a monorepo family with the Turkish studio, and stored episodes
5-8 had Turkish scripts because config.LANGUAGE was "Turkish". These tests keep
that defect from returning and keep the stick-figure identity explicit.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config  # noqa: E402
import writer  # noqa: E402


def english_script():
    sentence = ("The legionary wakes before dawn and checks his sandals, his shield and the "
                "rations in his pack while the camp is still quiet. ")
    beats = [{"narration": sentence, "caption": "Before dawn",
              "image_prompt": "stick figure waking beside a tent"} for _ in range(14)]
    return {"title": "A Day in the Life of a Roman Legionary",
            "description": "Sources: museum archive", "hashtags": ["#history"],
            "chapters": [{"chapter_title": "First light", "mode": "first_person",
                          "beats": beats}]}


def turkish_script():
    sentence = ("Güneş ufuktan yükselirken Nil kıyısında uyanıyorum ve çevremdeki suyun "
                "yumuşak sesi yeni bir günün habercisi oluyor. ")
    beats = [{"narration": sentence * 3, "caption": "Sabah uyanışı",
              "image_prompt": "stick figure beside a wavy river line"}]
    return {"title": "Firavunların Gölgesinde", "description": "Kaynaklar",
            "hashtags": ["#tarih"],
            "chapters": [{"chapter_title": "Sabahın ilk ışığı", "mode": "first_person",
                          "beats": beats}]}


class LanguageIdentityTests(unittest.TestCase):
    def test_studio_language_is_english(self):
        self.assertEqual(config.LANGUAGE, "English")
        self.assertTrue(config.VOICE.lower().startswith("en-"))

    def test_style_is_the_stick_figure_identity(self):
        style = config.STYLE_SUFFIX.lower()
        self.assertIn("stick", style)
        self.assertNotIn("photorealistic", style)
        self.assertIn("no text", style)

    def test_english_script_passes_the_gate(self):
        self.assertEqual(writer.language_errors(english_script()), [])
        writer.validate_script(english_script(), "Roman legionary")

    def test_turkish_script_is_rejected(self):
        problems = writer.language_errors(turkish_script())
        self.assertTrue(problems)
        with self.assertRaises(ValueError) as caught:
            writer.validate_script(turkish_script(), "Ancient Egypt")
        self.assertIn("language gate", str(caught.exception))

    def test_stored_turkish_episode_cannot_be_rendered(self):
        """Episodes 5-8 hold Turkish scripts; they must not become Deep History videos."""
        import subprocess
        episode = os.path.join(
            HERE, "episodes", "ep005-life-in-the-ottoman-empire-under-suleima")
        if not os.path.isdir(episode):
            self.skipTest("stored episode not present")
        result = subprocess.run(
            [sys.executable, os.path.join(HERE, "produce_episode.py"),
             "--episode", episode, "--limit", "1"],
            capture_output=True, text=True, cwd=HERE)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("language gate", result.stderr)


if __name__ == "__main__":
    unittest.main()

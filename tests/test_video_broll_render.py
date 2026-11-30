import os
import tempfile
import unittest
from unittest.mock import patch

from shared.production import render


class MotionBrollRenderTests(unittest.TestCase):
    def test_video_source_is_looped_and_used_as_the_visual_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = os.path.join(tmp, "licensed-broll.mp4")
            audio = os.path.join(tmp, "narration.wav")
            output = os.path.join(tmp, "segment.mp4")
            open(source, "wb").close()
            open(audio, "wb").close()
            with patch.object(render, "filter_available", return_value=False), \
                 patch.object(render, "_run") as run:
                render.make_segment(
                    "", audio, output, width=1080, height=1920, fps=30,
                    seconds=6, video_source=source,
                )
            command = run.call_args.args[0]
            self.assertIn("-stream_loop", command)
            self.assertIn(source, command)
            self.assertIn(audio, command)
            self.assertIn("libx264", command)
            self.assertNotIn("-loop", command)

    def test_missing_video_source_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            audio = os.path.join(tmp, "narration.wav")
            open(audio, "wb").close()
            with self.assertRaisesRegex(render.RenderError, "missing scene video"):
                render.make_segment(
                    "", audio, os.path.join(tmp, "segment.mp4"),
                    width=1080, height=1920, fps=30, seconds=6,
                    video_source=os.path.join(tmp, "missing.mp4"),
                )


if __name__ == "__main__":
    unittest.main()

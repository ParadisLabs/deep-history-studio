import os
import tempfile
import unittest

from PIL import Image

from shared.production.stickman import render_stickman_scene


class StickmanRendererTests(unittest.TestCase):
    def test_portrait_scene_is_real_drawn_artwork(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "portrait.png")
            render_stickman_scene(
                path, 1080, 1920,
                caption="A merchant follows the old trade route",
                visual="A merchant crosses the Silk Road with a caravan",
                index=2,
            )
            self.assertTrue(os.path.isfile(path))
            with Image.open(path) as image:
                self.assertEqual(image.size, (1080, 1920))
                colors = image.convert("RGB").getcolors(maxcolors=1000000)
                self.assertIsNotNone(colors)
                self.assertGreater(len(colors), 20)
            self.assertGreater(os.path.getsize(path), 12000)

    def test_landscape_scene_uses_native_landscape_composition(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "landscape.png")
            render_stickman_scene(
                path, 1920, 1080,
                caption="A scribe records the decree",
                visual="A scribe writes a manuscript in the palace",
                index=3,
            )
            with Image.open(path) as image:
                self.assertEqual(image.size, (1920, 1080))
                self.assertGreater(len(image.convert("RGB").getcolors(1000000) or []), 20)


if __name__ == "__main__":
    unittest.main()

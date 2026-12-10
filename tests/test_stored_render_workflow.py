from pathlib import Path
import unittest


class StoredRenderWorkflowTests(unittest.TestCase):
    def test_opshub_repository_dispatch_is_not_blocked_by_live_production_flag(self):
        workflow = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "render-stored-episode.yml"
        text = workflow.read_text(encoding="utf-8")
        self.assertIn("github.event.action == 'opshub.render_stored'", text)
        self.assertIn("github.event_name == 'repository_dispatch'", text)
        self.assertIn("vars.PRODUCTION_ENABLED == 'true'", text)

    def test_stored_render_uses_committed_episode_renderer(self):
        workflow = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "render-stored-episode.yml"
        text = workflow.read_text(encoding="utf-8")
        self.assertIn("python produce_episode.py --episode", text)
        self.assertNotIn("python phase3_produce.py", text)


if __name__ == "__main__":
    unittest.main()

from datetime import datetime, timedelta, timezone
import unittest

from shared.production.editorial import (
    validate_dossier,
    validate_script_references,
)
from shared.production.synthetic import SyntheticLLM


def trend_dossier():
    today = datetime.now(timezone.utc).date()
    return {
        "topic": "AI agent adoption",
        "editorial_angle": "Where agent deployments are moving from pilots to production",
        "discovery_timestamp": datetime.now(timezone.utc).isoformat(),
        "sources": [
            {"id": "s1", "url": "https://reuters.com/technology/agents",
             "publisher": "Reuters", "published_at": today.isoformat(), "type": "reporting"},
            {"id": "s2", "url": "https://www.nist.gov/ai/agents",
             "publisher": "NIST", "published_at": today.isoformat(), "type": "official"},
        ],
        "claims": [
            {"claim": "Claim with evidence", "status": "confirmed", "sources": ["s1", "s2"]}
        ],
    }


def crime_dossier():
    return {
        "case_title": "Example public court case",
        "jurisdiction": "Example jurisdiction",
        "case_status": "conviction",
        "as_of_date": datetime.now(timezone.utc).date().isoformat(),
        "sources": [
            {"id": "court", "url": "https://court.example.gov/case/1",
             "publisher": "Court Registry", "type": "court_record"},
            {"id": "news", "url": "https://news.example.org/report/1",
             "publisher": "Independent News", "type": "reputable_journalism"},
        ],
        "allegations": [
            {"claim": "The court convicted the defendant", "status": "conviction",
             "sources": ["court", "news"]}
        ],
        "timeline": [
            {"date": "2020-01-01", "event": "Court judgment", "source_ids": ["court", "news"]}
        ],
        "victims_protected": True,
        "minors_protected": True,
        "sensational": False,
    }


def history_dossier():
    return {
        "topic": "Silk Road trade networks",
        "sources": [
            {"id": "archive", "url": "https://archive.example.org/item/1",
             "publisher": "National Archive", "type": "archive"},
            {"id": "academic", "url": "https://journal.example.edu/article/1",
             "publisher": "History Journal", "type": "academic"},
        ],
        "timeline": [
            {"order": i, "year": str(1200 + i * 50), "event": f"Historical event {i}",
             "source_ids": ["archive", "academic"]}
            for i in range(1, 5)
        ],
        "narrator": {"name": "The Cartographer", "persona": "calm archival narrator"},
    }


class EditorialGateTests(unittest.TestCase):
    def test_trendscope_accepts_fresh_independent_sources(self):
        self.assertEqual(validate_dossier("trendscope", trend_dossier()), [])

    def test_trendscope_rejects_same_domain_sources(self):
        dossier = trend_dossier()
        dossier["sources"][1]["url"] = "https://www.reuters.com/other"
        dossier["sources"][1]["publisher"] = "Reuters"
        self.assertTrue(validate_dossier("trendscope", dossier))

    def test_trendscope_rejects_stale_sources(self):
        dossier = trend_dossier()
        stale = (datetime.now(timezone.utc).date() - timedelta(days=20)).isoformat()
        dossier["sources"][0]["published_at"] = stale
        self.assertTrue(any("stale source" in error for error in validate_dossier("trendscope", dossier)))

    def test_trendscope_script_must_cite_two_independent_sources_per_scene(self):
        dossier = trend_dossier()
        script = {"scenes": [{"narration": "A factual scene", "source_ids": ["s1"]}]}
        self.assertTrue(validate_script_references("trendscope", script, dossier))
        script["scenes"][0]["source_ids"] = ["s1", "s2"]
        self.assertEqual(validate_script_references("trendscope", script, dossier), [])

    def test_truecrime_requires_primary_source_for_conviction(self):
        dossier = crime_dossier()
        dossier["allegations"][0]["sources"] = ["news"]
        self.assertTrue(any("primary legal/official source" in error
                            for error in validate_dossier("true-crime", dossier)))

    def test_truecrime_requires_victim_and_minor_protection(self):
        dossier = crime_dossier()
        dossier["victims_protected"] = False
        self.assertTrue(validate_dossier("true-crime", dossier))

    def test_truecrime_rejects_sensational_content(self):
        dossier = crime_dossier()
        dossier["sensational"] = True
        self.assertTrue(validate_dossier("true-crime", dossier))

    def test_truecrime_script_preserves_legal_status_and_sources(self):
        dossier = crime_dossier()
        script = {"scenes": [{"narration": "A sourced scene", "status": "conviction",
                              "source_ids": ["court", "news"]}]}
        self.assertEqual(validate_script_references("true-crime", script, dossier), [])
        script["scenes"][0]["status"] = "unlabelled"
        self.assertTrue(validate_script_references("true-crime", script, dossier))

    def test_history_requires_chronology_and_two_sources_per_event(self):
        dossier = history_dossier()
        self.assertEqual(validate_dossier("deep-history", dossier), [])
        dossier["timeline"][0]["source_ids"] = ["archive"]
        self.assertTrue(validate_dossier("deep-history", dossier))

    def test_deep_history_script_chapters_must_cite_dossier_sources(self):
        dossier = history_dossier()
        script = {"chapters": [{"narration": "A sourced chapter", "source_ids": ["archive"]}]}
        self.assertEqual(validate_script_references("deep-history", script, dossier), [])
        script["chapters"][0]["source_ids"] = ["missing"]
        self.assertTrue(validate_script_references("deep-history", script, dossier))

    def test_all_studio_synthetic_fixtures_pass_without_public_urls(self):
        llm = SyntheticLLM("offline test")
        trend = llm.generate_json("trend", schema={"stage": "research"})["data"]
        crime = llm.generate_json("case", schema={"stage": "dossier"})["data"]
        history = llm.generate_json("historical chronology", schema={"stage": "research"})["data"]
        self.assertEqual(validate_dossier("trendscope", trend), [])
        self.assertEqual(validate_dossier("true-crime", crime), [])
        self.assertEqual(validate_dossier("deep-history", history), [])

    def test_synthetic_fixtures_remain_offline_and_non_publishable(self):
        synthetic = {
            "synthetic": True,
            "topic": "synthetic topic",
            "sources": [{"id": "a", "title": "Synthetic source A", "kind": "primary"},
                        {"id": "b", "title": "Synthetic source B", "kind": "reporting"}],
            "claims": [{"claim": "synthetic claim", "status": "confirmed", "sources": ["a", "b"]}],
        }
        self.assertEqual(validate_dossier("trendscope", synthetic), [])
        script = {"synthetic": True, "scenes": [{"narration": "synthetic scene"}]}
        self.assertEqual(validate_script_references("trendscope", script, synthetic), [])


if __name__ == "__main__":
    unittest.main()

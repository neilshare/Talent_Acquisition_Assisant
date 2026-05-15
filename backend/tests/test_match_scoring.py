import unittest

from app.api.routes.matches import _build_fallback_ranking


class MatchScoringTests(unittest.TestCase):
    def test_fallback_scores_are_rank_based_not_raw_rrf_scaled(self):
        candidates = [
            {"resume_id": "r1", "score": 0.012},
            {"resume_id": "r2", "score": 0.010},
            {"resume_id": "r3", "score": 0.008},
        ]
        gate_map = {
            "r1": {"must_have_pass": True, "failed_requirements": [], "score_cap": None},
            "r2": {"must_have_pass": True, "failed_requirements": [], "score_cap": None},
            "r3": {"must_have_pass": True, "failed_requirements": [], "score_cap": None},
        }

        ranked = _build_fallback_ranking(candidates, gate_map)

        self.assertEqual([item["resume_id"] for item in ranked], ["r1", "r2", "r3"])
        self.assertGreaterEqual(ranked[0]["overall_score"], 80)
        self.assertGreater(ranked[0]["overall_score"], ranked[-1]["overall_score"])
        self.assertNotEqual(ranked[0]["decision"], "not_qualified")

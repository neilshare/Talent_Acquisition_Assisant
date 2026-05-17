import unittest
from types import SimpleNamespace

from app.api.routes.matches import (
    _build_candidate_payload,
    _build_fallback_ranking,
    _infer_fallback_skill_analysis,
)
from app.prompts.match_rank import USER_MESSAGE_TEMPLATE
from app.services.search import _collect_similar_jd_map, _collect_vector_ranks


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
        self.assertGreaterEqual(ranked[0]["overall_score"], 75)
        self.assertGreater(ranked[0]["overall_score"], ranked[-1]["overall_score"])
        self.assertNotEqual(ranked[0]["decision"], "not_qualified")

    def test_fallback_ranking_includes_keyword_matched_skills_from_raw_text(self):
        candidates = [
            {
                "resume_id": "r1",
                "score": 0.012,
                "chunk_text": "主导 ADAS 规控算法开发，使用 Python、MPC、PID、LQR，并参与 ISO 26262 功能安全设计。",
            }
        ]
        gate_map = {
            "r1": {
                "must_have_pass": True,
                "failed_requirements": [],
                "score_cap": None,
                "fallback_matched_skills": [
                    {"skill": "ADAS", "evidence": "JD and resume text both mention ADAS", "confidence": 0.6},
                    {"skill": "MPC", "evidence": "JD and resume text both mention MPC", "confidence": 0.6},
                ],
                "fallback_missing_skills": ["ROS/ROS2"],
                "fallback_strengths": ["Matches ADAS", "Matches MPC"],
                "fallback_gaps": ["No clear evidence for ROS/ROS2"],
            }
        }

        ranked = _build_fallback_ranking(candidates, gate_map)

        self.assertEqual(
            [item["skill"] for item in ranked[0]["matched_skills"]],
            ["ADAS", "MPC"],
        )
        self.assertEqual(ranked[0]["missing_skills"], ["ROS/ROS2"])
        self.assertEqual(ranked[0]["strengths"], ["Matches ADAS", "Matches MPC"])
        self.assertEqual(ranked[0]["gaps"], ["No clear evidence for ROS/ROS2"])

    def test_fallback_skill_analysis_splits_matches_and_gaps(self):
        analysis = _infer_fallback_skill_analysis(
            jd_structured={},
            jd_text="岗位要求：ADAS 规控算法，Python，MPC，PID，ROS/ROS2，ISO 26262。",
            parsed_resume={},
            candidate_text="8 年 ADAS 规控算法经验，使用 Python、MPC、PID，并参与 ISO 26262 功能安全设计。",
        )

        self.assertIn("Python", [item["skill"] for item in analysis["matched_skills"]])
        self.assertIn("ROS/ROS2", analysis["missing_skills"])
        self.assertTrue(any("Python" in item for item in analysis["strengths"]))
        self.assertTrue(any("ROS/ROS2" in item for item in analysis["gaps"]))
        self.assertTrue(all(item.startswith("有明确证据支持：") for item in analysis["strengths"]))
        self.assertTrue(all(item.startswith("未看到明确证据：") for item in analysis["gaps"]))

    def test_candidate_payload_uses_chunk_text_when_structured_resume_is_empty(self):
        candidates = [
            {
                "resume_id": "r1",
                "score": 0.012,
                "chunk_text": "8 年 ADAS 规控算法经验，熟悉 Python、MPC、PID，并参与 ISO 26262 功能安全设计。",
            }
        ]
        resume_map = {
            "r1": SimpleNamespace(
                structured_data={},
                raw_text="8 年 ADAS 规控算法经验，熟悉 Python、MPC、PID，并参与 ISO 26262 功能安全设计。",
            )
        }

        payload, gate_map = _build_candidate_payload(
            candidates=candidates,
            resume_map=resume_map,
            jd_structured={},
            jd_text="岗位要求：ADAS 规控算法，Python，MPC，PID，ISO 26262。",
        )

        self.assertEqual(payload[0]["skills"][:3], ["ADAS", "规控算法", "Python"])
        self.assertIn("ADAS", payload[0]["resume_evidence_excerpt"])
        self.assertTrue(gate_map["r1"]["fallback_matched_skills"])

    def test_vector_rank_collection_skips_null_similarity_scores(self):
        rows = [
            SimpleNamespace(
                resume_id="bad-vector",
                chunk_type="raw_text",
                chunk_text="zero vector",
                cosine_sim=None,
            ),
            SimpleNamespace(
                resume_id="good-vector",
                chunk_type="raw_text",
                chunk_text="ADAS planning engineer",
                cosine_sim=0.71,
            ),
        ]

        ranked = _collect_vector_ranks(rows)

        self.assertNotIn("bad-vector", ranked)
        self.assertEqual(ranked["good-vector"], (1, 0.71, "raw_text", "ADAS planning engineer"))

    def test_similar_jd_collection_skips_null_similarity_scores(self):
        rows = [
            SimpleNamespace(jd_id="bad-jd", jd_title="Bad JD", similarity=None),
            SimpleNamespace(jd_id="good-jd", jd_title="Good JD", similarity=0.62),
        ]

        similar = _collect_similar_jd_map(rows)

        self.assertNotIn("bad-jd", similar)
        self.assertEqual(similar["good-jd"], {"jd_title": "Good JD", "similarity": 0.62})

    def test_match_prompt_establishes_baseline_before_scoring_candidates(self):
        message = USER_MESSAGE_TEMPLATE.format(
            jd_json="{}",
            positive_benchmarks_json="[{\"resume_id\":\"p1\"}]",
            positive_benchmark_count=1,
            negative_benchmarks_json="[{\"resume_id\":\"n1\"}]",
            negative_benchmark_count=1,
            candidates_json="[{\"resume_id\":\"c1\"}]",
        )

        self.assertIn("First establish your scoring baseline", message)
        self.assertIn("Then score the pending-review candidates", message)
        self.assertLess(message.index("Positive baseline"), message.index("Candidates:"))
        self.assertLess(message.index("Negative baseline"), message.index("Candidates:"))

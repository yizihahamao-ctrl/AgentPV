"""Tests for explicit missing-evidence behavior in retrieval."""
import unittest
from unittest.mock import patch

import numpy as np

from cloud.tools import AgentTools


class RetrievalContractTests(unittest.TestCase):
    def test_unrelated_query_returns_no_zero_score_document(self):
        tools = AgentTools()
        results = tools.retrieve_knowledge("zxqv nonmatchingtoken 918273645", top_k=3)
        self.assertEqual(results, [])

    def test_zero_score_stays_excluded_even_if_threshold_is_set_to_zero(self):
        tools = AgentTools()
        results = tools.retrieve_knowledge(
            "zxqv nonmatchingtoken 918273645", top_k=3, min_score=0
        )
        self.assertEqual(results, [])

    def test_bess_retrieval_excludes_pv_passages(self):
        tools = AgentTools()
        results = tools.retrieve_knowledge(
            "BESS_ThermalAnomaly critical temperature voltage current",
            top_k=10,
            domain="BESS",
        )
        self.assertTrue(results)
        self.assertTrue(all(tools.document_domain(doc) in {"BESS", "GENERAL"} for doc in results))
        self.assertNotIn("diagnostic_pv_001", {doc["id"] for doc in results})

    def test_threshold_is_applied_consistently(self):
        tools = AgentTools()
        results = tools.retrieve_knowledge(
            "BESS_ThermalAnomaly critical temperature voltage current",
            top_k=10,
            domain="BESS",
        )
        self.assertTrue(all(doc["retrieval_score"] >= 0.10 for doc in results))
        self.assertTrue(all(doc["retrieval_score_threshold"] == 0.10 for doc in results))

    def test_exact_threshold_is_included_but_lower_and_cross_domain_are_excluded(self):
        tools = AgentTools()
        scores = np.zeros(len(tools.documents))
        bess_indices = [i for i, doc in enumerate(tools.documents) if tools.document_domain(doc) == "BESS"]
        pv_index = next(i for i, doc in enumerate(tools.documents) if tools.document_domain(doc) == "PV")
        self.assertGreaterEqual(len(bess_indices), 2)
        scores[bess_indices[0]] = 0.10
        scores[bess_indices[1]] = 0.099999
        scores[pv_index] = 0.20
        with patch("cloud.tools.cosine_similarity", return_value=np.array([scores])):
            results = tools.retrieve_knowledge("boundary test", top_k=10, domain="BESS")
        self.assertEqual([doc["id"] for doc in results], [tools.documents[bess_indices[0]]["id"]])


if __name__ == "__main__":
    unittest.main()

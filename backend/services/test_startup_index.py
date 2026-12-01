"""Tests for startup_index.ensure_collections (no Qdrant needed).

Run from backend/: python services/test_startup_index.py
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import startup_index as s  # noqa: E402


class EnsureCollectionsTests(unittest.TestCase):
    def test_only_missing_collections_are_built(self):
        built = []
        outcome = s.ensure_collections(lambda: ["sparql_queries"],
                                       {"clean_examples": lambda: built.append("clean_examples"),
                                        "sparql_queries": lambda: built.append("sparql_queries")})
        self.assertEqual(built, ["clean_examples"])
        self.assertEqual(outcome, {"clean_examples": "built", "sparql_queries": "present"})

    def test_a_failure_doesnt_stop_the_others(self):
        built = []

        def broken():
            raise RuntimeError("no file")
        outcome = s.ensure_collections(lambda: [], {"a": broken, "b": lambda: built.append("b")})
        self.assertTrue(outcome["a"].startswith("failed"))
        self.assertEqual(built, ["b"])

    def test_the_catalog_is_in_the_repository(self):
        self.assertTrue((s._LIBRARIES / "example_library" / "catalog.jsonl").exists())

    def test_the_sparql_and_ontology_sources_are_in_the_repository(self):
        self.assertTrue((s._LIBRARIES / "sparql_library" / "queries").is_dir())
        self.assertTrue((s._LIBRARIES / "sparql_library" / "sparql_query_loader.py").exists())
        self.assertTrue((s._LIBRARIES / "ontology_library" / "ontology" / "indexing_data.json").exists())


if __name__ == "__main__":
    unittest.main()

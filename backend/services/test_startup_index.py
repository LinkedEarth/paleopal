"""Tests for startup_index (no Qdrant needed).

Run from backend/: python services/test_startup_index.py
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import startup_index as s  # noqa: E402


class EnsureCollectionsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.record = self.tmp / "fingerprints.json"
        self.source = self.tmp / "catalog.jsonl"
        self.source.write_text("one\n")
        self.built = []

    def collection(self, name):
        return s.Collection(lambda: self.built.append(name), [self.source])

    def ensure(self, existing, names, model="m"):
        return s.ensure_collections(lambda: existing, {n: self.collection(n) for n in names},
                                    model, self.record)

    def test_a_missing_collection_is_built_and_its_fingerprint_recorded(self):
        outcome = self.ensure([], ["a"])
        self.assertEqual(outcome, {"a": "built"})
        self.assertIn("a", json.loads(self.record.read_text()))

    def test_an_unchanged_collection_is_left_alone(self):
        self.ensure([], ["a"])
        self.built.clear()
        self.assertEqual(self.ensure(["a"], ["a"]), {"a": "present"})
        self.assertEqual(self.built, [])

    def test_a_changed_source_rebuilds(self):
        self.ensure([], ["a"])
        self.source.write_text("two\n")
        self.assertEqual(self.ensure(["a"], ["a"]), {"a": "built"})

    def test_a_changed_embedding_model_rebuilds(self):
        self.ensure([], ["a"], model="m1")
        self.assertEqual(self.ensure(["a"], ["a"], model="m2"), {"a": "built"})

    def test_an_existing_collection_with_no_record_is_rebuilt_once(self):
        # e.g. built before fingerprints existed, or the data volume was reset
        self.assertEqual(self.ensure(["a"], ["a"]), {"a": "built"})
        self.assertEqual(self.ensure(["a"], ["a"]), {"a": "present"})

    def test_a_deleted_collection_is_rebuilt_even_if_recorded(self):
        self.ensure([], ["a"])
        self.assertEqual(self.ensure([], ["a"]), {"a": "built"})

    def test_a_failure_doesnt_stop_the_others_and_records_nothing(self):
        def broken():
            raise RuntimeError("no file")
        outcome = s.ensure_collections(
            lambda: [], {"a": s.Collection(broken, [self.source]), "b": self.collection("b")},
            "m", self.record)
        self.assertTrue(outcome["a"].startswith("failed"))
        self.assertEqual(self.built, ["b"])
        self.assertNotIn("a", json.loads(self.record.read_text()))

    def test_a_missing_source_is_reported_not_raised(self):
        outcome = s.ensure_collections(
            lambda: [], {"a": s.Collection(lambda: None, [self.tmp / "nope"])}, "m", self.record)
        self.assertTrue(outcome["a"].startswith("failed"))


class FingerprintTests(unittest.TestCase):
    def test_a_folder_covers_every_file_in_it(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "q").mkdir()
        (tmp / "q" / "a.md").write_text("x")
        before = s.fingerprint([tmp / "q"], "m")
        (tmp / "q" / "b.md").write_text("y")
        self.assertNotEqual(before, s.fingerprint([tmp / "q"], "m"))

    def test_the_same_content_gives_the_same_fingerprint(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "f").write_text("x")
        self.assertEqual(s.fingerprint([tmp / "f"], "m"), s.fingerprint([tmp / "f"], "m"))


class RepositoryTests(unittest.TestCase):
    def test_every_source_is_in_the_repository(self):
        sys.path.insert(0, str(s._LIBRARIES))
        for name, collection in s.collections().items():
            for source in collection.sources:
                self.assertTrue(source.exists(), f"{name}: {source}")


if __name__ == "__main__":
    unittest.main()

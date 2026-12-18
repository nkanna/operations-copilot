"""Check the public demo and the separation between example and live configuration."""
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import demo


class DemoTests(unittest.TestCase):
    def test_answer_has_both_sources(self):
        result = demo.run("staffing")
        self.assertTrue(result["read_attempted"])
        self.assertEqual(result["status"], "ANSWERED")
        self.assertIn("3 consultants", result["answer"])
        self.assertIn("[SQL]", result["answer"])
        self.assertIn("$500", result["answer"])
        self.assertIn("[Retrieval: remote-work-policy.pdf, Source 1]", result["answer"])

    def test_read_pauses_without_disclosing_a_token(self):
        result = demo.run("review")
        self.assertEqual(result["status"], "NEEDS_CONFIRMATION")
        self.assertEqual(result["sql"], demo.REVIEW_SQL)
        self.assertFalse(result["read_attempted"])
        self.assertNotIn("token", json.dumps(result))

    def test_write_is_refused_before_read(self):
        result = demo.run("blocked")
        self.assertEqual(result["status"], "BLOCKED")
        self.assertFalse(result["read_attempted"])
        self.assertIsNone(result["sql"])

    def test_unavailable_question_is_declined(self):
        result = demo.run("unknown")
        self.assertEqual(result["status"], "UNANSWERABLE")
        self.assertFalse(result["read_attempted"])
        self.assertEqual(result["route"], "neither")


class CorpusTests(unittest.TestCase):
    def setUp(self):
        import retrieval_runtime
        import runtime_cloud
        from os import environ
        self.search = retrieval_runtime
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        for module in (retrieval_runtime, runtime_cloud):
            p = patch.object(module, "ROOT", self.path)
            p.start()
            self.addCleanup(p.stop)
        env = patch.dict(environ, {"OPENSEARCH_ENDPOINT": "", "OPENSEARCH_INDEX": ""})
        env.start()
        self.addCleanup(env.stop)
        self.manifest = self.path / "selected-corpus.json"
        self.report = self.path / "ingestion.json"
        self.report.write_bytes(b"{}")
        self.selection = {
            "ingestion_report": self.report.name,
            "ingestion_report_sha256": hashlib.sha256(self.report.read_bytes()).hexdigest(),
            "index": "policies", "region": "us-east-1", "domain": "example",
            "endpoint": "example.invalid", "bucket": "example",
            "embedding_model": "sentence-transformers/all-MiniLM-L6-v2", "dimension": 384,
            "ingestion_ids": ["a"], "document_count": 1, "chunk_count": 2,
            "source_by_ingestion_id": {"a": "remote-work-policy.pdf"},
        }
        self.manifest.write_text(json.dumps(self.selection))

    def test_one_source_per_id(self):
        selected, config = self.search.corpus_selection()
        self.assertEqual(selected["ingestion_ids"], ["a"])
        self.assertEqual(config["index"], "policies")

    def test_mismatched_document_mapping(self):
        self.selection["source_by_ingestion_id"] = {"b": "different.pdf"}
        self.manifest.write_text(json.dumps(self.selection))
        with self.assertRaisesRegex(ValueError, "map each selected document"):
            self.search.corpus_selection()

    def test_changed_report(self):
        self.report.write_bytes(b'{"modified":true}')
        with self.assertRaisesRegex(ValueError, "report changed"):
            self.search.corpus_selection()

    def test_missing_configuration(self):
        self.manifest.unlink()
        with self.assertRaisesRegex(ValueError, "manifest"):
            self.search.corpus_selection()

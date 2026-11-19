"""What these tests check: loading a prompt file with its hash, and rendering log chunks as evidence without
capture or chunk IDs (pipeline/prompt.py, D15). They run without the project's capture data, a model or a
GPU.
"""
import hashlib
import tempfile
import unittest
from pathlib import Path

from attack_rag.pipeline.prompt import format_context, load_prompt
from attack_rag.schemas import LogChunk, RetrievedChunk


class TestPrompt(unittest.TestCase):
    def test_load_prompt_v0001_and_hash(self):
        prompts_dir = Path(__file__).resolve().parent.parent / "prompts"
        text, digest = load_prompt(prompts_dir, "v0001")
        self.assertIn("{query}", text)
        self.assertIn("{evidence}", text)
        self.assertEqual(digest, hashlib.sha256(text.encode("utf-8")).hexdigest())

    def test_load_prompt_missing_or_invalid(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                load_prompt(tmp, "v9999")
            with self.assertRaises(ValueError):
                load_prompt(tmp, "../v0001")

    def test_format_context_strips_identifiers(self):
        c1 = LogChunk(
            "CAP-SECRET-123:0001",
            "CAP-SECRET-123",
            "powershell.exe -enc AAAA",
            {"capture_id": "CAP-SECRET-123", "host": "WIN10"},
        )
        c2 = LogChunk(
            "event:abc123",
            "CAP-SECRET-456",
            "rundll32.exe comsvcs.dll MiniDump",
            {"capture_id": "CAP-SECRET-456", "event_id": 1},
        )
        out = format_context([RetrievedChunk(c1, 0.9), RetrievedChunk(c2, 0.8)])
        self.assertIn("[1]\npowershell.exe -enc AAAA", out)
        self.assertIn("[2]\nrundll32.exe comsvcs.dll MiniDump", out)
        self.assertNotIn("CAP-SECRET-123", out)
        self.assertNotIn("CAP-SECRET-456", out)
        self.assertNotIn("event:abc123", out)
        self.assertNotIn("WIN10", out)

    def test_format_context_empty(self):
        self.assertEqual(format_context([]), "")


if __name__ == "__main__":
    unittest.main()

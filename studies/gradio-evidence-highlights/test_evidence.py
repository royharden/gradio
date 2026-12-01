"""Offline exact-output contract and deliberate faulty-output controls."""
import hashlib
from importlib.metadata import distribution
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from evidence import format_evidence


def span(start, end):
    return {"start": start, "end": end, "entity": "evidence"}


EXPECTED = [{"token": "alpha ", "class_or_confidence": None},
            {"token": "beta", "class_or_confidence": "evidence"}]


class Contract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.environ.get("GRADIO_ANALYTICS_ENABLED") != "False":
            raise RuntimeError("offline launcher required")
        import gradio
        from gradio.analytics import analytics_enabled

        if analytics_enabled():
            raise RuntimeError("analytics enabled")
        cls.gradio = gradio
        # Abort the whole class before any component call if the pin differs.
        cls("test_origin").test_origin()
        # Constructor/model-dump drift is an execution blocker, not a fallback.
        cls("test_exact_tokens").test_exact_tokens()
        cls("test_adjacent_and_unsorted").test_adjacent_and_unsorted()

    def test_origin(self):
        package = Path(self.gradio.__file__).resolve().parent
        environment = Path(sys.prefix).resolve()
        self.assertNotEqual(sys.prefix, sys.base_prefix, "use a virtual environment")
        self.assertTrue(package.is_relative_to(environment),
                        "Gradio must come from the selected virtual environment")
        self.assertEqual(distribution("gradio").version, "6.31.0")
        # SHA-256 digests of these files at the Gradio 6.31.0 Git pin.
        expected = {'components/highlighted_text.py': 'ff426fe60441fd9e2a2ea4860cd336901b6bd292d37ed4657b092081ee006cff', 'analytics.py': '7d21538bf2889f6e1e832f4aa4e6af30ac56eb084c122c66aee50a96c6cfa2a5'}
        hashes = {}
        for filename, digest in expected.items():
            installed = (package / filename).read_bytes().replace(b"\r\n", b"\n")
            hashes[filename] = hashlib.sha256(installed).hexdigest()
            self.assertEqual(hashes[filename], digest, f"pinned source differs: {filename}")
        print("ORIGIN", json.dumps({"gradio": "6.31.0", "sha256": hashes}))

    def test_exact_tokens(self):
        self.assertEqual(format_evidence("alpha beta", [span(6, 10)]), EXPECTED)

    def test_empty_spans(self):
        self.assertEqual(format_evidence("alpha", []),
                         [{"token": "alpha", "class_or_confidence": None}])
        self.assertEqual(format_evidence("", []), [])

    def test_adjacent_and_unsorted(self):
        ranges = [span(1, 2), span(0, 1)]
        original = [dict(item) for item in ranges]
        self.assertEqual(format_evidence("ab", ranges),
                         [{"token": "ab", "class_or_confidence": "evidence"}])
        self.assertEqual(ranges, original)

    def test_unicode_and_byte_boundaries(self):
        accented = chr(0xE9)
        text = "a" + accented + " z\n"
        result = format_evidence(text, [span(1, 2)])
        self.assertEqual(result[1], {"token": accented, "class_or_confidence": "evidence"})
        self.assertEqual("".join(item["token"] for item in result).encode(), text.encode())
        self.assertEqual(format_evidence(accented * 2048, [span(2047, 2048)])[-1]["token"], accented)
        format_evidence("a" * 4096, [])
        format_evidence("a" * 100, [span(i, i + 1) for i in range(100)])

    def test_rejections_before_component(self):
        bad = [("ab", [span(-1, 1)]), ("ab", [span(0, 3)]),
               ("ab", [span(2, 1)]), ("ab", [span(1, 1)]),
               ("ab", [span(0, 2), span(1, 2)]),
               ("ab", [span(False, 1)]), ("ab", [span(0, True)]),
               ("ab", [span(0.0, 1)]),
               ("ab", [{"start": 0, "end": 1, "entity": "other"}]),
               ("a" * 101, [span(i, i + 1) for i in range(101)]),
               ("a" * 4097, []), (chr(0xE9) * 2049, []),
               ("ab", [span(0, 1), span(0, 1)]), (None, []),
               ("ab", None), ("ab", [{}]), ("\ud800", [])]
        with patch.object(self.gradio, "HighlightedText") as component:
            for text, spans in bad:
                with self.subTest(text=repr(text)[:40], spans=repr(spans)[:80]):
                    with self.assertRaises(ValueError):
                        format_evidence(text, spans)
            component.assert_not_called()

    def test_shift_start_mutant_is_killed(self):
        # A surviving boundary-shift bug would retain the right characters but wrong labels.
        mutant = format_evidence("alpha beta", [span(7, 10)])
        with self.assertRaises(AssertionError):
            self.assertEqual(mutant, EXPECTED)

    def test_drop_unlabeled_mutant_is_killed(self):
        result = format_evidence("alpha beta", [span(6, 10)])
        mutant = [item for item in result if item["class_or_confidence"] is not None]
        with self.assertRaises(AssertionError):
            self.assertEqual("".join(item["token"] for item in mutant).encode(), b"alpha beta")


if __name__ == "__main__":
    unittest.main()

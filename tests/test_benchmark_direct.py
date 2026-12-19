import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from benchmark_direct import Quota, run, translate
from video import Cue


class DirectTests(unittest.TestCase):
    @patch("benchmark_direct.translate")
    def test_resume_skips_saved_batches(self, translate_batch):
        cues = [Cue(i*1000, i*1000+900, "Hi", "Merhaba") for i in range(99)]
        translate_batch.side_effect = [cues[:98], TimeoutError(), cues[98:]]
        with TemporaryDirectory() as tmp:
            args = (None, cues, Path(tmp), "test", "gemini-helium", 5)
            with self.assertRaises(TimeoutError):
                run(*args)
            run(*args)
            self.assertEqual([call.args[2] for call in translate_batch.call_args_list], [1, 99, 99])
            saved = json.loads((Path(tmp) / "test.json").read_text(encoding="utf-8"))
            self.assertEqual(len(saved), 99)
            self.assertFalse((Path(tmp) / "test.partial.json").exists())

    @patch("benchmark_direct.request_edits")
    def test_only_english_sent_and_timing_preserved(self, request):
        cues = [Cue(0, 900, "Hello", "Taslak"), Cue(900, 1500, "Bye", "Taslak")]
        request.return_value = [{"id": 51, "text": "Hoşça kal"}, {"id": 50, "text": "Selam"}]
        result = translate(None, cues, 50, "test", None)
        self.assertEqual(request.call_args.args[1], [{"id": 50, "en": "Hello"}, {"id": 51, "en": "Bye"}])
        self.assertEqual(result, [Cue(0, 900, "Hello", "Selam"), Cue(900, 1500, "Bye", "Hoşça kal")])

    @patch("benchmark_direct.request_edits")
    def test_no_silent_draft_fallback(self, request):
        cue = Cue(0, 900, "Hello", "Taslak")
        item = {"id": 1, "text": "Selam"}
        for rows in [[], [item, item], [{"id": 2, "text": "X"}], [{"id": 1, "text": " "}]]:
            request.return_value = rows
            with self.assertRaises(ValueError):
                translate(None, [cue], 1, "test", None)

    @patch("benchmark_direct.time.sleep")
    @patch("benchmark_direct.time.monotonic", side_effect=[0, 4, 10, 61])
    def test_rolling_limit_and_budget(self, clock, sleep):
        quota = Quota(2, 3)
        for _ in range(3):
            quota()
        sleep.assert_called_once_with(51)
        with self.assertRaises(RuntimeError):
            quota()

import unittest
from unittest.mock import Mock

from benchmark_gemini import MODEL, apply_edits, request_edits, valid_key
from video import Cue


class GeminiTests(unittest.TestCase):
    def test_key_format_allows_punctuation_but_not_spaces_or_line_breaks(self):
        self.assertTrue(valid_key("example.test-key_1234"))
        self.assertFalse(valid_key("example test-key_1234"))
        self.assertFalse(valid_key("example\ntest-key_1234"))

    def setUp(self):
        self.cues = [Cue(0, 900, "Hello", "Selam"), Cue(900, 1500, "[Sam] 20", "[Sam] 20")]

    def test_sparse_edits_keep_timing_and_first_pass(self):
        edits = [{"id": 50, "text": "Merhaba"}]
        result = list(apply_edits(self.cues, 50, edits))
        self.assertEqual(result, [Cue(0, 900, "Hello", "Merhaba", "Selam"), self.cues[1]])

    def test_invalid_ids_are_rejected(self):
        for ids in ([49], [50, 50], [52]):
            with self.assertRaises(ValueError):
                list(apply_edits(self.cues, 50, [{"id": i, "text": "X"} for i in ids]))

    def test_numbers_and_labels_are_preserved(self):
        for text in ("[Sam] 21", "[A] 20", "", "20"):
            self.assertEqual(list(apply_edits(self.cues, 1, [{"id": 2, "text": text}])), self.cues)

    def test_partial_response_is_not_used(self):
        client = Mock()
        response = client.post.return_value
        response.status_code = 200
        response.json.return_value = {"candidates": [{"finishReason": "MAX_TOKENS"}]}
        with self.assertRaises(RuntimeError):
            request_edits(client, [], MODEL)
        self.assertFalse(client.post.call_args.kwargs["allow_redirects"])

import unittest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from context import SentenceContext, stitch
from audio import SpeechChunks
import numpy as np

class ContextTests(unittest.TestCase):
    def test_negation_survives_an_artificial_stop(self):
        c = SentenceContext()
        c.update("You should never.", True, 0, 4)
        self.assertEqual(c.update("share your password.", False, 3.6, 6),
                         "You should never share your password.")

    def test_only_incomplete_tail_carries_over(self):
        c = SentenceContext()
        c.update("Open the file. We need to.", True, 0, 2)
        self.assertEqual(c.update("sort the array.", False, 1.6, 4), "We need to sort the array.")

    def test_brief_pause_after_incomplete_phrase(self):
        c = SentenceContext()
        c.update("We need to", False, 0, 2)
        self.assertEqual(c.update("sort the array.", False, 2.3, 4), "We need to sort the array.")

    def test_completed_sentence_after_pause(self):
        c = SentenceContext()
        c.update("Yes, I can.", False, 0, 2)
        self.assertEqual(c.update("Let's start.", False, 2.3, 4), "Let's start.")

    def test_stitch(self):
        self.assertEqual(stitch("we use the array", "the array here"), "here")
    def test_context(self):
        c = SentenceContext()
        self.assertEqual(c.update("we need to", True, 0, 2), "we need to")
        self.assertEqual(c.update("sort the array.", False, 1.6, 4), "we need to sort the array.")
        self.assertEqual(c.update("Next sentence.", False, 4, 5), "Next sentence.")
    def test_artificial_period(self):
        c = SentenceContext()
        c.update("we need to.", True, 0, 2)
        self.assertEqual(c.update("sort the array.", False, 1.6, 4), "we need to sort the array.")
    def test_gap(self):
        c = SentenceContext()
        c.update("we need to", True, 0, 2)
        self.assertEqual(c.update("Another topic.", False, 5, 6), "Another topic.")
    def test_audio_overlap(self):
        c = SpeechChunks(16000, max_seconds=2)
        chunks = []
        for _ in range(80):
            r = c.feed(np.full(800, 0.1, dtype=np.float32))
            if r is not None:
                chunks.append(r)
        self.assertEqual(len(chunks), 2)
        self.assertEqual(chunks[1].overlap, 0.4)
        self.assertEqual(len(chunks[1]), 38400)
        self.assertTrue(chunks[0].hard_cut)

if __name__ == "__main__":
    unittest.main()

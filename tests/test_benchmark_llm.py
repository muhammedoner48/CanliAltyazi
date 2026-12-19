import unittest

from benchmark_llm import guarded, review
from video import Cue


class LocalReviewTests(unittest.TestCase):
    def test_keep_numbers_speakers_and_questions(self):
        for first, second in [
            ("12 dakika", "14 dakika"),
            ("[Sam] Evet.", "Evet."),
            ("Nerede?", "Burada."),
            ("- Evet. - Hayır.", "- Evet, hayır."),
        ]:
            self.assertEqual(guarded(first, second), first)

    def test_no_alignment_no_change(self):
        items = [Cue(0, 1000, "Hi", "Selam"), Cue(1000, 2000, "Bye", "Hoşça kal")]
        self.assertEqual(review(items, lambda *_: "2|Güle güle"), items)

    def test_revision_keeps_time_and_first_pass(self):
        items = [Cue(55, 610, "Hi", "Selam")]
        result = review(items, lambda *_: "1|Merhaba")
        self.assertEqual(result, [Cue(55, 610, "Hi", "Merhaba", "Selam")])
        self.assertEqual(items[0].text, "Selam")

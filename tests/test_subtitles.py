import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from subtitles import DEFAULTS, ReadingQueue, load_style, save_style


class SubtitleTests(unittest.TestCase):
    def setUp(self):
        self.queue = ReadingQueue()
        self.style = dict(DEFAULTS, timeout="3")
        self.queue.enqueue(("a" * 102, "First.", 2.5, 0.3), 0)
        self.queue.advance(0, self.style)

    def test_long_line_keeps_six_seconds_and_preserves_order(self):
        self.queue.enqueue(("İkinci", "Second.", 2, 0.25), 1)
        self.queue.enqueue(("Üçüncü", "Third.", 2, 0.25), 2)
        self.assertFalse(self.queue.advance(5.9, self.style))
        self.assertTrue(self.queue.advance(6, self.style))
        self.assertEqual(self.queue.current, ("İkinci", "Second.", 7, 5.25))
        self.assertFalse(self.queue.advance(6.5, self.style))
        self.assertTrue(self.queue.advance(7.3, self.style))
        self.assertEqual(self.queue.current[0], "Üçüncü")

    def test_timeout_does_not_hide_unread_text(self):
        self.assertFalse(self.queue.advance(3, self.style))
        self.assertTrue(self.queue.advance(6, self.style))
        self.assertIsNone(self.queue.current)

    def test_reading_speed_can_change_during_playback(self):
        self.queue.enqueue(("Yeni", "New.", 2, 0.25), 1)
        self.assertFalse(self.queue.advance(6, dict(self.style, speed="Yavaş")))
        self.assertTrue(self.queue.advance(6, dict(self.style, speed="Hızlı")))

    def test_latest_skips_backlog_only_on_request(self):
        self.queue.enqueue(("İkinci", "Second.", 2, 0.25), 1)
        self.queue.enqueue(("Üçüncü", "Third.", 2, 0.25), 2)
        self.queue.advance(2, self.style, latest=True)
        self.assertEqual(self.queue.current[0], "Üçüncü")
        self.assertFalse(self.queue.pending)

    def test_completed_translation_replaces_queued_fragment(self):
        self.queue.enqueue(("Bize lazım.", "We need to", 2, 0.25), 1)
        self.queue.enqueue(("Gitmeliyiz.", "We need to go.", 2, 0.25), 2)
        self.queue.advance(6, self.style)
        self.assertEqual(self.queue.current[0], "Gitmeliyiz.")

    def test_style_round_trip_and_invalid_setting(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "style.json"
            save_style(dict(DEFAULTS, size="38", bilingual=True, foreground="oops"), path)
            self.assertEqual(load_style(path), dict(DEFAULTS, size="38", bilingual=True))

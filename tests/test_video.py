import json
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from video import Cancelled, Cue, Video, english_track, media_position, parse_track, prepare, sentences
from video import review_translations


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.cues = [
            Cue(0, 2000, "There's a river.", "Nehir var."),
            Cue(2100, 3800, "We sat on the bank.", "Bankada oturduk."),
            Cue(3900, 5500, "Cold water.", "Soğuk su."),
        ]
        self.engine = Mock(glossary={})
        self.engine.translate.return_value = "Nehir var. [1] Kıyıda oturduk. [2] Soğuk su."
        self.engine.prefers_revision.return_value = True

    def review(self):
        return review_translations(self.engine, self.cues, Mock(), Mock())

    def test_selective_review_skips_complete_lines_and_can_restore_source_numbers(self):
        self.cues[1] = Cue(2100, 3800, "We saw 320 birds.", "300 kuş gördük.")
        self.engine.translate.return_value = "Nehir var. [1] 320 kuş gördük. [2] Soğuk su."
        result, status = review_translations(self.engine, self.cues, Mock(), Mock(), selective=True)
        self.engine.translate.assert_called_once()
        self.assertEqual(result[1].text, "320 kuş gördük.")
        self.assertEqual(result[1].original, "300 kuş gördük.")
        self.assertIn("1 satır seçildi", status)
        self.assertEqual(result[::2], self.cues[::2])

    def test_revision_uses_both_neighbors_and_keeps_timing(self):
        result, status = self.review()
        self.engine.prefers_revision.assert_called_once_with(
            "There's a river. [1] We sat on the bank. [2] Cold water.",
            "Nehir var. [1] Bankada oturduk. [2] Soğuk su.",
            "Nehir var. [1] Kıyıda oturduk. [2] Soğuk su.")
        self.assertEqual(result[1], Cue(2100, 3800, "We sat on the bank.",
                                        "Kıyıda oturduk.", "Bankada oturduk."))
        self.assertIn("1 değişiklik", status)
        self.assertIn("Kıyıda oturduk.", Video("", "", 5500, result).srt())
        self.assertEqual(self.cues[1].text, "Bankada oturduk.")

    def test_weak_score_or_broken_alignment_preserves_first_pass(self):
        self.engine.prefers_revision.return_value = False
        self.assertEqual(self.review()[0], self.cues)
        self.engine.prefers_revision.return_value = True
        for bad in ("Eksik", "A [2] Bozuk çeviri [1] B", "A [1] 7 kişi oturdu. [2] B"):
            self.engine.translate.return_value = bad
            self.assertEqual(self.review()[0], self.cues)

    def test_glossary_and_scene_breaks(self):
        self.engine.glossary = {"bank": "kıyı"}
        self.assertEqual(self.review()[0], self.cues)
        self.engine.glossary = {}
        self.cues = [self.cues[0], self.cues[2]]
        self.engine.reset_mock()
        self.review()
        self.engine.translate.assert_not_called()

    def test_review_does_not_drop_sound_cues(self):
        self.cues[1] = Cue(2100, 3800, "(laughs) (siren)", "(güler) (siren)")
        self.engine.translate.return_value = "Nehir var. [1] (gülüyor) [2] Soğuk su."
        self.assertEqual(self.review()[0], self.cues)

    def test_single_line_preserves_translation(self):
        self.cues = self.cues[:1]
        result, status = self.review()
        self.assertEqual(result, self.cues)
        self.assertIn("Komşu satır", status)
        self.engine.translate.assert_not_called()

    def test_cancel_propagates_and_failure_preserves_translations(self):
        self.engine.translate.side_effect = Cancelled()
        with self.assertRaises(Cancelled):
            self.review()
        self.engine.translate.side_effect = RuntimeError()
        with self.assertLogs(level="ERROR"):
            result, status = self.review()
        self.assertEqual(result, self.cues)
        self.assertIn("tamamlanamadı", status)


class VideoTests(unittest.TestCase):
    def test_join_negation_across_old_time_limit(self):
        self.assertEqual(sentences([Cue(0, 4200, "You do not"),
                                    Cue(4200, 8400, "have to pay for this service.")]),
                         [Cue(0, 8400, "You do not have to pay for this service.")])

    def test_comparison_operators_survive_format_cleanup(self):
        source = "<i>If x < 3 and y > 5, return false.</i>"
        self.assertEqual(sentences([Cue(0, 1000, source)])[0].source,
                         "If x < 3 and y > 5, return false.")

    def test_rolling_captions_do_not_repeat_partial_line(self):
        cues = [Cue(0, 2000, "You can open the file"), Cue(1800, 3400, "open the file here.")]
        self.assertEqual(sentences(cues), [Cue(0, 3400, "You can open the file here.")])

    def test_manual_english_precedes_automatic(self):
        data = json.dumps({"events": [
            {"tStartMs": 0, "dDurationMs": 1000, "segs": [{"utf8": "We need to"}]},
            {"tStartMs": 1000, "dDurationMs": 1500, "segs": [{"utf8": "finish."}]},
        ]})
        info = {
            "subtitles": {"en-track": [{"ext": "json3", "data": data}]},
            "automatic_captions": {"en": [{"ext": "vtt", "url": "unused"}]},
        }
        client = Mock()
        self.assertEqual(english_track(client, info, Mock()), [Cue(0, 2500, "We need to finish.")])
        client.urlopen.assert_not_called()

    def test_vtt_markup_and_gaps(self):
        track = ("WEBVTT\n\n00:01.000 --> 00:02.500 align:start\n<i>Ben &amp; I</i>\n\n"
                 "00:00:04.000 --> 00:00:05.000\nHi.")
        self.assertEqual(sentences(parse_track(track, "vtt")),
                         [Cue(1000, 2500, "Ben & I"), Cue(4000, 5000, "Hi.")])

    def test_overlapping_lines_and_seek(self):
        cues = sentences([Cue(0, 1400, "One."), Cue(1200, 3000, "Two.")])
        video = Video("", "", 4000, cues)
        self.assertEqual(video.at(1200).source, "Two.")
        self.assertEqual(video.at(300).source, "One.")
        self.assertIsNone(video.at(3000))
        self.assertIsNone(video.at(-1))
        self.assertEqual(cues[0].end, 1200)

    def test_srt_round_trip(self):
        video = Video("", "", 4000000, [Cue(3600123, 3602456, "Yes.", "Evet, şöyle.")])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.srt"
            video.save(path)
            content = path.read_text(encoding="utf-8-sig")
        self.assertIn("01:00:00,123 --> 01:00:02,456", content)
        self.assertEqual(list(parse_track(content, "srt"))[0].source.strip(), "Evet, şöyle.")

    def test_browser_position_uses_elapsed_time_and_playback_rate(self):
        now = datetime.now(timezone.utc)
        timeline = SimpleNamespace(position=timedelta(seconds=3), last_updated_time=now - timedelta(seconds=2))
        self.assertEqual(media_position(timeline, True, 1.5, now), 6000)
        self.assertEqual(media_position(timeline, False, 1.5, now), 3000)

    def test_cancel_prevents_download_and_model_loading(self):
        stop = threading.Event()
        stop.set()
        with patch("yt_dlp.YoutubeDL") as downloader, patch("video.Models") as engine:
            with self.assertRaises(Cancelled):
                prepare("https://example.org/video", "base.en", "auto", "OPUS", False, "", Mock(), stop)
            downloader.return_value.__enter__.return_value.process_info.assert_not_called()
            engine.assert_not_called()


if __name__ == "__main__":
    unittest.main()

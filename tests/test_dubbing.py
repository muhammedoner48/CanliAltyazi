import unittest
from concurrent.futures import Future
from unittest.mock import Mock, patch

from dubbing import Dubbing
from video import Cue, Video


class DubbingTests(unittest.TestCase):
    def setUp(self):
        self.video = Video("", "", 20000, [
            Cue(i * 5000, i * 5000 + 4000, "", str(i)) for i in range(4)
        ])
        with patch("dubbing.WavePlayer"):
            self.dub = Dubbing()
        self.player = self.dub.player
        self.player.busy.return_value = False
        self.dub.pool.submit = Mock(side_effect=lambda fn, text, *args: self.ready(text))
        self.addCleanup(self.dub.close)

    def ready(self, text):
        future = Future()
        future.set_result(text)
        return future

    def test_long_line_holds_queue_until_device_finishes(self):
        self.dub.update(self.video, 0, True)
        self.player.busy.return_value = True
        for t in range(100, 11000, 100):
            self.dub.update(self.video, t, True)
        self.player.play.assert_called_once_with("0")
        self.player.stop.assert_not_called()
        self.assertLessEqual(len(self.dub.pending), 3)
        self.player.busy.return_value = False
        self.dub.update(self.video, 11000, True)
        self.player.play.assert_called_with("1")
        self.dub.update(self.video, 11100, True)
        self.player.play.assert_called_with("2")

    def test_pause_resume_and_rate_do_not_replay_or_trim(self):
        self.dub.update(self.video, 0, True)
        self.player.busy.return_value = True
        self.dub.update(self.video, 100, False)
        self.player.busy.assert_called_with(True)
        self.dub.update(self.video, 100, True, 2)
        self.player.busy.assert_called_with(False)
        self.player.play.assert_called_once_with("0")

    def test_delayed_audio_is_discarded_after_seek(self):
        old = Future()
        old.set_running_or_notify_cancel()
        self.dub.pool.submit.side_effect = [old, self.ready("1"), self.ready("2"), self.ready("3")]
        self.dub.update(self.video, 0, True)
        self.dub.update(self.video, 15000, True)
        old.set_result("0")
        self.dub.update(self.video, 15080, True)
        self.player.play.assert_called_once_with("3")

    def test_finish_last_sentence_after_end(self):
        self.dub.update(self.video, 18900, True)
        self.player.busy.return_value = True
        self.dub.update(self.video, 19500, True)
        self.assertTrue(self.dub.update(self.video, 20000, False))
        self.player.busy.assert_called_with(False)
        self.player.busy.return_value = False
        self.assertFalse(self.dub.update(self.video, 20000, False))
        self.player.play.assert_called_once_with("3")

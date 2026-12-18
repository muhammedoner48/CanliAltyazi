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
        self.player = Dubbing()
        self.player.play = Mock()
        self.player.pool.submit = Mock(side_effect=self.ready)
        self.sound = Mock()
        modules = patch.dict("sys.modules", winsound=self.sound)
        modules.start()
        self.addCleanup(modules.stop)
        self.addCleanup(self.player.close)

    def ready(self, generate, text, seconds, rate):
        result = Future()
        result.set_result(text)
        return result

    def test_play_once_and_prefetch_bounded(self):
        self.player.update(self.video, 0, True)
        self.player.update(self.video, 150, True)
        self.player.play.assert_called_once_with("0", 0)
        self.assertEqual(len(self.player.pending), 3)
        self.player.update(self.video, 5050, True)
        self.player.play.assert_called_with("1", 0)
        self.assertEqual(len(self.player.pending), 3)

    def test_pause_resume_seek_and_rate(self):
        self.player.update(self.video, 0, True)
        self.player.update(self.video, 1000, False)
        self.sound.PlaySound.assert_called_once_with(None, 0)
        self.player.update(self.video, 1000, True)
        self.player.play.assert_called_with("0", 1)
        self.player.update(self.video, 3000, True)
        self.player.play.assert_called_with("0", 3)
        self.player.update(self.video, 11000, True, 2)
        self.player.play.assert_called_with("2", 0.5)
        self.player.update(self.video, None, False)
        self.assertIsNone(self.player.active)

    def test_delayed_audio_is_discarded_after_seek(self):
        old = Future()
        old.set_running_or_notify_cancel()
        self.player.pool.submit.side_effect = [old, self.ready(None, "1", 1, 1),
                                                self.ready(None, "2", 1, 1), self.ready(None, "3", 1, 1)]
        self.player.update(self.video, 0, True)
        self.player.update(self.video, 15000, True)
        old.set_result("0")
        self.player.update(self.video, 15080, True)
        self.player.play.assert_called_once_with("3", 0)

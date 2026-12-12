import queue
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audio import SpeechChunks, put_latest, to_mono, to_16k


class AudioTests(unittest.TestCase):
    def test_stereo(self):
        data = np.array([8192, 8192, -8192, -8192], dtype=np.int16).tobytes()
        np.testing.assert_allclose(to_mono(data, 2), [0.25, -0.25])

    def test_resample(self):
        self.assertEqual(len(to_16k(np.ones(48000, dtype=np.float32), 48000)), 16000)

    def test_silence(self):
        c = SpeechChunks(16000)
        for _ in range(100):
            self.assertIsNone(c.feed(np.zeros(800, dtype=np.float32)))
        self.assertIsNone(c.flush())

    def test_pause_boundary(self):
        c = SpeechChunks(16000)
        results = []
        for amplitude in [0.05] * 25 + [0] * 10:
            result = c.feed(np.full(800, amplitude, dtype=np.float32))
            if result is not None:
                results.append(result)
        self.assertEqual(len(results), 1)
        self.assertGreater(len(results[0]), 16000)

    def test_max_length(self):
        c = SpeechChunks(16000, max_seconds=3)
        results = []
        for _ in range(60):
            result = c.feed(np.full(800, 0.05, dtype=np.float32))
            if result is not None:
                results.append(result)
        self.assertEqual(len(results), 1)
        self.assertEqual(len(results[0]), 48000)

    def test_queue(self):
        q = queue.Queue(maxsize=2)
        for i in range(5):
            put_latest(q, i)
        self.assertEqual([q.get(), q.get()], [3, 4])


if __name__ == "__main__":
    unittest.main()

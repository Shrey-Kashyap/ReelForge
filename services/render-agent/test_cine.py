import unittest

import numpy as np

from cine import voice


def tone(text, speed):
    t = np.arange(int(voice.RATE * 0.3 * len(text.split()) / speed)) / voice.RATE
    return (0.2 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)


class VoiceTests(unittest.TestCase):
    def test_reveal_gets_pause_and_lift(self):
        ph = voice.phrases(dict(text="Then it opened | its other eye.", emotion="surprise"), 2, 3)
        self.assertEqual([p.style for p in ph], ["tension", "surprise"])
        self.assertGreater(ph[1].pause, ph[0].pause)

    def test_timing_is_ordered(self):
        audio, words, reveal = voice.speak(dict(text="Wait, look | behind you!"), 1, 3, tone)
        edges = [t for a, b, *_ in words for t in (a, b)]
        self.assertEqual(edges, sorted(edges))
        self.assertLessEqual(edges[-1], len(audio) / voice.RATE + 1e-6)
        self.assertIsNotNone(reveal)
        self.assertLess(np.abs(audio).max(), 1)

    def test_pitch_moves_frequency(self):
        x = tone("a b c d", 1)
        peak = lambda y: np.abs(np.fft.rfft(y)).argmax() * voice.RATE / len(y)
        self.assertGreater(peak(voice.pitch_shift(x, 3)), peak(x) * 1.1)

    def test_unknown_emotion(self):
        with self.assertRaises(ValueError):
            voice.phrases(dict(text="Hi", emotion="angry"), 0, 1)


if __name__ == "__main__":
    unittest.main()

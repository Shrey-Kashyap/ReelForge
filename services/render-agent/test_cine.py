import unittest

import numpy as np

from PIL import Image

from cine import captions, grade, motion, sound, voice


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


class PictureTests(unittest.TestCase):
    def test_spring_overshoots_then_settles(self):
        self.assertEqual(motion.spring(0), 0)
        self.assertGreater(max(motion.spring(i / 60) for i in range(60)), 1.05)
        self.assertAlmostEqual(motion.spring(3), 1, places=3)

    def test_camera_never_leaves_source(self):
        white = Image.new("RGB", (216, 384), "white")
        for move in motion.Camera.MOVES:
            cam = motion.Camera(move, 2, 1, hit=0.5, energy=1.5)
            for i in range(60):
                self.assertGreater(min(cam.frame(white, i / 30, 108, 192).getextrema()[0]), 250, move)

    def test_grade_matrix(self):
        gray = Image.new("RGB", (8, 8), (60, 60, 60))
        r, _, b = gray.filter(grade.lut("teal_orange")).getpixel((0, 0))
        self.assertGreater(b, r)  # teal shadows
        with self.assertRaises(ValueError):
            grade.lut("nope")


class SoundAndCaptionTests(unittest.TestCase):
    def test_mix_is_bounded_and_keeps_length(self):
        v = tone("one two three four five six", 1)
        out = sound.mix(v, cuts=[0.0, 0.9], reveals=[1.2])
        self.assertEqual(len(out), len(v))
        self.assertLessEqual(np.abs(out).max(), 1)
        self.assertEqual(out[-1], 0)

    def test_chunks_and_lookup(self):
        words = [(i * 0.3, i * 0.3 + 0.3, w, "build") for i, w in enumerate("We looked. Nothing moved at all".split())]
        cues = captions.chunks(words)
        self.assertEqual(cues[0][2], "We looked.")
        track = captions.Track(cues)
        self.assertEqual(track.at(0.1), cues[0])
        self.assertIsNone(track.at(99))


if __name__ == "__main__":
    unittest.main()

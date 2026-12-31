import json
import os
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

import numpy as np

from PIL import Image

from cine import captions, grade, motion, quality, sound, voice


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

    def test_ambience_and_hindi_detection(self):
        import reel
        v = np.zeros(sound.RATE * 2, np.float32)
        plain = sound.mix(v)
        for name in sound.AMBIENCE:
            out = sound.mix(v, ambience=[(name, 0.5, 1.5)])
            self.assertGreater(np.abs(out - plain).max(), 0.01, name)
        self.assertEqual(reel.language(dict(scenes=[dict(text="चुप।")])), "hi")
        self.assertEqual(reel.language(dict(scenes=[dict(text="Quiet.")])), "en-us")

    def test_chunks_and_lookup(self):
        words = [(i * 0.3, i * 0.3 + 0.3, w, "build") for i, w in enumerate("We looked. Nothing moved at all".split())]
        cues = captions.chunks(words)
        self.assertEqual(cues[0][2], "We looked.")
        track = captions.Track(cues)
        self.assertEqual(track.at(0.1), cues[0])
        self.assertIsNone(track.at(99))


class RenderTests(unittest.TestCase):
    def test_parallel_render_and_cache(self):
        import reel
        plan = dict(scenes=[dict(text="The moon blinked."), dict(text="Then it opened | its other eye.")])
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"RF_MEDIA_CACHE": tmp + "/cache"}):
            def run():
                return reel.render_project(plan, Path(tmp) / "out", "procedural", True, 2,
                                           synth=tone, progress=lambda _: None)
            report = run()
            self.assertTrue(report["checks"]["sync"] and report["checks"]["portrait"], report)
            self.assertTrue(report["media"][0]["reveals"])
            shots = sorted(Path(tmp, "cache").glob("shot-*.mp4"))
            stamps = [p.stat().st_mtime_ns for p in shots]
            run()
            self.assertEqual(stamps, [p.stat().st_mtime_ns for p in shots])

    def test_stock_is_cached_and_quota_bounded(self):
        import reel
        plan = dict(title="t")
        scene = dict(text="It opened | its eye.", stockTerms="moon, sky")
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"RF_MEDIA_DAILY_LIMIT": "1"}), \
                patch.object(reel, "moneyprinter_clip", return_value=b"clip") as job:
            cache = Path(tmp)
            self.assertEqual(reel.stock(plan, scene, 2, cache), reel.stock(plan, scene, 2, cache))
            job.assert_called_once()
            self.assertNotIn("|", job.call_args.args[1])
            self.assertEqual(job.call_args.args[2], ["moon", "sky"])
            with self.assertRaises(ValueError):
                reel.stock(plan, dict(text="Another line."), 2, cache)

    def test_missing_media_is_an_error(self):
        import reel
        with self.assertRaises(ValueError):
            reel.footage("local", dict(scenes=[dict(text="x")]), 0, 1, Path("."), Path("."))


class FootageTests(unittest.TestCase):
    def clip(self, folder, source):
        path = Path(folder, f"{abs(hash(source))}.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", source, "-t", "3",
                        "-pix_fmt", "yuv420p", str(path)], check=True)
        return path

    def test_scores_and_repeats(self):
        with tempfile.TemporaryDirectory() as tmp:
            good = self.clip(tmp, "testsrc2=size=180x320")
            black = self.clip(tmp, "color=black:size=180x320")
            reasons, hashes = quality.inspect(good)
            self.assertEqual(reasons, [])
            self.assertIn("too dark", quality.inspect(black)[0])
            self.assertTrue(quality.repeats(hashes, hashes))

    def test_weak_clip_gets_one_retake(self):
        import reel
        with tempfile.TemporaryDirectory() as tmp:
            good = self.clip(tmp, "testsrc2=size=180x320")
            paths = [self.clip(tmp, "color=black:size=180x320")]
            with patch.object(reel, "stock", return_value=good) as retake:
                self.assertEqual(reel.review(dict(scenes=[{}]), paths, [dict(frames=90)], Path(tmp)), [])
            retake.assert_called_once()
            self.assertEqual(paths, [good])


class ComfyTests(unittest.TestCase):
    def test_character_image_to_video(self):
        import reel
        calls = []
        with tempfile.TemporaryDirectory() as tmp:
            Image.new("RGB", (512, 896), "gray").save(Path(tmp, "maa.png"))
            graph = {"1": {"class_type": "LoadImage", "inputs": {"image": "{{IMAGE}}"}},
                     "2": {"class_type": "Text", "inputs": {"text": "{{PROMPT}}", "length": "{{FRAMES}}"}}}
            Path(tmp, "i2v.json").write_text(json.dumps(graph))

            class Handler(BaseHTTPRequestHandler):
                def log_message(self, *a):
                    pass

                def reply(self, data):
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(data if isinstance(data, bytes) else json.dumps(data).encode())

                def do_POST(self):
                    body = self.rfile.read(int(self.headers["Content-Length"]))
                    calls.append((self.path, body))
                    self.reply({"name": "ref.png", "subfolder": ""} if self.path == "/upload/image"
                               else {"prompt_id": "abc"})

                def do_GET(self):
                    calls.append((self.path, b""))
                    if self.path.startswith("/view"):
                        return self.reply(b"video")
                    out = {"9": {"images": [{"filename": "a.mp4", "subfolder": "", "type": "output"}]}}
                    self.reply({"abc": {"status": {"completed": True}, "outputs": out}})

            with HTTPServer(("127.0.0.1", 0), Handler) as server:
                threading.Thread(target=server.serve_forever, daemon=True).start()
                env = {"RF_COMFY_URL": f"http://127.0.0.1:{server.server_port}",
                       "RF_COMFY_I2V_WORKFLOW": str(Path(tmp, "i2v.json"))}
                plan = dict(characters=dict(maa=dict(image="maa.png", look="woman in a green sari")),
                            scenes=[dict(text="x", character="maa", action="she turns to the camera")])
                with patch.dict(os.environ, env):
                    path = reel.footage("comfy", plan, 0, 3, Path(tmp), Path(tmp))
                    self.assertEqual(path, reel.footage("comfy", plan, 0, 3, Path(tmp), Path(tmp)))
                server.shutdown()
            self.assertEqual(path.read_bytes(), b"video")
            sent = [json.loads(b) for p, b in calls if p == "/prompt"]
            self.assertEqual(len(sent), 1)
            self.assertEqual(sent[0]["prompt"]["1"]["inputs"]["image"], "ref.png")
            self.assertEqual(sent[0]["prompt"]["2"]["inputs"]["length"], 73)
            self.assertIn("green sari", sent[0]["prompt"]["2"]["inputs"]["text"])
            with self.assertRaises(ValueError):
                reel.footage("mpt", plan, 0, 3, Path(tmp), Path(tmp))


if __name__ == "__main__":
    unittest.main()

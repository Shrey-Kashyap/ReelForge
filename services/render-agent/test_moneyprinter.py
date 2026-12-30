"""Offline integration test with a local API fixture and real ffprobe validation."""
import json
import os
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

import turbo as p


class TestFootage(unittest.TestCase):
    def test_pipeline(self):
        calls = []
        clip = subprocess.check_output([
            "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=270x480:duration=2","-f","lavfi","-i","sine=frequency=400:duration=2","-c:v","libx264","-c:a","aac",
            "-movflags", "frag_keyframe+empty_moov", "-f", "mp4", "pipe:1"])

        speech = subprocess.check_output(["ffmpeg","-v","error","-f","lavfi","-i","sine=duration=2","-f","mp3","pipe:1"])
        class Handler(BaseHTTPRequestHandler):
            def reply(self, data):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(data if isinstance(data, bytes) else json.dumps(
                    {"status": 200, "data": data}).encode())

            def do_POST(self):
                calls.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                self.reply({"task_id": "job-1"})

            def do_GET(self):
                calls.append((self.path, self.headers.get("x-api-key")))
                if self.path.startswith("/tasks/"):
                    self.reply(clip if self.path.endswith(".mp4") else speech if self.path.endswith(".mp3")
                               else b"1\n00:00:00,000 --> 00:00:01,500\nRain starts falling.\n")
                elif len(calls) == 2:
                    self.reply({"state": 4})
                else:
                    self.reply({"state": 1, "audio_file":"/tasks/job-1/audio.mp3","subtitle_path":"/tasks/job-1/subtitle.srt","videos":
                                ["http://invalid.example/tasks/job-1/final-1.mp4"]})

        with HTTPServer(("127.0.0.1", 0), Handler) as server, tempfile.TemporaryDirectory() as tmp:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                with patch.dict(os.environ, {"RF_MPT_URL":f"http://127.0.0.1:{server.server_port}",
                        "RF_VIDEO_PROVIDER":"moneyprinterturbo","RF_MEDIA_CACHE":tmp,
                        "RF_MPT_API_KEY":"fixture","RF_MPT_SOURCE":"pexels"}, clear=True):
                    project = dict(title="Water", niche="Space and astronomy", duration=2,
                                   scenes=[dict(label="Rain", text="Rain starts falling.", stockTerms="rain, lake"),
                                           dict(label="River",text="The river rises.")])
                    report = p.render_turbo(project,Path(tmp),True)
                    self.assertEqual([c[0] for c in calls], ["/api/v1/videos", "/api/v1/tasks/job-1",
                                     "/api/v1/tasks/job-1", "/tasks/job-1/final-1.mp4",
                                     "/tasks/job-1/subtitle.srt","/tasks/job-1/audio.mp3"])
                    self.assertEqual(calls[0][1]["video_terms"], ["rain","lake","River"])
                    self.assertTrue(calls[0][1]["subtitle_enabled"])
                    self.assertIn("The river rises.",calls[0][1]["video_script"])
                    self.assertEqual(calls[-1][1], "fixture")
                    for f in ("film.mp4","film.vtt","film.srt","film.json","voice.wav"):
                        self.assertGreater((Path(tmp)/f).stat().st_size,0)
                    self.assertTrue(report["checks"]["portrait"])
                    self.assertTrue(report["checks"]["encoding"])
            finally:
                server.shutdown()

    def test_bad_results(self):
        for bad in ({"state":-1}, {"state":1,"audio_file":"/tasks/job-1/audio.mp3","subtitle_path":"/tasks/job-1/subtitle.srt","videos":["/tasks/other/final-1.mp4"]}):
            with patch.object(p,"request",side_effect=[json.dumps({"status":200,"data":data})
                    for data in ({"task_id":"test"},bad)]), self.assertRaises(ValueError):
                p.submit(("http://localhost", "pexels", "voice"), "test", ["rain"], 3,"Rain",1)

    def test_remote_url_rejected(self):
        with patch.dict(os.environ, {"RF_MPT_URL":"https://invalid.example"}), self.assertRaises(ValueError):
            p.mpt_settings()


if __name__ == "__main__":
    unittest.main()

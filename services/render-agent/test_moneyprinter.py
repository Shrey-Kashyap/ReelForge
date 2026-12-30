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

import providers as p


class TestFootage(unittest.TestCase):
    def test_pipeline(self):
        calls = []
        clip = subprocess.check_output([
            "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=size=270x480:duration=2",
            "-movflags", "frag_keyframe+empty_moov", "-f", "mp4", "pipe:1"])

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
                    self.reply(clip)
                elif len(calls) == 2:
                    self.reply({"state": 4})
                else:
                    self.reply({"state": 1, "combined_videos":
                                ["http://invalid.example/tasks/job-1/combined-1.mp4"]})

        with HTTPServer(("127.0.0.1", 0), Handler) as server, tempfile.TemporaryDirectory() as tmp:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                with patch.dict(os.environ, {"RF_MPT_URL":f"http://127.0.0.1:{server.server_port}",
                        "RF_VIDEO_PROVIDER":"moneyprinterturbo","RF_MEDIA_CACHE":tmp,
                        "RF_MPT_API_KEY":"fixture","RF_MPT_SOURCE":"pexels"}, clear=True):
                    project = dict(title="Water", style="Documentary", mediaMode="AI video",
                                   scenes=[dict(label="Rain", text="Rain starts falling.", stockTerms="rain, lake"),
                                           dict(asset="owner")])
                    media = {}
                    for cached in (False, True):
                        report = p.generate_media(project, media, Path(tmp))
                        self.assertEqual(report[0]["cacheHit"], cached)
                        self.assertEqual(report[1]["provider"], "owner upload")
                    self.assertEqual([c[0] for c in calls], ["/api/v1/videos", "/api/v1/tasks/job-1",
                                     "/api/v1/tasks/job-1", "/tasks/job-1/combined-1.mp4"])
                    self.assertEqual(calls[0][1]["video_terms"], ["rain","lake"])
                    self.assertEqual(calls[-1][1], "fixture")
                    self.assertEqual(p.validate_clip(next(iter(media.values()))), 2)
            finally:
                server.shutdown()

    def test_bad_results(self):
        for bad in ({"state":-1}, {"state":1,"combined_videos":["/tasks/other/combined-1.mp4"]}):
            with patch.object(p,"request",side_effect=[json.dumps({"status":200,"data":data})
                    for data in ({"task_id":"test"},bad)]), self.assertRaises(ValueError):
                p.moneyprinter_clip(("http://localhost", "pexels", "voice"), "test", ["rain"], 3)

    def test_remote_url_rejected(self):
        with patch.dict(os.environ, {"RF_MPT_URL":"https://invalid.example"}), self.assertRaises(ValueError):
            p.mpt_settings()


if __name__ == "__main__":
    unittest.main()

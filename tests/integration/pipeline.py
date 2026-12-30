"""Run only against an isolated local Wrangler instance with an empty queue."""

from local import j, s, origin, post, env
import sys
from pathlib import Path

sys.path.insert(0, str(Path("services/render-agent").resolve()))
from agent import work

# The isolated CI runner has no upstream stock provider. Exercise the real
# agent, artifact conversion, QA and uploads with a deterministic API boundary.
from unittest.mock import patch
import subprocess


def fixture(settings, narration, terms, seconds, title, rate):
    assert narration.strip() and terms
    def ff(*args):
        return subprocess.check_output(["ffmpeg", "-v", "error", *args, "pipe:1"])
    sound = ["-f", "lavfi", "-i", "sine=frequency=440:duration=3"]
    video = ff("-f", "lavfi", "-i", "testsrc2=size=540x960:rate=30:duration=3",
               *sound, "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac",
               "-movflags", "frag_keyframe+empty_moov", "-f", "mp4")
    return video, b"1\n00:00:00,000 --> 00:00:02,500\nTest narration\n", ff(*sound, "-f", "mp3")


with patch("turbo.submit", side_effect=fixture) as upstream:
    assert work(origin + "/api/agent/", env["AGENT_KEY"])
    upstream.assert_called_once()
row = next(x for x in s.get(origin + "/api/state").json()["jobs"] if x["id"] == j["id"])
assert row["state"] == "Review", row["error"]
assert (
    s.get(
        origin + "/api/file/" + j["id"] + "/mp4", headers={"Range": "bytes=0-31"}
    ).content[4:8]
    == b"ftyp"
)
assert (
    s.post(
        origin + "/api/action/" + j["id"] + "/schedule",
        json={
            "approved": True,
            "kids": False,
            "synthetic": True,
            "due": 1,
            "privacyStatus": "public",
            "channel": "unconnected",
        },
    ).status_code
    == 409
)
print("Render, retrieval and preview publishing gate passed")


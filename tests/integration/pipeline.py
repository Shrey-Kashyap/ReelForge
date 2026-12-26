"""Run only against an isolated local Wrangler instance with an empty queue."""

from local import j, s, origin, post, env
import sys
from pathlib import Path

sys.path.insert(0, str(Path("services/render-agent").resolve()))
from agent import work

assert work(origin + "/api/agent/", env["AGENT_KEY"])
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

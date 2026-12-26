from pathlib import Path
import tempfile, sys
from unittest.mock import patch
import numpy as np

sys.path.insert(0, str(Path("services/render-agent").resolve()))
import film

with tempfile.TemporaryDirectory() as d, patch.object(film, "engine") as model:
    model.return_value.create.return_value = (np.ones(48000) * 0.1, 24000)
    p = {
        "scenes": [
            {"text": "One two three four five."},
            {"text": "Now the next line."},
        ],
        "voice": "af_heart",
        "speed": 1,
    }
    duration = film.narrate(p, Path(d))
    first, second = p["scenes"]
    assert (
        first["start"] == 0
        and first["end"] == second["start"]
        and second["end"] == duration
    )
    assert all(len(chunk[-1]) <= 4 for sc in p["scenes"] for chunk in sc["chunks"])
    assert (Path(d) / "film.vtt").read_text().startswith("WEBVTT")
    assert "00:00:00,100" in (Path(d) / "film.srt").read_text()
    print("Caption and timing checks passed")

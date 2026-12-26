from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "services/render-agent"))
from film import validate, stamp

assert stamp(63.125) == "00:01:03.125"
for path in sys.argv[1:] or ["apps/web/public/signal.mp4", "apps/web/public/echo.mp4"]:
    report = validate(path)
    print(path, report)
    assert report["passQA"]

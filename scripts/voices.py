from pathlib import Path
import sys, soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "services/render-agent"))
from film import engine, ROOT

for voice in ("af_heart", "am_michael", "bf_emma", "bm_george"):
    samples, sr = engine().create(
        "The journey starts here, with a single signal in the dark.",
        voice=voice,
        lang="en-gb" if voice.startswith("b") else "en-us",
    )
    sf.write(ROOT / "apps/web/public" / f"{voice}.wav", samples, sr)

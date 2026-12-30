import json, tempfile, unittest
from types import SimpleNamespace
from pathlib import Path
import numpy as np
import soundfile as sf
from directed import verify, timeline


class DirectedTests(unittest.TestCase):
    def test_word_gate(self):
        words = [SimpleNamespace(word=w,start=i/2,end=(i+1)/2) for i,w in enumerate(["Wait","listen"])]
        self.assertEqual(verify("Wait, listen!",words,1),[0,.5,1])
        self.assertIsNone(verify("Wait don't listen",words,1))
        self.assertIsNone(verify("Wait listen",words,.8))
        self.assertIsNone(verify("Listen wait",words[::-1],1))

    def test_timing(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            p={"scenes":[dict(text="Wait, listen!",delivery=d) for d in ("Urgent","Reflective")]}
            for i in range(2):
                sf.write(folder/f"take-{i}.wav",np.zeros(24000),24000)
                (folder/f"take-{i}.json").write_text(json.dumps([0,.5,1]))
            seconds=timeline(p,folder)
            a,b=p["scenes"]
            self.assertEqual(a["end"],b["start"])
            self.assertLess(a["frames"],b["frames"])
            self.assertAlmostEqual(sf.info(folder/"voice.wav").duration,seconds)
            self.assertIn("00:00:01,167",(folder/"film.srt").read_text())
            self.assertEqual((folder/"film.vtt").read_text().count("-->"),2)


if __name__=="__main__":
    unittest.main()

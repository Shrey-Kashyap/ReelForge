"""Unit tests with mocked providers: no live inference, OAuth or paid API calls."""
import base64
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"services/render-agent"))
from providers import (service_url, cloudflare_image, generate_media, validated_image,
                       substitute, take_quota, comfy_media, workflow_bytes, external_speech)
from cinematic import still_frame, captions, video_frames
from film import validate, compose
import subprocess
import numpy as np
import soundfile as sf

def jpg():
    im=Image.new("RGB",(640,960),"#bb8855")
    for y in range(0,960,30):
        for x in range(0,640,30):
            im.paste((x%255,y%255,(x+y)%255),(x,y,x+30,y+30))
    buf=io.BytesIO()
    im.save(buf,"JPEG")
    return buf.getvalue()

class Providers(unittest.TestCase):
    def test_remote_url_and_workflow_no_redirect(self):
        for u in ("http://api.example.org/v1", "https://user:pw@example.com", "https://example.com/?secret=1"):
            with self.assertRaises(ValueError): service_url(u)
        self.assertEqual(service_url("http://127.0.0.1:8080/v1"),"http://127.0.0.1:8080/v1")
        with self.assertRaises(ValueError): service_url("https://example.com",True)

    def test_flux_response(self):
        raw=jpg()
        with patch.dict(os.environ,{"RF_CF_ACCOUNT_ID":"a"*32,"RF_CF_API_TOKEN":"fixture"},clear=True):
            with patch("providers.request",return_value=json.dumps({"success":True,"result":{"image":base64.b64encode(raw).decode()}}).encode()) as req:
                self.assertEqual(cloudflare_image("prompt",5),raw)
                self.assertIn("flux-1-schnell",req.call_args.args[1])
                self.assertEqual(req.call_args.kwargs["json"]["seed"],5)
            with patch("providers.request",return_value=b'{"success":false}'):
                with self.assertRaises(ValueError): cloudflare_image("prompt",5)

    def test_comfy_api_workflow(self):
        graph={"1":{"class_type":"Fixture","inputs":{"prompt":"{{PROMPT}}","seed":"{{SEED}}"}}}
        responses=[b'{"prompt_id":"demo-1"}',json.dumps({"demo-1":{"status":{"completed":True},"outputs":{"2":{"gifs":[{"filename":"clip.mp4","subfolder":"","type":"output"}]}}}}).encode(),b"fixture"]
        with patch.dict(os.environ,{},clear=True), patch("providers.request",side_effect=responses) as req:
            self.assertEqual(comfy_media("a scene",42,"AI video",json.dumps(graph).encode()),b"fixture")
            self.assertEqual(req.call_args_list[0].kwargs["json"]["prompt"]["1"]["inputs"],{"prompt":"a scene","seed":42})
            self.assertEqual(req.call_args_list[2].kwargs["params"]["filename"],"clip.mp4")

    def test_asset_cache_and_quota(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{"RF_IMAGE_PROVIDER":"cloudflare","RF_MEDIA_CACHE":tmp,"RF_MEDIA_DAILY_LIMIT":"1"},clear=True):
            p={"title":"Story","style":"Cinematic documentary","mediaMode":"AI images","continuity":"same character", "scenes":[{"label":"One","text":"I hear the noise."}]}
            media={}
            with patch("providers.cloudflare_image",return_value=jpg()) as image:
                result=generate_media(p,media,Path(tmp))
                self.assertFalse(result[0]["cacheHit"])
                self.assertTrue(generate_media(p,media,Path(tmp))[0]["cacheHit"])
                self.assertEqual(image.call_count,1)
                p["scenes"][0]["text"]="I turn to face the noise."
                with self.assertRaisesRegex(ValueError,"limit reached"): generate_media(p,media,Path(tmp))
            self.assertEqual(len(media),1)

    def test_missing_config_no_fallback(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{},clear=True):
            p={"title":"Story","style":"Cinematic documentary","mediaMode":"AI images","scenes":[{"label":"One","text":"One"}]}
            with self.assertRaisesRegex(ValueError,"RF_IMAGE_PROVIDER"): generate_media(p,{},Path(tmp))

    def test_native_still_and_caption(self):
        im=validated_image(jpg())
        a=still_frame(im,1080,1920,0,"Push in")
        b=still_frame(im,1080,1920,1,"Push in")
        self.assertEqual(a.size,(1080,1920))
        self.assertNotEqual(a.tobytes(),b.tobytes())
        c=captions(a.copy(),{"chunks":[(0,1,0,["Look","now"])],"words":[0,.5,1]},.2,{"caption":"Plain"})
        self.assertNotEqual(a.tobytes(),c.tobytes())

    def test_external_speech_wav_and_instructions(self):
        buf=io.BytesIO()
        sf.write(buf,np.zeros(24000,dtype=np.float32),24000,format="WAV")
        with patch.dict(os.environ,{"RF_TTS_API_BASE":"http://127.0.0.1:8000/v1","RF_TTS_MODEL":"fixture","RF_TTS_VOICE":"preset","RF_TTS_SUPPORTS_INSTRUCTIONS":"yes"},clear=True):
            with patch("providers.request",return_value=buf.getvalue()) as req:
                result,sr=external_speech("Hello","Intimate",.95)
                self.assertEqual((len(result),sr),(24000,24000))
                self.assertIn("Intimate",req.call_args.kwargs["json"]["instructions"])

    def test_full_resolution_cinematic_compositor(self):
        # Deterministic test-only signal; avoids calling any speech or model provider.
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            count=45
            duration=3.0
            t=np.arange(int(24000*duration))/24000
            sf.write(folder/"voice.wav",(.18*np.sin(2*np.pi*220*t)*(0.65+0.35*np.sin(2*np.pi*3*t))),24000)
            p={"style":"Cinematic documentary","mediaMode":"AI images","caption":"Plain","music":False,
               "scenes":[{"text":"Look now", "visual":"Auto","_renderAsset":"x","motion":"Push in","start":0,"end":1.5,"frames":count,"chunks":[(.1,1.3,0,["Look","now"])],"words":[.1,.5,1.3]},
                         {"text":"See tomorrow", "visual":"Auto","_renderAsset":"y","motion":"Pull back","start":1.5,"end":3,"frames":count,"chunks":[(1.6,2.8,0,["See","tomorrow"])],"words":[1.6,2.1,2.8]}]}
            im=validated_image(jpg())
            r=compose(p,folder,duration,False,{"x":im,"y":im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)},lambda _:None)
            self.assertEqual(r["width"],1080)
            self.assertEqual(r["seconds"],3)
            self.assertTrue(r["passQA"],r)

    def test_native_video_decode_and_short_rejection(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"clip.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=size=360x640:rate=24","-t","2","-c:v","libx264","-pix_fmt","yuv420p",str(path)],check=True)
            frames=list(video_frames(path,45,270,480))
            self.assertEqual(len(frames),45)
            self.assertEqual(frames[0].size,(270,480))
            self.assertNotEqual(frames[0].tobytes(),frames[-1].tobytes())
            with self.assertRaisesRegex(ValueError,"too short"): next(video_frames(path,300,270,480))

if __name__=="__main__":
    unittest.main()

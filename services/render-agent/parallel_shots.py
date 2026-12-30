"""Independent silent shots. Exact 30 fps timeline, ordered assembly and atomic cache."""
from concurrent.futures import ThreadPoolExecutor
import hashlib, json, os, subprocess as sp, tempfile
from pathlib import Path

def checked(path, frames):
    if not path.is_file(): return False
    r=sp.run(['ffprobe','-v','error','-select_streams','v:0','-show_entries',
              'stream=width,height,r_frame_rate,nb_frames','-of','json',str(path)],capture_output=True)
    if r.returncode: return False
    return json.loads(r.stdout).get('streams')==[dict(width=1080,height=1920,r_frame_rate='30/1',nb_frames=str(frames))]

def assemble(shots, folder, workers=3):
    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    def one(shot):
        source,frames,filters=shot
        digest=hashlib.sha256(Path(source).read_bytes())
        digest.update(json.dumps(['v1',frames,filters]).encode())
        path=folder/(digest.hexdigest()+'.mp4')
        if checked(path,frames): return path
        with tempfile.TemporaryDirectory(dir=folder) as d:
            tmp=Path(d)/'part.mp4'
            sp.run(['ffmpeg','-v','error','-filter_threads','1','-i',str(source),'-vf',filters,
                    '-frames:v',str(frames),'-an','-r','30','-pix_fmt','yuv420p','-c:v','libx264',
                    '-threads','2','-preset','veryfast','-crf','16',str(tmp)],check=True)
            if not checked(tmp,frames): raise ValueError(f'Incomplete shot {source}')
            os.replace(tmp,path)
        return path
    with ThreadPoolExecutor(max_workers=max(1,min(workers,4))) as pool:
        parts=list(pool.map(one,shots))
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        d=Path(temp)
        (d/'cuts.txt').write_text(''.join(f'file ../{p.name}\n' for p in parts))
        sp.run(['ffmpeg','-v','error','-f','concat','-safe','0','-i',str(d/'cuts.txt'),'-c','copy',str(d/'motion.mp4')],check=True)
        if not checked(d/'motion.mp4',sum(s[1] for s in shots)): raise ValueError('Timeline drift')
        os.replace(d/'motion.mp4',folder/'motion.mp4')
    return folder/'motion.mp4'

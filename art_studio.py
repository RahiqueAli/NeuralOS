"""Offline SD-Turbo renderer and a camera-space particle compositor for short MP4s."""
import base64
import io
import os
from pathlib import Path
import re
import secrets
import subprocess
import tempfile
from PIL import Image
from guardrails import filtered

BASE = Path(__file__).resolve().parent
RUNTIME = BASE/"ai"/"art"
OUTPUT = BASE/"data"/"creations"


def render(prompt, seed, target):
    binary = RUNTIME/"sd-cli.exe"
    model = RUNTIME/"sd_turbo.gguf"
    if not (binary.is_file() and model.is_file()):
        raise ValueError("SD-Turbo is not installed. Check ai/art.")
    args = [str(binary),"-m",str(model),"-p",prompt,"-W","512","-H","512",
            "--steps","4","--cfg-scale","1","--sampling-method","euler_a",
            "--scheduler","discrete","--vae-tiling","-t","4","-s",str(seed),"-o",str(target)]
    env = dict(os.environ)
    env.pop("OPENAI_API_KEY",None)
    result = subprocess.run(args,cwd=RUNTIME,env=env,timeout=240,creationflags=0x08000000,
                            stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    if result.returncode or not target.is_file():
        raise ValueError("The image renderer failed. Close GPU-intensive apps and try again.")
    with Image.open(target) as im:
        im.load()
        if im.size!=(512,512):
            raise ValueError("Unexpected image size.")
        # Re-encode without embedding prompt and model metadata.
        rgb = im.convert("RGB")
    rgb.save(target)


def animate(paths, dest, effect, seed):
    import imageio_ffmpeg
    import numpy as np
    import cv2
    scenes = [np.asarray(Image.open(p).convert("RGB"),dtype=np.float32) for p in paths]
    rng = np.random.default_rng(seed)
    fps, span = 24, 96
    count = 260 if effect=="snow" else 130
    xyz = rng.uniform([-1,-1,0],[1,1,1],size=(count,3))
    speed = rng.uniform(.08,.24,count)
    phases = rng.uniform(0,2*math.pi,count)
    stream = imageio_ffmpeg.write_frames(str(dest),(512,512),fps=fps,codec="libx264",
                   pix_fmt_in="rgb24",pix_fmt_out="yuv420p",quality=8,ffmpeg_log_level="error",
                   output_params=["-movflags","+faststart"])
    stream.send(None)
    try:
        for n in range(span*len(scenes)):
            t=n/fps
            idx=n//span
            mix=max(0,(n%span-span+24)/24)
            mix=mix*mix*(3-2*mix)
            frame=cv2.addWeighted(scenes[idx],1-mix,scenes[(idx+1)%len(scenes)],mix,0)
            if effect!="none":
                layer=np.zeros_like(frame)
                z=.65+2.7*((xyz[:,2]-t*.046)%1)
                x=xyz[:,0]+.08*np.sin(phases+t*1.35)+.02*math.sin(t)
                sign=1 if effect=="snow" else -1
                y=(xyz[:,1]+sign*speed*t+1)%2-1
                coords=(np.column_stack([x,y])*540/z[:,None]+256).astype(int)
                for i,(u,v) in enumerate(coords):
                    if not (-6<=u<=518 and -6<=v<=518):
                        continue
                    alpha=(.45+.25*math.sin(t*2+phases[i]))*min(1,2/z[i])
                    color=(210,232,255) if effect=="snow" else (255,178,77)
                    cv2.circle(layer,(int(u),int(v)),max(1,round(2.5/z[i])),tuple(float(c*alpha) for c in color),-1)
                glow=cv2.GaussianBlur(layer,(15,15),4)
                frame+=cv2.GaussianBlur(layer,(5,5),.8)+1.8*glow
            stream.send(np.clip(frame,0,255).astype("uint8").tobytes())
    finally:
        stream.close()
    if not dest.exists() or dest.stat().st_size<1000:
        raise ValueError("Video encoding failed.")


def create(p):
    mode = p["mode"]
    effect = p.get("effect","snow")
    if mode not in ("image","video") or effect not in ("snow","embers","none"):
        raise ValueError("Choose an image or video and a valid effect.")
    prompt = filtered(p["prompt"].strip())
    lines = [line.strip() for line in prompt.splitlines() if line.strip()] if mode=="video" else [prompt]
    if not 1<=len(lines)<=3 or any(not 1<=len(line)<=550 for line in lines):
        raise ValueError("Write up to 550 characters per scene, with at most three scenes.")
    if mode=="video" and effect=="none" and len(lines)==1:
        raise ValueError("Choose a motion effect or write a second scene on a new line.")
    seed = int(p["seed"]) if str(p.get("seed","")).strip() else secrets.randbelow(2**31)
    if not 0<=seed<2**31-3:
        raise ValueError("Use a seed between 0 and 2147483644.")
    # Release this worker's model process before sharing limited GPU memory.
    import assistant_ai
    assistant_ai.cleanup()
    OUTPUT.mkdir(exist_ok=True,parents=True)
    key=secrets.token_hex(10)
    with tempfile.TemporaryDirectory(dir=OUTPUT) as d:
        paths=[]
        for i,line in enumerate(lines):
            path=Path(d)/f"frame{i}.png"
            render(line,seed+i,path)
            paths.append(path)
        if mode=="video":
            vid=Path(d)/"motion.mp4"
            animate(paths,vid,effect,seed)
            vid.rename(OUTPUT/(key+".mp4"))
        paths[0].rename(OUTPUT/(key+".png"))
    return dict(item=describe(key),seed=seed)


def describe(key):
    if not re.fullmatch("[0-9a-f]{20}",key):
        raise ValueError("Invalid creation.")
    src=OUTPUT/(key+".png")
    with Image.open(src) as im:
        im.thumbnail((512,512))
        preview=io.BytesIO()
        im.convert("RGB").save(preview,"JPEG",quality=90)
    ext=".mp4" if (OUTPUT/(key+".mp4")).is_file() else ".png"
    return dict(id=key,preview=base64.b64encode(preview.getvalue()).decode(),ext=ext,path=str(OUTPUT/(key+ext)))


def handle(p):
    if p["action"]=="art_create":
        return create(p)
    if p["action"]=="art_list":
        paths=sorted(OUTPUT.glob("*.png"),key=lambda f:f.stat().st_mtime,reverse=True)
        return dict(items=[describe(f.stem) for f in paths[:12] if re.fullmatch("[0-9a-f]{20}",f.stem)])
    if p["action"]=="art_open":
        item=describe(p["id"])
        os.startfile(item["path"])
        return {}
    raise ValueError("Unknown creation command.")

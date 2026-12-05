#!/usr/bin/env python3
"""
render_chapter.py — renderer chapter yang berjalan DI DALAM GitHub Actions.

Input: folder staging berisi:
  - gambar-gambar (.png/.jpg/.jpeg/.webp) — diurutkan berdasarkan nama file
  - tepat 1 file audio chapter (.mp3/.wav/.m4a/.ogg)
  - opsional: beatmap.json  [{"image":"...","duration":7.5,"move":"dolly-in"}, ...]
  - opsional: subtitle .srt (dipakai apa adanya) ATAU .txt timing
             (format .txt: satu segmen per baris "start|end|teks" dalam detik)

Output: video-<slug>-ch<N>.mp4 1920x1080, 24fps, H.264 + AAC.
Render internal 960x540 lalu upscale ke 1920x1080 (sesuai skill: renderer
hanya memakai 960x540).

Gerakan per scene bila beatmap tidak ada: slow zoom bergantian
(zoom-in / zoom-out) via ffmpeg zoompan. Bila beatmap ada, field "move"
yang dikenali: dolly-in (zoom in), pull-back (zoom out), pan-left,
pan-right (crop bergerak). Gerakan lain di beatmap diperlakukan sebagai
dolly-in — renderer Actions ini versi minimal, BUKAN renderer hybrid
penuh (tidak ada glow Cairo / parallax layer di sini; lihat README).

Subtitle: bila ada .srt, dibakar pakai filter subtitles ffmpeg.
Bila ada .txt timing, dikonversi ke .srt dulu.
Font subtitle mengikuti standar skill sebisa ffmpeg: putih, outline hitam.
Ukuran persis 45px di 1920x1080 didekati dengan FontSize pada resolusi
PlayRes 1920x1080 untuk .srt yang dikonversi; .srt eksternal dipakai apa adanya.
"""
import argparse, json, subprocess, sys
from pathlib import Path

INTERNAL_W, INTERNAL_H = 960, 540
OUT_W, OUT_H = 1920, 1080
FPS = 24

def run(cmd):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-3000:]); print(r.stderr[-3000:], file=sys.stderr)
        raise SystemExit(f"command failed: {cmd[0]}")
    return r

def probe_duration(path: Path) -> float:
    out = subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",str(path)], text=True)
    return float(out.strip())

def find_inputs(staging: Path):
    imgs = sorted(p for p in staging.iterdir() if p.suffix.lower() in {".png",".jpg",".jpeg",".webp"})
    auds = sorted(p for p in staging.iterdir() if p.suffix.lower() in {".mp3",".wav",".m4a",".ogg","flac"} or p.suffix.lower()==".flac")
    if not imgs: raise SystemExit("tidak ada gambar di staging")
    if len(auds)!=1: raise SystemExit(f"harus tepat 1 file audio chapter, ketemu {len(auds)}: {[a.name for a in auds]}")
    return imgs, auds[0]

def build_scenes(staging: Path, imgs, audio_dur: float):
    beatmap = staging/"beatmap.json"
    if beatmap.exists():
        data=json.loads(beatmap.read_text())
        scenes=[]
        by_name={p.name:p for p in imgs}
        for entry in data:
            p=by_name.get(entry.get("image",""))
            if p is None: continue
            scenes.append((p, float(entry.get("duration",8)), entry.get("move","dolly-in")))
        if scenes:
            total=sum(d for _,d,_ in scenes)
            # skala proporsional ke durasi audio bila beda >1 detik
            if abs(total-audio_dur)>1.0:
                k=audio_dur/total
                scenes=[(p,d*k,m) for p,d,m in scenes]
            return scenes
    per=audio_dur/len(imgs)
    moves=["dolly-in","pull-back"]
    return [(p, per, moves[i%2]) for i,p in enumerate(imgs)]

def scene_filter(idx:int, dur:float, move:str) -> str:
    frames=max(1,int(round(dur*FPS)))
    # sumber diskalakan besar dulu supaya zoompan tidak jitter
    base=f"scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,scale={INTERNAL_W*2}:{INTERNAL_H*2}"
    if move=="pull-back":
        z=f"1.18-0.18*on/{frames}"
    elif move in ("pan-left","pan-right"):
        # zoom tetap 1.15, x bergerak
        if move=="pan-left":
            x=f"(iw-iw/zoom)*(1-on/{frames})"
        else:
            x=f"(iw-iw/zoom)*(on/{frames})"
        return (f"[{idx}:v]{base},zoompan=z='1.15':x='{x}':y='(ih-ih/zoom)/2'"
                f":d={frames}:s={INTERNAL_W}x{INTERNAL_H}:fps={FPS}[v{idx}]")
    else:  # dolly-in default
        z=f"1.0+0.15*on/{frames}"
    return (f"[{idx}:v]{base},zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d={frames}:s={INTERNAL_W}x{INTERNAL_H}:fps={FPS}[v{idx}]")

def txt_to_srt(txt: Path, out: Path):
    lines=[]
    for i,raw in enumerate(txt.read_text(encoding="utf-8").splitlines(),1):
        raw=raw.strip()
        if not raw or "|" not in raw: continue
        parts=raw.split("|",2)
        if len(parts)!=3: continue
        def ts(s):
            s=float(s); h=int(s//3600); m=int((s%3600)//60); sec=s%60
            return f"{h:02d}:{m:02d}:{sec:06.3f}".replace(".",",")
        lines.append(f"{i}\n{ts(parts[0])} --> {ts(parts[1])}\n{parts[2]}\n")
    if lines:
        out.write_text("\n".join(lines), encoding="utf-8"); return out
    return None

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("staging")
    ap.add_argument("--slug", default="chapter")
    ap.add_argument("--chapter", type=int, default=1)
    ap.add_argument("--out", default=None)
    a=ap.parse_args()
    staging=Path(a.staging)
    imgs,audio=find_inputs(staging)
    audio_dur=probe_duration(audio)
    scenes=build_scenes(staging, imgs, audio_dur)
    print(f"scenes={len(scenes)} audio={audio_dur:.2f}s")
    out=Path(a.out) if a.out else Path(f"video-{a.slug}-ch{a.chapter}.mp4")

    filters=[scene_filter(i,d,m) for i,(_,d,m) in enumerate(scenes)]
    concat_inputs="".join(f"[v{i}]" for i in range(len(scenes)))
    filters.append(f"{concat_inputs}concat=n={len(scenes)}:v=1:a=0,scale={OUT_W}:{OUT_H}:flags=lanczos,format=yuv420p[vid]")
    # subtitle
    srt=None
    srts=sorted(staging.glob("*.srt"))
    if srts: srt=srts[0]
    else:
        txts=sorted(staging.glob("*.txt"))
        if txts: srt=txt_to_srt(txts[0], staging/"_converted.srt")
    map_label="[vid]"
    if srt:
        esc=str(srt).replace("\\","\\\\").replace(":","\\:").replace("'","\\'")
        filters.append(f"[vid]subtitles='{esc}':force_style='FontSize=22,Bold=1,PrimaryColour=&HFFFFFF,OutlineColour=&H000000,Outline=1,MarginV=30'[vsub]")
        map_label="[vsub]"
    cmd=["ffmpeg","-y"]
    for p,_,_ in scenes: cmd+=["-loop","1","-i",str(p)]
    cmd+=["-i",str(audio),"-filter_complex",";".join(filters),
           "-map",map_label,"-map",f"{len(scenes)}:a",
           "-c:v","libx264","-preset","medium","-crf","20","-r",str(FPS),
           "-c:a","aac","-b:a","160k","-shortest",str(out)]
    run(cmd)
    print(f"OK -> {out} ({out.stat().st_size/1e6:.2f} MB, {probe_duration(out):.2f}s)")

if __name__=="__main__":
    main()

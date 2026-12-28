# every shot lasts whole beats of the track. py cut2.py TRACK BPM FIRSTBEAT MUSICSTART NAME
import subprocess, sys
TRACK, BPM, FIRST, START, NAME = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
from PIL import Image, ImageDraw, ImageFont
BEAT, FPS, DROP_BEAT = 60/BPM, 60, 24
# take, start, beats, zoom from, zoom to
SHOTS = [("take2",25.2,4,1.22,1.0), ("take3",24.0,2,1.0,1.06), ("take3",29.0,2,1.2,1.28), ("take1",222.4,2,1.0,1.08),
    ("take3",50.2,2,1.22,1.3), ("take1",15.0,2,1.0,1.08), ("take3",53.0,2,1.2,1.28), ("take1",16.4,2,1.0,1.1),
    ("take3",48.6,2,1.0,1.06), ("take2",29.6,2,1.22,1.3), ("take3",27.0,2,1.05,1.15),
    ("take3",100.6,4,1.0,1.18), ("take2",90.0,2,1.0,1.06), ("take2",92.4,2,1.25,1.32), ("take3",143.2,2,1.0,1.08),
    ("take3",145.4,2,1.22,1.34), ("take3",147.4,6,1.05,1.15)]
card = Image.new("RGBA", (1920,1080), (15,8,30,120)); d = ImageDraw.Draw(card)
for text, size, y, color in (("THE FLOOR IS",150,390,(255,255,255)), ("MONSTERS",300,620,(255,214,40))):
    d.text((960,y), text, font=ImageFont.truetype("C:/Windows/Fonts/impact.ttf",size), anchor="mm", fill=color, stroke_width=size//14, stroke_fill=(25,12,45))
card.save("card.png")
def run(*a): subprocess.run(["ffmpeg","-v","error","-y",*a], check=True)
beats = frame = 0
with open("list.txt","w") as out:
    for i,(take,start,n,a,b) in enumerate(SHOTS):
        beats += n; end = round(beats*BEAT*FPS); count = end-frame; frame = end
        zoom = f"({a}+({b}-{a})*n/{count})"
        zoom = f"({a}+({b}-{a})*on/{count})"
        vf = (f"crop=1584:891:175:196,fps={FPS},scale=3840:2160:flags=bicubic,"
              f"zoompan=z='{zoom}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s=1920x1080:fps={FPS},eq=saturation=1.06")
        if beats-n == DROP_BEAT: vf += ",fade=in:0:9:color=white"
        args = ["-ss",str(start),"-i",f"{take}.mkv"]
        if i == len(SHOTS)-1: args += ["-i","card.png","-filter_complex",f"[0:v]{vf}[v];[v][1:v]overlay[o]","-map","[o]"]
        else: args += ["-vf",vf]
        run(*args,"-frames:v",str(count),"-an","-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p",f"c{i}.mp4")
        out.write(f"file c{i}.mp4\n")
total = frame/FPS
run("-f","concat","-safe","0","-i","list.txt","-ss",f"{FIRST+round((START-FIRST)/BEAT)*BEAT:.3f}","-i",f"../../music/{TRACK}.mp3","-map","0:v","-map","1:a","-c:v","copy",
    "-af",f"atrim=0:{total},loudnorm=I=-14:TP=-1.5,afade=in:0:d=0.05,afade=out:st={total-1.0}:d=1.0","-c:a","aac","-b:a","192k","-t",f"{total}","-movflags","+faststart",f"{NAME}.mp4")
run("-i",f"{NAME}.mp4","-vf","scale=1280:720","-r","30","-c:v","libx264","-crf","25","-c:a","aac","-b:a","128k","-movflags","+faststart",f"{NAME}_phone.mp4")
import os
for f in ["list.txt","card.png"]+[f"c{i}.mp4" for i in range(len(SHOTS))]: os.remove(f)
print(round(total,2))

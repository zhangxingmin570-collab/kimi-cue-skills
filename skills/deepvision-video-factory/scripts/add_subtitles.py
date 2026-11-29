#!/usr/bin/env python3
"""Generate ASS from an explicit JSON timeline, optionally render an MP4.

Timeline: [{"start":0,"end":2,"text":"中文标题"}, ...].
Timestamps must describe the final soundtrack or a silent scene timeline.
Requires only Python stdlib for --ass-only; rendering needs ffmpeg/libass,
ffprobe and an available font with the required glyphs.
"""
import argparse
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def load_timeline(path, duration):
    rows = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(rows, list) or not rows:
        raise ValueError("timeline must be a nonempty list")
    previous_end = 0.0
    for row in rows:
        start, end, text = row["start"], row["end"], row["text"]
        for value in (start, end):
            if isinstance(value, bool) or not isinstance(value, (int,float)) or not math.isfinite(value):
                raise ValueError("times must be finite seconds")
        if start < previous_end or end <= start or end > duration + 0.001:
            raise ValueError("timeline must be ordered, non-overlapping, within duration")
        if round(end*100) <= round(start*100):
            raise ValueError("subtitle must remain visible at ASS centisecond precision")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("subtitle text must be nonempty")
        if any(c in text for c in "{}\\"):
            raise ValueError("literal braces/backslashes unsupported; do not supply ASS overrides")
        previous_end = end
    return rows


def timestamp(seconds):
    centiseconds = round(seconds*100)
    hours, rest = divmod(centiseconds, 360000)
    minutes, rest = divmod(rest, 6000)
    whole, fraction = divmod(rest, 100)
    return f"{hours}:{minutes:02}:{whole:02}.{fraction:02}"


def make_ass(rows, width, height, family, size):
    if not family.strip() or any(c in family for c in ",\r\n"):
        raise ValueError("invalid ASS font family")
    margin_x, margin_y = round(width*0.05), round(height*0.06)
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{family},{size},&H00FFFFFF,&H00FFFFFF,&H80000000,&H80000000,0,0,0,0,100,100,0,0,3,2,0,2,{margin_x},{margin_x},{margin_y},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []
    for row in rows:
        text = row["text"].replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\\N")
        events.append(f"Dialogue: 0,{timestamp(row['start'])},{timestamp(row['end'])},Default,,0,0,0,,{text}")
    return header + "\n".join(events) + "\n"


def probe(path, binary):
    return json.loads(subprocess.check_output([
        binary, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)
    ], text=True))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--timeline", type=Path, required=True)
    p.add_argument("--duration", type=float, required=True)
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--height", type=int, default=720)
    p.add_argument("--font-family", required=True)
    p.add_argument("--font-size", type=int, default=36)
    p.add_argument("--fonts-dir", type=Path)
    p.add_argument("--ass-output", type=Path, required=True)
    p.add_argument("--ass-only", action="store_true")
    p.add_argument("--video", type=Path)
    p.add_argument("--output", type=Path)
    audio = p.add_mutually_exclusive_group()
    audio.add_argument("--audio", type=Path, help="Final soundtrack, same duration as video")
    audio.add_argument("--silent", action="store_true")
    p.add_argument("--ffmpeg", default=os.environ.get("FFMPEG", "ffmpeg"))
    p.add_argument("--ffprobe", default=os.environ.get("FFPROBE", "ffprobe"))
    a = p.parse_args()
    if not math.isfinite(a.duration) or min(a.duration,a.width,a.height,a.font_size) <= 0:
        p.error("duration, dimensions and font size must be positive")
    if a.ass_output.exists() or (a.output and a.output.exists()):
        p.error("output exists; choose a fresh output path")
    if a.output and a.output.resolve() == a.ass_output.resolve():
        p.error("ASS and MP4 output paths must differ")
    if a.fonts_dir and not a.fonts_dir.is_dir():
        p.error("fonts directory not found")
    rows = load_timeline(a.timeline, a.duration)
    ass = make_ass(rows, a.width, a.height, a.font_family, a.font_size)
    if not a.ass_only:
        if not a.video or not a.output:
            p.error("rendering requires --video and --output")
        if a.output.suffix.lower() != ".mp4":
            p.error("rendered output must have .mp4 suffix")
        if not shutil.which(a.ffmpeg) or not shutil.which(a.ffprobe):
            p.error("ffmpeg/ffprobe unavailable; use --ass-only or an existing binary path")
        a.ffmpeg = str(Path(shutil.which(a.ffmpeg)).resolve())
        a.ffprobe = str(Path(shutil.which(a.ffprobe)).resolve())
        info = probe(a.video, a.ffprobe)
        video = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
        if not video or (video["width"],video["height"]) != (a.width,a.height):
            p.error("video dimensions differ from ASS dimensions")
        actual_duration = float(info["format"]["duration"])
        if abs(actual_duration-a.duration) > 0.1:
            p.error("video duration differs from timeline duration by more than 0.1s")
        if a.audio:
            audio_info = probe(a.audio, a.ffprobe)
            if not any(s["codec_type"] == "audio" for s in audio_info["streams"]):
                p.error("replacement soundtrack has no audio stream")
            if abs(float(audio_info["format"]["duration"])-actual_duration) > 0.1:
                p.error("replacement soundtrack duration differs by more than 0.1s; align first")
    a.ass_output.parent.mkdir(parents=True, exist_ok=True)
    a.ass_output.write_text(ass, encoding="utf-8")
    print(f"ASS timeline written: {a.ass_output}")
    if a.ass_only:
        print("ASS-only: no video rendering, font rendering or audio validation performed")
        return
    a.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="subtitle-render-") as tmp:
        tmp = Path(tmp)
        (tmp/"captions.ass").write_text(ass, encoding="utf-8")
        vf = "ass=filename=captions.ass"
        if a.fonts_dir:
            (tmp/"fonts").symlink_to(a.fonts_dir.resolve(), target_is_directory=True)
            vf += ":fontsdir=fonts"
        cmd = [a.ffmpeg,"-v","error","-nostdin","-i",str(a.video.resolve())]
        if a.audio:
            cmd += ["-i",str(a.audio.resolve())]
        cmd += ["-map","0:v:0","-vf",vf,"-c:v","libx264","-crf","20","-pix_fmt","yuv420p"]
        if a.silent:
            cmd += ["-an"]
        else:
            cmd += ["-map","1:a:0" if a.audio else "0:a:0?","-c:a","aac","-b:a","192k"]
        cmd += ["-t",str(a.duration),"-movflags","+faststart",str(tmp/"render.mp4")]
        subprocess.run(cmd, cwd=tmp, check=True)
        subprocess.run([a.ffmpeg,"-v","error","-i",str(tmp/"render.mp4"),"-f","null","-"], check=True)
        shutil.copyfile(tmp/"render.mp4", a.output)
    print(f"Rendered and decoded: {a.output}; visual and listening checks still required")


if __name__ == "__main__":
    main()

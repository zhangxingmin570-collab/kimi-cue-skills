#!/usr/bin/env bash
# Python stdlib only for WAV planning; render uses existing ffmpeg/ffprobe.
# Fixed time windows are optional project choices, never a speech alignment claim.
set -euo pipefail
exec "${PYTHON_BIN:-python3}" - "$@" <<'PY'
import argparse, json, math, os, shutil, subprocess, tempfile, wave
from pathlib import Path

def duration(path, ffprobe):
    try:
        with wave.open(str(path), "rb") as audio:
            return audio.getnframes()/audio.getframerate()
    except (wave.Error, EOFError):
        return float(subprocess.check_output([
            ffprobe,"-v","error","-show_entries","format=duration",
            "-of","default=noprint_wrappers=1:nokey=1",str(path)
        ], text=True).strip())

def tempo_chain(ratio):
    parts = []
    while ratio > 2:
        parts.append(2.0)
        ratio /= 2
    while ratio < 0.5:
        parts.append(0.5)
        ratio /= 0.5
    parts.append(ratio)
    return ",".join(f"atempo={x:.12g}" for x in parts)

p = argparse.ArgumentParser(description="Adjust audio to equal fixed windows and concatenate WAV; not ASR synchronization or dereverberation.")
p.add_argument("--inputs", nargs="+", type=Path, required=True)
p.add_argument("--target-seconds", type=float, required=True)
p.add_argument("--output", type=Path, required=True)
p.add_argument("--plan-only", action="store_true", help="Inspect WAV durations and filter plan without running FFmpeg")
p.add_argument("--ffmpeg", default=os.environ.get("FFMPEG","ffmpeg"))
p.add_argument("--ffprobe", default=os.environ.get("FFPROBE","ffprobe"))
a = p.parse_args()
if not math.isfinite(a.target_seconds) or a.target_seconds <= 0:
    p.error("target seconds must be finite and positive")
if a.output.exists() or a.output.suffix.lower() != ".wav":
    p.error("choose a new .wav output; source files are never overwritten")
plans = []
for path in a.inputs:
    if not path.is_file():
        p.error(f"input not found: {path}")
    seconds = duration(path,a.ffprobe)
    if not math.isfinite(seconds) or seconds <= 0:
        p.error(f"invalid input duration: {path}")
    ratio = seconds/a.target_seconds
    plans.append({"input":str(path.resolve()),"source_seconds":seconds,
                  "target_seconds":a.target_seconds,"speed_ratio":ratio,
                  "filter":tempo_chain(ratio)+f",apad,atrim=duration={a.target_seconds},asetpts=PTS-STARTPTS"})
print(json.dumps({"segments":plans,"target_total_seconds":len(plans)*a.target_seconds,
                  "listening_required":True},ensure_ascii=False,indent=2))
if a.plan_only:
    raise SystemExit(0)
if not shutil.which(a.ffmpeg) or not shutil.which(a.ffprobe):
    p.error("ffmpeg/ffprobe unavailable; use --plan-only or existing binary paths")
a.output.parent.mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory(prefix="align-audio-") as tmp:
    tmp = Path(tmp)
    segments = []
    for i,plan in enumerate(plans):
        out = tmp/f"segment-{i}.wav"
        subprocess.run([a.ffmpeg,"-v","error","-nostdin","-i",plan["input"],
                        "-vn","-af",plan["filter"],"-ar","48000","-ac","2",
                        "-c:a","pcm_s16le",str(out)],check=True)
        if abs(duration(out,a.ffprobe)-a.target_seconds) > 1/48000:
            raise ValueError("rendered segment duration mismatch")
        segments.append(out)
    cmd = [a.ffmpeg,"-v","error","-nostdin"]
    for segment in segments:
        cmd += ["-i",str(segment)]
    chain = "".join(f"[{i}:a:0]" for i in range(len(segments)))
    chain += f"concat=n={len(segments)}:v=0:a=1[out]"
    out = tmp/"joined.wav"
    cmd += ["-filter_complex",chain,"-map","[out]","-c:a","pcm_s16le",str(out)]
    subprocess.run(cmd,check=True)
    if abs(duration(out,a.ffprobe)-len(plans)*a.target_seconds) > len(plans)/48000:
        raise ValueError("final duration mismatch")
    subprocess.run([a.ffmpeg,"-v","error","-i",str(out),"-f","null","-"],check=True)
    shutil.copyfile(out,a.output)
print(f"Aligned WAV written: {a.output}; listen and regenerate final subtitle timestamps")
PY

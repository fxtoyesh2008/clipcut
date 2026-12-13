"""ClipCut CLI: cut vertical 1080x1920 clips from a video with ffmpeg.

No paid dependencies. Requires ffmpeg + ffprobe on PATH for actual cutting.
"""
from __future__ import annotations

import argparse
import csv
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ClipJob:
    start: float
    end: float
    name: str = "clip"
    hook: str = ""

    @property
    def duration(self) -> float:
        return self.end - self.start


def parse_timestamp(value: str) -> float:
    """Parse seconds, MM:SS, or HH:MM:SS (fraction allowed) into seconds."""
    value = value.strip()
    if not value:
        raise ValueError("empty timestamp")
    parts = value.split(":")
    if len(parts) > 3:
        raise ValueError(f"bad timestamp: {value!r}")
    try:
        nums = [float(p) for p in parts]
    except ValueError:
        raise ValueError(f"bad timestamp: {value!r}") from None
    if any(n < 0 for n in nums):
        raise ValueError(f"negative timestamp: {value!r}")
    seconds = 0.0
    for n in nums:
        seconds = seconds * 60 + n
    return seconds


def safe_name(name: str) -> str:
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", name.strip()).strip("-.")
    return name or "clip"


def read_csv_jobs(path: str | Path) -> list[ClipJob]:
    """Read batch jobs from CSV with header: start,end,name,hook (name/hook optional)."""
    jobs: list[ClipJob] = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None:
            raise ValueError("CSV has no header row (need start,end)")
        fields = {fn.strip().lower(): fn for fn in reader.fieldnames if fn}
        if "start" not in fields or "end" not in fields:
            raise ValueError("CSV must have start,end columns")
        for i, row in enumerate(reader, start=2):
            raw_start = (row.get(fields["start"]) or "").strip()
            raw_end = (row.get(fields["end"]) or "").strip()
            if not raw_start and not raw_end:
                continue
            try:
                start = parse_timestamp(raw_start)
                end = parse_timestamp(raw_end)
            except ValueError as e:
                raise ValueError(f"CSV line {i}: {e}") from None
            if end <= start:
                raise ValueError(f"CSV line {i}: end must be after start")
            name = ""
            hook = ""
            if "name" in fields:
                name = (row.get(fields["name"]) or "").strip()
            if "hook" in fields:
                hook = (row.get(fields["hook"]) or "").strip()
            jobs.append(ClipJob(start, end, safe_name(name or f"clip-{len(jobs)+1:02d}"), hook))
    if not jobs:
        raise ValueError("CSV contains no clips")
    return jobs


def escape_drawtext(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace(":", "\\:")
        .replace("'", "\\'")
        .replace("%", "\\%")
        .replace("\n", " ")
    )


def build_filter(mode: str = "crop", hook: str = "", width: int = 1080, height: int = 1920) -> str:
    """Video filter: vertical crop or blur-pad, optional hook text at top."""
    if mode == "crop":
        vf = (
            f"scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},setsar=1"
        )
    elif mode == "blur":
        vf = (
            f"split[a][b];"
            f"[a]scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},boxblur=40:5[bg];"
            f"[b]scale={width}:-2[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1"
        )
    else:
        raise ValueError(f"unknown mode: {mode!r} (use crop or blur)")
    if hook:
        vf += (
            f",drawtext=text='{escape_drawtext(hook)}':fontsize=64:fontcolor=white"
            f":borderw=4:bordercolor=black:x=(w-text_w)/2:y=80"
        )
    return vf


def build_command(
    source: str | Path,
    job: ClipJob,
    output: str | Path,
    mode: str = "crop",
    loudnorm: bool = False,
    crf: int = 18,
    preset: str = "medium",
) -> list[str]:
    """Build an ffmpeg command. Accurate seek: -ss before -i plus re-encode."""
    cmd = [
        "ffmpeg", "-y",
        "-ss", f"{job.start:.3f}",
        "-i", str(source),
        "-t", f"{job.duration:.3f}",
        "-vf", build_filter(mode, job.hook),
        "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
        "-pix_fmt", "yuv420p", "-r", "30",
    ]
    if loudnorm:
        cmd += ["-af", "loudnorm=I=-14:TP=-1.5:LRA=11"]
    cmd += ["-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(output)]
    return cmd


def require_ffmpeg() -> None:
    missing = [t for t in ("ffmpeg", "ffprobe") if shutil.which(t) is None]
    if missing:
        sys.exit(
            f"Missing {', '.join(missing)}. Install ffmpeg first:\n"
            "  Windows: winget install Gyan.FFmpeg\n"
            "  macOS:   brew install ffmpeg\n"
            "  Ubuntu:  sudo apt install ffmpeg"
        )


def run_jobs(source: Path, jobs: list[ClipJob], outdir: Path, mode: str,
             loudnorm: bool, dry_run: bool = False) -> list[Path]:
    outdir.mkdir(parents=True, exist_ok=True)
    outputs: list[Path] = []
    for job in jobs:
        output = outdir / f"{safe_name(job.name)}.mp4"
        cmd = build_command(source, job, output, mode=mode, loudnorm=loudnorm)
        print(f"[{job.name}] {job.start:.1f}s -> {job.end:.1f}s ({job.duration:.1f}s)")
        if dry_run:
            print("  " + " ".join(cmd))
        else:
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode != 0:
                tail = "\n".join(result.stderr.strip().splitlines()[-8:])
                raise RuntimeError(f"ffmpeg failed for {job.name}:\n{tail}")
            print(f"  saved {output} ({output.stat().st_size / 1e6:.1f} MB)")
        outputs.append(output)
    return outputs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="clipcut",
        description="Cut vertical 1080x1920 clips from a video. Free, uses ffmpeg.",
    )
    parser.add_argument("source", help="input video file (mp4/mkv/mov...)")
    parser.add_argument("--start", help="clip start, e.g. 90, 1:30, 00:01:30")
    parser.add_argument("--end", help="clip end, e.g. 2:05")
    parser.add_argument("--csv", help="batch CSV with start,end,name,hook columns")
    parser.add_argument("--name", default="clip", help="output name for single clip")
    parser.add_argument("--hook", default="", help="hook text burned at top of clip")
    parser.add_argument("--mode", choices=["crop", "blur"], default="crop",
                        help="crop = fill frame center-crop; blur = blurred background pad")
    parser.add_argument("--loudnorm", action="store_true",
                        help="normalize loudness to -14 LUFS (Instagram/TikTok level)")
    parser.add_argument("--outdir", default="clips", help="output folder (default: clips)")
    parser.add_argument("--dry-run", action="store_true", help="print ffmpeg commands, cut nothing")
    args = parser.parse_args(argv)

    source = Path(args.source)
    if not args.dry_run:
        if not source.exists():
            parser.error(f"source not found: {source}")
        require_ffmpeg()

    if args.csv:
        jobs = read_csv_jobs(args.csv)
    elif args.start and args.end:
        start, end = parse_timestamp(args.start), parse_timestamp(args.end)
        if end <= start:
            parser.error("--end must be after --start")
        jobs = [ClipJob(start, end, safe_name(args.name), args.hook)]
    else:
        parser.error("give --start and --end, or --csv batch file")

    try:
        outputs = run_jobs(source, jobs, Path(args.outdir), args.mode,
                           args.loudnorm, dry_run=args.dry_run)
    except (ValueError, RuntimeError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    print(f"Done: {len(outputs)} clip(s) in {args.outdir}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

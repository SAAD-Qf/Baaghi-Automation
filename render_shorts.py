#!/usr/bin/env python3
"""Create a standalone vertical Baaghi Scholar Short from one rendered scene.

This utility only renders a local MP4. It does not upload, publish, call APIs,
or modify the existing long-form renderer.
"""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path


def run(command: list[str]) -> None:
    result = subprocess.run(command, text=True, capture_output=True)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "FFmpeg command failed")


def media_duration(path: Path) -> float:
    result = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(path),
        ],
        text=True, capture_output=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"Could not read media duration: {path}")
    try:
        return float(result.stdout.strip())
    except ValueError as exc:
        raise RuntimeError(f"Invalid media duration for {path}") from exc


def create_short(
    video_path: Path,
    audio_path: Path,
    output_path: Path,
    start: float = 0.0,
    duration: float = 35.0,
) -> Path:
    video_path = video_path.resolve()
    audio_path = audio_path.resolve()
    output_path = output_path.resolve()

    if not video_path.is_file() or not audio_path.is_file():
        raise FileNotFoundError("Both scene video and narration audio must exist.")
    if start < 0 or duration <= 0 or duration > 60:
        raise ValueError("Use start >= 0 and a duration between 1 and 60 seconds.")

    available = min(media_duration(video_path), media_duration(audio_path)) - start
    actual_duration = min(duration, available)
    if actual_duration < 5:
        raise ValueError("Selected scene has less than 5 seconds available.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fade_start = max(0.0, actual_duration - 0.5)

    run([
        "ffmpeg", "-y",
        "-ss", str(start), "-i", str(video_path),
        "-ss", str(start), "-i", str(audio_path),
        "-t", f"{actual_duration:.3f}",
        "-vf",
        "scale=1080:1920:force_original_aspect_ratio=increase,"
        "crop=1080:1920,setsar=1,fps=30",
        "-af",
        f"atrim=duration={actual_duration:.3f},asetpts=PTS-STARTPTS,"
        f"afade=t=out:st={fade_start:.3f}:d=0.5",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart",
        str(output_path),
    ])
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Render a vertical 9:16 Short from a rendered scene."
    )
    parser.add_argument("--video", required=True, type=Path, help="Scene MP4")
    parser.add_argument("--audio", required=True, type=Path, help="Narration MP3")
    parser.add_argument("--output", default=Path("work/baaghi_short.mp4"), type=Path)
    parser.add_argument("--start", default=0.0, type=float, help="Trim start in seconds")
    parser.add_argument("--duration", default=35.0, type=float, help="Target length (max 60s)")
    args = parser.parse_args()

    result = create_short(
        args.video, args.audio, args.output, args.start, args.duration
    )
    print(f"SHORT_RENDERED={result}")
    print(f"SHORT_DURATION={media_duration(result):.2f}")


if __name__ == "__main__":
    main()

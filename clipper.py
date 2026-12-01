#!/usr/bin/env python3
"""Audio-energy highlight candidate extractor and vertical clip renderer.

Requires FFmpeg installed on PATH. Uses loudness as a rough candidate signal;
it does not understand whether a moment is funny or visually interesting.
A direct video-file URL may be supplied with --input-url. A YouTube watch-page
URL is not a direct video file and is not supported.
"""
from __future__ import annotations

import argparse
import csv
import math
import subprocess
import tempfile
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

import yt_dlp

import numpy as np
import soundfile as sf
from faster_whisper import WhisperModel


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True)


def download_direct_video(url: str, output_dir: Path) -> Path:
    """Download a direct, authorized video-file URL (not a webpage/watch URL)."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise SystemExit("--input-url must be a direct http(s) video-file URL")

    suffix = Path(parsed.path).suffix.lower()
    if suffix not in (".mp4", ".m4v", ".mov", ".mkv", ".webm", ".avi", ".mpeg", ".mpg"):
        suffix = ".mp4"
    destination = output_dir / f"source_download{suffix}"

    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            content_type = response.headers.get("Content-Type", "").lower()
            if "text/html" in content_type:
                raise SystemExit(
                    "That URL returned a webpage, not a video file. "
                    "Use an authorized direct video-file download URL."
                )
            with destination.open("wb") as target:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    target.write(chunk)
    except SystemExit:
        raise
    except Exception as exc:
        raise SystemExit(f"Could not download the direct video URL: {exc}") from exc

    if not destination.exists() or destination.stat().st_size == 0:
        raise SystemExit("The download was empty. Check the direct video URL.")
    print(f"Downloaded source file: {destination} ({destination.stat().st_size:,} bytes)")
    return destination


def download_youtube_video(url: str, output_dir: Path) -> Path:
    """Fetch a publicly accessible YouTube video using yt-dlp."""
    if "youtube.com/" not in url and "youtu.be/" not in url:
        raise SystemExit("--youtube-url must be a YouTube video URL")
    template = str(output_dir / "source_youtube.%(ext)s")
    options = {
        "format": "bestvideo*+bestaudio/best",
        "outtmpl": template,
        "merge_output_format": "mp4",
        "noplaylist": True,
        "quiet": False,
        "no_warnings": False,
    }
    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            ydl.download([url])
    except Exception as exc:
        raise SystemExit(
            "YouTube download failed. The video may be unavailable, restricted, "
            "or unsupported by the current extractor. Details: " + str(exc)
        ) from exc

    candidates = [
        path for path in output_dir.glob("source_youtube.*")
        if path.is_file() and not path.name.endswith((".part", ".ytdl"))
    ]
    if not candidates:
        raise SystemExit("yt-dlp finished but no downloaded video file was found.")
    # Prefer the MP4 created by FFmpeg merging.
    candidates.sort(key=lambda path: (path.suffix.lower() != ".mp4", -path.stat().st_size))
    video_path = candidates[0]
    print(f"YouTube source saved: {video_path} ({video_path.stat().st_size:,} bytes)")
    return video_path


def probe_duration(path: Path) -> float:
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path)
    ], text=True).strip()
    return float(raw)


def parse_crop(value: str) -> tuple[int, int, int, int]:
    parts = tuple(int(x) for x in value.split(","))
    if len(parts) != 4 or any(x < 0 for x in parts) or parts[2] == 0 or parts[3] == 0:
        raise argparse.ArgumentTypeError("Crop must be x,y,width,height with positive width/height")
    return parts


def select_windows(audio_path: Path, duration: float, count: int, clip_len: int) -> list[tuple[float, float]]:
    audio, sr = sf.read(audio_path, dtype="float32")
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    hop = sr
    usable = len(audio) // hop
    if usable < clip_len:
        raise ValueError("Source audio is shorter than the requested clip duration")
    rms = np.array([
        math.sqrt(float(np.mean(audio[i * hop:(i + 1) * hop] ** 2)) + 1e-12)
        for i in range(usable)
    ])
    candidates = []
    step = 5
    for start in range(0, max(1, usable - clip_len + 1), step):
        end = start + clip_len
        if end <= usable:
            candidates.append((float(np.mean(rms[start:end])), float(start)))
    candidates.sort(reverse=True)
    chosen: list[tuple[float, float]] = []
    for score, start in candidates:
        if all(abs(start - old) >= clip_len for _, old in chosen):
            chosen.append((score, start))
        if len(chosen) == count:
            break
    if len(chosen) < count:
        raise ValueError(f"Only {len(chosen)} non-overlapping windows found; reduce count or duration")
    return sorted([(s, s + clip_len) for _, s in chosen])


def main() -> None:
    p = argparse.ArgumentParser()
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--input", type=Path, help="Local video file")
    source.add_argument("--input-url", help="Direct authorized video-file URL")
    source.add_argument("--youtube-url", help="YouTube video URL to fetch in the cloud")
    p.add_argument("--output", default=Path("clips"), type=Path)
    p.add_argument("--count", default=32, type=int)
    p.add_argument("--duration", default=30, type=int)
    p.add_argument("--facecam", required=True, type=parse_crop, help="x,y,w,h")
    p.add_argument("--gameplay", required=True, type=parse_crop, help="x,y,w,h")
    p.add_argument("--model", default="small", help="Whisper model size: tiny, base, small, medium")
    args = p.parse_args()

    args.output.mkdir(parents=True, exist_ok=True)
    if args.input:
        input_path = args.input
    elif args.input_url:
        input_path = download_direct_video(args.input_url, args.output)
    else:
        input_path = download_youtube_video(args.youtube_url, args.output)
    if not input_path.exists():
        raise SystemExit(f"Input file not found: {input_path}")
    total = probe_duration(input_path)
    if args.duration < 20 or args.duration > 40:
        raise SystemExit("--duration must be between 20 and 40 seconds")

    with tempfile.TemporaryDirectory() as temp:
        wav = Path(temp) / "audio.wav"
        run(["ffmpeg", "-y", "-i", str(input_path), "-vn", "-ac", "1", "-ar", "16000", str(wav)])
        windows = select_windows(wav, total, args.count, args.duration)
        model = WhisperModel(args.model, device="cpu", compute_type="int8")

        rows = []
        fx, fy, fw, fh = args.facecam
        gx, gy, gw, gh = args.gameplay
        for idx, (start, end) in enumerate(windows, 1):
            stem = f"clip_{idx:02d}"
            srt = args.output / f"{stem}.srt"
            mp4 = args.output / f"{stem}.mp4"
            segments, _ = model.transcribe(
                str(input_path), language=None, vad_filter=True,
                clip_timestamps=[start, end]
            )
            with srt.open("w", encoding="utf-8") as f:
                for n, seg in enumerate(segments, 1):
                    a = max(0.0, seg.start - start)
                    b = max(a + 0.1, seg.end - start)
                    def stamp(t: float) -> str:
                        ms = int(round(t * 1000))
                        h, rem = divmod(ms, 3600000)
                        m, rem = divmod(rem, 60000)
                        sec, milli = divmod(rem, 1000)
                        return f"{h:02}:{m:02}:{sec:02},{milli:03}"
                    f.write(f"{n}\n{stamp(a)} --> {stamp(b)}\n{seg.text.strip()}\n\n")

            filters = (
                f"[0:v]crop={fw}:{fh}:{fx}:{fy},scale=1080:960[face];"
                f"[0:v]crop={gw}:{gh}:{gx}:{gy},scale=1080:960[game];"
                f"[face][game]vstack=inputs=2,subtitles='{srt.as_posix()}'[v]"
            )
            run([
                "ffmpeg", "-y", "-ss", str(start), "-i", str(input_path),
                "-t", str(args.duration), "-filter_complex", filters,
                "-map", "[v]", "-map", "0:a?", "-c:v", "libx264",
                "-preset", "veryfast", "-crf", "23", "-c:a", "aac",
                "-b:a", "160k", "-movflags", "+faststart", str(mp4)
            ])
            rows.append((stem, round(start, 2), round(end, 2), str(srt.name), str(mp4.name)))

    with (args.output / "moments.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["clip", "start_seconds", "end_seconds", "captions", "video"])
        writer.writerows(rows)
    print(f"Rendered {len(rows)} candidate clips in {args.output.resolve()}")


if __name__ == "__main__":
    main()

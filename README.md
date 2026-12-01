# IShowSpeed GTA 6 Clipper

A starter project for making vertical highlight clips from video files you are authorized to edit.

## What this first version does
- Finds non-overlapping candidate windows using audio energy (loud reactions are only a **proxy**, not proof that a moment is funny or interesting).
- Transcribes each selected window with Faster-Whisper and writes captions.
- Uses FFmpeg to create 1080x1920 videos with a facecam panel above gameplay.
- Exports one MP4 per moment plus an SRT subtitle file.

## Important limitations
- This tool does **not** watch or semantically understand a YouTube stream. Audio-energy ranking can miss visual-only moments and may select loud but uninteresting sections. Review the candidates before publishing.
- You can provide a local video file with `--input`, a direct video-file URL with `--input-url`, or a YouTube video URL with `--youtube-url`. The YouTube option uses yt-dlp in the cloud runtime and may fail for unavailable, restricted, or unsupported videos. Use it only for footage you are authorized to download and edit.
- Use footage you own or have permission to download, edit, and publish, and follow the source platform's terms.
- You must provide the facecam and gameplay crop rectangles for the source video. This first version does not locate the facecam automatically.
- A long stream needs substantial storage, bandwidth, and processing time. A phone browser alone cannot render six hours of video; use a computer or a cloud runtime with enough disk and compute.

## Setup
Install FFmpeg, then:

```bash
python -m pip install -r requirements.txt
```

## Run with a local file
```bash
python clipper.py --input source.mp4 --output clips --count 32 --duration 30 --facecam 1200,80,520,360 --gameplay 0,0,1920,1080
```

## Run with a YouTube URL in a cloud runtime

```bash
python clipper.py --youtube-url "https://www.youtube.com/watch?v=VIDEO_ID" --output clips --count 32 --duration 30 --facecam 1200,80,520,360 --gameplay 0,0,1920,1080
```

The runtime downloads the video before processing. Long livestreams can require many gigabytes of storage and may exceed the cloud runtime's time or disk limits.

## Run with a direct video-file URL
```bash
python clipper.py --input-url "https://example.com/authorized-source.mp4" --output clips --count 32 --duration 30 --facecam 1200,80,520,360 --gameplay 0,0,1920,1080
```

The URL must point directly to a downloadable video file, not a webpage, YouTube watch link, or sign-in page. The file is downloaded into the output folder before processing.

Crop format is `x,y,width,height`, measured in pixels in the original video. The facecam crop becomes the top half; gameplay becomes the bottom half.

Outputs are written to `clips/clip_01.mp4` onward, with matching `.srt` caption files and a `moments.csv` timestamp list.

**This is a starter workflow, not a guarantee of publish-ready highlights.** Inspect and adjust the selected timestamps and crops before publishing.

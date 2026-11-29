# IShowSpeed GTA 6 Clipper

A starter project for making vertical highlight clips from video files you are authorized to edit.

## What this first version does
- Finds 32 non-overlapping candidate windows using audio energy (loud reactions are only a **proxy**, not proof that a moment is funny or interesting).
- Transcribes each selected window with Faster-Whisper and writes captions.
- Uses FFmpeg to create 1080x1920 videos with a facecam panel above gameplay.
- Exports one MP4 per moment plus an SRT subtitle file.

## Important limitations
- This tool does **not** watch or semantically understand a YouTube stream. Audio-energy ranking can miss visual-only moments and may select loud but uninteresting sections. Review the candidates before publishing.
- It processes a local video file; a YouTube watch URL alone is not a video file. Use footage you own or have permission to download, edit, and publish, and follow YouTube's terms.
- You must provide the facecam and gameplay crop rectangles for the source video. This first version does not locate the facecam automatically.
- A long stream needs substantial storage, bandwidth, and processing time. A phone browser alone cannot render six hours of video; use a computer or a cloud runtime with enough disk and compute.

## Setup
Install FFmpeg, then:

```bash
python -m pip install -r requirements.txt
```

## Run
Example (replace the crop coordinates with the actual rectangles in your source video):

```bash
python clipper.py --input source.mp4 --output clips --count 32 --duration 30 --facecam 1200,80,520,360 --gameplay 0,0,1920,1080
```

Crop format is `x,y,width,height`, measured in pixels in the original video. The facecam crop becomes the top half; gameplay becomes the bottom half.

Outputs are written to `clips/clip_01.mp4` through `clip_32.mp4`, with matching `.srt` caption files and a `moments.csv` timestamp list.

**This is a starter workflow, not a guarantee of 32 publish-ready highlights.** Inspect and adjust the selected timestamps and crops before publishing.

# ClipCut ✂️

Free tool for clippers: cut vertical **1080×1920** clips from a stream VOD or any video, ready for TikTok / Instagram Reels / YouTube Shorts.

No paid software, no watermark, no upload to some website. It runs on your own computer using [ffmpeg](https://ffmpeg.org).

## Features
- Single clip or **batch cut** from a CSV of timestamps (cut 50 clips in one run)
- Vertical output 1080×1920, 30fps, faststart MP4
- Two layouts: `crop` (fill frame, center crop) or `blur` (blurred background pad, nothing cut off)
- Optional **hook text** burned at the top of the clip
- Optional **loudnorm** to -14 LUFS
- Accurate cuts (re-encoded, frame-accurate start)

## Install
You need Python 3.9+ and ffmpeg.
```bash
winget install Gyan.FFmpeg
git clone https://github.com/fxtoyesh2008/clipcut.git
cd clipcut
python clipcut.py --help
```

## Usage
```bash
python clipcut.py vod.mp4 --start 1:30 --end 2:05 --name funny-moment --hook "HE LOST IT"
python clipcut.py vod.mp4 --csv examples/clips.csv --outdir clips
```

## Roadmap
- [ ] Auto captions (Whisper)
- [ ] Facecam-aware crop
- [ ] Silence/dead-air removal
- [ ] Download VOD from Twitch/YouTube link

## License
MIT — free to use, modify, and share. See [LICENSE](LICENSE).

Built by a clipper, for clippers. Issues and pull requests welcome.

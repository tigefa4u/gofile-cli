# Presentation film

A 48-second product film for gofile-cli 1.2.0, rendered with
[Bloodshot](https://github.com/anomalyco/bloodshot) at 2560x1440, 30 fps, with
English voice narration, word-by-word captions and a sparse cue bed.

- **Film:** [`docs/gofile_cli.mp4`](gofile_cli.mp4) (source render at `~/Projects/Github/bloodshot/target/gofile_cli.mp4`)
- **Source:** `~/Projects/Github/bloodshot/src/examples/flagship/gofile_cli.blood`
- **Format:** MP4, H.264 2560x1440 @ 30 fps, AAC 48 kHz stereo, 48.0 s, 4.7 MB

## Scenes

| Time | Scene | What it shows |
|---|---|---|
| 0.0–4.8 s | Hook | Title and a terminal upload of `laporan-q4.pdf` with progress bar, exit status and download link. |
| 4.8–10.8 s | Promise | "One command." Animated recursive folder upload with per-file progress and a result card. |
| 10.8–20.7 s | Demo | Multi-command terminal session, the `Uploaded files` result table and the short aliases (`up`, `me`, `ls`, `rm`, `mkdir`, `cp`, `mv`, `dl`). |
| 20.7–32.2 s | Capabilities | Token precedence (`--token` → env → first `.env`), API errors with documented meanings and `Retry-After`, English/Indonesian catalogs with parity test, and SHA-256 folder passwords. |
| 32.2–39.3 s | Command deck | `upload`, `whoami`, `mkdir`, `contents`, `account`, `directlinks`; stats strip `v1.2.0`, 94 tests, Python 3.15+, Typer, MIT. |
| 39.3–48.0 s | Install | `uv tool install git+https://gitlab.com/tigefa/gofile-cli.git`, repository URL and GitHub mirror. |

## Narration

The voice track uses Piper TTS (`en_US-lessac-medium`). Captions are rendered by the
film from the same cue text and word timings, so they stay in sync with the voice.

| Start | Narration |
|---|---|
| 0.35 s | Gofile CLI. Upload and manage your files, straight from the terminal. |
| 5.05 s | No browser tabs, no hand-written curl. Upload one file, or a whole folder, recursively. |
| 11.05 s | Each upload prints a clean table: name, size, download page, and parent folder. |
| 16.35 s | Then create folders, rename, or delete, with short aliases. |
| 21.00 s | Authentication resolves from the flag, an environment variable, or a dot env file. |
| 26.15 s | Errors explain themselves. Rate limits say back off. And messages speak English or Indonesian. |
| 32.50 s | Upload, whoami, folders, contents, and direct links. Plus short aliases and a generated usage spec. |
| 39.60 s | Open source, MIT licensed. Install with uv, from GitLab dot com slash tigefa slash gofile CLI. |

## Rebuilding

Run from the Bloodshot checkout:

```sh
# 1. Verify the film (silent, synthesized cue bed)
./scripts/bloodshot verify gofile_cli

# 2. Synthesize the cue bed
./target/gofile_cli --audio-out /tmp/opencode/tts/bed.wav

# 3. Assemble narration, normalize to -16 LUFS and write caption env exports
python3 /tmp/opencode/tts/make_narration.py

# 4. Mix narration with the bed at -9 dB and check the mix
ffmpeg -y -v error -i /tmp/opencode/tts/voice48_norm.wav -i /tmp/opencode/tts/bed.wav \
  -filter_complex "[1:a]volume=-9dB[b];[0:a][b]amix=inputs=2:duration=longest:normalize=0[a]" \
  -map "[a]" -ar 48000 -ac 2 -c:a pcm_s16le /tmp/opencode/tts/mix.wav
./scripts/bloodshot qa --audio /tmp/opencode/tts/mix.wav

# 5. Render with narration and captions
. /tmp/opencode/tts/env.sh
./scripts/bloodshot render gofile_cli target/gofile_cli.mp4
```

The film reads these environment variables when present:
`GOFILE_VOICE_WAV`, `GOFILE_CAPTION`, `GOFILE_CAPTION_TIMES` and
`GOFILE_CAPTION_END_MS`. Without `GOFILE_VOICE_WAV` it renders silent except for
the synthesized cue bed.

## Automated checks

- `./scripts/bloodshot verify gofile_cli` — `CLEAN (1440 frames, 0 findings)`,
  both silent and with the narration caption environment.
- `./scripts/bloodshot qa --video target/gofile_cli.mp4` — passed: 2560x1440,
  30 fps, 1440 frames, 0 flash violations, no black head/tail frames.
- Audio extracted from the MP4, `./scripts/bloodshot qa --audio` — passed:
  −15.97 LUFS integrated, −1.99 dBTP true peak, 0 clipped samples, 0 clicks.
- `gofile-cli` test suite — 94 tests passing.

The checks are numeric and text-based (lint, layout dump, ffprobe, QA); the
frames themselves were not reviewed visually in that run.

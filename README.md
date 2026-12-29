# Local SFX MCP

Python stdio server for generating individual sound effects and batches of clips for video editing. It uses Stable Audio 3 Small SFX on Apple Silicon through MLX. The first generation loads the model. Subsequent requests reuse it on a single inference thread.

## Setup

Use an Apple Silicon Mac with [uv](https://docs.astral.sh/uv/getting-started/installation/), curl and about 4 GB of free space for the model. From the root of your clone, run

```sh
uv venv --python 3.12
uv pip install -r requirements.txt
.venv/bin/python local-sfx/download.py
```

The downloader fetches the [MLX model](https://huggingface.co/mlx-community/stable-audio-3-small-sfx) from a pinned revision and verifies each file with SHA-256. Run it again to resume an interrupted download. The model lives in `local-sfx/model/`. To use an existing copy, set `LOCAL_SFX_MODEL` to its absolute path in the server environment.

The server runs offline and writes protocol messages to stdout. Diagnostics go to stderr.

## Try a sound effect

Generate a transition sound directly from the terminal.

```sh
.venv/bin/python generate.py "A short airy whoosh sweeping past the microphone" --seconds 2
```

The script prints the WAV path under `local-sfx/output/`. Run it without arguments to generate all five presets. MCP requests save clips under `output/` by default.

## Codex

Add this entry to `~/.codex/config.toml`, replacing `/path/to/local-sfx-mcp` with the absolute path to your clone. Start a new session and ask Codex to generate a whoosh using `local_sfx` and return the WAV path.

```toml
[mcp_servers.local_sfx]
command = "/path/to/local-sfx-mcp/.venv/bin/python"
args = ["/path/to/local-sfx-mcp/server.py"]
tool_timeout_sec = 600
```

## Tools

### list_presets

Call with `{}` to see the prompts and durations for `whoosh`, `ding`, `click`, `pop` and `success`.

### generate_sound_effect

Use one preset or one English prompt. The default destination is a unique file in `output/`. A custom `output_path` must be an absolute path to a new WAV file.

```json
{"preset":"whoosh","seed":42}
```

```json
{"prompt":"One short metallic switch click, close up and dry","seconds":1,"output_path":"/tmp/switch.wav"}
```

The optional `seconds` sets the generation window in whole seconds from 1 to 10. Custom prompts default to 2 seconds. Quiet edges are trimmed, short fades are applied and peaks are normalized to roughly −1 dBFS. Use the returned `duration_seconds` for the actual clip length. Omit `seed` for a new take or reuse a returned seed with the same prompt and settings.

### generate_sound_effects

Send 1–32 effects in one request. The server returns a directory and an ordered `effects` list. Each clip has a separate WAV and the same metadata as a single effect. The batch folder appears after every clip succeeds.

```json
{
  "effects": [
    {"preset":"click","start_seconds":1.25},
    {"prompt":"One short bright electronic notification beep","seconds":1,"start_seconds":2.5}
  ]
}
```

## Editing

Import each returned `path` as a stereo 44.1 kHz 24-bit PCM WAV. For either tool, optional `start_seconds` sets the desired timeline position, rounded to the nearest sample. The clip begins at file sample zero. Place it at the returned `start_sample` on your timeline. The end is exclusive and equals `start_sample + samples`. Overlaps are allowed.

For commercial use check the [Stability AI Community License](https://stability.ai/community-license) and [Gemma terms](https://ai.google.dev/gemma/terms).

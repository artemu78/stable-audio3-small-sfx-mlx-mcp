# Local sound effects on Apple Silicon

[Stable Audio 3 Small SFX for MLX](https://huggingface.co/mlx-community/stable-audio-3-small-sfx) runs locally through MLX Audio. The model and text encoder live in `model/`. Generation works offline.

## Generate the five examples

Follow the [setup instructions](../README.md#setup) and run these commands from the repository root.

```sh
.venv/bin/python generate.py
```

This creates a new folder under `local-sfx/output/` with whoosh, ding, click, pop and success WAV files. Each run uses a random seed. To repeat a take, pass the printed seed with `--seed`.

## Make a custom effect

```sh
.venv/bin/python generate.py "A single short metallic switch click, dry and close up" --seconds 1 --seed 42
```

Describe one sound in English. Include the material, movement and decay you want. Try a new seed for a different take. The script accepts 1–10 seconds and trims quiet edges, applies short fades and normalizes peaks to about −1 dBFS. The files are 24-bit stereo PCM WAV at 44.1 kHz.

## Restore the installation

With an internet connection and uv installed, run these commands from the repository root.

```sh
uv venv --python 3.12
uv pip install -r requirements.txt
.venv/bin/python local-sfx/download.py
```

The downloader checks SHA-256 hashes and fetches missing files from the pinned Hugging Face revision. It uses macOS curl.

## Terms

Review the [Stability AI Community License](https://stability.ai/community-license) and [Gemma Terms of Use](https://ai.google.dev/gemma/terms) before commercial use.

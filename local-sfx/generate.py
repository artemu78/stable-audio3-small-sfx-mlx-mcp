"""Generate short sound effects using the local Stable Audio 3 Small SFX model."""
import argparse
import os
import secrets
import tempfile
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"

import numpy as np
import soundfile as sf
from mlx_audio.music.utils import load_model

ROOT = Path(__file__).resolve().parent
EXAMPLES = {
    "whoosh": ("A single fast airy whoosh sweeping past the microphone, clean short transition sound effect, dry studio recording", 2),
    "ding": ("One bright clear high pitched notification bell ding, sharp attack and a short smooth ringing decay, isolated", 2),
    "click": ("A single crisp mechanical computer mouse button click, close up, dry and isolated in silence", 1),
    "pop": ("A single soft rounded bubble pop, short playful user interface sound, dry and isolated", 1),
    "success": ("A short digital success notification, two clean ascending electronic chimes, crisp and bright, isolated", 2),
}


def prepare(audio, rate):
    """Trim quiet edges, leave a little room around the transient and prevent cuts."""
    samples = np.asarray(audio, dtype=np.float32).copy()
    level = np.max(np.abs(samples), axis=1)
    peak = level.max()
    if peak < 0.00001:
        raise ValueError("Silent output. Try a different seed.")
    active = np.flatnonzero(level > peak * 0.01)
    start = max(0, active[0] - round(rate * 0.015))
    end = active[-1] + round(rate * 0.08)
    samples = samples[start:end]
    fade = min(round(rate * 0.003), len(samples) // 2)
    if fade:
        ramp = np.linspace(0, 1, fade)[:, None]
        samples[:fade] *= ramp
        samples[-fade:] *= ramp[::-1]
    return samples * (0.89 / np.max(np.abs(samples)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prompt", nargs="?", help="English description, or omit for all examples")
    parser.add_argument("--seconds", type=int, choices=range(1, 11), metavar="1-10",
                        help="Generation length before trimming (default 2 for custom prompts)")
    parser.add_argument("--seed", type=int, help="Repeat a take using the same seed")
    args = parser.parse_args()
    if args.prompt is not None and not args.prompt.strip():
        parser.error("Provide a non-empty prompt.")
    if args.seed is not None and not 0 <= args.seed < 2**32:
        parser.error("Seed must be between 0 and 4294967295.")
    seed = args.seed if args.seed is not None else secrets.randbits(32)
    effects = EXAMPLES if args.prompt is None else {"custom": (args.prompt, 2)}
    model_dir = ROOT / "model"
    if not (model_dir / "t5gemma-b-b-ul2/model.safetensors").is_file():
        parser.error("Missing local model. Run local-sfx/download.py from the repository root first.")
    print(f"Loading local model, seed {seed}", flush=True)
    model = load_model(model_dir)
    output = ROOT / "output"
    output.mkdir(exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix=f"seed-{seed}-", dir=output))
    for name, (prompt, seconds) in effects.items():
        result = next(model.generate(prompt, duration=args.seconds or seconds, seed=seed))
        audio = prepare(result.audio, result.sample_rate)
        path = folder / f"{name}.wav"
        sf.write(path, audio, result.sample_rate, subtype="PCM_24")
        print(f"{path}  {len(audio)/result.sample_rate:.2f}s  "
              f"generated in {result.processing_time_seconds:.2f}s  "
              f"MLX peak {result.peak_memory_usage:.2f} GB", flush=True)


if __name__ == "__main__":
    main()

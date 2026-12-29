"""Generate local sound effects for video editing over MCP stdio."""
import asyncio
import os
import secrets
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Literal
from uuid import uuid4

if __name__ == "__main__":
    # Keep native library diagnostics away from the MCP transport.
    sys.stdout = os.fdopen(os.dup(1), "w", encoding="utf-8", buffering=1)
    os.dup2(2, 1)

import soundfile as sf
from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, ConfigDict, Field, model_validator

import generate

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "output"
MODEL = Path(os.getenv("LOCAL_SFX_MODEL", generate.ROOT / "model")).expanduser().resolve()
mcp = FastMCP("Local SFX")
# Load and evaluate MLX on the same thread, one request at a time.
worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="sfx")
Preset = Literal["whoosh", "ding", "click", "pop", "success"]
Seconds = Annotated[int, Field(ge=1, le=10)]
Seed = Annotated[int, Field(ge=0, lt=2**32)]
Start = Annotated[float, Field(ge=0, le=86400, allow_inf_nan=False)]


class Effect(BaseModel):
    model_config = ConfigDict(extra="forbid")
    prompt: str | None = None
    preset: Preset | None = None
    seconds: Seconds | None = None
    seed: Seed | None = None
    start_seconds: Start | None = None

    @model_validator(mode="after")
    def check_source(self):
        if (self.prompt is None) == (self.preset is None):
            raise ValueError("Provide exactly one of prompt or preset")
        if self.prompt is not None and not self.prompt.strip():
            raise ValueError("Prompt must contain a sound description")
        return self


@mcp.tool()
def list_presets() -> dict[str, Any]:
    """List built-in video sound effects, their English prompts and generation lengths."""
    return {"presets": [
        {"preset": name, "prompt": prompt, "seconds": seconds}
        for name, (prompt, seconds) in generate.EXAMPLES.items()
    ]}


@lru_cache(maxsize=1)
def load_model():
    if not (MODEL / "t5gemma-b-b-ul2/model.safetensors").is_file():
        raise FileNotFoundError(
            f"Missing local weights in {MODEL}. Run local-sfx/download.py or check LOCAL_SFX_MODEL."
        )
    return generate.load_model(MODEL)


def render(effect: Effect, output: Path) -> dict[str, Any]:
    if output.suffix.lower() != ".wav" or output.exists() or output.is_symlink():
        raise ValueError("output_path must be a new .wav file")
    prompt, default_seconds = generate.EXAMPLES[effect.preset] if effect.preset else (effect.prompt.strip(), 2)
    seconds = effect.seconds or default_seconds
    seed = effect.seed if effect.seed is not None else secrets.randbits(32)
    result = next(load_model().generate(prompt, duration=seconds, seed=seed))
    rate = result.sample_rate
    audio = generate.prepare(result.audio, rate)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as folder:
        temporary = Path(folder) / "effect.wav"
        sf.write(temporary, audio, rate, subtype="PCM_24")
        # A concurrent writer cannot replace an existing take.
        os.link(temporary, output)

    metadata = {
        "path": str(output), "prompt": prompt, "preset": effect.preset,
        "seed": seed, "generation_seconds": seconds, "sample_rate_hz": rate,
        "channels": 2, "samples": len(audio), "duration_seconds": len(audio) / rate,
    }
    if effect.start_seconds is not None:
        start = round(effect.start_seconds * rate)
        metadata.update(start_sample=start, end_sample=start + len(audio),
                        start_seconds=start / rate, end_seconds=(start + len(audio)) / rate)
    return metadata


@mcp.tool()
async def generate_sound_effect(
    prompt: str | None = None,
    preset: Preset | None = None,
    seconds: Seconds | None = None,
    seed: Seed | None = None,
    start_seconds: Start | None = None,
    output_path: str | None = None,
) -> dict[str, Any]:
    """Generate one isolated sound effect as a stereo 44.1 kHz 24-bit WAV.

    Supply one English prompt or one preset. Use seconds for the generation window
    before silence trimming (default 2 for custom prompts). Omit seed for a new
    take. An optional start_seconds marks the clip's timeline position without
    inserting silence. Use a new absolute .wav output_path or accept a unique path.
    """
    effect = Effect(prompt=prompt, preset=preset, seconds=seconds, seed=seed,
                    start_seconds=start_seconds)
    output = OUTPUT / f"{preset or 'effect'}-{uuid4()}.wav"
    if output_path is not None:
        output = Path(output_path).expanduser()
        if not output.is_absolute():
            raise ValueError("output_path must be absolute")
    return await asyncio.get_running_loop().run_in_executor(worker, render, effect, output)


def render_batch(effects: list[Effect]) -> dict[str, Any]:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    destination = OUTPUT / f"batch-{uuid4()}"
    with tempfile.TemporaryDirectory(dir=OUTPUT) as folder:
        clips = []
        for index, effect in enumerate(effects, start=1):
            name = f"{index:02d}-{effect.preset or 'effect'}.wav"
            clip = render(effect, Path(folder) / name)
            clip["path"] = str(destination / name)
            clips.append(clip)
        Path(folder).rename(destination)
    return {"directory": str(destination), "effects": clips}


@mcp.tool()
async def generate_sound_effects(
    effects: Annotated[list[Effect], Field(min_length=1, max_length=32)],
) -> dict[str, Any]:
    """Generate 1–32 separate WAV clips in order, in a new batch folder.

    Each item takes one preset or English prompt, plus optional seconds, seed and
    start_seconds. Example: [{"preset":"click","start_seconds":1.25},
    {"prompt":"A single soft electronic beep","seconds":1,"start_seconds":3}].
    Timeline sample ranges are zero-based and end-exclusive. Clips may overlap.
    """
    return await asyncio.get_running_loop().run_in_executor(worker, render_batch, effects)


if __name__ == "__main__":
    mcp.run(transport="stdio")

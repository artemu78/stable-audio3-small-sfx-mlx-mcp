"""Restore the minimum files required for local inference from Hugging Face."""
import hashlib
import subprocess
from pathlib import Path

MODEL = Path(__file__).resolve().parent / "model"
URL = "https://huggingface.co/mlx-community/stable-audio-3-small-sfx/resolve/ca6c38718d27cd2b446a4661c8851f1f3d0a3870"
FILES = {
    "config.json": "723b38c2f5fda2b573360af528c1ff4ab991257b27f23a2be60386259d11bc79",
    "model.safetensors": "62a18dc8888f1867a3da97c758ce440d79c7a6379c78640e4afd7bd0f6acc23c",
    "t5gemma-b-b-ul2/model.safetensors": "9b05ea5a4f211d023832f706fb2c0e83e4fc721b6da35ab69ceb0b55eb7800d3",
    "t5gemma-b-b-ul2/tokenizer.model": "61a7b147390c64585d6c3543dd6fc636906c9af3865a5548f27f31aee1d4c8e2",
}


def checksum(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def main():
    for name, expected in FILES.items():
        path = MODEL / name
        if path.is_file() and checksum(path) == expected:
            print(f"Verified {name}")
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_suffix(".part")
        subprocess.run(["curl", "-fL", "--retry", "3", "-C", "-", "-o", str(partial),
                        f"{URL}/{name}"], check=True)
        if checksum(partial) != expected:
            raise SystemExit(f"Checksum mismatch for {partial}. Check the model revision.")
        partial.replace(path)
        print(f"Downloaded and verified {name}")


if __name__ == "__main__":
    main()

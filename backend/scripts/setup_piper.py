"""Download the self-contained Piper TTS engine + neural voices (Windows).

    .venv\\Scripts\\python scripts\\setup_piper.py

Piper is local + free. We use the standalone binary so we don't need the
piper-phonemize pip package (no reliable Windows wheel).
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import requests

BASE = Path(__file__).resolve().parents[1]  # backend/
PIPER_DIR = BASE / "piper"
MODELS_DIR = BASE / "models" / "piper"

PIPER_ZIP = (
    "https://github.com/rhasspy/piper/releases/download/2023.11.14-2/"
    "piper_windows_amd64.zip"
)
HF = "https://huggingface.co/rhasspy/piper-voices/resolve/main/"

# Safe, known-good medium voices. Alan = calm British male (our JARVIS).
VOICES = {
    "en_GB-alan-medium": "en/en_GB/alan/medium/",
    "en_US-amy-medium": "en/en_US/amy/medium/",
    "en_US-ryan-medium": "en/en_US/ryan/medium/",
}


def _download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        print("  exists:", dest.name)
        return
    print("  downloading:", url)
    with requests.get(url, stream=True, timeout=300) as r:
        r.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in r.iter_content(1 << 16):
                f.write(chunk)
    print("  saved:", dest.name, f"({dest.stat().st_size // 1024} KB)")


def main() -> None:
    print("== Piper engine ==")
    if (PIPER_DIR / "piper.exe").exists():
        print("  piper.exe present")
    else:
        print("  downloading engine zip…")
        resp = requests.get(PIPER_ZIP, timeout=600)
        resp.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(resp.content)) as z:
            z.extractall(PIPER_DIR.parent)  # zip has a top-level piper/ folder
        print("  extracted ->", PIPER_DIR)

    print("== Voices ==")
    for name, path in VOICES.items():
        _download(HF + path + f"{name}.onnx", MODELS_DIR / f"{name}.onnx")
        _download(HF + path + f"{name}.onnx.json", MODELS_DIR / f"{name}.onnx.json")

    print("DONE")


if __name__ == "__main__":
    main()

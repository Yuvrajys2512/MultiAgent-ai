"""Text-to-speech.

Primary backend: **Piper** (local neural TTS via the self-contained Windows
binary) — natural voices, a distinct one per agent. Falls back to Windows SAPI
(pyttsx3) if Piper isn't set up. All synthesis runs on one worker thread.

Set up Piper with:  .venv\\Scripts\\python scripts\\setup_piper.py
"""

from __future__ import annotations

import asyncio
import json
import subprocess
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from . import state

_BACKEND = Path(__file__).resolve().parents[2]
_PIPER_DIR = _BACKEND / "piper"
_PIPER_EXE = _PIPER_DIR / "piper.exe"
_MODELS = _BACKEND / "models" / "piper"

# agent -> (piper voice, length_scale). Higher length_scale = slower/weightier.
_AGENT_PIPER: dict[str, tuple[str, float]] = {
    "jarvis": ("en_GB-alan-medium", 1.0),   # calm British butler
    "friday": ("en_US-amy-medium", 0.96),    # quick, warm
    "edith": ("en_US-ryan-medium", 1.0),     # precise
    "ultron": ("en_US-ryan-medium", 1.16),   # slow, dramatic
    "karen": ("en_US-amy-medium", 1.0),      # easygoing
}

# SAPI fallback: (voice-name substring, rate).
_AGENT_SAPI: dict[str, tuple[str, int]] = {
    "jarvis": ("david", 165),
    "friday": ("zira", 188),
    "edith": ("david", 178),
    "ultron": ("david", 148),
    "karen": ("zira", 198),
}

_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="tts")


def _voice_files(name: str) -> tuple[Path, Path]:
    return _MODELS / f"{name}.onnx", _MODELS / f"{name}.onnx.json"


def _piper_ready(agent_id: str) -> bool:
    name = _AGENT_PIPER.get(agent_id, ("en_GB-alan-medium", 1.0))[0]
    onnx, cfg = _voice_files(name)
    return _PIPER_EXE.exists() and onnx.exists() and cfg.exists()


def _piper_speak(text: str, agent_id: str) -> None:
    import sounddevice as sd

    name, length_scale = _AGENT_PIPER.get(agent_id, ("en_GB-alan-medium", 1.0))
    onnx, cfg = _voice_files(name)

    sample_rate = 22050
    try:
        with open(cfg, encoding="utf-8") as f:
            sample_rate = json.load(f).get("audio", {}).get("sample_rate", 22050)
    except Exception:
        pass

    proc = subprocess.run(
        [
            str(_PIPER_EXE),
            "-m", str(onnx),
            "--output-raw",
            "--length_scale", str(length_scale),
        ],
        input=text.encode("utf-8"),
        capture_output=True,
        cwd=str(_PIPER_DIR),  # so piper finds espeak-ng-data
    )
    if proc.returncode != 0 or not proc.stdout:
        raise RuntimeError(proc.stderr.decode("utf-8", "ignore")[:300] or "piper failed")

    audio = np.frombuffer(proc.stdout, dtype=np.int16)
    sd.play(audio, samplerate=sample_rate)
    sd.wait()


def _sapi_speak(text: str, agent_id: str) -> None:
    import pyttsx3

    engine = pyttsx3.init()
    match, rate = _AGENT_SAPI.get(agent_id, ("david", 175))
    for voice in engine.getProperty("voices"):
        if match in f"{voice.id} {voice.name}".lower():
            engine.setProperty("voice", voice.id)
            break
    engine.setProperty("rate", rate)
    engine.say(text)
    engine.runAndWait()
    engine.stop()


def _speak_blocking(text: str, agent_id: str) -> None:
    if _piper_ready(agent_id):
        try:
            _piper_speak(text, agent_id)
            return
        except Exception:
            traceback.print_exc()  # fall through to SAPI
    _sapi_speak(text, agent_id)


async def speak(text: str, agent_id: str) -> None:
    """Speak `text` in `agent_id`'s voice, muting capture while it plays."""
    loop = asyncio.get_running_loop()
    state.speaking.set()
    try:
        await loop.run_in_executor(_executor, _speak_blocking, text, agent_id)
    finally:
        state.speaking.clear()

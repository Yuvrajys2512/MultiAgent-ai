"""Probe the local voice environment. Run once after installing voice deps:

    .venv\\Scripts\\python scripts\\voice_check.py
"""

import traceback

import numpy as np

print("== sounddevice (mic + speakers) ==")
try:
    import sounddevice as sd

    print(sd.query_devices())
    print("default [in, out]:", sd.default.device)
except Exception:
    traceback.print_exc()

print("\n== pyttsx3 (Windows SAPI voices) ==")
try:
    import pyttsx3

    eng = pyttsx3.init()
    for v in eng.getProperty("voices"):
        print(" -", v.name, "|", v.id)
    eng.stop()
except Exception:
    traceback.print_exc()

print("\n== openWakeWord ('hey_jarvis') ==")
try:
    import openwakeword
    from openwakeword.model import Model

    openwakeword.utils.download_models()
    m = Model(wakeword_models=["hey_jarvis"], inference_framework="onnx")
    print("loaded wake models:", list(m.models.keys()))
except Exception:
    traceback.print_exc()


def try_whisper(device: str, compute_type: str):
    from faster_whisper import WhisperModel

    w = WhisperModel("base.en", device=device, compute_type=compute_type)
    # Force real compute to surface CUDA/cuDNN issues.
    segments, _ = w.transcribe(np.zeros(16000, dtype=np.float32), language="en")
    list(segments)
    return w


print("\n== faster-whisper (GPU? then CPU fallback) ==")
try:
    try_whisper("cuda", "float16")
    print("WHISPER DEVICE -> cuda (float16)")
except Exception as e:
    print("cuda unavailable:", repr(e)[:160])
    try:
        try_whisper("cpu", "int8")
        print("WHISPER DEVICE -> cpu (int8)")
    except Exception:
        traceback.print_exc()

print("\nDONE")

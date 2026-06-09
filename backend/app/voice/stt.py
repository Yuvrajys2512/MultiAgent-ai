"""Speech-to-text via faster-whisper. Tries CUDA (RTX 3050), falls back to CPU."""

from __future__ import annotations

import numpy as np

_model = None
_device_desc = "uninitialized"

# base.en is a good speed/accuracy balance; bump to "small.en" for more accuracy.
_MODEL_SIZE = "base.en"


def _build():
    from faster_whisper import WhisperModel

    last_err: Exception | None = None
    for device, compute_type in (("cuda", "float16"), ("cpu", "int8")):
        try:
            model = WhisperModel(_MODEL_SIZE, device=device, compute_type=compute_type)
            # Force real compute so CUDA/cuDNN problems surface now, not later.
            segments, _ = model.transcribe(
                np.zeros(16000, dtype=np.float32), language="en"
            )
            list(segments)
            return model, f"{device}/{compute_type}"
        except Exception as err:  # noqa: BLE001
            last_err = err
    raise RuntimeError(f"Whisper failed on cuda and cpu: {last_err}")


def load() -> str:
    """Initialize the model (downloads on first run). Returns the device used."""
    global _model, _device_desc
    if _model is None:
        _model, _device_desc = _build()
    return _device_desc


def transcribe(audio: np.ndarray) -> str:
    """audio: mono float32 @ 16 kHz in [-1, 1]."""
    if _model is None:
        load()
    assert _model is not None
    segments, _ = _model.transcribe(audio, language="en", beam_size=1)
    return "".join(seg.text for seg in segments).strip()


def device_desc() -> str:
    return _device_desc

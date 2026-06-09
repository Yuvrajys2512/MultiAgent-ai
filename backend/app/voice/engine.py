"""The always-on capture loop, run on its own thread.

  WAIT  -> openWakeWord listens for "Hey Jarvis"
  RECORD -> capture until ~0.8s of trailing silence (energy endpointing)
  -> transcribe (Whisper) -> hand the text to the agent layer

Set VOICE_DEBUG=1 (default) to print what the loop is hearing.
"""

from __future__ import annotations

import os
import threading
import traceback
from collections.abc import Callable

import numpy as np

from . import state, stt

SR = 16000          # sample rate openWakeWord + Whisper expect
CHUNK = 1280        # 80 ms frames
WAKE_THRESHOLD = float(os.getenv("WAKE_THRESHOLD", "0.3"))
SILENCE_RMS = float(os.getenv("SILENCE_RMS", "70"))    # below this counts as silence
SPEECH_RMS = float(os.getenv("SPEECH_RMS", "130"))     # above this counts as real speech
SILENCE_END_S = 0.8     # trailing silence that ends an utterance
MAX_UTTERANCE_S = 12.0
START_TIMEOUT_S = 4.0   # give up if no speech follows the wake word

DEBUG = os.getenv("VOICE_DEBUG", "1") == "1"


class VoiceEngine:
    def __init__(
        self,
        submit_turn: Callable[[str], None],
        emit: Callable[[dict], None],
    ) -> None:
        self.submit_turn = submit_turn
        self.emit = emit
        self.device_desc = ""
        self.ready = False
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True, name="voice")
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    # -- internals --------------------------------------------------------
    def _run(self) -> None:
        try:
            self._loop()
        except Exception:
            traceback.print_exc()

    def _loop(self) -> None:
        import sounddevice as sd
        import openwakeword
        from openwakeword.model import Model

        self.device_desc = stt.load()
        print(f"[voice] whisper ready on {self.device_desc}", flush=True)
        openwakeword.utils.download_models()
        oww = Model(wakeword_models=["hey_jarvis"], inference_framework="onnx")
        try:
            in_dev = sd.query_devices(kind="input")["name"]
        except Exception:
            in_dev = "?"
        print(f"[voice] wake word armed — say 'Hey Jarvis' (mic: {in_dev})", flush=True)
        self.ready = True

        recording = False
        buf: list[np.ndarray] = []
        silence_s = wait_s = rec_s = 0.0
        speech_seen = False
        max_rms = 0.0
        dbg_n = 0
        dbg_peak = 0.0
        dt = CHUNK / SR

        with sd.InputStream(
            samplerate=SR, channels=1, dtype="int16", blocksize=CHUNK
        ) as stream:
            self.emit({"type": "status", "status": "idle"})
            while not self._stop.is_set():
                data, _ = stream.read(CHUNK)
                frame = np.ascontiguousarray(data[:, 0])

                # Ignore everything while the agent is talking.
                if state.speaking.is_set():
                    if hasattr(oww, "reset"):
                        oww.reset()
                    continue

                if not recording:
                    score = max(oww.predict(frame).values())
                    if DEBUG:
                        rms0 = float(np.sqrt(np.mean(frame.astype(np.float32) ** 2)))
                        dbg_peak = max(dbg_peak, score)
                        dbg_n += 1
                        if dbg_n >= 25:  # ~every 2s
                            print(
                                f"[voice] idle — peak wake={dbg_peak:.2f} rms={rms0:.0f}",
                                flush=True,
                            )
                            dbg_n, dbg_peak = 0, 0.0
                    if score >= WAKE_THRESHOLD:
                        print(f"[voice] WAKE (score={score:.2f})", flush=True)
                        recording = True
                        buf = []
                        silence_s = wait_s = rec_s = 0.0
                        speech_seen = False
                        max_rms = 0.0
                        self.emit({"type": "status", "status": "listening"})
                    continue

                # --- recording an utterance ---
                buf.append(frame)
                rms = float(np.sqrt(np.mean(frame.astype(np.float32) ** 2)))
                max_rms = max(max_rms, rms)
                rec_s += dt
                if rms >= SILENCE_RMS:
                    silence_s = 0.0
                else:
                    silence_s += dt
                if rms >= SPEECH_RMS:
                    speech_seen = True
                if not speech_seen:
                    wait_s += dt

                ended = (speech_seen and silence_s >= SILENCE_END_S) or rec_s >= MAX_UTTERANCE_S
                aborted = (not speech_seen) and wait_s >= START_TIMEOUT_S

                if aborted:
                    recording = False
                    if hasattr(oww, "reset"):
                        oww.reset()
                    print(
                        f"[voice] aborted — no speech after wake (max_rms={max_rms:.0f})",
                        flush=True,
                    )
                    self.emit({"type": "status", "status": "idle"})
                    continue

                if ended:
                    recording = False
                    if hasattr(oww, "reset"):
                        oww.reset()
                    audio = (
                        np.concatenate(buf).astype(np.float32) / 32768.0
                        if buf
                        else np.zeros(0, dtype=np.float32)
                    )
                    self.emit({"type": "status", "status": "thinking"})
                    text = ""
                    if speech_seen and audio.size > int(SR * 0.3):
                        try:
                            text = stt.transcribe(audio)
                        except Exception:
                            traceback.print_exc()
                    print(
                        f"[voice] end dur={rec_s:.1f}s speech={speech_seen} "
                        f"max_rms={max_rms:.0f} text={text!r}",
                        flush=True,
                    )
                    if text:
                        self.submit_turn(text)
                    else:
                        self.emit({"type": "status", "status": "idle"})

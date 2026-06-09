"use client";

import { useCallback, useRef } from "react";

export interface MicHandle {
  analyser: AnalyserNode | null;
  data: Uint8Array<ArrayBuffer> | null;
}

/**
 * Owns the microphone + a Web Audio AnalyserNode. The handle ref is read every
 * frame (inside the R3F render loop and a low-rate DOM poll) so the reactor and
 * the HUD status can react to your voice in real time. No re-renders involved.
 */
export function useMicAnalyser() {
  const handleRef = useRef<MicHandle>({ analyser: null, data: null });
  const ctxRef = useRef<AudioContext | null>(null);

  const start = useCallback(async () => {
    if (handleRef.current.analyser) return true;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true },
      });
      const Ctx =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext: typeof AudioContext })
          .webkitAudioContext;
      const ctx = new Ctx();
      await ctx.resume();
      const source = ctx.createMediaStreamSource(stream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 1024;
      analyser.smoothingTimeConstant = 0.82;
      source.connect(analyser);

      handleRef.current.analyser = analyser;
      handleRef.current.data = new Uint8Array(analyser.fftSize);
      ctxRef.current = ctx;
      return true;
    } catch (err) {
      console.error("[mic] failed to start", err);
      return false;
    }
  }, []);

  return { handleRef, start };
}

/** RMS loudness of the current frame, ~0..1. Safe to call before mic starts. */
export function readLevel(handle: MicHandle): number {
  const { analyser, data } = handle;
  if (!analyser || !data) return 0;
  analyser.getByteTimeDomainData(data);
  let sum = 0;
  for (let i = 0; i < data.length; i++) {
    const v = (data[i] - 128) / 128;
    sum += v * v;
  }
  return Math.min(1, Math.sqrt(sum / data.length) * 1.6);
}

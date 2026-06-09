"use client";

import { Canvas } from "@react-three/fiber";
import { Bloom, EffectComposer } from "@react-three/postprocessing";
import type { MicHandle } from "@/lib/audio/useMicAnalyser";
import { ParticleField } from "./ParticleField";
import { ReactorOrb } from "./ReactorOrb";
import { WireShell } from "./WireShell";

interface Props {
  rgb: [number, number, number];
  handleRef: React.RefObject<MicHandle>;
}

/** The full WebGL scene: orb + cage + particles, lit by additive bloom. */
export function Reactor({ rgb, handleRef }: Props) {
  return (
    <Canvas
      camera={{ position: [0, 0, 3.4], fov: 50 }}
      dpr={[1, 2]}
      gl={{ antialias: true, alpha: false }}
    >
      <color attach="background" args={["#03060a"]} />
      <ReactorOrb rgb={rgb} handleRef={handleRef} />
      <WireShell rgb={rgb} />
      <ParticleField rgb={rgb} handleRef={handleRef} />
      <EffectComposer>
        <Bloom
          intensity={1.25}
          luminanceThreshold={0.12}
          luminanceSmoothing={0.35}
          radius={0.8}
          mipmapBlur
        />
      </EffectComposer>
    </Canvas>
  );
}

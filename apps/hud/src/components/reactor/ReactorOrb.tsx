"use client";

import { useEffect, useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import { type MicHandle, readLevel } from "@/lib/audio/useMicAnalyser";
import { ORB_FRAGMENT, ORB_VERTEX } from "./glsl";

interface Props {
  rgb: [number, number, number];
  handleRef: React.RefObject<MicHandle>;
}

/** The living core: an icosahedron displaced by noise + your voice. */
export function ReactorOrb({ rgb, handleRef }: Props) {
  const material = useMemo(
    () =>
      new THREE.ShaderMaterial({
        uniforms: {
          uTime: { value: 0 },
          uAudio: { value: 0 },
          uColor: { value: new THREE.Color(rgb[0], rgb[1], rgb[2]) },
          uBaseAmp: { value: 0.14 },
          uAudioAmp: { value: 0.6 },
          uNoiseScale: { value: 1.3 },
        },
        vertexShader: ORB_VERTEX,
        fragmentShader: ORB_FRAGMENT,
      }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [],
  );

  const mesh = useRef<THREE.Mesh>(null);
  const audio = useRef(0);

  useEffect(() => {
    material.uniforms.uColor.value.setRGB(rgb[0], rgb[1], rgb[2]);
  }, [rgb, material]);

  useEffect(() => () => material.dispose(), [material]);

  useFrame((_, dt) => {
    const lvl = readLevel(handleRef.current);
    audio.current += (lvl - audio.current) * Math.min(1, dt * 8);
    material.uniforms.uTime.value += dt;
    material.uniforms.uAudio.value = audio.current;
    if (mesh.current) {
      mesh.current.rotation.y += dt * 0.12;
      mesh.current.rotation.x += dt * 0.04;
    }
  });

  return (
    <mesh ref={mesh} material={material}>
      <icosahedronGeometry args={[1, 24]} />
    </mesh>
  );
}

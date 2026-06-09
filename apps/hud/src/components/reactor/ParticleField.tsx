"use client";

import { useEffect, useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import { type MicHandle, readLevel } from "@/lib/audio/useMicAnalyser";

interface Props {
  rgb: [number, number, number];
  handleRef: React.RefObject<MicHandle>;
}

/** A drifting shell of points that flares outward when you speak. */
export function ParticleField({ rgb, handleRef }: Props) {
  const COUNT = 500;
  const positions = useMemo(() => {
    const arr = new Float32Array(COUNT * 3);
    for (let i = 0; i < COUNT; i++) {
      const r = 2.2 + Math.random() * 1.6;
      const theta = Math.random() * Math.PI * 2;
      const phi = Math.acos(2 * Math.random() - 1);
      arr[i * 3] = r * Math.sin(phi) * Math.cos(theta);
      arr[i * 3 + 1] = r * Math.sin(phi) * Math.sin(theta);
      arr[i * 3 + 2] = r * Math.cos(phi);
    }
    return arr;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const points = useRef<THREE.Points>(null);
  const color = useMemo(() => new THREE.Color(rgb[0], rgb[1], rgb[2]), []); // eslint-disable-line react-hooks/exhaustive-deps
  const audio = useRef(0);

  useEffect(() => {
    color.setRGB(rgb[0], rgb[1], rgb[2]);
  }, [rgb, color]);

  useFrame((_, dt) => {
    const lvl = readLevel(handleRef.current);
    audio.current += (lvl - audio.current) * Math.min(1, dt * 6);
    if (points.current) {
      points.current.rotation.y += dt * 0.05;
      const s = 1 + audio.current * 0.5;
      points.current.scale.setScalar(s);
    }
  });

  return (
    <points ref={points}>
      <bufferGeometry>
        <bufferAttribute attach="attributes-position" args={[positions, 3]} />
      </bufferGeometry>
      <pointsMaterial
        color={color}
        size={0.022}
        sizeAttenuation
        transparent
        opacity={0.8}
        depthWrite={false}
        blending={THREE.AdditiveBlending}
      />
    </points>
  );
}

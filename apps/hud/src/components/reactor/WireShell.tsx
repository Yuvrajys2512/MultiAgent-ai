"use client";

import { useEffect, useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";

/** A slow-rotating wireframe cage around the core for that "containment field" look. */
export function WireShell({ rgb }: { rgb: [number, number, number] }) {
  const inner = useRef<THREE.Mesh>(null);
  const outer = useRef<THREE.Mesh>(null);
  const color = useMemo(() => new THREE.Color(rgb[0], rgb[1], rgb[2]), []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    color.setRGB(rgb[0], rgb[1], rgb[2]);
  }, [rgb, color]);

  useFrame((_, dt) => {
    if (inner.current) {
      inner.current.rotation.y -= dt * 0.1;
      inner.current.rotation.z += dt * 0.05;
    }
    if (outer.current) {
      outer.current.rotation.y += dt * 0.06;
      outer.current.rotation.x -= dt * 0.03;
    }
  });

  return (
    <group>
      <mesh ref={inner}>
        <icosahedronGeometry args={[1.45, 1]} />
        <meshBasicMaterial color={color} wireframe transparent opacity={0.16} />
      </mesh>
      <mesh ref={outer}>
        <icosahedronGeometry args={[1.9, 2]} />
        <meshBasicMaterial color={color} wireframe transparent opacity={0.07} />
      </mesh>
    </group>
  );
}

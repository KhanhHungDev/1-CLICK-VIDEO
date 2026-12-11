import React, { useMemo } from 'react';
import * as THREE from 'three';
import { useCurrentFrame } from 'remotion';

type V3 = [number, number, number];

function rng(seed: number) {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

/* ---------- Đèn lồng đỏ đung đưa ---------- */
export const Lantern: React.FC<{ position: V3; scale?: number; color?: string; phase?: number; glow?: number }> = ({
  position,
  scale = 1,
  color = '#e63946',
  phase = 0,
  glow = 0.9,
}) => {
  const f = useCurrentFrame();
  const sway = Math.sin(f * 0.07 + phase) * 0.08;
  return (
    <group position={position} rotation={[0, 0, sway]} scale={scale}>
      <mesh position={[0, 0.18, 0]}>
        <cylinderGeometry args={[0.004, 0.004, 0.36, 4]} />
        <meshStandardMaterial color="#3b2a1a" />
      </mesh>
      <mesh position={[0, -0.12, 0]} scale={[1, 0.82, 1]}>
        <sphereGeometry args={[0.2, 20, 14]} />
        <meshStandardMaterial color={color} emissive={color} emissiveIntensity={glow} roughness={0.5} />
      </mesh>
      <mesh position={[0, 0.04, 0]}>
        <cylinderGeometry args={[0.09, 0.09, 0.05, 14]} />
        <meshStandardMaterial color="#f4c430" metalness={0.4} roughness={0.4} />
      </mesh>
      <mesh position={[0, -0.28, 0]}>
        <cylinderGeometry args={[0.09, 0.09, 0.05, 14]} />
        <meshStandardMaterial color="#f4c430" metalness={0.4} roughness={0.4} />
      </mesh>
      <mesh position={[0, -0.4, 0]}>
        <coneGeometry args={[0.045, 0.2, 8]} />
        <meshStandardMaterial color="#f4c430" />
      </mesh>
    </group>
  );
};

export const LanternString: React.FC<{ x0: number; x1: number; y: number; z: number; count: number; seed?: number }> = ({
  x0,
  x1,
  y,
  z,
  count,
  seed = 1,
}) => {
  const items = [];
  for (let i = 0; i < count; i++) {
    const t = count === 1 ? 0.5 : i / (count - 1);
    const sag = Math.sin(t * Math.PI) * 0.25;
    items.push(<Lantern key={i} position={[x0 + (x1 - x0) * t, y - sag, z]} scale={0.8} phase={i * 1.3 + seed} />);
  }
  return (
    <group>
      <mesh position={[(x0 + x1) / 2, y - 0.12, z]} rotation={[0, 0, Math.PI / 2]}>
        <cylinderGeometry args={[0.006, 0.006, Math.abs(x1 - x0), 4]} />
        <meshStandardMaterial color="#3b2a1a" />
      </mesh>
      {items}
    </group>
  );
};

/* ---------- Cây hoa đào / hoa mai ---------- */
export const BlossomTree: React.FC<{ position: V3; scale?: number; color?: string; seed?: number }> = ({
  position,
  scale = 1,
  color = '#ff8fab',
  seed = 3,
}) => {
  const blossoms = useMemo(() => {
    const r = rng(seed);
    const arr: { p: V3; s: number; c: string }[] = [];
    const branches: V3[] = [
      [0, 1.2, 0],
      [-0.45, 1.45, 0.1],
      [0.5, 1.5, -0.1],
      [-0.2, 1.8, -0.05],
      [0.25, 1.85, 0.1],
    ];
    for (const b of branches) {
      for (let i = 0; i < 18; i++) {
        arr.push({
          p: [b[0] + (r() - 0.5) * 0.6, b[1] + (r() - 0.5) * 0.4, b[2] + (r() - 0.5) * 0.5],
          s: 0.05 + r() * 0.05,
          c: r() > 0.3 ? color : '#ffffff',
        });
      }
    }
    return arr;
  }, [seed, color]);
  return (
    <group position={position} scale={scale}>
      <mesh position={[0, 0.6, 0]} rotation={[0, 0, 0.08]} castShadow>
        <cylinderGeometry args={[0.05, 0.09, 1.2, 8]} />
        <meshStandardMaterial color="#5a3a22" roughness={0.9} />
      </mesh>
      <mesh position={[-0.22, 1.32, 0.05]} rotation={[0, 0, 0.9]} castShadow>
        <cylinderGeometry args={[0.025, 0.04, 0.6, 6]} />
        <meshStandardMaterial color="#5a3a22" />
      </mesh>
      <mesh position={[0.25, 1.36, -0.05]} rotation={[0, 0, -0.85]} castShadow>
        <cylinderGeometry args={[0.025, 0.04, 0.6, 6]} />
        <meshStandardMaterial color="#5a3a22" />
      </mesh>
      {blossoms.map((b, i) => (
        <mesh key={i} position={b.p}>
          <icosahedronGeometry args={[b.s, 0]} />
          <meshStandardMaterial color={b.c} emissive={b.c} emissiveIntensity={0.15} roughness={0.6} />
        </mesh>
      ))}
    </group>
  );
};

/* ---------- Chậu hoa ---------- */
export const FlowerPot: React.FC<{ position: V3; color?: string; scale?: number; seed?: number }> = ({
  position,
  color = '#ffd60a',
  scale = 1,
  seed = 1,
}) => (
  <group position={position} scale={scale}>
    <mesh position={[0, 0.15, 0]} castShadow>
      <cylinderGeometry args={[0.18, 0.13, 0.3, 14]} />
      <meshStandardMaterial color="#b5542f" roughness={0.8} />
    </mesh>
    <BlossomTree position={[0, 0.2, 0]} scale={0.35} color={color} seed={seed} />
  </group>
);

/* ---------- Bụi tre ---------- */
export const Bamboo: React.FC<{ position: V3; count?: number; seed?: number; height?: number }> = ({
  position,
  count = 6,
  seed = 5,
  height = 3,
}) => {
  const stalks = useMemo(() => {
    const r = rng(seed);
    return Array.from({ length: count }, () => ({
      x: (r() - 0.5) * 0.8,
      z: (r() - 0.5) * 0.6,
      h: height * (0.7 + r() * 0.4),
      tilt: (r() - 0.5) * 0.15,
    }));
  }, [count, seed, height]);
  return (
    <group position={position}>
      {stalks.map((s, i) => (
        <group key={i} position={[s.x, 0, s.z]} rotation={[0, 0, s.tilt]}>
          <mesh position={[0, s.h / 2, 0]} castShadow>
            <cylinderGeometry args={[0.035, 0.045, s.h, 8]} />
            <meshStandardMaterial color="#6aa84f" roughness={0.6} />
          </mesh>
          {Array.from({ length: Math.floor(s.h / 0.4) }, (_, j) => (
            <mesh key={j} position={[0, 0.4 * (j + 1), 0]}>
              <torusGeometry args={[0.042, 0.01, 6, 10]} />
              <meshStandardMaterial color="#4e7d36" />
            </mesh>
          ))}
          <mesh position={[0.12, s.h * 0.92, 0]} rotation={[0, 0, -1.1]}>
            <coneGeometry args={[0.07, 0.45, 4]} />
            <meshStandardMaterial color="#5aa04a" />
          </mesh>
          <mesh position={[-0.12, s.h * 0.82, 0.05]} rotation={[0, 0, 1.1]}>
            <coneGeometry args={[0.07, 0.45, 4]} />
            <meshStandardMaterial color="#76b852" />
          </mesh>
        </group>
      ))}
    </group>
  );
};

/* ---------- Cây tán lá nhiều khối ---------- */
export const LeafyTree: React.FC<{ position: V3; scale?: number; color?: string; seed?: number }> = ({
  position,
  scale = 1,
  color = '#3a8d4f',
  seed = 2,
}) => {
  const blobs = useMemo(() => {
    const r = rng(seed);
    return Array.from({ length: 6 }, () => ({
      p: [(r() - 0.5) * 0.9, 1.5 + r() * 0.7, (r() - 0.5) * 0.6] as V3,
      s: 0.35 + r() * 0.25,
      c: r() > 0.5 ? color : '#4fae5f',
    }));
  }, [seed, color]);
  return (
    <group position={position} scale={scale}>
      <mesh position={[0, 0.75, 0]} castShadow>
        <cylinderGeometry args={[0.08, 0.13, 1.5, 8]} />
        <meshStandardMaterial color="#6b4423" roughness={0.9} />
      </mesh>
      {blobs.map((b, i) => (
        <mesh key={i} position={b.p} castShadow>
          <icosahedronGeometry args={[b.s, 1]} />
          <meshStandardMaterial color={b.c} roughness={0.8} flatShading />
        </mesh>
      ))}
    </group>
  );
};

export const Rock: React.FC<{ position: V3; scale?: number; color?: string }> = ({ position, scale = 1, color = '#8d8f91' }) => (
  <mesh position={position} scale={[scale, scale * 0.7, scale]} castShadow receiveShadow>
    <dodecahedronGeometry args={[0.3, 0]} />
    <meshStandardMaterial color={color} roughness={0.95} flatShading />
  </mesh>
);

/* ---------- Bàn ---------- */
export const Table: React.FC<{ position: V3; w?: number; d?: number; h?: number; map?: THREE.Texture; color?: string; round?: boolean }> = ({
  position,
  w = 1.2,
  d = 0.7,
  h = 0.75,
  map,
  color = '#a86b3c',
  round = false,
}) => (
  <group position={position}>
    {round ? (
      <mesh position={[0, h, 0]} castShadow receiveShadow>
        <cylinderGeometry args={[w / 2, w / 2, 0.06, 32]} />
        <meshStandardMaterial map={map} color={map ? '#ffffff' : color} roughness={0.6} />
      </mesh>
    ) : (
      <mesh position={[0, h, 0]} castShadow receiveShadow>
        <boxGeometry args={[w, 0.06, d]} />
        <meshStandardMaterial map={map} color={map ? '#ffffff' : color} roughness={0.6} />
      </mesh>
    )}
    {(round
      ? [
          [w * 0.3, w * 0.3],
          [-w * 0.3, w * 0.3],
          [w * 0.3, -w * 0.3],
          [-w * 0.3, -w * 0.3],
        ]
      : [
          [w / 2 - 0.06, d / 2 - 0.06],
          [-w / 2 + 0.06, d / 2 - 0.06],
          [w / 2 - 0.06, -d / 2 + 0.06],
          [-w / 2 + 0.06, -d / 2 + 0.06],
        ]
    ).map(([x, z], i) => (
      <mesh key={i} position={[x, h / 2, z]} castShadow>
        <boxGeometry args={[0.06, h, 0.06]} />
        <meshStandardMaterial color="#6b3f1f" roughness={0.7} />
      </mesh>
    ))}
  </group>
);

/* ---------- Bánh chưng / bánh giầy / mâm ngũ quả ---------- */
export const BanhChung: React.FC<{ position: V3; size?: number; rotY?: number }> = ({ position, size = 0.28, rotY = 0 }) => (
  <group position={position} rotation={[0, rotY, 0]}>
    <mesh position={[0, size * 0.3, 0]} castShadow>
      <boxGeometry args={[size, size * 0.6, size]} />
      <meshStandardMaterial color="#2f8f4e" roughness={0.7} />
    </mesh>
    {[-1, 1].map((k) => (
      <mesh key={'a' + k} position={[k * size * 0.22, size * 0.3, 0]}>
        <boxGeometry args={[size * 0.05, size * 0.62, size * 1.02]} />
        <meshStandardMaterial color="#e9d8a6" />
      </mesh>
    ))}
    {[-1, 1].map((k) => (
      <mesh key={'b' + k} position={[0, size * 0.3, k * size * 0.22]}>
        <boxGeometry args={[size * 1.02, size * 0.62, size * 0.05]} />
        <meshStandardMaterial color="#e9d8a6" />
      </mesh>
    ))}
  </group>
);

export const BanhGiay: React.FC<{ position: V3; size?: number }> = ({ position, size = 0.14 }) => (
  <group position={position}>
    <mesh position={[0, 0.01, 0]} receiveShadow>
      <cylinderGeometry args={[size * 1.5, size * 1.5, 0.01, 20]} />
      <meshStandardMaterial color="#4caf50" />
    </mesh>
    <mesh position={[0, size * 0.35, 0]} scale={[1, 0.45, 1]} castShadow>
      <sphereGeometry args={[size, 20, 14]} />
      <meshStandardMaterial color="#fffdf6" roughness={0.35} />
    </mesh>
  </group>
);

export const FruitTray: React.FC<{ position: V3; scale?: number }> = ({ position, scale = 1 }) => {
  const fruits: [V3, number, string][] = [
    [[0, 0.12, 0], 0.11, '#7cb342'],
    [[0.12, 0.08, 0.06], 0.08, '#ff9800'],
    [[-0.12, 0.08, 0.05], 0.08, '#e53935'],
    [[0.05, 0.08, -0.12], 0.08, '#fdd835'],
    [[-0.07, 0.07, 0.12], 0.07, '#ff7043'],
    [[0.02, 0.21, 0.02], 0.06, '#c0ca33'],
  ];
  return (
    <group position={position} scale={scale}>
      <mesh position={[0, 0.02, 0]} castShadow>
        <cylinderGeometry args={[0.24, 0.18, 0.04, 24]} />
        <meshStandardMaterial color="#f4c430" metalness={0.5} roughness={0.35} />
      </mesh>
      {fruits.map(([p, r, c], i) => (
        <mesh key={i} position={p} castShadow>
          <sphereGeometry args={[r, 16, 12]} />
          <meshStandardMaterial color={c} roughness={0.45} />
        </mesh>
      ))}
    </group>
  );
};

/* ---------- Cột son ---------- */
export const Pillar: React.FC<{ position: V3; h?: number; map?: THREE.Texture; color?: string }> = ({
  position,
  h = 3.2,
  map,
  color = '#b5121b',
}) => (
  <group position={position}>
    <mesh position={[0, h / 2, 0]} castShadow receiveShadow>
      <cylinderGeometry args={[0.16, 0.18, h, 18]} />
      <meshStandardMaterial map={map} color={map ? '#ffffff' : color} roughness={0.45} />
    </mesh>
    <mesh position={[0, 0.08, 0]}>
      <cylinderGeometry args={[0.26, 0.28, 0.16, 18]} />
      <meshStandardMaterial color="#f4c430" metalness={0.4} roughness={0.4} />
    </mesh>
    <mesh position={[0, h - 0.06, 0]}>
      <cylinderGeometry args={[0.24, 0.2, 0.12, 18]} />
      <meshStandardMaterial color="#f4c430" metalness={0.4} roughness={0.4} />
    </mesh>
  </group>
);

/* ---------- Mái ngói cong ---------- */
export const TiledRoof: React.FC<{ position: V3; w?: number; d?: number; map?: THREE.Texture }> = ({
  position,
  w = 3,
  d = 1.4,
  map,
}) => (
  <group position={position}>
    <mesh position={[0, 0, d * 0.25]} rotation={[0.55, 0, 0]} castShadow>
      <boxGeometry args={[w, 0.06, d * 0.7]} />
      <meshStandardMaterial map={map} color={map ? '#ffffff' : '#b23a2b'} roughness={0.7} />
    </mesh>
    <mesh position={[0, 0, -d * 0.25]} rotation={[-0.55, 0, 0]} castShadow>
      <boxGeometry args={[w, 0.06, d * 0.7]} />
      <meshStandardMaterial map={map} color={map ? '#ffffff' : '#b23a2b'} roughness={0.7} />
    </mesh>
    <mesh position={[0, 0.2, 0]} rotation={[0, 0, Math.PI / 2]}>
      <cylinderGeometry args={[0.06, 0.06, w + 0.1, 10]} />
      <meshStandardMaterial color="#7a1f16" />
    </mesh>
    {[-1, 1].map((k) => (
      <mesh key={k} position={[k * (w / 2 + 0.05), 0.32, 0]} rotation={[0, 0, k * -0.5]}>
        <coneGeometry args={[0.06, 0.32, 6]} />
        <meshStandardMaterial color="#f4c430" />
      </mesh>
    ))}
  </group>
);

/* ---------- Nhà tranh ---------- */
export const Hut: React.FC<{ position: V3; wallMap?: THREE.Texture; roofMap?: THREE.Texture; scale?: number }> = ({
  position,
  wallMap,
  roofMap,
  scale = 1,
}) => (
  <group position={position} scale={scale}>
    <mesh position={[0, 0.8, 0]} castShadow receiveShadow>
      <boxGeometry args={[2.4, 1.6, 1.6]} />
      <meshStandardMaterial map={wallMap} color={wallMap ? '#ffffff' : '#c8a27a'} roughness={0.9} />
    </mesh>
    <mesh position={[0, 2.05, 0]} rotation={[0, Math.PI / 4, 0]} scale={[1.55, 1, 1.15]} castShadow>
      <coneGeometry args={[1.45, 1.1, 4]} />
      <meshStandardMaterial map={roofMap} color={roofMap ? '#ffffff' : '#c99a4e'} roughness={1} />
    </mesh>
    <mesh position={[0.35, 0.6, 0.81]}>
      <planeGeometry args={[0.6, 1.2]} />
      <meshStandardMaterial color="#3d2614" />
    </mesh>
    <mesh position={[-0.6, 0.95, 0.81]}>
      <planeGeometry args={[0.5, 0.4]} />
      <meshStandardMaterial color="#ffcf73" emissive="#ffb347" emissiveIntensity={0.7} />
    </mesh>
  </group>
);

export const RiceSack: React.FC<{ position: V3; scale?: number }> = ({ position, scale = 1 }) => (
  <group position={position} scale={scale}>
    <mesh position={[0, 0.22, 0]} castShadow>
      <cylinderGeometry args={[0.2, 0.24, 0.44, 14]} />
      <meshStandardMaterial color="#d9c29a" roughness={0.95} />
    </mesh>
    <mesh position={[0, 0.46, 0]} scale={[1, 0.4, 1]}>
      <sphereGeometry args={[0.19, 14, 10]} />
      <meshStandardMaterial color="#fffaf0" roughness={0.6} />
    </mesh>
  </group>
);

export const Haystack: React.FC<{ position: V3; scale?: number }> = ({ position, scale = 1 }) => (
  <group position={position} scale={scale}>
    <mesh position={[0, 0.45, 0]} castShadow>
      <coneGeometry args={[0.55, 0.9, 12]} />
      <meshStandardMaterial color="#e3b94f" roughness={1} flatShading />
    </mesh>
    <mesh position={[0, 0.95, 0]}>
      <cylinderGeometry args={[0.02, 0.02, 0.3, 4]} />
      <meshStandardMaterial color="#6b4423" />
    </mesh>
  </group>
);

/* ---------- Bếp lửa + nồi ---------- */
export const Stove: React.FC<{ position: V3 }> = ({ position }) => {
  const f = useCurrentFrame();
  return (
    <group position={position}>
      <mesh position={[0, 0.25, 0]} castShadow receiveShadow>
        <boxGeometry args={[0.8, 0.5, 0.6]} />
        <meshStandardMaterial color="#9c5b3a" roughness={0.95} />
      </mesh>
      {[0, 1, 2].map((i) => (
        <mesh
          key={i}
          position={[(i - 1) * 0.14, 0.62 + Math.sin(f * 0.5 + i) * 0.02, 0.18]}
          scale={[1, 1 + Math.sin(f * 0.6 + i * 2) * 0.25, 1]}
        >
          <coneGeometry args={[0.08, 0.3, 8]} />
          <meshStandardMaterial color="#ff9f1c" emissive="#ff6d00" emissiveIntensity={2.2} transparent opacity={0.9} />
        </mesh>
      ))}
      <mesh position={[0, 0.78, 0]} castShadow>
        <cylinderGeometry args={[0.3, 0.26, 0.4, 20]} />
        <meshStandardMaterial color="#2b2b2b" metalness={0.5} roughness={0.4} />
      </mesh>
      {[0, 1, 2].map((i) => {
        const t = ((f * 0.02 + i / 3) % 1);
        return (
          <mesh key={'s' + i} position={[Math.sin(i * 2 + f * 0.05) * 0.08, 1.05 + t * 0.6, 0]} scale={0.6 + t}>
            <sphereGeometry args={[0.08, 10, 8]} />
            <meshStandardMaterial color="#ffffff" transparent opacity={0.45 * (1 - t)} />
          </mesh>
        );
      })}
      <pointLight position={[0, 0.7, 0.4]} intensity={2.5} distance={3} color="#ff8c42" />
    </group>
  );
};

/* ---------- Cối giã gạo ---------- */
export const Mortar: React.FC<{ position: V3 }> = ({ position }) => (
  <group position={position}>
    <mesh position={[0, 0.25, 0]} castShadow receiveShadow>
      <cylinderGeometry args={[0.32, 0.26, 0.5, 20]} />
      <meshStandardMaterial color="#8e8e8e" roughness={0.95} />
    </mesh>
    <mesh position={[0, 0.505, 0]}>
      <cylinderGeometry args={[0.24, 0.24, 0.01, 20]} />
      <meshStandardMaterial color="#fffaf0" />
    </mesh>
  </group>
);

/* ---------- Ngai vàng ---------- */
export const Throne: React.FC<{ position: V3 }> = ({ position }) => (
  <group position={position}>
    <mesh position={[0, 0.25, 0]} castShadow receiveShadow>
      <boxGeometry args={[1.6, 0.5, 1.0]} />
      <meshStandardMaterial color="#8c1b1b" roughness={0.5} />
    </mesh>
    <mesh position={[0, 0.75, -0.1]} castShadow>
      <boxGeometry args={[1.0, 0.5, 0.6]} />
      <meshStandardMaterial color="#f4c430" metalness={0.5} roughness={0.35} />
    </mesh>
    <mesh position={[0, 1.4, -0.38]} castShadow>
      <boxGeometry args={[1.1, 1.3, 0.12]} />
      <meshStandardMaterial color="#f4c430" metalness={0.5} roughness={0.35} />
    </mesh>
    <mesh position={[0, 2.1, -0.38]} rotation={[Math.PI / 2, 0, 0]}>
      <torusGeometry args={[0.18, 0.04, 8, 24]} />
      <meshStandardMaterial color="#f4c430" metalness={0.5} roughness={0.35} />
    </mesh>
  </group>
);

/* ---------- Thuyền ---------- */
export const Boat: React.FC<{ position: V3; rotY?: number }> = ({ position, rotY = 0 }) => {
  const f = useCurrentFrame();
  return (
    <group position={[position[0], position[1] + Math.sin(f * 0.08) * 0.03, position[2]]} rotation={[0, rotY, Math.sin(f * 0.06) * 0.04]}>
      <mesh castShadow>
        <boxGeometry args={[1.4, 0.22, 0.5]} />
        <meshStandardMaterial color="#8b5a2b" />
      </mesh>
      <mesh position={[0, 0.7, 0]}>
        <cylinderGeometry args={[0.025, 0.025, 1.3, 6]} />
        <meshStandardMaterial color="#5a3a22" />
      </mesh>
      <mesh position={[0.25, 0.75, 0]}>
        <planeGeometry args={[0.5, 0.9]} />
        <meshStandardMaterial color="#e76f51" side={THREE.DoubleSide} />
      </mesh>
    </group>
  );
};

/* ---------- Hạt lấp lánh ---------- */
export const Sparkles: React.FC<{ center: V3; count?: number; radius?: number; color?: string; seed?: number }> = ({
  center,
  count = 18,
  radius = 1,
  color = '#ffd166',
  seed = 9,
}) => {
  const f = useCurrentFrame();
  const pts = useMemo(() => {
    const r = rng(seed);
    return Array.from({ length: count }, () => ({ a: r() * Math.PI * 2, h: r(), sp: 0.5 + r(), rr: 0.3 + r() * 0.7 }));
  }, [count, seed]);
  return (
    <group position={center}>
      {pts.map((p, i) => {
        const t = (f * 0.01 * p.sp + p.h) % 1;
        const a = p.a + f * 0.02 * p.sp;
        return (
          <mesh key={i} position={[Math.cos(a) * radius * p.rr, t * radius * 1.6 - radius * 0.3, Math.sin(a) * radius * p.rr * 0.5]} scale={0.6 + Math.sin(f * 0.3 + i) * 0.4}>
            <octahedronGeometry args={[0.035, 0]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.5} />
          </mesh>
        );
      })}
    </group>
  );
};

/* ---------- Tường / Sàn ---------- */
export const Wall: React.FC<{ position: V3; w: number; h: number; map?: THREE.Texture; color?: string; rotY?: number }> = ({
  position,
  w,
  h,
  map,
  color = '#ffffff',
  rotY = 0,
}) => (
  <mesh position={position} rotation={[0, rotY, 0]} receiveShadow>
    <planeGeometry args={[w, h]} />
    <meshStandardMaterial map={map} color={color} roughness={0.85} />
  </mesh>
);

export const Floor: React.FC<{ map?: THREE.Texture; color?: string; size?: number; y?: number }> = ({
  map,
  color = '#ffffff',
  size = 30,
  y = 0,
}) => (
  <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, y, 0]} receiveShadow>
    <planeGeometry args={[size, size]} />
    <meshStandardMaterial map={map} color={color} roughness={0.85} />
  </mesh>
);

/** Lớp nền 2D phẳng ở xa (không chịu sương mù / ánh sáng) */
export const Backdrop: React.FC<{ map: THREE.Texture; z?: number; y?: number; w?: number; h?: number }> = ({
  map,
  z = -9,
  y = 3.5,
  w = 16,
  h = 22,
}) => (
  <mesh position={[0, y, z]}>
    <planeGeometry args={[w, h]} />
    <meshBasicMaterial map={map} fog={false} toneMapped={false} />
  </mesh>
);

/** Khung cửa sổ có lớp nền 2D phía sau */
export const WindowFrame: React.FC<{ position: V3; w?: number; h?: number; map: THREE.Texture; frameColor?: string }> = ({
  position,
  w = 1.1,
  h = 1.1,
  map,
  frameColor = '#7a4a26',
}) => (
  <group position={position}>
    <mesh position={[0, 0, -0.01]}>
      <planeGeometry args={[w, h]} />
      <meshBasicMaterial map={map} toneMapped={false} />
    </mesh>
    {[
      [0, h / 2, w + 0.1, 0.08],
      [0, -h / 2, w + 0.1, 0.08],
      [0, 0, w, 0.05],
    ].map(([x, y, ww, hh], i) => (
      <mesh key={'h' + i} position={[x, y, 0.02]}>
        <boxGeometry args={[ww, hh, 0.06]} />
        <meshStandardMaterial color={frameColor} />
      </mesh>
    ))}
    {[-w / 2, 0, w / 2].map((x, i) => (
      <mesh key={'v' + i} position={[x, 0, 0.02]}>
        <boxGeometry args={[i === 1 ? 0.05 : 0.08, h + 0.1, 0.06]} />
        <meshStandardMaterial color={frameColor} />
      </mesh>
    ))}
  </group>
);

/** Vầng hào quang thần tiên */
export const Halo: React.FC<{ position: V3; color?: string; size?: number }> = ({ position, color = '#fff3b0', size = 0.6 }) => {
  const f = useCurrentFrame();
  return (
    <group position={position}>
      <mesh rotation={[0, 0, f * 0.01]}>
        <torusGeometry args={[size, 0.03, 8, 48]} />
        <meshStandardMaterial color={color} emissive={color} emissiveIntensity={2.5} />
      </mesh>
      <mesh position={[0, 0, -0.05]} scale={1 + Math.sin(f * 0.1) * 0.05}>
        <circleGeometry args={[size * 1.4, 40]} />
        <meshBasicMaterial color={color} transparent opacity={0.28} toneMapped={false} />
      </mesh>
      <pointLight intensity={4} distance={6} color={color} />
    </group>
  );
};

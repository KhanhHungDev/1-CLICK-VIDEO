import React, { Suspense, useMemo } from 'react';
import * as THREE from 'three';
import { AbsoluteFill, Audio, interpolate, staticFile, useCurrentFrame, useVideoConfig } from 'remotion';
import { ThreeCanvas } from '@remotion/three';
import { useThree } from '@react-three/fiber';
import { DynamicStickman2D, DynamicExpression } from '../components/DynamicStickman2D';
import {
  createAwningTexture,
  createPavementTexture,
  createSignTexture,
  createSkyBackdropTexture,
  createWallTexture,
  createWoodTexture,
} from '../utils/proceduralTextures';

const SCENES = [
  { id: 'S01', start: 0, end: 734, title: 'NGUYÊN ĐÁN', skyTop: '#2b5876', bg: '#3b4d70' },
  { id: 'S02', start: 734, end: 1324, title: 'MÂM CỖ TẾT', skyTop: '#4a3b32', bg: '#4a3b32' },
  { id: 'S03', start: 1324, end: 1999, title: 'VUA HÙNG VI', skyTop: '#5c1f1f', bg: '#5c1f1f' },
  { id: 'S04', start: 1999, end: 2711, title: 'LÊN RỪNG XUỐNG BIỂN', skyTop: '#2d6a4f', bg: '#2d6a4f' },
  { id: 'S05', start: 2711, end: 3336, title: 'LANG LIÊU', skyTop: '#6b5b45', bg: '#5a4a36' },
  { id: 'S06', start: 3336, end: 4013, title: 'GIẤC MƠ THẦN', skyTop: '#1d2d50', bg: '#1d2d50' },
  { id: 'S07', start: 4013, end: 4636, title: 'BÁNH CHƯNG', skyTop: '#6e3222', bg: '#5c281b' },
  { id: 'S08', start: 4636, end: 5193, title: 'BÁNH GIẦY', skyTop: '#5a4e3c', bg: '#4a4031' },
  { id: 'S09', start: 5193, end: 5838, title: 'DÂNG LỄ', skyTop: '#6b2727', bg: '#5c1f1f' },
  { id: 'S10', start: 5838, end: 6427, title: 'TRỜI TRÒN ĐẤT VUÔNG', skyTop: '#7c5329', bg: '#69441f' },
  { id: 'S11', start: 6427, end: 6945, title: 'CHỢ HOA TẾT', skyTop: '#8a2334', bg: '#6b1d2b' },
  { id: 'S12', start: 6945, end: 7429, title: 'SUM VẦY', skyTop: '#7a3e2e', bg: '#633124' },
];

const SceneCamera: React.FC<{ sceneIdx: number; localProgress: number }> = ({ sceneIdx, localProgress }) => {
  const frame = useCurrentFrame();
  const { camera } = useThree();

  const z = interpolate(localProgress, [0, 1], [4.3, 3.6]);
  const x = Math.sin(frame * 0.025 + sceneIdx) * 0.14;
  const y = 1.48 + Math.cos(frame * 0.02 + sceneIdx) * 0.05;
  camera.position.set(x, y, z);
  camera.lookAt(0, 1.12, 0);
  return null;
};

export const TetStoryScene: React.FC = () => {
  const { width, height } = useVideoConfig();
  const frame = useCurrentFrame();

  const sceneIdx = Math.max(
    0,
    SCENES.findIndex((s) => frame >= s.start && frame < s.end)
  );
  const cur = SCENES[sceneIdx] || SCENES[SCENES.length - 1];
  const localProgress = Math.min(1, Math.max(0, (frame - cur.start) / Math.max(1, cur.end - cur.start)));

  const textures = useMemo(() => {
    return {
      wood: createWoodTexture('#9e6e44', '#754c29'),
      pavement: createPavementTexture(),
      wall: createWallTexture('#e6dfd5', '#d5cbbe'),
      redWall: createWallTexture('#a82424', '#8c1b1b'),
      awning: createAwningTexture(),
      sky: createSkyBackdropTexture(),
      signTet: createSignTexture('TET NGUYEN DAN'),
    };
  }, []);

  const expr: DynamicExpression =
    sceneIdx === 5 || sceneIdx === 8
      ? 'surprised'
      : sceneIdx === 4 || sceneIdx === 2
        ? 'skeptical'
        : sceneIdx >= 9 || sceneIdx === 1
          ? 'happy'
          : 'default';

  const armWave = Math.sin(frame * 0.12) * 0.25;

  return (
    <AbsoluteFill style={{ backgroundColor: cur.bg }}>
      <Audio src={staticFile('audio/tet_vo.wav')} />

      <ThreeCanvas
        width={width}
        height={height}
        shadows
        gl={{
          toneMapping: THREE.ACESFilmicToneMapping,
          toneMappingExposure: 1.2,
        }}
      >
        <color attach="background" args={[cur.bg]} />
        <SceneCamera sceneIdx={sceneIdx} localProgress={localProgress} />

        <Suspense fallback={null}>
          {/* Ánh sáng Warm vs Cool */}
          <hemisphereLight args={['#ffe3b8', '#4a5568', 1.15]} />
          <directionalLight position={[3, 6, 4]} intensity={1.5} color="#ffd89c" castShadow />
          <pointLight position={[-1.8, 2.5, 1.2]} intensity={3.0} distance={9} color="#ff9f43" />

          {/* Nền trời 2D xa */}
          <mesh position={[0, 4.2, -10]}>
            <planeGeometry args={[20, 24]} />
            <meshBasicMaterial map={textures.sky} />
          </mesh>

          {/* Sàn 3D có vân */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]} receiveShadow>
            <planeGeometry args={[18, 18]} />
            <meshStandardMaterial
              map={sceneIdx === 0 || sceneIdx === 3 || sceneIdx === 10 ? textures.pavement : textures.wood}
              roughness={0.8}
            />
          </mesh>

          {/* Tường / Kiến trúc thay đổi theo cảnh */}
          {(sceneIdx === 2 || sceneIdx === 8) && (
            <>
              <mesh position={[-1.5, 1.8, -1.8]} castShadow>
                <cylinderGeometry args={[0.18, 0.2, 3.6, 16]} />
                <meshStandardMaterial map={textures.redWall} roughness={0.6} />
              </mesh>
              <mesh position={[1.5, 1.8, -1.8]} castShadow>
                <cylinderGeometry args={[0.18, 0.2, 3.6, 16]} />
                <meshStandardMaterial map={textures.redWall} roughness={0.6} />
              </mesh>
            </>
          )}

          {(sceneIdx === 0 || sceneIdx === 10) && (
            <group position={[0, 0, -2.4]}>
              <mesh position={[0, 2.8, 0]} castShadow>
                <boxGeometry args={[2.8, 0.75, 0.2]} />
                <meshStandardMaterial map={textures.signTet} emissive="#ffb703" emissiveIntensity={0.45} />
              </mesh>
              <mesh position={[-1.3, 2.2, 0.2]}>
                <sphereGeometry args={[0.24, 16, 16]} />
                <meshStandardMaterial color="#e63946" emissive="#ff4d4d" emissiveIntensity={0.9} />
              </mesh>
              <mesh position={[1.3, 2.2, 0.2]}>
                <sphereGeometry args={[0.24, 16, 16]} />
                <meshStandardMaterial color="#e63946" emissive="#ff4d4d" emissiveIntensity={0.9} />
              </mesh>
            </group>
          )}

          {/* Bàn gỗ + Bánh Chưng vuông xanh & Bánh Giầy tròn trắng */}
          {(sceneIdx === 1 || sceneIdx === 6 || sceneIdx === 7 || sceneIdx === 9 || sceneIdx === 11) && (
            <group position={[0.45, 0, -0.3]}>
              <mesh position={[0, 0.45, 0]} castShadow receiveShadow>
                <boxGeometry args={[1.1, 0.9, 0.7]} />
                <meshStandardMaterial map={textures.wood} roughness={0.7} />
              </mesh>
              {/* Bánh Chưng vuông xanh */}
              <mesh position={[-0.22, 0.99, 0.05]} castShadow>
                <boxGeometry args={[0.32, 0.16, 0.32]} />
                <meshStandardMaterial color="#2d6a4f" roughness={0.6} />
              </mesh>
              {/* Bánh Giầy tròn trắng */}
              <mesh position={[0.22, 0.98, 0.05]} castShadow>
                <cylinderGeometry args={[0.16, 0.16, 0.12, 20]} />
                <meshStandardMaterial color="#f8f9fa" roughness={0.4} />
              </mesh>
            </group>
          )}

          {/* Nhân vật chính kể chuyện / diễn xuất */}
          <DynamicStickman2D
            position={[-0.35, 0, 0.25]}
            scale={1.9}
            shirtColor={sceneIdx >= 2 && sceneIdx <= 9 ? '#C1121F' : '#E05A47'}
            pantsColor="#1D3557"
            hairColor="#1B161D"
            hairStyle="short"
            isSpeaking={true}
            expression={expr}
            rightShoulderAngle={1.0 + armWave}
            rightElbowAngle={0.35 + armWave * 0.4}
            seed={sceneIdx + 1}
          />

          {/* Nhân vật phụ ở các cảnh đối thoại / sum vầy */}
          {(sceneIdx === 2 || sceneIdx === 5 || sceneIdx === 8 || sceneIdx === 10 || sceneIdx === 11) && (
            <DynamicStickman2D
              position={[0.65, 0, 0.1]}
              scale={1.85}
              shirtColor="#457B9D"
              pantsColor="#2B2D42"
              hairColor="#E9C46A"
              hairStyle="bob"
              isSpeaking={false}
              mouthShape="smile"
              expression={sceneIdx === 5 ? 'surprised' : 'happy'}
              facing={-1}
              seed={sceneIdx + 20}
            />
          )}
        </Suspense>
      </ThreeCanvas>
    </AbsoluteFill>
  );
};

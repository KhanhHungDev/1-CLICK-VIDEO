import React, { Suspense, useMemo } from 'react';
import * as THREE from 'three';
import {
  AbsoluteFill,
  Audio,
  Easing,
  Sequence,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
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
import timingData from '../data/timing_v2.json';

const SCENES = timingData.scenes;
const CAPTIONS = timingData.captions;

const SCENE_COLORS = [
  '#2b5876', // S01: Cổng làng bình minh
  '#4a3b32', // S02: Mâm cỗ Tết
  '#5c1f1f', // S03: Cung điện Vua Hùng
  '#2d6a4f', // S04: Rừng núi & Biển cả
  '#5a4a36', // S05: Nhà tranh Lang Liêu
  '#1d2d50', // S06: Giấc mơ thần tiên
  '#6e3222', // S07: Bếp lửa gói bánh
  '#4a4031', // S08: Cối giã bánh giầy
  '#5c1f1f', // S09: Dâng lễ triều đình
  '#69441f', // S10: Trời tròn Đất vuông
  '#6b1d2b', // S11: Phố chợ hoa Tết
  '#633124', // S12: Bữa cơm sum vầy
];

const SceneCameraV2: React.FC<{ sceneIdx: number; localProgress: number }> = ({ sceneIdx, localProgress }) => {
  const { camera } = useThree();

  // Luôn có chuyển động camera sống (dolly in/out hoặc pan) + thay đổi góc máy Toàn/Trung/Cận cảnh
  const eased = Easing.out(Easing.cubic)(localProgress);
  const mode = sceneIdx % 3;

  if (mode === 0) {
    // Toàn cảnh -> đẩy nhẹ vào
    const z = interpolate(eased, [0, 1], [4.9, 3.8]);
    const x = interpolate(eased, [0, 1], [-0.35, 0.2]);
    camera.position.set(x, 1.55, z);
    camera.lookAt(0, 1.15, 0);
  } else if (mode === 1) {
    // Trung cảnh -> pan ngang
    const x = interpolate(eased, [0, 1], [0.45, -0.35]);
    camera.position.set(x, 1.42, 3.6);
    camera.lookAt(0, 1.12, 0);
  } else {
    // Cận cảnh biểu cảm -> kéo nhẹ ra
    const z = interpolate(eased, [0, 1], [2.7, 3.3]);
    camera.position.set(0.1, 1.38, z);
    camera.lookAt(-0.15, 1.25, 0);
  }
  return null;
};

export const TetStorySceneV2: React.FC = () => {
  const { width, height } = useVideoConfig();
  const frame = useCurrentFrame();

  const sceneIdx = Math.max(
    0,
    SCENES.findIndex((s) => frame >= s.startFrame && frame < s.endFrame)
  );
  const cur = SCENES[sceneIdx] || SCENES[SCENES.length - 1];
  const localProgress = Math.min(
    1,
    Math.max(0, (frame - cur.startFrame) / Math.max(1, cur.endFrame - cur.startFrame))
  );

  const activeCaption = CAPTIONS.find((c) => frame >= c.startFrame && frame < c.endFrame);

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
        : sceneIdx >= 9 || sceneIdx === 1 || sceneIdx === 11
          ? 'happy'
          : 'default';

  // Diễn xuất thay đổi theo từng phân cảnh (cấm đứng đơ 1 tư thế)
  const walkSwing = Math.sin(frame * 0.25) * 0.35;
  const bodyLean = sceneIdx === 3 || sceneIdx === 6 || sceneIdx === 7 ? 0.14 : sceneIdx === 5 ? -0.08 : 0.03;
  const kneeBend = sceneIdx === 6 || sceneIdx === 7 ? 0.35 : sceneIdx === 3 ? Math.abs(Math.sin(frame * 0.2)) * 0.25 : 0;
  const rShoulder =
    sceneIdx === 0 || sceneIdx === 2
      ? -0.6 + Math.sin(frame * 0.15) * 0.15 // chỉ tay
      : sceneIdx === 3
        ? 0.4 + walkSwing // cầm giáo / đi rừng
        : sceneIdx === 5
          ? -1.1 // giơ tay giật mình
          : 1.05 + Math.sin(frame * 0.12) * 0.15;

  const bgColor = SCENE_COLORS[sceneIdx] || '#2b5876';

  return (
    <AbsoluteFill style={{ backgroundColor: bgColor }}>
      {/* Giọng đọc VieNeu-TTS + BGM nhẹ + SFX chuyển cảnh */}
      <Audio src={staticFile('audio/tet_vo_v2.wav')} />
      <Audio src={staticFile('audio/tet_bgm.wav')} volume={0.14} />
      {SCENES.slice(1).map((s) => (
        <Sequence key={s.id} from={s.startFrame} durationInFrames={15}>
          <Audio src={staticFile('audio/whoosh_soft.wav')} volume={0.22} />
        </Sequence>
      ))}

      <ThreeCanvas
        width={width}
        height={height}
        shadows
        gl={{
          toneMapping: THREE.ACESFilmicToneMapping,
          toneMappingExposure: 1.2,
        }}
      >
        <color attach="background" args={[bgColor]} />
        <SceneCameraV2 sceneIdx={sceneIdx} localProgress={localProgress} />

        <Suspense fallback={null}>
          <hemisphereLight args={['#ffe3b8', '#4a5568', 1.2]} />
          <directionalLight position={[3, 6, 4]} intensity={1.55} color="#ffd89c" castShadow />
          <pointLight
            position={[-1.5, 2.5, 1.2]}
            intensity={sceneIdx === 5 ? 4.5 : 2.8}
            distance={9}
            color={sceneIdx === 5 ? '#72efdd' : '#ff9f43'}
          />

          {/* Nền trời 2D xa */}
          <mesh position={[0, 4.2, -10]}>
            <planeGeometry args={[22, 26]} />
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

          {/* Đạo cụ & kiến trúc đặc thù từng cảnh */}
          {(sceneIdx === 0 || sceneIdx === 10) && (
            <group position={[0, 0, -2.5]}>
              <mesh position={[0, 2.75, 0]} castShadow>
                <boxGeometry args={[2.7, 0.78, 0.2]} />
                <meshStandardMaterial map={textures.signTet} emissive="#ffb703" emissiveIntensity={0.5} />
              </mesh>
              <mesh position={[-1.35, 2.1, 0.2]}>
                <sphereGeometry args={[0.24, 16, 16]} />
                <meshStandardMaterial color="#e63946" emissive="#ff4d4d" emissiveIntensity={0.9} />
              </mesh>
              <mesh position={[1.35, 2.1, 0.2]}>
                <sphereGeometry args={[0.24, 16, 16]} />
                <meshStandardMaterial color="#e63946" emissive="#ff4d4d" emissiveIntensity={0.9} />
              </mesh>
            </group>
          )}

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

          {sceneIdx === 3 && (
            <group position={[1.2, 0, -1.2]}>
              <mesh position={[0, 0.65, 0]} castShadow>
                <cylinderGeometry args={[0.1, 0.14, 1.3, 12]} />
                <meshStandardMaterial map={textures.wood} roughness={0.85} />
              </mesh>
              <mesh position={[0, 1.55, 0]} castShadow>
                <dodecahedronGeometry args={[0.55, 1]} />
                <meshStandardMaterial color="#40916c" roughness={0.75} />
              </mesh>
            </group>
          )}

          {(sceneIdx === 1 || sceneIdx === 6 || sceneIdx === 7 || sceneIdx === 9 || sceneIdx === 11) && (
            <group position={[0.42, 0, -0.25]}>
              <mesh position={[0, 0.45, 0]} castShadow receiveShadow>
                <boxGeometry args={[1.1, 0.9, 0.7]} />
                <meshStandardMaterial map={textures.wood} roughness={0.7} />
              </mesh>
              <mesh position={[-0.22, 0.99, 0.05]} castShadow>
                <boxGeometry args={[0.32, 0.16, 0.32]} />
                <meshStandardMaterial color="#2d6a4f" roughness={0.6} />
              </mesh>
              <mesh position={[0.22, 0.98, 0.05]} castShadow>
                <cylinderGeometry args={[0.16, 0.16, 0.12, 20]} />
                <meshStandardMaterial color="#f8f9fa" roughness={0.4} />
              </mesh>
            </group>
          )}

          {/* Nhân vật chính diễn xuất */}
          <DynamicStickman2D
            position={[-0.3, 0, 0.25]}
            scale={1.9}
            shirtColor={sceneIdx >= 2 && sceneIdx <= 9 ? '#C1121F' : '#E05A47'}
            pantsColor="#1D3557"
            hairColor="#1B161D"
            hairStyle="short"
            isSpeaking={true}
            expression={expr}
            bodyLean={bodyLean}
            kneeBend={kneeBend}
            rightShoulderAngle={rShoulder}
            rightElbowAngle={0.35}
            seed={sceneIdx + 1}
          />

          {/* Nhân vật phụ */}
          {(sceneIdx === 2 || sceneIdx === 5 || sceneIdx === 8 || sceneIdx === 10 || sceneIdx === 11) && (
            <DynamicStickman2D
              position={[0.62, 0, 0.1]}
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

      {/* Phụ đề Ricks Clips: chữ trắng đậm viền đen dày, 1-3 từ mỗi nhịp ở vùng an toàn dưới */}
      {activeCaption && (
        <div
          style={{
            position: 'absolute',
            bottom: 240,
            left: 60,
            right: 60,
            textAlign: 'center',
            pointerEvents: 'none',
          }}
        >
          <span
            style={{
              fontFamily: 'Arial, sans-serif',
              fontWeight: 900,
              fontSize: 64,
              color: '#FFFFFF',
              textTransform: 'uppercase',
              WebkitTextStroke: '4px #141619',
              textShadow: '0 6px 14px rgba(0,0,0,0.75)',
              lineHeight: 1.15,
            }}
          >
            {activeCaption.text}
          </span>
        </div>
      )}
    </AbsoluteFill>
  );
};

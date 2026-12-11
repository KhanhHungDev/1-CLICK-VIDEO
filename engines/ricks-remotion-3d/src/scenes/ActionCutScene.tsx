import React, { Suspense, useMemo } from 'react';
import * as THREE from 'three';
import { AbsoluteFill, Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { ThreeCanvas } from '@remotion/three';
import { useThree } from '@react-three/fiber';
import { DynamicStickman2D } from '../components/DynamicStickman2D';
import {
  createAwningTexture,
  createPavementTexture,
  createPosterTexture,
  createSignTexture,
  createSkyBackdropTexture,
  createWallTexture,
  createWoodTexture,
} from '../utils/proceduralTextures';

const CUT_FRAME = 54; // 1.8s @ 30fps

const ActionCamera: React.FC = () => {
  const frame = useCurrentFrame();
  const { camera } = useThree();

  if (frame < CUT_FRAME) {
    // Cảnh 1: Zoom nhẹ vào quầy + rung 3 frame lúc đập nút (frame 47..50)
    const zoom = interpolate(frame, [0, CUT_FRAME - 1], [3.45, 3.05], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    });
    const shakeActive = frame >= 47 && frame <= 50;
    const shakeX = shakeActive ? Math.sin(frame * 4.2) * 0.06 : 0;
    const shakeY = shakeActive ? Math.cos(frame * 5.1) * 0.05 : 0;
    camera.position.set(0.12 + shakeX, 1.42 + shakeY, zoom);
    camera.lookAt(0.1, 1.02, 0);
  } else {
    // Cảnh 2: Smooth zoom/glide đẩy nhẹ vào mặt tiền CAFE 24H
    const t = interpolate(frame, [CUT_FRAME, 119], [0, 1], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
      easing: Easing.out(Easing.cubic),
    });
    const z = interpolate(t, [0, 1], [4.75, 4.05]);
    const y = interpolate(t, [0, 1], [1.62, 1.48]);
    camera.position.set(-0.08, y, z);
    camera.lookAt(0, 1.25, -0.5);
  }
  return null;
};

export const ActionCutScene: React.FC = () => {
  const { width, height, fps } = useVideoConfig();
  const frame = useCurrentFrame();
  const isScene1 = frame < CUT_FRAME;

  const textures = useMemo(() => {
    return {
      wood: createWoodTexture('#9e6e44', '#754c29'),
      deskWood: createWoodTexture('#b58458', '#8c5e35'),
      pavement: createPavementTexture(),
      wall: createWallTexture('#dce4f2', '#c8d4e8'),
      sideWall: createWallTexture('#c9b8a8', '#b5a393'),
      awning: createAwningTexture(),
      sign: createSignTexture('CAFE 24H'),
      poster: createPosterTexture(),
      sky: createSkyBackdropTexture(),
    };
  }, []);

  // === CẢNH 1: ANTICIPATION (15..34) -> ACTION (35..47) -> IMPACT (47..53) ===
  const kneeBend1 =
    frame < 15
      ? 0
      : frame < 35
        ? interpolate(frame, [15, 35], [0, 0.55], { easing: Easing.out(Easing.quad) })
        : interpolate(frame, [35, 47], [0.55, 0.25], { extrapolateRight: 'clamp' });

  const bodyLean1 =
    frame < 15
      ? 0.02
      : frame < 35
        ? interpolate(frame, [15, 35], [0.02, -0.09], { easing: Easing.out(Easing.quad) })
        : interpolate(frame, [35, 47], [-0.09, 0.19], {
            extrapolateRight: 'clamp',
            easing: Easing.in(Easing.cubic),
          });

  const rightShoulder1 =
    frame < 15
      ? 1.05
      : frame < 35
        ? interpolate(frame, [15, 35], [1.05, -1.25], { easing: Easing.out(Easing.cubic) })
        : interpolate(frame, [35, 47], [-1.25, 0.52], {
            extrapolateRight: 'clamp',
            easing: Easing.in(Easing.cubic),
          });

  const rightElbow1 =
    frame < 15
      ? 0.35
      : frame < 35
        ? interpolate(frame, [15, 35], [0.35, -0.65], { easing: Easing.out(Easing.cubic) })
        : interpolate(frame, [35, 47], [-0.65, 0.08], {
            extrapolateRight: 'clamp',
            easing: Easing.in(Easing.cubic),
          });

  const hitButton = frame >= 47;
  const buttonSpring = hitButton
    ? spring({ frame: frame - 47, fps, config: { damping: 8, stiffness: 260 } })
    : 0;
  const buttonY = 0.96 - buttonSpring * 0.09;
  const cupShake = hitButton ? Math.sin(frame * 3.8) * 0.025 * Math.max(0, 1 - (frame - 47) / 7) : 0;

  // === CẢNH 2: PHẢN ỨNG MÔI TRƯỜNG & CÔ GÁI ===
  const awningSpring = !isScene1
    ? spring({ frame: frame - CUT_FRAME, fps, config: { damping: 9, stiffness: 180 } })
    : 0;
  const doorOpenAngle = !isScene1
    ? interpolate(frame, [CUT_FRAME, CUT_FRAME + 14], [0, -1.15], {
        extrapolateRight: 'clamp',
        easing: Easing.out(Easing.cubic),
      })
    : 0;

  // Cô gái giật nảy người lên (frame 56..68) rồi nhún gối tiếp đất
  const girlJumpY =
    frame >= 56 && frame <= 68
      ? Math.sin(((frame - 56) / 12) * Math.PI) * 0.22
      : 0;
  const girlKneeBend =
    frame >= 68 && frame <= 75
      ? Math.sin(((frame - 68) / 7) * Math.PI) * 0.45
      : 0;
  const girlSurprised = frame >= 57 && frame <= 72; // đúng 0.5s (15 frames)
  const girlHandsUp = frame >= 56 && frame <= 76;

  return (
    <AbsoluteFill style={{ backgroundColor: isScene1 ? '#293245' : '#4a6fa5' }}>
      <ThreeCanvas
        width={width}
        height={height}
        shadows
        gl={{
          toneMapping: THREE.ACESFilmicToneMapping,
          toneMappingExposure: 1.2,
        }}
      >
        <color attach="background" args={[isScene1 ? '#293245' : '#5882c1']} />

        <ActionCamera />

        <Suspense fallback={null}>
          {isScene1 ? (
            <>
              {/* === CẢNH 1: BÊN TRONG QUẦY CAFE 24H === */}
              <hemisphereLight args={['#a9c8ff', '#6b4c35', 1.15]} />
              <directionalLight position={[2.8, 5.5, 4.0]} intensity={1.55} color="#ffe3b3" castShadow />
              <pointLight position={[-1.0, 2.2, 0.2]} intensity={3.8} distance={7} color="#ffb347" />
              <pointLight
                position={[0.24, 1.35, 0.3]}
                intensity={hitButton ? 4.5 : 1.5}
                distance={4}
                color={hitButton ? '#2ec4b6' : '#ff4d4d'}
              />

              {/* Sàn gỗ + Phào chỉ chân tường */}
              <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]} receiveShadow>
                <planeGeometry args={[12, 12]} />
                <meshStandardMaterial map={textures.wood} roughness={0.75} />
              </mesh>
              <mesh position={[0, 0.08, -1.75]} receiveShadow>
                <boxGeometry args={[10, 0.16, 0.1]} />
                <meshStandardMaterial map={textures.deskWood} roughness={0.65} />
              </mesh>

              {/* Tường sau + Cửa sổ kính nhìn ra phố */}
              <mesh position={[0, 2.2, -1.8]} receiveShadow>
                <planeGeometry args={[10, 5]} />
                <meshStandardMaterial map={textures.wall} roughness={0.85} />
              </mesh>
              <group position={[-0.95, 1.85, -1.74]}>
                <mesh>
                  <planeGeometry args={[1.35, 1.15]} />
                  <meshBasicMaterial map={textures.sky} />
                </mesh>
                <mesh position={[0, 0, 0.02]}>
                  <boxGeometry args={[1.45, 0.06, 0.05]} />
                  <meshStandardMaterial map={textures.deskWood} roughness={0.6} />
                </mesh>
              </group>

              {/* Kệ chai lọ + Áp phích phía sau */}
              <mesh position={[1.05, 1.85, -1.74]}>
                <planeGeometry args={[0.72, 0.9]} />
                <meshStandardMaterial map={textures.poster} roughness={0.7} />
              </mesh>
              <mesh position={[0.15, 1.45, -1.65]} castShadow>
                <boxGeometry args={[0.9, 0.06, 0.25]} />
                <meshStandardMaterial map={textures.deskWood} roughness={0.65} />
              </mesh>
              <mesh position={[-0.05, 1.62, -1.65]} castShadow>
                <cylinderGeometry args={[0.05, 0.05, 0.26, 12]} />
                <meshStandardMaterial color="#2ec4b6" roughness={0.3} />
              </mesh>
              <mesh position={[0.25, 1.6, -1.65]} castShadow>
                <cylinderGeometry args={[0.05, 0.05, 0.22, 12]} />
                <meshStandardMaterial color="#ff9f1c" roughness={0.3} />
              </mesh>

              {/* Đèn thả trần ấm áp */}
              <mesh position={[-0.85, 2.35, -0.3]}>
                <coneGeometry args={[0.26, 0.24, 16]} />
                <meshStandardMaterial color="#ffd166" emissive="#ffb703" emissiveIntensity={1.2} />
              </mesh>

              {/* Bàn điều khiển đặt SÁT nhân vật + Nút đỏ + Đèn báo + Cốc cà phê 3D */}
              <mesh position={[0.32, 0.45, 0.15]} castShadow receiveShadow>
                <boxGeometry args={[0.85, 0.9, 0.75]} />
                <meshStandardMaterial map={textures.deskWood} roughness={0.65} />
              </mesh>
              {/* Nút đỏ */}
              <mesh position={[0.22, buttonY, 0.15]} castShadow>
                <cylinderGeometry args={[0.15, 0.17, 0.14, 24]} />
                <meshStandardMaterial
                  color="#e63946"
                  emissive="#ff2a2a"
                  emissiveIntensity={hitButton ? 1.6 : 0.4}
                  roughness={0.35}
                />
              </mesh>
              {/* Đèn báo chuyển xanh khi nhấn */}
              <mesh position={[0.48, 0.94, 0.05]}>
                <sphereGeometry args={[0.055, 12, 12]} />
                <meshStandardMaterial
                  color={hitButton ? '#2ec4b6' : '#e63946'}
                  emissive={hitButton ? '#2ec4b6' : '#ff2a2a'}
                  emissiveIntensity={hitButton ? 2.2 : 0.6}
                />
              </mesh>
              {/* Cốc cà phê 3D rung lắc theo lực đập */}
              <mesh position={[0.52 + cupShake, 0.99, 0.28]} rotation={[0, 0, cupShake * 3]} castShadow>
                <cylinderGeometry args={[0.06, 0.05, 0.16, 14]} />
                <meshStandardMaterial color="#f8f9fa" roughness={0.4} />
              </mesh>

              {/* Nhân vật nam đứng SÁT bàn điều khiển */}
              <DynamicStickman2D
                position={[-0.22, 0, 0.15]}
                scale={1.9}
                shirtColor="#E05A47"
                pantsColor="#2B3A4A"
                hairColor="#1B161D"
                hairStyle="short"
                isSpeaking={false}
                mouthShape="flat"
                expression={hitButton ? 'surprised' : 'skeptical'}
                bodyLean={bodyLean1}
                kneeBend={kneeBend1}
                rightShoulderAngle={rightShoulder1}
                rightElbowAngle={rightElbow1}
                seed={10}
              />
            </>
          ) : (
            <>
              {/* === CẢNH 2: MẶT TIỀN BÊN NGOÀI CAFE 24H === */}
              <hemisphereLight args={['#ffd6e0', '#6c757d', 1.25]} />
              <directionalLight position={[-3.5, 6, 4.5]} intensity={1.7} color="#ffe0a3" castShadow />

              {/* Nền trời 2D gradient rực rỡ */}
              <mesh position={[0, 4.5, -10.5]}>
                <planeGeometry args={[22, 26]} />
                <meshBasicMaterial map={textures.sky} />
              </mesh>

              {/* Vỉa hè lát gạch */}
              <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]} receiveShadow>
                <planeGeometry args={[20, 20]} />
                <meshStandardMaterial map={textures.pavement} roughness={0.8} />
              </mesh>

              {/* Dãy nhà kế bên ở 2 mép trái/phải */}
              <mesh position={[-3.6, 1.9, -2.8]} castShadow receiveShadow>
                <boxGeometry args={[2.6, 3.8, 1.4]} />
                <meshStandardMaterial map={textures.sideWall} roughness={0.85} />
              </mesh>
              <mesh position={[3.6, 2.0, -2.8]} castShadow receiveShadow>
                <boxGeometry args={[2.6, 4.0, 1.4]} />
                <meshStandardMaterial map={textures.sideWall} roughness={0.85} />
              </mesh>

              {/* Mặt tiền quán CAFE 24H + Cửa kính lớn + Cửa bật mở + Mái hiên nảy lò xo */}
              <group position={[0, 0, -2.6]}>
                {/* Tường bao quanh cửa kính */}
                <mesh position={[0, 1.8, 0]} castShadow receiveShadow>
                  <boxGeometry args={[4.2, 3.6, 1.2]} />
                  <meshStandardMaterial map={textures.wall} roughness={0.85} />
                </mesh>
                {/* Cửa kính lớn nhìn xuyên thấy nội thất mờ ấm bên trong */}
                <mesh position={[-0.65, 1.15, 0.62]}>
                  <planeGeometry args={[1.5, 1.9]} />
                  <meshStandardMaterial color="#ffe5b4" emissive="#ffb347" emissiveIntensity={0.35} roughness={0.2} />
                </mesh>
                {/* Cánh cửa kính bật mở */}
                <group position={[0.45, 0, 0.63]} rotation={[0, doorOpenAngle, 0]}>
                  <mesh position={[0.45, 1.05, 0]}>
                    <boxGeometry args={[0.9, 2.0, 0.05]} />
                    <meshStandardMaterial color="#a8dadc" transparent opacity={0.65} roughness={0.15} />
                  </mesh>
                  <mesh position={[0.8, 1.05, 0.04]}>
                    <cylinderGeometry args={[0.02, 0.02, 0.25, 8]} />
                    <meshStandardMaterial color="#ffb703" metalness={0.6} />
                  </mesh>
                </group>

                {/* Mái hiên sọc bật bung ra với hiệu ứng nảy lò xo */}
                <mesh
                  position={[0, 2.35, 0.95]}
                  rotation={[0.45, 0, 0]}
                  scale={[1, 1, 0.3 + awningSpring * 0.7]}
                  castShadow
                >
                  <boxGeometry args={[3.6, 0.12, 1.1]} />
                  <meshStandardMaterial map={textures.awning} roughness={0.6} />
                </mesh>

                {/* Biển hiệu CAFE 24H bật sáng phát quang */}
                <mesh position={[0, 3.05, 0.68]} castShadow>
                  <boxGeometry args={[2.5, 0.78, 0.12]} />
                  <meshStandardMaterial
                    map={textures.sign}
                    emissive="#ffb703"
                    emissiveIntensity={0.65}
                    roughness={0.35}
                  />
                </mesh>
              </group>

              {/* Bộ bàn ghế nhỏ ngoài vỉa hè + ly nước */}
              <group position={[-1.35, 0, -0.8]}>
                <mesh position={[0, 0.65, 0]} castShadow>
                  <cylinderGeometry args={[0.38, 0.38, 0.05, 20]} />
                  <meshStandardMaterial map={textures.deskWood} roughness={0.65} />
                </mesh>
                <mesh position={[0, 0.32, 0]} castShadow>
                  <cylinderGeometry args={[0.04, 0.04, 0.64, 10]} />
                  <meshStandardMaterial color="#2b303a" roughness={0.5} />
                </mesh>
                <mesh position={[0.08, 0.74, 0.05]} castShadow>
                  <cylinderGeometry args={[0.04, 0.035, 0.12, 10]} />
                  <meshStandardMaterial color="#48cae4" roughness={0.3} />
                </mesh>
              </group>

              {/* Cây xanh ghép từ 4 tán lá */}
              <group position={[1.75, 0, -0.9]}>
                <mesh position={[0, 0.65, 0]} castShadow>
                  <cylinderGeometry args={[0.1, 0.14, 1.3, 12]} />
                  <meshStandardMaterial map={textures.wood} roughness={0.85} />
                </mesh>
                <mesh position={[0, 1.55, 0]} castShadow>
                  <dodecahedronGeometry args={[0.52, 1]} />
                  <meshStandardMaterial color="#40916c" roughness={0.75} />
                </mesh>
                <mesh position={[-0.32, 1.38, 0.12]} castShadow>
                  <dodecahedronGeometry args={[0.38, 1]} />
                  <meshStandardMaterial color="#52b788" roughness={0.75} />
                </mesh>
                <mesh position={[0.34, 1.42, -0.08]} castShadow>
                  <dodecahedronGeometry args={[0.4, 1]} />
                  <meshStandardMaterial color="#2d6a4f" roughness={0.75} />
                </mesh>
                <mesh position={[0.05, 1.92, 0.08]} castShadow>
                  <dodecahedronGeometry args={[0.35, 1]} />
                  <meshStandardMaterial color="#74c69d" roughness={0.75} />
                </mesh>
              </group>

              {/* Hạt tia sáng 3D bay ra khi biển hiệu bật sáng */}
              {frame < CUT_FRAME + 20 && (
                <>
                  <mesh position={[-0.9, 2.2 + (frame - CUT_FRAME) * 0.03, -1.2]}>
                    <octahedronGeometry args={[0.08, 0]} />
                    <meshStandardMaterial color="#ffd166" emissive="#ffd166" emissiveIntensity={2} />
                  </mesh>
                  <mesh position={[0.95, 2.0 + (frame - CUT_FRAME) * 0.025, -1.1]}>
                    <octahedronGeometry args={[0.07, 0]} />
                    <meshStandardMaterial color="#ffd166" emissive="#ffd166" emissiveIntensity={2} />
                  </mesh>
                </>
              )}

              {/* Cô gái tóc vàng ngoài cửa */}
              <DynamicStickman2D
                position={[0, 0, 0.35]}
                scale={1.92}
                shirtColor="#457B9D"
                pantsColor="#1D3557"
                hairColor="#E9C46A"
                hairStyle="bob"
                isSpeaking={false}
                mouthShape={girlSurprised ? 'o' : frame >= 73 ? 'smile' : 'flat'}
                expression={girlSurprised ? 'surprised' : frame >= 73 ? 'happy' : 'default'}
                jumpY={girlJumpY}
                kneeBend={girlKneeBend}
                rightShoulderAngle={girlHandsUp ? -0.95 : 1.15}
                rightElbowAngle={girlHandsUp ? -0.4 : 0.35}
                leftShoulderAngle={girlHandsUp ? -2.2 : 1.95}
                leftElbowAngle={girlHandsUp ? 0.4 : -0.3}
                seed={20}
              />
            </>
          )}
        </Suspense>
      </ThreeCanvas>
    </AbsoluteFill>
  );
};

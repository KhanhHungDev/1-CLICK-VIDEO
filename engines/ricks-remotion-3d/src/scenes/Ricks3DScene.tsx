import React, { Suspense, useMemo } from 'react';
import * as THREE from 'three';
import { useLoader } from '@react-three/fiber';
import { AbsoluteFill, staticFile, useCurrentFrame, useVideoConfig } from 'remotion';
import { ThreeCanvas } from '@remotion/three';
import { CameraRig } from '../components/CameraRig';
import { Stickman2D } from '../components/Stickman2D';

export type Ricks3DSceneProps = {
  title: string;
  ambientLuma: number;
};

const Backdrop2D: React.FC = () => {
  const texture = useLoader(THREE.TextureLoader, staticFile('backdrops/city_twilight.png'));
  useMemo(() => {
    texture.colorSpace = THREE.SRGBColorSpace;
  }, [texture]);

  return (
    <mesh position={[0, 4.5, -12.5]}>
      <planeGeometry args={[24, 30]} />
      <meshBasicMaterial map={texture} />
    </mesh>
  );
};

export const Ricks3DScene: React.FC<Ricks3DSceneProps> = ({ ambientLuma }) => {
  const { width, height } = useVideoConfig();
  const frame = useCurrentFrame();

  // Cả 2 nhân vật ngoài cửa đều đối thoại và đổi biểu cảm mắt theo nhịp
  const leftSpeaking = frame < 30;
  const rightSpeaking = frame >= 22 && frame < 55;
  const receptionistSpeaking = frame >= 95;

  const leftExpr = frame < 20 ? 'neutral' : 'surprised';
  const rightExpr = frame < 30 ? 'skeptical' : 'happy';

  return (
    <AbsoluteFill style={{ backgroundColor: '#161924' }}>
      <ThreeCanvas width={width} height={height} shadows>
        <color attach="background" args={['#161924']} />
        <fog attach="fog" args={['#161924', 8.5, 22]} />

        <ambientLight intensity={ambientLuma} color="#cdd8f0" />
        <directionalLight
          position={[3.2, 6.5, 4.5]}
          intensity={1.1}
          color="#dce6ff"
          castShadow
          shadow-mapSize-width={1024}
          shadow-mapSize-height={1024}
        />

        {/* Đèn đường ấm ở Cảnh 1 (ngoài cửa) */}
        <pointLight position={[-1.9, 2.75, 0.8]} intensity={3.0} distance={9} color="#ffb36b" castShadow />
        {/* Đèn trần ấm ở Cảnh 2 (quầy lễ tân bên trong) */}
        <pointLight position={[0.1, 2.8, -5.2]} intensity={3.6} distance={10} color="#ffd7a3" castShadow />

        {/* Camera tự trôi từ Cảnh 1 sang Cảnh 2 theo đường cong Ease-Out */}
        <CameraRig glideStartFrame={35} glideEndFrame={115} />

        <Suspense fallback={null}>
          {/* Nền 2D xa */}
          <Backdrop2D />

          {/* === CẢNH 1: NGOÀI CỬA HÀNG (z = 2 .. -2.5) === */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]} receiveShadow>
            <planeGeometry args={[14, 6]} />
            <meshStandardMaterial color="#2b2f3a" roughness={0.88} />
          </mesh>

          {/* Cột đèn đường 3D bên trái */}
          <group position={[-2.1, 0, -0.4]}>
            <mesh position={[0, 1.4, 0]} castShadow receiveShadow>
              <cylinderGeometry args={[0.05, 0.08, 2.8, 12]} />
              <meshStandardMaterial color="#1f232c" roughness={0.5} metalness={0.4} />
            </mesh>
            <mesh position={[0.2, 2.75, 0.1]}>
              <sphereGeometry args={[0.14, 16, 16]} />
              <meshStandardMaterial color="#ffcf96" emissive="#ffb36b" emissiveIntensity={1.6} />
            </mesh>
          </group>

          {/* Khung cửa kính mở rộng (lối đi ở giữa x = -1.35..1.35 thông thoáng, không xuyên tường) */}
          <group position={[0, 0, -2.5]}>
            <mesh position={[-2.35, 1.6, 0]} castShadow receiveShadow>
              <boxGeometry args={[2.0, 3.2, 0.2]} />
              <meshStandardMaterial color="#363d4d" roughness={0.7} />
            </mesh>
            <mesh position={[2.35, 1.6, 0]} castShadow receiveShadow>
              <boxGeometry args={[2.0, 3.2, 0.2]} />
              <meshStandardMaterial color="#363d4d" roughness={0.7} />
            </mesh>
            <mesh position={[0, 3.0, 0]} castShadow receiveShadow>
              <boxGeometry args={[2.7, 0.4, 0.25]} />
              <meshStandardMaterial color="#495368" roughness={0.6} />
            </mesh>
          </group>

          {/* 2 nhân vật đứng nói chuyện ở Cảnh 1 */}
          <Stickman2D
            imageSrc="characters/char_left.png"
            position={[-0.68, 0, 0.2]}
            scale={1.85}
            isSpeaking={leftSpeaking}
            expression={leftExpr}
            seed={1}
          />
          <Stickman2D
            imageSrc="characters/char_right.png"
            position={[0.66, 0, 0.1]}
            scale={1.95}
            isSpeaking={rightSpeaking}
            expression={rightExpr}
            seed={2}
          />

          {/* === CẢNH 2: QUẦY LỄ TÂN BÊN TRONG (z = -2.5 .. -9) === */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.002, -5.8]} receiveShadow>
            <planeGeometry args={[12, 7]} />
            <meshStandardMaterial color="#4a3c31" roughness={0.75} />
          </mesh>

          {/* Quầy lễ tân 3D */}
          <group position={[0.15, 0, -5.6]}>
            <mesh position={[0, 0.55, 0]} castShadow receiveShadow>
              <boxGeometry args={[2.2, 1.1, 0.7]} />
              <meshStandardMaterial color="#6e5644" roughness={0.65} />
            </mesh>
            <mesh position={[0, 1.12, 0]} castShadow receiveShadow>
              <boxGeometry args={[2.35, 0.08, 0.82]} />
              <meshStandardMaterial color="#d9cfc4" roughness={0.4} />
            </mesh>
          </group>

          {/* Nhân vật lễ tân đứng sau quầy ở Cảnh 2 */}
          <Stickman2D
            imageSrc="characters/char_left.png"
            position={[0.15, 0, -6.25]}
            scale={1.85}
            isSpeaking={receptionistSpeaking}
            expression="happy"
            seed={3}
          />
        </Suspense>
      </ThreeCanvas>
    </AbsoluteFill>
  );
};

import React, { useMemo } from 'react';
import * as THREE from 'three';
import { useLoader } from '@react-three/fiber';
import { staticFile, useCurrentFrame, useVideoConfig } from 'remotion';

export type CharacterExpression = 'neutral' | 'surprised' | 'skeptical' | 'happy';

export interface Stickman2DProps {
  imageSrc: string;
  position?: [number, number, number];
  scale?: number;
  isSpeaking?: boolean;
  audioAmplitude?: number;
  expression?: CharacterExpression;
  seed?: number;
  /** Tọa độ tương đối của mắt [x, y] tính theo đơn vị chiều cao chuẩn hóa (-0.5..0.5) */
  eyeOffset?: [number, number];
  /** Tọa độ tương đối của miệng [x, y] tính theo đơn vị chiều cao chuẩn hóa (-0.5..0.5) */
  mouthOffset?: [number, number];
}

/**
 * Tính trạng thái chớp mắt tự nhiên (2-3 frame ở 30fps, lặp ngẫu nhiên 2-4 giây/lần)
 */
function useNaturalBlink(frame: number, fps: number, seed: number): boolean {
  return useMemo(() => {
    // Chu kỳ giả ngẫu nhiên từ 2.0s đến 4.0s
    const minFrames = Math.round(fps * 2.0);
    const maxFrames = Math.round(fps * 4.0);
    let cursor = Math.round((seed * 37) % minFrames);

    while (cursor <= frame) {
      const hash = Math.abs(Math.sin((cursor + 1) * 12.9898 + seed * 78.233) * 43758.5453);
      const frac = hash - Math.floor(hash);
      const interval = minFrames + Math.floor(frac * (maxFrames - minFrames));
      const blinkDuration = frac > 0.5 ? 3 : 2; // 2-3 frames

      if (frame >= cursor && frame < cursor + blinkDuration) {
        return true;
      }
      cursor += interval;
    }
    return false;
  }, [frame, fps, seed]);
}

export const Stickman2D: React.FC<Stickman2DProps> = ({
  imageSrc,
  position = [0, 0, 0],
  scale = 1.8,
  isSpeaking = false,
  audioAmplitude,
  expression = 'neutral',
  seed = 1,
  eyeOffset = [0, 0.255],
  mouthOffset = [0, 0.175],
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const texture = useLoader(THREE.TextureLoader, staticFile(imageSrc));

  useMemo(() => {
    texture.colorSpace = THREE.SRGBColorSpace;
    texture.minFilter = THREE.LinearFilter;
    texture.magFilter = THREE.LinearFilter;
  }, [texture]);

  // 1. Nhịp thở nhẹ liên tục (ngay cả khi đứng nghe)
  const breathCycle = Math.sin(frame * 0.08 + seed * 2.1);
  const breathScaleY = 1 + breathCycle * 0.008;
  const breathY = breathCycle * 0.006;

  // 2. Chớp mắt tự nhiên (2-3 frame, lặp 2-4s/lần)
  const isBlinking = useNaturalBlink(frame, fps, seed);

  // 3. Mấp máy miệng khi nói (theo audioAmplitude hoặc trạng thái isSpeaking)
  const rawLip =
    audioAmplitude !== undefined
      ? audioAmplitude
      : isSpeaking
        ? Math.max(0, 0.5 + 0.5 * Math.sin(frame * 0.65 + seed) * Math.cos(frame * 0.29))
        : 0;
  const mouthOpen = isSpeaking || (audioAmplitude ?? 0) > 0.05 ? rawLip : 0;

  // Nhún nhẹ thân/đầu khi đang nói
  const speakBob = isSpeaking ? Math.abs(Math.sin(frame * 0.32 + seed)) * 0.025 : 0;
  const speakTilt = isSpeaking ? Math.sin(frame * 0.16 + seed) * 0.02 : breathCycle * 0.004;

  // Aspect ratio của PNG v8 xuất ra là 720 / 940 ≈ 0.766
  const width = 0.766 * scale;
  const height = 1.0 * scale;

  return (
    <group
      position={[position[0], position[1] + height / 2 + breathY + speakBob, position[2]]}
      rotation={[0, 0, speakTilt]}
      scale={[1, breathScaleY, 1]}
    >
      {/* Lớp nhân vật 2D chính bắt sáng 3D */}
      <mesh castShadow receiveShadow>
        <planeGeometry args={[width, height]} />
        <meshStandardMaterial
          map={texture}
          transparent
          alphaTest={0.08}
          roughness={0.85}
          metalness={0.0}
          side={THREE.DoubleSide}
        />
      </mesh>

      {/* Lớp biểu cảm mắt & chân mày động (khi không chớp mắt) */}
      {!isBlinking && expression !== 'neutral' && (
        <group position={[eyeOffset[0] * scale, eyeOffset[1] * scale, 0.005]}>
          {expression === 'surprised' && (
            <>
              <mesh position={[-0.042 * scale, 0.028 * scale, 0]} rotation={[0, 0, 0.12]}>
                <planeGeometry args={[0.042 * scale, 0.007 * scale]} />
                <meshStandardMaterial color="#1B161D" roughness={0.9} />
              </mesh>
              <mesh position={[0.042 * scale, 0.028 * scale, 0]} rotation={[0, 0, -0.12]}>
                <planeGeometry args={[0.042 * scale, 0.007 * scale]} />
                <meshStandardMaterial color="#1B161D" roughness={0.9} />
              </mesh>
            </>
          )}
          {expression === 'skeptical' && (
            <>
              <mesh position={[-0.042 * scale, 0.018 * scale, 0]} rotation={[0, 0, -0.18]}>
                <planeGeometry args={[0.046 * scale, 0.009 * scale]} />
                <meshStandardMaterial color="#1B161D" roughness={0.9} />
              </mesh>
              <mesh position={[0.042 * scale, 0.024 * scale, 0]} rotation={[0, 0, 0.15]}>
                <planeGeometry args={[0.046 * scale, 0.009 * scale]} />
                <meshStandardMaterial color="#1B161D" roughness={0.9} />
              </mesh>
            </>
          )}
          {expression === 'happy' && (
            <>
              <mesh position={[-0.042 * scale, 0.004 * scale, 0]} rotation={[0, 0, 0.12]}>
                <planeGeometry args={[0.044 * scale, 0.008 * scale]} />
                <meshStandardMaterial color="#1B161D" roughness={0.9} />
              </mesh>
              <mesh position={[0.042 * scale, 0.004 * scale, 0]} rotation={[0, 0, -0.12]}>
                <planeGeometry args={[0.044 * scale, 0.008 * scale]} />
                <meshStandardMaterial color="#1B161D" roughness={0.9} />
              </mesh>
            </>
          )}
        </group>
      )}

      {/* Lớp chớp mắt (2 mí mắt nhắm) */}
      {isBlinking && (
        <group position={[eyeOffset[0] * scale, eyeOffset[1] * scale, 0.006]}>
          <mesh position={[-0.042 * scale, 0, 0]}>
            <planeGeometry args={[0.055 * scale, 0.036 * scale]} />
            <meshStandardMaterial color="#FCF3F4" roughness={0.9} />
          </mesh>
          <mesh position={[-0.042 * scale, -0.004 * scale, 0.002]}>
            <planeGeometry args={[0.048 * scale, 0.008 * scale]} />
            <meshStandardMaterial color="#1B161D" roughness={0.9} />
          </mesh>
          <mesh position={[0.042 * scale, 0, 0]}>
            <planeGeometry args={[0.055 * scale, 0.036 * scale]} />
            <meshStandardMaterial color="#FCF3F4" roughness={0.9} />
          </mesh>
          <mesh position={[0.042 * scale, -0.004 * scale, 0.002]}>
            <planeGeometry args={[0.048 * scale, 0.008 * scale]} />
            <meshStandardMaterial color="#1B161D" roughness={0.9} />
          </mesh>
        </group>
      )}

      {/* Lớp mấp máy miệng (lip-sync) */}
      {mouthOpen > 0.08 && (
        <group position={[mouthOffset[0] * scale, mouthOffset[1] * scale, 0.006]}>
          <mesh scale={[1, 0.35 + mouthOpen * 0.9, 1]}>
            <circleGeometry args={[0.022 * scale, 16]} />
            <meshStandardMaterial color="#1B161D" roughness={0.9} />
          </mesh>
        </group>
      )}
    </group>
  );
};

import React from 'react';
import { Easing, interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import { useThree } from '@react-three/fiber';

export interface CameraRigProps {
  /** Tổng thời gian trôi từ cảnh 1 sang cảnh 2 (frames) */
  glideStartFrame?: number;
  glideEndFrame?: number;
}

export const CameraRig: React.FC<CameraRigProps> = ({
  glideStartFrame = 35,
  glideEndFrame = 115,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const { camera } = useThree();

  const tSec = frame / fps;

  // Đường cong gia tốc Ease-Out (xuất phát nhanh dứt khoát, hãm tốc độ từ từ khi dừng ở cảnh 2)
  const glideProgress = interpolate(frame, [glideStartFrame, glideEndFrame], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: Easing.out(Easing.cubic),
  });

  // Trôi từ ngoài cửa (z = 4.0) qua lối mở vào quầy lễ tân (z = -1.6)
  const baseZ = interpolate(glideProgress, [0, 1], [4.0, -1.6]);
  const baseX = interpolate(glideProgress, [0, 1], [-0.15, 0.1]);
  const baseY = interpolate(glideProgress, [0, 1], [1.45, 1.38]);

  // Camera drift tự nhiên nhẹ nhàng
  const driftX = Math.sin(tSec * 0.9) * 0.04;
  const driftY = Math.cos(tSec * 0.7) * 0.025;

  camera.position.set(baseX + driftX, baseY + driftY, baseZ);
  camera.lookAt(
    interpolate(glideProgress, [0, 1], [0.0, 0.15]),
    1.18,
    interpolate(glideProgress, [0, 1], [0.0, -5.8])
  );

  return null;
};

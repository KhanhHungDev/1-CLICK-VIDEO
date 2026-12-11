import React, { useEffect, useMemo } from 'react';
import * as THREE from 'three';
import { useCurrentFrame, useVideoConfig } from 'remotion';

export type DynamicExpression =
  | 'default'
  | 'happy'
  | 'skeptical'
  | 'surprised'
  | 'worried'
  | 'determined'
  | 'sleepy';
export type MouthShape = 'flat' | 'smile' | 'o' | 'grin' | 'frown';
export type HatType = 'none' | 'crown' | 'nonla' | 'khan' | 'topknot';
export type CostumeType = 'shirt' | 'robe' | 'aodai' | 'tunic';
export type HoldItem = 'none' | 'spear' | 'banhchung' | 'banhgiay' | 'lantern' | 'pestle' | 'basket' | 'pearl' | 'tray';

export interface DynamicStickman2DProps {
  position?: [number, number, number];
  scale?: number;
  shirtColor?: string;
  pantsColor?: string;
  trimColor?: string;
  hairColor?: string;
  hairStyle?: 'short' | 'bob' | 'long' | 'bald';
  hat?: HatType;
  costume?: CostumeType;
  holdItem?: HoldItem;
  isSpeaking?: boolean;
  mouthOpen?: number; // 0..1 biên độ giọng thật (ưu tiên hơn nhịp giả)
  expression?: DynamicExpression;
  bodyLean?: number;
  headTilt?: number;
  kneeBend?: number;
  jumpY?: number;
  walkPhase?: number; // rad; undefined/NaN = đứng
  lookX?: number; // -1..1 hướng nhìn con ngươi
  rightShoulderAngle?: number;
  rightElbowAngle?: number;
  leftShoulderAngle?: number;
  leftElbowAngle?: number;
  sweat?: boolean;
  blush?: boolean;
  mustache?: boolean;
  mouthShape?: MouthShape;
  seed?: number;
  facing?: 1 | -1;
}

const INK = '#1B161D';
const SKIN = '#FCF3F4';

function isBlinkingFrame(frame: number, fps: number, seed: number): boolean {
  const minF = Math.round(fps * 3.0);
  const maxF = Math.round(fps * 4.0);
  let cursor = Math.round((seed * 41) % minF);
  while (cursor <= frame) {
    const hash = Math.abs(Math.sin((cursor + 1) * 12.9898 + seed * 78.233) * 43758.5453);
    const frac = hash - Math.floor(hash);
    const interval = minF + Math.floor(frac * (maxF - minF));
    if (frame >= cursor && frame < cursor + 3) return true;
    cursor += interval;
  }
  return false;
}

function shade(hex: string, amt: number): string {
  const n = parseInt(hex.replace('#', ''), 16);
  const r = Math.max(0, Math.min(255, ((n >> 16) & 255) + amt));
  const g = Math.max(0, Math.min(255, ((n >> 8) & 255) + amt));
  const b = Math.max(0, Math.min(255, (n & 255) + amt));
  return `rgb(${r},${g},${b})`;
}

/** Vẽ tay 2 khúc, trả về vị trí bàn tay + góc cẳng tay */
function drawArm(
  ctx: CanvasRenderingContext2D,
  x0: number,
  y0: number,
  ang1: number,
  ang2: number,
  sleeve: string
): { hx: number; hy: number; ang: number } {
  const L1 = 62;
  const L2 = 58;
  const x1 = x0 + Math.cos(ang1) * L1;
  const y1 = y0 + Math.sin(ang1) * L1;
  const a2 = ang1 + ang2;
  const x2 = x1 + Math.cos(a2) * L2;
  const y2 = y1 + Math.sin(a2) * L2;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  // tay áo (khúc trên dày, màu áo)
  ctx.strokeStyle = INK;
  ctx.lineWidth = 22;
  ctx.beginPath();
  ctx.moveTo(x0, y0);
  ctx.lineTo(x0 + (x1 - x0) * 0.75, y0 + (y1 - y0) * 0.75);
  ctx.stroke();
  ctx.strokeStyle = sleeve;
  ctx.lineWidth = 15;
  ctx.stroke();
  // cánh tay que
  ctx.strokeStyle = INK;
  ctx.lineWidth = 10;
  ctx.beginPath();
  ctx.moveTo(x0 + (x1 - x0) * 0.7, y0 + (y1 - y0) * 0.7);
  ctx.lineTo(x1, y1);
  ctx.lineTo(x2, y2);
  ctx.stroke();
  // bàn tay
  ctx.fillStyle = SKIN;
  ctx.strokeStyle = INK;
  ctx.lineWidth = 4.5;
  ctx.beginPath();
  ctx.arc(x2, y2, 9.5, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();
  return { hx: x2, hy: y2, ang: a2 };
}

function drawHeldItem(ctx: CanvasRenderingContext2D, item: HoldItem, hx: number, hy: number, frame: number) {
  ctx.save();
  ctx.translate(hx, hy);
  ctx.lineWidth = 5;
  ctx.strokeStyle = INK;
  switch (item) {
    case 'spear': {
      ctx.strokeStyle = '#8a5a2b';
      ctx.lineWidth = 9;
      ctx.beginPath();
      ctx.moveTo(0, 120);
      ctx.lineTo(0, -170);
      ctx.stroke();
      ctx.fillStyle = '#cfd8dc';
      ctx.strokeStyle = INK;
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.moveTo(0, -215);
      ctx.lineTo(14, -168);
      ctx.lineTo(-14, -168);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      break;
    }
    case 'banhchung':
    case 'tray': {
      if (item === 'tray') {
        ctx.fillStyle = '#c9932e';
        ctx.beginPath();
        ctx.ellipse(0, -6, 62, 12, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
        ctx.translate(-22, -18);
      } else {
        ctx.translate(0, -20);
      }
      ctx.fillStyle = '#2f8f4e';
      ctx.fillRect(-22, -22, 44, 40);
      ctx.strokeRect(-22, -22, 44, 40);
      ctx.strokeStyle = '#e9d8a6';
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(-22, -2);
      ctx.lineTo(22, -2);
      ctx.moveTo(0, -22);
      ctx.lineTo(0, 18);
      ctx.stroke();
      if (item === 'tray') {
        ctx.translate(46, 6);
        ctx.fillStyle = '#ffffff';
        ctx.strokeStyle = INK;
        ctx.lineWidth = 4;
        ctx.beginPath();
        ctx.ellipse(0, 0, 20, 12, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
      }
      break;
    }
    case 'banhgiay': {
      ctx.fillStyle = '#ffffff';
      ctx.beginPath();
      ctx.ellipse(0, -14, 24, 15, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      break;
    }
    case 'lantern': {
      ctx.strokeStyle = INK;
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(0, 0);
      ctx.lineTo(0, 30);
      ctx.stroke();
      const glow = 0.85 + Math.sin(frame * 0.2) * 0.1;
      ctx.fillStyle = `rgba(230,57,70,${glow})`;
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.ellipse(0, 62, 28, 34, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#ffd166';
      ctx.fillRect(-14, 26, 28, 6);
      ctx.fillRect(-14, 92, 28, 6);
      break;
    }
    case 'pestle': {
      ctx.strokeStyle = '#7a4e26';
      ctx.lineWidth = 14;
      ctx.beginPath();
      ctx.moveTo(0, -60);
      ctx.lineTo(0, 110);
      ctx.stroke();
      ctx.strokeStyle = INK;
      ctx.lineWidth = 3;
      ctx.stroke();
      break;
    }
    case 'basket': {
      ctx.fillStyle = '#c99a5b';
      ctx.beginPath();
      ctx.moveTo(-36, -4);
      ctx.lineTo(36, -4);
      ctx.lineTo(28, 34);
      ctx.lineTo(-28, 34);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#ffffff';
      ctx.beginPath();
      ctx.ellipse(0, -6, 34, 12, 0, Math.PI, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      break;
    }
    case 'pearl': {
      ctx.fillStyle = '#f1faee';
      ctx.beginPath();
      ctx.arc(0, -16, 15, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = 'rgba(255,255,255,0.9)';
      ctx.beginPath();
      ctx.arc(-5, -21, 4, 0, Math.PI * 2);
      ctx.fill();
      break;
    }
    default:
      break;
  }
  ctx.restore();
}

export const DynamicStickman2D: React.FC<DynamicStickman2DProps> = ({
  position = [0, 0, 0],
  scale = 1.9,
  shirtColor = '#E05A47',
  pantsColor = '#2E3B4E',
  trimColor = '#FFD166',
  hairColor = '#1B161D',
  hairStyle = 'short',
  hat = 'none',
  costume = 'shirt',
  holdItem = 'none',
  isSpeaking = false,
  mouthOpen,
  mouthShape = 'flat',
  expression = 'default',
  bodyLean = 0,
  headTilt = 0,
  kneeBend = 0,
  jumpY = 0,
  walkPhase,
  lookX = 0.2,
  rightShoulderAngle = 1.25,
  rightElbowAngle = 0.25,
  leftShoulderAngle = 1.9,
  leftElbowAngle = -0.25,
  sweat = false,
  blush = true,
  mustache = false,
  seed = 1,
  facing = 1,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const { canvas, texture } = useMemo(() => {
    const c = document.createElement('canvas');
    c.width = 512;
    c.height = 760;
    const t = new THREE.CanvasTexture(c);
    t.colorSpace = THREE.SRGBColorSpace;
    t.minFilter = THREE.LinearFilter;
    t.magFilter = THREE.LinearFilter;
    t.anisotropy = 4;
    return { canvas: c, texture: t };
  }, []);

  const blink = isBlinkingFrame(frame, fps, seed);
  const breath = Math.sin(frame * 0.09 + seed * 2.1);
  const walking = walkPhase !== undefined && !Number.isNaN(walkPhase);
  const wp = walking ? (walkPhase as number) : 0;
  const walkBob = walking ? Math.abs(Math.sin(wp)) * 7 : 0;

  useEffect(() => {
    const ctx = canvas.getContext('2d')!;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.save();
    ctx.translate(256, 735);
    ctx.scale(facing, 1);

    const hipY = -150 + kneeBend * 24 - walkBob;

    // ===== CHÂN =====
    const legSwing = walking ? Math.sin(wp) * 0.42 : 0;
    const drawLeg = (hx: number, swing: number, side: number) => {
      const footX = hx + Math.sin(swing) * 150 + side * 4;
      const footY = walking ? -Math.max(0, Math.cos(wp + (side > 0 ? Math.PI : 0))) * 14 : 0;
      const kneeX = (hx + footX) / 2 + side * kneeBend * 16 + (walking ? Math.sin(swing) * 10 : 0);
      const kneeY = (hipY + footY) / 2 + kneeBend * 6;
      ctx.strokeStyle = INK;
      ctx.lineWidth = 10;
      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';
      ctx.beginPath();
      ctx.moveTo(hx, hipY);
      ctx.lineTo(kneeX, kneeY);
      ctx.lineTo(footX, footY - 6);
      ctx.stroke();
      // giày
      ctx.fillStyle = INK;
      ctx.beginPath();
      ctx.ellipse(footX + 8, footY - 7, 19, 9.5, 0, 0, Math.PI * 2);
      ctx.fill();
    };
    drawLeg(-22, legSwing, -1);
    drawLeg(22, -legSwing, 1);

    // ===== THÂN =====
    ctx.save();
    ctx.translate(0, hipY + breath * 2.5);
    ctx.rotate(bodyLean + breath * 0.01);

    const backSwing = walking ? Math.sin(wp) * 0.5 : 0;
    // tay sau
    drawArm(ctx, -36, -112, leftShoulderAngle + backSwing, leftElbowAngle, shade(shirtColor, -35));

    // quần/khối dưới
    if (costume === 'shirt' || costume === 'tunic') {
      ctx.fillStyle = pantsColor;
      ctx.strokeStyle = INK;
      ctx.lineWidth = 6;
      ctx.beginPath();
      ctx.roundRect(-40, -34, 80, 44, 12);
      ctx.fill();
      ctx.stroke();
    }

    // áo theo kiểu trang phục (màu phẳng cel-shading + một mảng bóng một bên)
    ctx.strokeStyle = INK;
    ctx.lineWidth = 6;
    ctx.fillStyle = shirtColor;
    ctx.beginPath();
    if (costume === 'robe' || costume === 'aodai') {
      const hem = costume === 'robe' ? 108 : 70;
      ctx.moveTo(-40, -136);
      ctx.quadraticCurveTo(0, -150, 40, -136);
      ctx.lineTo(56, hem);
      ctx.quadraticCurveTo(0, hem + 12, -56, hem);
      ctx.closePath();
    } else {
      ctx.roundRect(-46, -138, 92, 112, 28);
    }
    ctx.fill();
    ctx.stroke();
    // bóng một bên
    ctx.save();
    ctx.clip();
    ctx.fillStyle = 'rgba(20,10,30,0.16)';
    ctx.fillRect(14, -160, 80, 300);
    ctx.restore();
    // viền cổ / nẹp áo
    ctx.strokeStyle = trimColor;
    ctx.lineWidth = 6;
    ctx.beginPath();
    if (costume === 'robe' || costume === 'aodai' || costume === 'tunic') {
      ctx.moveTo(-26, -138);
      ctx.lineTo(8, -60);
      ctx.moveTo(26, -138);
      ctx.lineTo(8, -60);
      if (costume === 'robe') {
        ctx.moveTo(-50, -10);
        ctx.lineTo(50, -10);
      }
    } else {
      ctx.moveTo(-18, -136);
      ctx.quadraticCurveTo(0, -118, 18, -136);
    }
    ctx.stroke();

    // ===== ĐẦU =====
    ctx.save();
    ctx.translate(0, -218 + breath * 1.5);
    ctx.rotate(bodyLean * 0.25 + headTilt);

    // tóc dài phía sau
    if (hairStyle === 'long') {
      ctx.fillStyle = hairColor;
      ctx.beginPath();
      ctx.moveTo(-84, -10);
      ctx.quadraticCurveTo(-96, 110, -60, 150);
      ctx.lineTo(60, 150);
      ctx.quadraticCurveTo(96, 110, 84, -10);
      ctx.closePath();
      ctx.fill();
    }

    // viền cằm 2 lớp
    ctx.fillStyle = INK;
    ctx.beginPath();
    ctx.ellipse(0, 8, 84, 82, 0, 0, Math.PI * 2);
    ctx.fill();
    const faceGrad = ctx.createRadialGradient(-22, -26, 12, 0, 0, 92);
    faceGrad.addColorStop(0, '#FFFFFF');
    faceGrad.addColorStop(0.7, SKIN);
    faceGrad.addColorStop(1, '#EBDCDD');
    ctx.fillStyle = faceGrad;
    ctx.beginPath();
    ctx.ellipse(0, 0, 80, 78, 0, 0, Math.PI * 2);
    ctx.fill();

    if (blush) {
      ctx.fillStyle = 'rgba(244,140,150,0.35)';
      ctx.beginPath();
      ctx.ellipse(-44, 22, 14, 8, 0, 0, Math.PI * 2);
      ctx.ellipse(44, 22, 14, 8, 0, 0, Math.PI * 2);
      ctx.fill();
    }

    // tóc trước
    ctx.fillStyle = hairColor;
    if (hairStyle === 'bob' || hairStyle === 'long') {
      ctx.beginPath();
      ctx.arc(0, -10, 84, Math.PI * 0.97, Math.PI * 2.03);
      ctx.lineTo(80, 26);
      ctx.quadraticCurveTo(52, -26, 0, -30);
      ctx.quadraticCurveTo(-52, -26, -80, 26);
      ctx.closePath();
      ctx.fill();
    } else if (hairStyle === 'short') {
      ctx.beginPath();
      ctx.arc(0, -16, 80, Math.PI * 1.04, Math.PI * 1.96);
      ctx.quadraticCurveTo(10, -44, -76, -12);
      ctx.fill();
    }

    // ===== MẮT =====
    const eyeY = -2;
    const eL = -26;
    const eR = 26;
    const px = Math.max(-1, Math.min(1, lookX)) * 4;
    ctx.strokeStyle = INK;
    ctx.lineCap = 'round';
    if (blink || expression === 'sleepy') {
      ctx.lineWidth = 5;
      ctx.beginPath();
      if (expression === 'sleepy' && !blink) {
        ctx.arc(eL, eyeY - 4, 13, Math.PI * 0.15, Math.PI * 0.85);
        ctx.moveTo(eR + 13, eyeY);
        ctx.arc(eR, eyeY - 4, 13, Math.PI * 0.15, Math.PI * 0.85);
      } else {
        ctx.moveTo(eL - 14, eyeY);
        ctx.lineTo(eL + 14, eyeY);
        ctx.moveTo(eR - 14, eyeY);
        ctx.lineTo(eR + 14, eyeY);
      }
      ctx.stroke();
    } else if (expression === 'happy') {
      ctx.lineWidth = 5.5;
      ctx.beginPath();
      ctx.arc(eL, eyeY + 6, 13, Math.PI * 1.1, Math.PI * 1.9);
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(eR, eyeY + 6, 13, Math.PI * 1.1, Math.PI * 1.9);
      ctx.stroke();
    } else {
      const big = expression === 'surprised' || expression === 'worried';
      const r = big ? 17 : 14;
      const pr = expression === 'surprised' ? 3.6 : 5.6;
      ctx.fillStyle = '#FFFFFF';
      ctx.lineWidth = 4;
      for (const ex of [eL, eR]) {
        ctx.beginPath();
        ctx.arc(ex, eyeY, r, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
      }
      ctx.fillStyle = INK;
      for (const ex of [eL, eR]) {
        ctx.beginPath();
        ctx.arc(ex + px, eyeY + 2, pr, 0, Math.PI * 2);
        ctx.fill();
      }
      // mí mắt (cắt bằng clip trong vòng tròn mắt)
      const lid = (ex: number, cover: number, slant: number) => {
        if (cover <= 0) return;
        ctx.save();
        ctx.beginPath();
        ctx.arc(ex, eyeY, r - 2, 0, Math.PI * 2);
        ctx.clip();
        ctx.fillStyle = SKIN;
        ctx.beginPath();
        const yy = eyeY - r + cover * 2 * r;
        ctx.moveTo(ex - r - 2, yy - slant);
        ctx.lineTo(ex + r + 2, yy + slant);
        ctx.lineTo(ex + r + 2, eyeY - r - 4);
        ctx.lineTo(ex - r - 2, eyeY - r - 4);
        ctx.closePath();
        ctx.fill();
        ctx.strokeStyle = INK;
        ctx.lineWidth = 4;
        ctx.beginPath();
        ctx.moveTo(ex - r - 2, yy - slant);
        ctx.lineTo(ex + r + 2, yy + slant);
        ctx.stroke();
        ctx.restore();
      };
      if (expression === 'default') {
        lid(eL, 0.45, 0);
        lid(eR, 0.45, 0);
      } else if (expression === 'skeptical') {
        lid(eL, 0.3, 0);
        lid(eR, 0.58, -3);
      } else if (expression === 'determined') {
        lid(eL, 0.38, 5);
        lid(eR, 0.38, -5);
      }
    }

    // ===== CHÂN MÀY =====
    ctx.lineWidth = 6;
    ctx.beginPath();
    const brow = (x1: number, y1: number, x2: number, y2: number) => {
      ctx.moveTo(x1, y1);
      ctx.lineTo(x2, y2);
    };
    switch (expression) {
      case 'surprised':
        brow(eL - 15, eyeY - 30, eL + 12, eyeY - 35);
        brow(eR - 12, eyeY - 35, eR + 15, eyeY - 30);
        break;
      case 'worried':
        brow(eL - 15, eyeY - 24, eL + 12, eyeY - 32);
        brow(eR - 12, eyeY - 32, eR + 15, eyeY - 24);
        break;
      case 'skeptical':
        brow(eL - 15, eyeY - 26, eL + 12, eyeY - 28);
        brow(eR - 12, eyeY - 18, eR + 15, eyeY - 14);
        break;
      case 'determined':
        brow(eL - 15, eyeY - 26, eL + 12, eyeY - 18);
        brow(eR - 12, eyeY - 18, eR + 15, eyeY - 26);
        break;
      case 'happy':
        brow(eL - 14, eyeY - 26, eL + 12, eyeY - 29);
        brow(eR - 12, eyeY - 29, eR + 14, eyeY - 26);
        break;
      default:
        brow(eL - 13, eyeY - 21, eL + 12, eyeY - 21);
        brow(eR - 12, eyeY - 21, eR + 13, eyeY - 21);
    }
    ctx.stroke();

    if (mustache) {
      ctx.fillStyle = INK;
      ctx.beginPath();
      ctx.ellipse(-12, 24, 14, 6, 0.3, 0, Math.PI * 2);
      ctx.ellipse(12, 24, 14, 6, -0.3, 0, Math.PI * 2);
      ctx.fill();
    }

    // ===== MIỆNG (chỉ mấp máy khi isSpeaking) =====
    ctx.strokeStyle = INK;
    ctx.fillStyle = INK;
    ctx.lineWidth = 5;
    const my = 38;
    if (isSpeaking) {
      const amp = mouthOpen !== undefined ? mouthOpen : Math.abs(Math.sin(frame * 0.7 + seed));
      const open = 1.5 + amp * 13;
      ctx.beginPath();
      ctx.ellipse(2, my, 10 + amp * 3, open, 0, 0, Math.PI * 2);
      ctx.fill();
    } else if (mouthShape === 'o') {
      ctx.beginPath();
      ctx.ellipse(2, my, 9, 12, 0, 0, Math.PI * 2);
      ctx.fill();
    } else if (mouthShape === 'grin') {
      ctx.beginPath();
      ctx.moveTo(-18, my - 6);
      ctx.quadraticCurveTo(2, my + 22, 22, my - 6);
      ctx.closePath();
      ctx.fill();
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(-12, my - 5, 28, 5);
    } else if (mouthShape === 'frown') {
      ctx.beginPath();
      ctx.arc(2, my + 14, 13, Math.PI * 1.2, Math.PI * 1.8);
      ctx.stroke();
    } else if (mouthShape === 'smile' || expression === 'happy') {
      ctx.beginPath();
      ctx.arc(2, my - 10, 15, 0.18 * Math.PI, 0.82 * Math.PI);
      ctx.stroke();
    } else {
      ctx.beginPath();
      ctx.moveTo(-10, my);
      ctx.lineTo(14, my);
      ctx.stroke();
    }

    if (sweat) {
      const sy = (frame % 30) * 0.6;
      ctx.fillStyle = '#7ec8f2';
      ctx.strokeStyle = INK;
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(66, -40 + sy);
      ctx.quadraticCurveTo(80, -14 + sy, 66, -8 + sy);
      ctx.quadraticCurveTo(52, -14 + sy, 66, -40 + sy);
      ctx.fill();
      ctx.stroke();
    }

    // ===== MŨ =====
    ctx.strokeStyle = INK;
    ctx.lineWidth = 5;
    if (hat === 'crown') {
      ctx.fillStyle = '#F4C430';
      ctx.beginPath();
      ctx.moveTo(-52, -62);
      ctx.lineTo(-58, -118);
      ctx.lineTo(-28, -90);
      ctx.lineTo(0, -128);
      ctx.lineTo(28, -90);
      ctx.lineTo(58, -118);
      ctx.lineTo(52, -62);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#E63946';
      ctx.beginPath();
      ctx.arc(0, -80, 8, 0, Math.PI * 2);
      ctx.fill();
    } else if (hat === 'nonla') {
      ctx.fillStyle = '#F2D59B';
      ctx.beginPath();
      ctx.moveTo(-118, -38);
      ctx.lineTo(0, -138);
      ctx.lineTo(118, -38);
      ctx.quadraticCurveTo(0, -24, -118, -38);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      ctx.strokeStyle = 'rgba(120,80,30,0.45)';
      ctx.lineWidth = 2.5;
      for (let i = 1; i < 4; i++) {
        ctx.beginPath();
        ctx.moveTo(-118 + i * 26, -38 - i * 22);
        ctx.lineTo(118 - i * 26, -38 - i * 22);
        ctx.stroke();
      }
    } else if (hat === 'khan') {
      ctx.fillStyle = '#8B1E2D';
      ctx.beginPath();
      ctx.ellipse(0, -58, 80, 30, 0, Math.PI, Math.PI * 2);
      ctx.lineTo(80, -50);
      ctx.quadraticCurveTo(0, -36, -80, -50);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      ctx.strokeStyle = '#F4C430';
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(-70, -62);
      ctx.quadraticCurveTo(0, -78, 70, -62);
      ctx.stroke();
    } else if (hat === 'topknot') {
      ctx.fillStyle = hairColor;
      ctx.beginPath();
      ctx.arc(0, -92, 22, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = trimColor;
      ctx.fillRect(-16, -74, 32, 8);
    }

    ctx.restore(); // đầu

    // tay trước + vật cầm
    const frontSwing = walking ? -Math.sin(wp) * 0.5 : 0;
    const hand = drawArm(ctx, 36, -112, rightShoulderAngle + frontSwing, rightElbowAngle, shirtColor);
    if (holdItem !== 'none') drawHeldItem(ctx, holdItem, hand.hx, hand.hy, frame);

    ctx.restore(); // thân
    ctx.restore();
    texture.needsUpdate = true;
  });

  const width = (512 / 760) * scale * 1.12;
  const height = 1.12 * scale;

  return (
    <mesh position={[position[0], position[1] + height / 2 + jumpY - 0.03 * scale, position[2]]} castShadow>
      <planeGeometry args={[width, height]} />
      <meshStandardMaterial
        map={texture}
        transparent
        alphaTest={0.1}
        roughness={0.85}
        metalness={0}
        emissive="#ffffff"
        emissiveMap={texture}
        emissiveIntensity={0.18}
        side={THREE.DoubleSide}
      />
    </mesh>
  );
};

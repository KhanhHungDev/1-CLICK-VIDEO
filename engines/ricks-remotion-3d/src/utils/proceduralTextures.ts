import * as THREE from 'three';

function makeCanvas(w: number, h: number): [HTMLCanvasElement, CanvasRenderingContext2D] {
  const canvas = document.createElement('canvas');
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext('2d')!;
  return [canvas, ctx];
}

function finalizeTexture(canvas: HTMLCanvasElement, repeatX = 1, repeatY = 1): THREE.CanvasTexture {
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(repeatX, repeatY);
  tex.needsUpdate = true;
  return tex;
}

export function createWoodTexture(base = '#9a6b43', grain = '#744b2a'): THREE.CanvasTexture {
  const [c, ctx] = makeCanvas(256, 256);
  ctx.fillStyle = base;
  ctx.fillRect(0, 0, 256, 256);

  // Ván gỗ
  for (let y = 0; y < 256; y += 32) {
    ctx.fillStyle = 'rgba(0,0,0,0.12)';
    ctx.fillRect(0, y, 256, 2);
    ctx.strokeStyle = grain;
    ctx.lineWidth = 1.5;
    for (let i = 0; i < 6; i++) {
      ctx.beginPath();
      const yy = y + 6 + i * 4;
      ctx.moveTo(0, yy);
      ctx.bezierCurveTo(85, yy + (i % 2 ? 3 : -3), 170, yy + (i % 2 ? -2 : 2), 256, yy);
      ctx.stroke();
    }
  }
  return finalizeTexture(c, 3, 3);
}

export function createPavementTexture(): THREE.CanvasTexture {
  const [c, ctx] = makeCanvas(256, 256);
  ctx.fillStyle = '#a8b0bc';
  ctx.fillRect(0, 0, 256, 256);
  const tile = 64;
  for (let y = 0; y < 256; y += tile) {
    for (let x = 0; x < 256; x += tile) {
      const shade = ((x + y) / tile) % 2 === 0 ? '#b6bec9' : '#9ea6b3';
      ctx.fillStyle = shade;
      ctx.fillRect(x + 2, y + 2, tile - 4, tile - 4);
    }
  }
  return finalizeTexture(c, 5, 5);
}

export function createWallTexture(base = '#dfe5ef', stripe = '#cfd7e6'): THREE.CanvasTexture {
  const [c, ctx] = makeCanvas(256, 256);
  ctx.fillStyle = base;
  ctx.fillRect(0, 0, 256, 256);
  ctx.fillStyle = stripe;
  for (let x = 0; x < 256; x += 32) {
    ctx.fillRect(x, 0, 8, 256);
  }
  return finalizeTexture(c, 2, 1);
}

export function createAwningTexture(): THREE.CanvasTexture {
  const [c, ctx] = makeCanvas(256, 128);
  for (let x = 0; x < 256; x += 32) {
    ctx.fillStyle = (x / 32) % 2 === 0 ? '#e63946' : '#fff8f0';
    ctx.fillRect(x, 0, 32, 128);
  }
  return finalizeTexture(c, 2, 1);
}

export function createSignTexture(text = 'CAFE 24H'): THREE.CanvasTexture {
  const [c, ctx] = makeCanvas(512, 160);
  ctx.fillStyle = '#1d3557';
  ctx.fillRect(0, 0, 512, 160);
  ctx.strokeStyle = '#ffb703';
  ctx.lineWidth = 10;
  ctx.strokeRect(10, 10, 492, 140);
  ctx.fillStyle = '#ffd166';
  ctx.font = 'bold 74px Arial, sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(text, 256, 84, 450);
  return finalizeTexture(c, 1, 1);
}

export function createPosterTexture(): THREE.CanvasTexture {
  const [c, ctx] = makeCanvas(256, 320);
  const grad = ctx.createLinearGradient(0, 0, 0, 320);
  grad.addColorStop(0, '#ff9f1c');
  grad.addColorStop(1, '#e71d36');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 256, 320);
  ctx.fillStyle = '#ffffff';
  ctx.beginPath();
  ctx.arc(128, 130, 58, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = '#1d3557';
  ctx.font = 'bold 34px Arial, sans-serif';
  ctx.textAlign = 'center';
  ctx.fillText('ALERT!', 128, 255);
  return finalizeTexture(c, 1, 1);
}

export function createSkyBackdropTexture(): THREE.CanvasTexture {
  const [c, ctx] = makeCanvas(1024, 1280);
  const grad = ctx.createLinearGradient(0, 0, 0, 1280);
  grad.addColorStop(0, '#2b5876');
  grad.addColorStop(0.45, '#6a82fb');
  grad.addColorStop(0.75, '#fc5c7d');
  grad.addColorStop(1, '#ffd194');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 1024, 1280);

  // Mặt trời / ánh hoàng hôn rực rỡ
  ctx.fillStyle = 'rgba(255, 240, 200, 0.85)';
  ctx.beginPath();
  ctx.arc(720, 540, 110, 0, Math.PI * 2);
  ctx.fill();

  // Mây mềm
  ctx.fillStyle = 'rgba(255, 255, 255, 0.72)';
  const clouds = [
    [200, 280, 90],
    [270, 270, 110],
    [350, 285, 80],
    [680, 220, 85],
    [760, 215, 105],
    [840, 230, 75],
  ];
  for (const [cx, cy, r] of clouds) {
    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, Math.PI * 2);
    ctx.fill();
  }

  // Đường chân trời thành phố xa
  ctx.fillStyle = '#3b3c58';
  const heights = [220, 310, 180, 360, 250, 290, 210, 340, 240];
  const bw = 1024 / heights.length;
  heights.forEach((h, i) => {
    ctx.fillRect(i * bw, 1080 - h, bw - 6, h + 200);
  });

  return finalizeTexture(c, 1, 1);
}

// ================== V3: TEXTURE BỐI CẢNH TẾT ==================

export interface BackdropOpts {
  stops: [number, string][];
  sun?: { x: number; y: number; r: number; color: string };
  stars?: boolean;
  clouds?: boolean;
  mountains?: string[];
  city?: string;
  fields?: boolean;
  sea?: string;
  fireworks?: boolean;
  seed?: number;
}

function rng(seed: number) {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

export function createBackdrop(opts: BackdropOpts): THREE.CanvasTexture {
  const [c, ctx] = makeCanvas(1024, 1400);
  const r = rng(opts.seed ?? 7);
  const g = ctx.createLinearGradient(0, 0, 0, 1400);
  for (const [p, col] of opts.stops) g.addColorStop(p, col);
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 1024, 1400);

  if (opts.stars) {
    for (let i = 0; i < 220; i++) {
      ctx.fillStyle = `rgba(255,255,240,${0.4 + r() * 0.6})`;
      const s = r() * 2.6 + 0.6;
      ctx.fillRect(r() * 1024, r() * 900, s, s);
    }
  }
  if (opts.sun) {
    const { x, y, r: rad, color } = opts.sun;
    const sg = ctx.createRadialGradient(x, y, rad * 0.2, x, y, rad * 2.6);
    sg.addColorStop(0, color);
    sg.addColorStop(0.35, color + 'aa');
    sg.addColorStop(1, color + '00');
    ctx.fillStyle = sg;
    ctx.fillRect(0, 0, 1024, 1400);
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.arc(x, y, rad, 0, Math.PI * 2);
    ctx.fill();
  }
  if (opts.fireworks) {
    const cols = ['#ffd166', '#ff6b6b', '#72efdd', '#f72585', '#ffffff'];
    for (let k = 0; k < 6; k++) {
      const cx = 120 + r() * 780;
      const cy = 120 + r() * 420;
      const col = cols[k % cols.length];
      ctx.strokeStyle = col;
      ctx.lineWidth = 3;
      for (let a = 0; a < 18; a++) {
        const ang = (a / 18) * Math.PI * 2;
        const l = 40 + r() * 40;
        ctx.beginPath();
        ctx.moveTo(cx + Math.cos(ang) * 12, cy + Math.sin(ang) * 12);
        ctx.lineTo(cx + Math.cos(ang) * l, cy + Math.sin(ang) * l);
        ctx.stroke();
      }
    }
  }
  if (opts.clouds) {
    for (let k = 0; k < 7; k++) {
      const cx = r() * 1024;
      const cy = 150 + r() * 450;
      ctx.fillStyle = 'rgba(255,255,255,0.55)';
      for (let j = 0; j < 4; j++) {
        ctx.beginPath();
        ctx.ellipse(cx + j * 38 - 60, cy + (j % 2) * 10, 70 - j * 6, 26, 0, 0, Math.PI * 2);
        ctx.fill();
      }
    }
  }
  if (opts.mountains) {
    opts.mountains.forEach((col, li) => {
      ctx.fillStyle = col;
      ctx.beginPath();
      const base = 860 + li * 90;
      ctx.moveTo(0, 1400);
      ctx.lineTo(0, base);
      let x = 0;
      while (x <= 1024) {
        const peak = base - 120 - r() * 200 + li * 40;
        ctx.quadraticCurveTo(x + 80, peak, x + 170, base - r() * 40);
        x += 170;
      }
      ctx.lineTo(1024, 1400);
      ctx.closePath();
      ctx.fill();
    });
  }
  if (opts.city) {
    let x = 0;
    while (x < 1024) {
      const w = 60 + r() * 70;
      const h = 160 + r() * 260;
      ctx.fillStyle = opts.city;
      ctx.fillRect(x, 1050 - h, w - 6, h + 400);
      ctx.fillStyle = 'rgba(255,214,102,0.85)';
      for (let wy = 1050 - h + 18; wy < 1030; wy += 28) {
        for (let wx = x + 10; wx < x + w - 18; wx += 20) {
          if (r() < 0.45) ctx.fillRect(wx, wy, 9, 13);
        }
      }
      x += w;
    }
  }
  if (opts.sea) {
    ctx.fillStyle = opts.sea;
    ctx.fillRect(0, 980, 1024, 420);
    ctx.strokeStyle = 'rgba(255,255,255,0.5)';
    ctx.lineWidth = 3;
    for (let y = 1000; y < 1400; y += 28) {
      ctx.beginPath();
      for (let x = 0; x <= 1024; x += 32) {
        ctx.lineTo(x, y + Math.sin(x * 0.05 + y) * 5);
      }
      ctx.stroke();
    }
  }
  if (opts.fields) {
    for (let i = 0; i < 9; i++) {
      ctx.fillStyle = i % 2 ? '#7cc36a' : '#95d26f';
      ctx.beginPath();
      ctx.moveTo(0, 1000 + i * 48);
      ctx.lineTo(1024, 980 + i * 50);
      ctx.lineTo(1024, 1030 + i * 50);
      ctx.lineTo(0, 1048 + i * 48);
      ctx.closePath();
      ctx.fill();
    }
  }
  return finalizeTexture(c, 1, 1);
}

export function createRoofTileTexture(base = '#b23a2b'): THREE.CanvasTexture {
  const [c, ctx] = makeCanvas(256, 256);
  ctx.fillStyle = base;
  ctx.fillRect(0, 0, 256, 256);
  for (let y = 0; y < 256; y += 24) {
    for (let x = (y / 24) % 2 ? -16 : 0; x < 256; x += 32) {
      ctx.fillStyle = 'rgba(0,0,0,0.18)';
      ctx.beginPath();
      ctx.arc(x + 16, y + 24, 16, Math.PI, 0);
      ctx.fill();
      ctx.fillStyle = 'rgba(255,255,255,0.12)';
      ctx.fillRect(x + 6, y + 6, 6, 12);
    }
  }
  return finalizeTexture(c, 3, 2);
}

export function createThatchTexture(): THREE.CanvasTexture {
  const [c, ctx] = makeCanvas(256, 256);
  ctx.fillStyle = '#c99a4e';
  ctx.fillRect(0, 0, 256, 256);
  const r = rng(3);
  for (let i = 0; i < 700; i++) {
    ctx.strokeStyle = r() > 0.5 ? 'rgba(120,80,30,0.5)' : 'rgba(240,200,120,0.5)';
    ctx.lineWidth = 2;
    const x = r() * 256;
    const y = r() * 256;
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.lineTo(x + (r() - 0.5) * 6, y + 18 + r() * 14);
    ctx.stroke();
  }
  return finalizeTexture(c, 3, 3);
}

export function createLacquerTexture(base = '#a4161a', gold = '#f4c430'): THREE.CanvasTexture {
  const [c, ctx] = makeCanvas(256, 256);
  ctx.fillStyle = base;
  ctx.fillRect(0, 0, 256, 256);
  ctx.strokeStyle = gold;
  ctx.lineWidth = 3;
  for (let y = 16; y < 256; y += 64) {
    for (let x = 16; x < 256; x += 64) {
      ctx.beginPath();
      ctx.arc(x + 16, y + 16, 14, 0, Math.PI * 2);
      ctx.moveTo(x + 2, y + 16);
      ctx.lineTo(x + 30, y + 16);
      ctx.moveTo(x + 16, y + 2);
      ctx.lineTo(x + 16, y + 30);
      ctx.stroke();
    }
  }
  return finalizeTexture(c, 2, 2);
}

export function createCalligraphyTexture(text: string, bg = '#c1121f', fg = '#ffd166'): THREE.CanvasTexture {
  const [c, ctx] = makeCanvas(256, 512);
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, 256, 512);
  ctx.strokeStyle = fg;
  ctx.lineWidth = 8;
  ctx.strokeRect(12, 12, 232, 488);
  ctx.fillStyle = fg;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  const chars = Array.from(text);
  const fs = Math.min(150, 420 / Math.max(1, chars.length));
  ctx.font = `bold ${fs}px "Segoe UI", Arial, sans-serif`;
  chars.forEach((ch, i) => {
    ctx.fillText(ch, 128, 256 + (i - (chars.length - 1) / 2) * fs * 1.05, 210);
  });
  return finalizeTexture(c, 1, 1);
}

export function createBannerTexture(text: string, bg = '#c1121f', fg = '#ffd166'): THREE.CanvasTexture {
  const [c, ctx] = makeCanvas(1024, 256);
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, 1024, 256);
  ctx.strokeStyle = fg;
  ctx.lineWidth = 12;
  ctx.strokeRect(14, 14, 996, 228);
  ctx.fillStyle = fg;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = 'bold 130px "Segoe UI", Arial, sans-serif';
  ctx.fillText(text, 512, 134, 920);
  return finalizeTexture(c, 1, 1);
}

export function createWaterTexture(): THREE.CanvasTexture {
  const [c, ctx] = makeCanvas(256, 256);
  const g = ctx.createLinearGradient(0, 0, 0, 256);
  g.addColorStop(0, '#2a9fd6');
  g.addColorStop(1, '#1b6fa8');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 256, 256);
  ctx.strokeStyle = 'rgba(255,255,255,0.45)';
  ctx.lineWidth = 3;
  for (let y = 10; y < 256; y += 22) {
    ctx.beginPath();
    for (let x = 0; x <= 256; x += 16) ctx.lineTo(x, y + Math.sin(x * 0.1 + y) * 4);
    ctx.stroke();
  }
  return finalizeTexture(c, 4, 4);
}

export function createGrassTexture(): THREE.CanvasTexture {
  const [c, ctx] = makeCanvas(256, 256);
  ctx.fillStyle = '#5fae4f';
  ctx.fillRect(0, 0, 256, 256);
  const r = rng(11);
  for (let i = 0; i < 900; i++) {
    ctx.strokeStyle = r() > 0.5 ? '#4b9a3e' : '#79c860';
    ctx.lineWidth = 2;
    const x = r() * 256;
    const y = r() * 256;
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.lineTo(x + (r() - 0.5) * 4, y - 8 - r() * 6);
    ctx.stroke();
  }
  return finalizeTexture(c, 6, 6);
}

export function createTileFloorTexture(a = '#e9c46a', b = '#d4a84f'): THREE.CanvasTexture {
  const [c, ctx] = makeCanvas(256, 256);
  for (let y = 0; y < 256; y += 64) {
    for (let x = 0; x < 256; x += 64) {
      ctx.fillStyle = ((x + y) / 64) % 2 === 0 ? a : b;
      ctx.fillRect(x, y, 64, 64);
      ctx.strokeStyle = 'rgba(0,0,0,0.15)';
      ctx.strokeRect(x + 1, y + 1, 62, 62);
      ctx.strokeStyle = 'rgba(255,255,255,0.25)';
      ctx.beginPath();
      ctx.moveTo(x + 32, y + 8);
      ctx.lineTo(x + 56, y + 32);
      ctx.lineTo(x + 32, y + 56);
      ctx.lineTo(x + 8, y + 32);
      ctx.closePath();
      ctx.stroke();
    }
  }
  return finalizeTexture(c, 6, 6);
}

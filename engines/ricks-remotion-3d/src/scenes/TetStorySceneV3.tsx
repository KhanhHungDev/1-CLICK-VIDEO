import React, { Suspense, useMemo } from 'react';
import * as THREE from 'three';
import {
  AbsoluteFill,
  Audio,
  Easing,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import { ThreeCanvas } from '@remotion/three';
import { useThree } from '@react-three/fiber';
import { DynamicStickman2D } from '../components/DynamicStickman2D';
import {
  BanhChung,
  BanhGiay,
  Backdrop,
  Bamboo,
  BlossomTree,
  Boat,
  Floor,
  FlowerPot,
  FruitTray,
  Halo,
  Haystack,
  Hut,
  Lantern,
  LanternString,
  LeafyTree,
  Mortar,
  Pillar,
  RiceSack,
  Rock,
  Sparkles,
  Stove,
  Table,
  Throne,
  TiledRoof,
  Wall,
  WindowFrame,
} from '../components/TetProps';
import {
  createBackdrop,
  createBannerTexture,
  createCalligraphyTexture,
  createGrassTexture,
  createLacquerTexture,
  createPavementTexture,
  createRoofTileTexture,
  createThatchTexture,
  createTileFloorTexture,
  createWallTexture,
  createWaterTexture,
  createWoodTexture,
  createAwningTexture,
} from '../utils/proceduralTextures';
import timing from '../data/timing_v4.json';

type V3 = [number, number, number];
const SCENES = timing.scenes;
const CAPTIONS = timing.captions;
const CUES = timing.cues as Record<string, Record<string, number>>;
const MOUTH = timing.mouth as number[];
const easeOut = Easing.out(Easing.cubic);
const clamp01 = (x: number) => Math.max(0, Math.min(1, x));
const seg = (p: number, a: number, b: number) => clamp01((p - a) / (b - a));
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
const lerp3 = (a: V3, b: V3, t: number): V3 => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];

/* ================= CAMERA ================= */
type Shot = { at: number; from: V3; to: V3; lookFrom: V3; lookTo: V3; fov?: number };

const CameraDirector: React.FC<{ shots: Shot[]; p: number; shake?: number }> = ({ shots, p, shake = 0 }) => {
  const { camera } = useThree();
  const frame = useCurrentFrame();
  let i = 0;
  for (let k = 0; k < shots.length; k++) if (p >= shots[k].at) i = k;
  const s = shots[i];
  const end = i + 1 < shots.length ? shots[i + 1].at : 1;
  const t = clamp01((p - s.at) / Math.max(0.001, end - s.at));
  // vào nhanh – dừng êm, nhưng vẫn trôi nhẹ đến cuối cảnh (không bao giờ đứng im)
  const e = easeOut(t) * 0.85 + t * 0.15;
  const pos = lerp3(s.from, s.to, e);
  const look = lerp3(s.lookFrom, s.lookTo, e);
  const dx = Math.sin(frame * 0.045) * 0.03 + Math.sin(frame * 1.9) * shake;
  const dy = Math.cos(frame * 0.037) * 0.02 + Math.cos(frame * 2.3) * shake;
  camera.position.set(pos[0] + dx, pos[1] + dy, pos[2]);
  const cam = camera as THREE.PerspectiveCamera;
  const fov = s.fov ?? 50;
  if (Math.abs(cam.fov - fov) > 0.01) {
    cam.fov = fov;
    cam.updateProjectionMatrix();
  }
  camera.lookAt(look[0], look[1], look[2]);
  return null;
};

/* ================= ÁNH SÁNG ================= */
const Lights: React.FC<{
  sky: string;
  ground: string;
  hemi?: number;
  keyColor: string;
  keyPos: V3;
  keyInt?: number;
  fill?: string;
  fillPos?: V3;
  fillInt?: number;
}> = ({ sky, ground, hemi = 1.1, keyColor, keyPos, keyInt = 1.8, fill, fillPos = [2, 2, 2], fillInt = 2 }) => (
  <>
    <hemisphereLight args={[sky, ground, hemi]} />
    <directionalLight
      position={keyPos}
      intensity={keyInt}
      color={keyColor}
      castShadow
      shadow-mapSize-width={2048}
      shadow-mapSize-height={2048}
      shadow-camera-left={-5}
      shadow-camera-right={5}
      shadow-camera-top={5}
      shadow-camera-bottom={-5}
      shadow-camera-near={0.5}
      shadow-camera-far={30}
      shadow-bias={-0.0005}
    />
    {fill && <pointLight position={fillPos} intensity={fillInt} distance={10} color={fill} />}
  </>
);

type Tex = ReturnType<typeof useTextures>;
function useTextures() {
  return useMemo(() => {
    const t = {
      sunrise: createBackdrop({
        stops: [
          [0, '#5b8fe0'],
          [0.42, '#ff9e7a'],
          [0.66, '#ffd27f'],
          [1, '#ffe9b5'],
        ],
        sun: { x: 560, y: 860, r: 85, color: '#fff2c2' },
        mountains: ['#9b86cf', '#7a68b0'],
        fields: true,
        seed: 3,
      }),
      day: createBackdrop({
        stops: [
          [0, '#5fb6f2'],
          [0.6, '#bfe6ff'],
          [1, '#eaf7d8'],
        ],
        clouds: true,
        mountains: ['#86c48a', '#5e9c5d'],
        fields: true,
        seed: 5,
      }),
      night: createBackdrop({
        stops: [
          [0, '#0d1f5c'],
          [0.6, '#2b4a8f'],
          [1, '#6c80c9'],
        ],
        stars: true,
        sun: { x: 760, y: 280, r: 60, color: '#fff7d6' },
        mountains: ['#1d2b5a'],
        seed: 8,
      }),
      sea: createBackdrop({
        stops: [
          [0, '#3fa7f5'],
          [0.65, '#b8e4ff'],
          [1, '#ffe8c2'],
        ],
        clouds: true,
        sea: '#1f8fd1',
        sun: { x: 260, y: 520, r: 60, color: '#fff6d1' },
        seed: 12,
      }),
      forest: createBackdrop({
        stops: [
          [0, '#8fd3ff'],
          [0.55, '#d5f2ff'],
          [1, '#cdeac0'],
        ],
        mountains: ['#5f9e64', '#3f7d4a', '#2f6a3c'],
        seed: 15,
      }),
      evening: createBackdrop({
        stops: [
          [0, '#2b2d7e'],
          [0.5, '#d2477e'],
          [1, '#ffb26b'],
        ],
        fireworks: true,
        city: '#4b2e6b',
        seed: 21,
      }),
      fireworks: createBackdrop({
        stops: [
          [0, '#1b1f5e'],
          [1, '#5b3c8c'],
        ],
        fireworks: true,
        stars: true,
        seed: 31,
      }),
      wood: createWoodTexture('#b07a48', '#8a5a2f'),
      woodDark: createWoodTexture('#7a4f2c', '#5c3a1e'),
      woodTable: createWoodTexture('#c48a54', '#9a6634'),
      grass: createGrassTexture(),
      pavement: createPavementTexture(),
      tileGold: createTileFloorTexture('#f2c14e', '#d9a43a'),
      tileWarm: createTileFloorTexture('#f6d7a7', '#e8c18c'),
      tileBrick: createTileFloorTexture('#de8a5e', '#c9734a'),
      wallWarm: createWallTexture('#ffe2b8', '#f7cf9a'),
      wallKitchen: createWallTexture('#e8b07a', '#d99c62'),
      wallShop1: createWallTexture('#ffd6a5', '#fbc68a'),
      wallShop2: createWallTexture('#bde0fe', '#a2d2ff'),
      lacquer: createLacquerTexture('#b5121b', '#f4c430'),
      lacquerDark: createLacquerTexture('#8c1016', '#e0b030'),
      roof: createRoofTileTexture('#c0392b'),
      thatch: createThatchTexture(),
      water: createWaterTexture(),
      awning: createAwningTexture(),
      bannerXuan: createBannerTexture('MỪNG XUÂN'),
      bannerVua: createBannerTexture('VUA HÙNG', '#7a0f14', '#ffd166'),
      bannerTet: createBannerTexture('CHÚC MỪNG NĂM MỚI'),
      bannerCho: createBannerTexture('CHỢ HOA TẾT', '#2a9d8f', '#fff3b0'),
      phuc: createCalligraphyTexture('PHÚC'),
      loc: createCalligraphyTexture('LỘC'),
      tho: createCalligraphyTexture('THỌ'),
      tet: createCalligraphyTexture('TẾT'),
    };
    return t;
  }, []);
}

type SP = { lf: number; p: number; T: Tex; dur: number; cue: (name: string, fallback: number) => number; mouth: number };

const ADULT = 1.9;
const KID = 1.45;

/* ================= S01: CỔNG LÀNG BÌNH MINH ================= */
const S01: React.FC<SP> = ({ lf, p, T, cue }) => {
  const cS = cue('stretch', 0.55);
  const cW = cue('wave', 0.75);
  const walkT = seg(p, 0, cS);
  const walking = p < cS;
  const stretch = easeOut(seg(p, cS, cS + 0.14));
  const waving = p >= cW;
  return (
    <>
      <Lights sky="#ffe2bd" ground="#7aa35a" hemi={1.15} keyColor="#ffd08a" keyPos={[-3, 4, 4]} keyInt={2} fill="#ff9e7a" fillPos={[2, 2.5, 2]} />
      <fog attach="fog" args={['#ffd3a3', 7, 18]} />
      <CameraDirector
        p={p}
        shots={[{ at: 0, from: [0, 2.8, 5.6], to: [0.15, 1.25, 3.1], lookFrom: [0, 1.8, -2], lookTo: [0, 0.95, 0] }]}
      />
      <Backdrop map={T.sunrise} />
      <Floor map={T.grass} size={60} />
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.004, -1]} receiveShadow>
        <planeGeometry args={[1.6, 12]} />
        <meshStandardMaterial color="#d9a86c" roughness={1} />
      </mesh>
      {/* Cổng làng */}
      <Pillar position={[-1.15, 0, -2.2]} h={2.6} map={T.lacquer} />
      <Pillar position={[1.15, 0, -2.2]} h={2.6} map={T.lacquer} />
      <TiledRoof position={[0, 2.8, -2.2]} w={3.2} d={1.2} map={T.roof} />
      <mesh position={[0, 2.35, -2.12]}>
        <planeGeometry args={[1.8, 0.45]} />
        <meshStandardMaterial map={T.bannerXuan} emissive="#ffb703" emissiveIntensity={0.2} />
      </mesh>
      <Lantern position={[-0.75, 2.25, -2.0]} phase={0} />
      <Lantern position={[0.75, 2.25, -2.0]} phase={1.5} />
      <Bamboo position={[-2.3, 0, -1.8]} count={7} seed={2} />
      <Bamboo position={[2.4, 0, -2.0]} count={6} seed={4} />
      <BlossomTree position={[-1.55, 0, -0.5]} color="#ff8fab" seed={6} scale={0.95} />
      <Haystack position={[1.75, 0, -0.9]} scale={0.9} />
      <Rock position={[1.2, 0.08, 0.3]} scale={0.6} />
      <LeafyTree position={[3.0, 0, -4]} seed={9} />
      <LeafyTree position={[-3.2, 0, -4.5]} seed={10} />
      {/* Nhân vật */}
      <DynamicStickman2D
        position={[lerp(-1.3, -0.35, walkT), 0, 0.25]}
        scale={ADULT}
        hat="nonla"
        costume="tunic"
        shirtColor="#9c5a2b"
        pantsColor="#3d405b"
        trimColor="#f2cc8f"
        walkPhase={walking ? lf * 0.38 : undefined}
        expression={walking ? 'default' : 'happy'}
        mouthShape={walking ? 'flat' : 'grin'}
        rightShoulderAngle={lerp(1.2, -1.35, stretch)}
        rightElbowAngle={lerp(0.3, -0.2, stretch)}
        leftShoulderAngle={lerp(1.9, -1.8, stretch)}
        leftElbowAngle={lerp(-0.3, 0.2, stretch)}
        bodyLean={walking ? 0.06 : -0.05 * stretch}
        seed={1}
      />
      <DynamicStickman2D
        position={[0.62, 0, 0.0]}
        scale={ADULT}
        costume="aodai"
        hairStyle="long"
        shirtColor="#e63946"
        pantsColor="#ffffff"
        trimColor="#ffd166"
        expression="happy"
        mouthShape={waving ? 'grin' : 'smile'}
        facing={-1}
        rightShoulderAngle={waving ? -1.0 : 1.2}
        rightElbowAngle={waving ? -0.5 + Math.sin(lf * 0.35) * 0.45 : 0.3}
        seed={2}
      />
    </>
  );
};

/* ================= S02: MÂM CỖ TẾT ================= */
const S02: React.FC<SP> = ({ lf, p, T, cue }) => {
  const cP = cue('point', 0.3);
  const cH = cue('happy', 0.6);
  const pointing = p >= cP;
  const react = p >= cH;
  const hop = react ? Math.max(0, Math.sin(seg(p, cH, cH + 0.13) * Math.PI)) * 0.18 : 0;
  return (
    <>
      <Lights sky="#fff1d6" ground="#b5651d" hemi={1.1} keyColor="#ffd59a" keyPos={[2, 4, 3]} keyInt={1.6} fill="#ff7b54" fillPos={[-1.2, 2.2, 0.8]} fillInt={2.2} />
      <fog attach="fog" args={['#f7cf9a', 6, 14]} />
      <CameraDirector
        p={p}
        shots={[{ at: 0, from: [-0.45, 1.55, 3.7], to: [-0.1, 1.15, 2.45], lookFrom: [-0.05, 1.05, -0.5], lookTo: [0.0, 0.95, -0.4] }]}
      />
      <Floor map={T.tileWarm} />
      <Wall position={[0, 2, -1.6]} w={9} h={4.5} map={T.wallWarm} />
      <Wall position={[-2.2, 2, 0]} w={6} h={4.5} map={T.wallWarm} rotY={Math.PI / 2} />
      <mesh position={[0, 0.15, -1.58]}>
        <boxGeometry args={[9, 0.3, 0.04]} />
        <meshStandardMaterial color="#8a5a2f" />
      </mesh>
      <mesh position={[0.35, 2.05, -1.57]}>
        <planeGeometry args={[0.6, 1.2]} />
        <meshStandardMaterial map={T.phuc} />
      </mesh>
      <mesh position={[-0.45, 1.95, -1.57]}>
        <planeGeometry args={[0.38, 0.85]} />
        <meshStandardMaterial map={T.loc} />
      </mesh>
      <mesh position={[1.15, 1.95, -1.57]}>
        <planeGeometry args={[0.38, 0.85]} />
        <meshStandardMaterial map={T.tho} />
      </mesh>
      <Table position={[0.35, 0, -0.75]} w={1.6} d={0.6} h={0.8} map={T.woodTable} />
      <mesh position={[0.35, 0.835, -0.75]}>
        <boxGeometry args={[1.5, 0.01, 0.5]} />
        <meshStandardMaterial color="#c1121f" />
      </mesh>
      <BanhChung position={[0.0, 0.84, -0.7]} size={0.3} rotY={0.3} />
      <BanhGiay position={[0.45, 0.84, -0.62]} size={0.13} />
      <FruitTray position={[0.85, 0.84, -0.8]} />
      <FlowerPot position={[-1.4, 0, -1.0]} color="#ff8fab" scale={1.6} seed={3} />
      <FlowerPot position={[1.7, 0, -1.0]} color="#ffd60a" scale={1.6} seed={4} />
      <Lantern position={[-0.9, 2.7, -0.9]} phase={0.5} />
      <Lantern position={[1.4, 2.7, -0.9]} phase={2} />
      <Sparkles center={[0.3, 1.0, -0.6]} radius={0.5} count={10} />
      <DynamicStickman2D
        position={[-0.42, 0, 0.2]}
        scale={KID}
        shirtColor="#ffb703"
        pantsColor="#1d3557"
        expression={react ? 'happy' : pointing ? 'surprised' : 'default'}
        mouthShape={react ? 'grin' : pointing ? 'o' : 'flat'}
        jumpY={hop}
        rightShoulderAngle={react ? -0.3 + Math.sin(lf * 0.3) * 0.1 : pointing ? 0.15 : 1.2}
        rightElbowAngle={react ? -0.6 : pointing ? 0 : 0.3}
        leftShoulderAngle={react ? -1.8 : 1.9}
        lookX={0.9}
        seed={3}
      />
      <DynamicStickman2D
        position={[-1.15, 0, -0.35]}
        scale={ADULT}
        costume="aodai"
        hairStyle="long"
        shirtColor="#2a9d8f"
        pantsColor="#ffffff"
        trimColor="#ffd166"
        expression="happy"
        mouthShape="smile"
        rightShoulderAngle={0.9}
        rightElbowAngle={-1.6}
        lookX={0.6}
        headTilt={0.06 * Math.sin(lf * 0.08)}
        seed={4}
      />
    </>
  );
};

/* ================= CUNG ĐIỆN (dùng chung S03/S09/S10) ================= */
const PalaceSet: React.FC<{ T: Tex; throneX?: number; glow?: boolean }> = ({ T, throneX = 0, glow = false }) => (
  <>
    <Floor map={T.tileGold} />
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[throneX * 0.5, 0.005, -0.5]} receiveShadow>
      <planeGeometry args={[1.1, 6]} />
      <meshStandardMaterial color="#c1121f" roughness={0.9} />
    </mesh>
    <Wall position={[0, 2.4, -3.2]} w={10} h={5} map={T.lacquerDark} />
    <mesh position={[0, 3.3, -3.1]}>
      <planeGeometry args={[2.4, 0.6]} />
      <meshStandardMaterial map={T.bannerVua} emissive="#ffd166" emissiveIntensity={glow ? 0.6 : 0.15} />
    </mesh>
    <mesh position={[0, 4.6, -1]}>
      <boxGeometry args={[10, 0.3, 6]} />
      <meshStandardMaterial color="#6b0f13" />
    </mesh>
    {[-2.2, -1.1, 0, 1.1, 2.2].map((x) => (
      <mesh key={x} position={[x, 4.4, -1]}>
        <boxGeometry args={[0.18, 0.2, 6]} />
        <meshStandardMaterial color="#f4c430" metalness={0.3} />
      </mesh>
    ))}
    <Pillar position={[-1.6, 0, -2.2]} h={4.4} map={T.lacquer} />
    <Pillar position={[1.6, 0, -2.2]} h={4.4} map={T.lacquer} />
    <Pillar position={[-1.9, 0, 0.4]} h={4.4} map={T.lacquer} />
    <Pillar position={[1.9, 0, 0.4]} h={4.4} map={T.lacquer} />
    <Throne position={[throneX, 0, -2.5]} />
    <Lantern position={[-1.0, 3.0, -2.2]} color="#f4a300" phase={0.3} />
    <Lantern position={[1.0, 3.0, -2.2]} color="#f4a300" phase={1.7} />
    <Lantern position={[-1.6, 3.2, -0.6]} phase={2.2} />
    <Lantern position={[1.6, 3.2, -0.6]} phase={0.9} />
  </>
);

const King: React.FC<{ position: V3; facing?: 1 | -1; expression?: any; mouth?: any; speaking?: boolean; mouthOpen?: number; arm?: number; elbow?: number; lf: number }> = ({
  position,
  facing = 1,
  expression = 'determined',
  mouth = 'flat',
  speaking = false,
  mouthOpen,
  arm = 1.0,
  elbow = 0.2,
  lf,
}) => (
  <DynamicStickman2D
    position={position}
    scale={ADULT}
    hat="crown"
    costume="robe"
    shirtColor="#f4c430"
    pantsColor="#7a0f14"
    trimColor="#c1121f"
    hairColor="#d9d9d9"
    mustache
    expression={expression}
    mouthShape={mouth}
    isSpeaking={speaking}
    mouthOpen={mouthOpen}
    facing={facing}
    rightShoulderAngle={arm}
    rightElbowAngle={elbow}
    headTilt={Math.sin(lf * 0.05) * 0.04}
    seed={7}
  />
);

/* ================= S03: VUA HÙNG RA LỆNH ================= */
const S03: React.FC<SP> = ({ lf, p, T, cue, mouth }) => {
  const cO = cue('order', 0.5);
  const cR = cue('react', 0.8);
  const order = p >= cO && p < cR;
  const reacted = p >= cR;
  return (
    <>
      <Lights sky="#ffd59a" ground="#7a0f14" hemi={1.05} keyColor="#ffcc80" keyPos={[1.5, 5, 3]} keyInt={1.8} fill="#ffb347" fillPos={[0, 2.5, -1]} fillInt={3} />
      <fog attach="fog" args={['#7a2a1a', 8, 18]} />
      <CameraDirector
        p={p}
        shots={[
          { at: 0, from: [0, 0.75, 4.4], to: [0, 0.9, 3.4], lookFrom: [0, 1.5, -2.2], lookTo: [0, 1.35, -2.0] },
          { at: cO, from: [0.25, 1.55, -0.55], to: [0.1, 1.55, -0.9], lookFrom: [0, 1.5, -2.3], lookTo: [0, 1.5, -2.3], fov: 48 },
          { at: cR, from: [0, 1.2, 3.0], to: [0, 1.25, 2.6], lookFrom: [0, 1.1, -1.0], lookTo: [0, 1.1, -1.0] },
        ]}
      />
      <PalaceSet T={T} />
      <King
        position={[0, 0.5, -2.25]}
        lf={lf}
        speaking={order}
        mouthOpen={mouth}
        expression={order ? 'determined' : 'default'}
        arm={order ? -0.45 + Math.sin(lf * 0.12) * 0.15 : 1.1}
        elbow={order ? -0.3 : 0.2}
      />
      {[
        { x: -1.0, z: -0.8, f: 1 as const, c: '#3a86ff', e: 'happy', m: 'grin' },
        { x: -0.5, z: 0.1, f: 1 as const, c: '#8338ec', e: 'determined', m: 'flat' },
        { x: 1.0, z: -0.6, f: -1 as const, c: '#2a9d8f', e: 'skeptical', m: 'flat' },
      ].map((pr, i) => (
        <DynamicStickman2D
          key={i}
          position={[pr.x, 0, pr.z]}
          scale={ADULT}
          hat="topknot"
          costume="robe"
          shirtColor={pr.c}
          trimColor="#ffd166"
          facing={pr.f}
          kneeBend={0.7}
          bodyLean={0.1}
          expression={(reacted ? pr.e : 'default') as any}
          mouthShape={(reacted ? pr.m : 'flat') as any}
          rightShoulderAngle={0.7}
          rightElbowAngle={-1.4}
          lookX={0.8}
          seed={10 + i}
        />
      ))}
    </>
  );
};

/* ================= S04: LÊN RỪNG / XUỐNG BIỂN ================= */
const S04: React.FC<SP> = ({ lf, p, T, cue }) => {
  const cSea = cue('sea', 0.5);
  const forest = p < cSea;
  const t = forest ? seg(p, 0, cSea) : seg(p, cSea, 1);
  const water = T.water;
  water.offset.set(lf * 0.002, lf * 0.004);
  return (
    <>
      <Lights
        sky={forest ? '#d6f5c9' : '#c9ecff'}
        ground={forest ? '#3f7d4a' : '#e0c48a'}
        hemi={1.15}
        keyColor="#fff1c9"
        keyPos={[-2.5, 5, 3.5]}
        keyInt={2}
        fill={forest ? '#9be15d' : '#ffd29a'}
        fillPos={[2, 2, 2]}
      />
      <fog attach="fog" args={[forest ? '#bfe3b4' : '#cdeeff', 6, 16]} />
      <CameraDirector
        p={p}
        shots={[
          { at: 0, from: [-0.9, 1.3, 3.0], to: [0.2, 1.2, 2.7], lookFrom: [-0.7, 1.0, 0], lookTo: [0.2, 1.0, 0] },
          { at: cSea, from: [0.3, 1.35, 3.3], to: [0.05, 1.2, 2.4], lookFrom: [0, 1.0, -0.5], lookTo: [0, 1.05, -0.3] },
        ]}
      />
      {forest ? (
        <>
          <Backdrop map={T.forest} />
          <Floor map={T.grass} size={60} />
          {[
            [-2.0, -1.5, 1],
            [-1.2, -2.6, 2],
            [0.4, -2.2, 3],
            [1.6, -1.3, 4],
            [2.4, -2.8, 5],
            [-2.6, -3.4, 6],
            [1.0, -4.0, 7],
            [-0.6, -4.5, 8],
          ].map(([x, z, s]) => (
            <LeafyTree key={s} position={[x, 0, z]} seed={s} scale={0.9 + (s % 3) * 0.15} color={s % 2 ? '#2f7d42' : '#3f9a52'} />
          ))}
          <Bamboo position={[-1.7, 0, -0.6]} count={4} seed={11} height={2.6} />
          <Rock position={[1.0, 0.1, -0.3]} scale={0.8} />
          <Rock position={[-0.9, 0.08, 0.5]} scale={0.5} />
          <DynamicStickman2D
            position={[lerp(-1.0, 0.25, t), 0, 0.2]}
            scale={ADULT}
            hat="topknot"
            costume="tunic"
            shirtColor="#3a86ff"
            pantsColor="#1d3557"
            trimColor="#ffd166"
            holdItem="spear"
            walkPhase={lf * 0.42}
            expression="determined"
            rightShoulderAngle={0.6}
            rightElbowAngle={-1.5}
            bodyLean={0.08}
            seed={20}
          />
          <DynamicStickman2D
            position={[lerp(-1.8, -0.7, t), 0, -0.7]}
            scale={ADULT}
            hat="topknot"
            costume="tunic"
            shirtColor="#e76f51"
            pantsColor="#264653"
            holdItem="spear"
            walkPhase={lf * 0.42 + 1.4}
            expression="skeptical"
            rightShoulderAngle={0.6}
            rightElbowAngle={-1.5}
            seed={21}
          />
        </>
      ) : (
        <>
          <Backdrop map={T.sea} />
          <Floor color="#f2d49b" size={60} />
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.01, -6]}>
            <planeGeometry args={[40, 10]} />
            <meshStandardMaterial map={water} roughness={0.25} metalness={0.1} />
          </mesh>
          <Boat position={[1.1, 0.12, -2.4]} rotY={0.4} />
          <Rock position={[-1.4, 0.1, -0.8]} scale={1.1} color="#a1887f" />
          <Rock position={[-1.9, 0.1, -1.5]} scale={0.8} color="#8d6e63" />
          <LeafyTree position={[-2.2, 0, -2.2]} seed={14} color="#43aa8b" />
          <DynamicStickman2D
            position={[0.0, 0, 0.1]}
            scale={ADULT}
            hat="topknot"
            costume="tunic"
            shirtColor="#8338ec"
            pantsColor="#3a0ca3"
            holdItem="pearl"
            expression="happy"
            mouthShape="grin"
            jumpY={Math.max(0, Math.sin(seg(t, 0.1, 0.4) * Math.PI)) * 0.2}
            rightShoulderAngle={-1.25}
            rightElbowAngle={-0.15}
            seed={22}
          />
          <Sparkles center={[0.35, 1.35, 0.1]} radius={0.35} count={10} color="#ffffff" />
          <DynamicStickman2D
            position={[0.95, 0, -0.6]}
            scale={ADULT}
            hat="topknot"
            costume="tunic"
            shirtColor="#06d6a0"
            pantsColor="#073b4c"
            holdItem="basket"
            facing={-1}
            expression="worried"
            sweat
            rightShoulderAngle={0.9}
            rightElbowAngle={-1.4}
            seed={23}
          />
        </>
      )}
    </>
  );
};

/* ================= S05: LANG LIÊU NGHÈO KHÓ ================= */
const S05: React.FC<SP> = ({ lf, p, T, cue }) => {
  const cWr = cue('worried', 0.45);
  const sigh = seg(p, cWr, cWr + 0.25);
  return (
    <>
      <Lights sky="#e6f6ff" ground="#8a6a3f" hemi={1.15} keyColor="#ffe7b0" keyPos={[-3, 5, 3]} keyInt={1.9} fill="#ffcf8a" fillPos={[1.5, 2, 2]} />
      <fog attach="fog" args={['#dff1ff', 7, 18]} />
      <CameraDirector
        p={p}
        shots={[{ at: 0, from: [-0.9, 1.6, 3.7], to: [-0.05, 1.12, 1.85], lookFrom: [0, 1.0, -0.8], lookTo: [-0.15, 1.0, 0] }]}
      />
      <Backdrop map={T.day} />
      <Floor map={T.grass} size={60} />
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.004, -0.6]} receiveShadow>
        <circleGeometry args={[2.6, 40]} />
        <meshStandardMaterial color="#d2a679" roughness={1} />
      </mesh>
      <Hut position={[0.3, 0, -2.7]} wallMap={T.woodDark} roofMap={T.thatch} />
      <RiceSack position={[1.15, 0, -1.0]} />
      <RiceSack position={[1.5, 0, -1.35]} scale={0.9} />
      <RiceSack position={[0.95, 0, -1.45]} scale={0.8} />
      <Haystack position={[-1.7, 0, -1.8]} />
      <Bamboo position={[-2.4, 0, -2.6]} count={6} seed={7} />
      {[-2.0, -1.6, -1.2, -0.8].map((x) => (
        <mesh key={x} position={[x, 0.3, -1.5]} castShadow>
          <boxGeometry args={[0.06, 0.6, 0.06]} />
          <meshStandardMaterial color="#8a5a2f" />
        </mesh>
      ))}
      <mesh position={[-1.4, 0.45, -1.5]}>
        <boxGeometry args={[1.3, 0.05, 0.04]} />
        <meshStandardMaterial color="#8a5a2f" />
      </mesh>
      <DynamicStickman2D
        position={[-0.2, 0, 0.15]}
        scale={ADULT}
        costume="tunic"
        shirtColor="#a0522d"
        pantsColor="#5c4033"
        trimColor="#e9d8a6"
        holdItem="basket"
        expression={p < cWr ? 'default' : 'worried'}
        mouthShape={p < cWr ? 'flat' : 'frown'}
        sweat={p > cWr + 0.08}
        headTilt={0.12 * sigh}
        bodyLean={0.05 * sigh}
        lookX={0.7}
        rightShoulderAngle={0.95}
        rightElbowAngle={-1.45 + Math.sin(lf * 0.1) * 0.05}
        seed={30}
      />
    </>
  );
};

/* ================= S06: GIẤC MƠ GẶP THẦN ================= */
const S06: React.FC<SP> = ({ lf, p, T, dur, cue, mouth }) => {
  const cD = cue('deity', 0.3);
  const cWk = cue('wake', 0.5);
  const wake = p >= cWk;
  const appear = spring({ frame: lf - Math.round(cD * dur), fps: 30, config: { damping: 12, stiffness: 90 } });
  const floatY = Math.sin(lf * 0.08) * 0.06;
  return (
    <>
      <Lights sky="#8fb3ff" ground="#1d2d50" hemi={0.85} keyColor="#a9c4ff" keyPos={[2, 5, 3]} keyInt={0.9} fill="#ffd27a" fillPos={[0.7, 1.8, -0.4]} fillInt={3.5} />
      <fog attach="fog" args={['#1d2d50', 6, 15]} />
      <CameraDirector
        p={p}
        shots={[
          { at: 0, from: [-0.1, 2.1, 2.5], to: [-0.05, 1.8, 2.1], lookFrom: [0.0, 0.45, -0.2], lookTo: [0.05, 0.55, -0.2] },
          { at: cWk, from: [-0.05, 1.2, 2.5], to: [0.1, 1.2, 2.05], lookFrom: [0.15, 1.15, -0.3], lookTo: [0.2, 1.2, -0.4] },
        ]}
      />
      <Backdrop map={T.night} />
      <Floor map={T.woodDark} />
      <Wall position={[-1.8, 1.6, -1.6]} w={2.2} h={3.2} map={T.woodDark} />
      <WindowFrame position={[0.6, 1.7, -1.55]} w={1.2} h={1.0} map={T.night} />
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[-0.3, 0.01, 0]} receiveShadow>
        <planeGeometry args={[1.6, 0.8]} />
        <meshStandardMaterial color="#d9b77a" roughness={1} />
      </mesh>
      <mesh position={[-1.25, 0.12, -0.4]}>
        <cylinderGeometry args={[0.08, 0.1, 0.24, 12]} />
        <meshStandardMaterial color="#b5542f" />
      </mesh>
      <mesh position={[-1.25, 0.3, -0.4]}>
        <coneGeometry args={[0.04, 0.12, 8]} />
        <meshStandardMaterial color="#ffb703" emissive="#ff8c00" emissiveIntensity={2.5} />
      </mesh>
      {/* Thần hiện ra */}
      <group position={[0.7, 0.45 + floatY, -0.6]} scale={appear}>
        <Halo position={[0, 1.05, -0.08]} size={0.45} />
        <DynamicStickman2D
          position={[0, 0, 0]}
          scale={ADULT}
          costume="robe"
          shirtColor="#fdfcf5"
          trimColor="#f4c430"
          hairColor="#e6e6e6"
          hat="topknot"
          mustache
          facing={-1}
          expression="happy"
          isSpeaking={wake}
          mouthOpen={mouth}
          rightShoulderAngle={-0.6}
          rightElbowAngle={-0.5 + Math.sin(lf * 0.1) * 0.2}
          seed={40}
        />
      </group>
      <Sparkles center={[0.7, 1.2, -0.6]} radius={0.8} count={24} color="#fff3b0" />
      {/* Lang Liêu: nằm ngủ -> bật dậy */}
      {!wake ? (
        <group position={[0.4, 0.2, 0.05]} rotation={[0, 0, Math.PI / 2]}>
          <DynamicStickman2D
            position={[0, 0, 0]}
            scale={ADULT}
            costume="tunic"
            shirtColor="#a0522d"
            pantsColor="#5c4033"
            trimColor="#e9d8a6"
            expression="sleepy"
            mouthShape="o"
            rightShoulderAngle={1.4}
            leftShoulderAngle={1.7}
            seed={30}
          />
        </group>
      ) : (
        <DynamicStickman2D
          position={[-0.22, 0, 0.1]}
          scale={ADULT}
          costume="tunic"
          shirtColor="#a0522d"
          pantsColor="#5c4033"
          trimColor="#e9d8a6"
          expression="surprised"
          mouthShape="o"
          kneeBend={0.85}
          bodyLean={-0.08}
          headTilt={-0.1}
          lookX={1}
          jumpY={Math.max(0, Math.sin(seg(p, cWk, cWk + 0.1) * Math.PI)) * 0.12}
          rightShoulderAngle={-0.9}
          rightElbowAngle={-0.6}
          leftShoulderAngle={-2.0}
          seed={30}
        />
      )}
    </>
  );
};

/* ================= S07: GÓI BÁNH CHƯNG ================= */
const S07: React.FC<SP> = ({ lf, p, T, cue }) => {
  const cDn = cue('done', 0.6);
  const done = p > cDn;
  const n = done ? 3 : Math.min(2, Math.floor((p / Math.max(0.05, cDn)) * 2.5));
  return (
    <>
      <Lights sky="#fff0d6" ground="#8a5a2f" hemi={1.1} keyColor="#ffe1a8" keyPos={[1.5, 4.5, 3]} keyInt={1.6} fill="#ff8c42" fillPos={[-1.4, 1.2, -0.4]} fillInt={2.5} />
      <fog attach="fog" args={['#f2c38f', 6, 14]} />
      <CameraDirector
        p={p}
        shots={[{ at: 0, from: [0.3, 2.4, 2.7], to: [0.05, 1.4, 2.3], lookFrom: [0.1, 0.85, -0.35], lookTo: [0.0, 1.0, -0.2] }]}
      />
      <Floor map={T.wood} />
      <Wall position={[0, 2, -1.8]} w={9} h={4.5} map={T.wallKitchen} />
      <WindowFrame position={[0.9, 1.8, -1.77]} w={1.0} h={0.9} map={T.day} />
      <mesh position={[-0.6, 1.75, -1.7]}>
        <boxGeometry args={[1.1, 0.05, 0.25]} />
        <meshStandardMaterial map={T.woodDark} />
      </mesh>
      {[-0.95, -0.7, -0.45, -0.25].map((x, i) => (
        <mesh key={x} position={[x, 1.9, -1.7]} castShadow>
          <cylinderGeometry args={[0.07, 0.08, 0.22 + (i % 2) * 0.06, 12]} />
          <meshStandardMaterial color={['#e76f51', '#2a9d8f', '#e9c46a', '#264653'][i]} />
        </mesh>
      ))}
      <Table position={[0.25, 0, -0.4]} w={1.6} d={0.8} h={0.78} map={T.woodTable} />
      {[0, 1, 2, 3].map((i) => (
        <mesh key={i} position={[-0.25, 0.82 + i * 0.012, -0.35]} rotation={[-Math.PI / 2, 0, i * 0.4]}>
          <planeGeometry args={[0.42, 0.28]} />
          <meshStandardMaterial color={i % 2 ? '#2d8a47' : '#3fa45a'} side={THREE.DoubleSide} />
        </mesh>
      ))}
      <mesh position={[0.15, 0.85, -0.3]}>
        <cylinderGeometry args={[0.14, 0.1, 0.08, 18]} />
        <meshStandardMaterial color="#5d7fa3" />
      </mesh>
      <mesh position={[0.15, 0.89, -0.3]} scale={[1, 0.4, 1]}>
        <sphereGeometry args={[0.12, 14, 10]} />
        <meshStandardMaterial color="#ffffff" />
      </mesh>
      <mesh position={[0.45, 0.85, -0.5]}>
        <cylinderGeometry args={[0.11, 0.08, 0.07, 18]} />
        <meshStandardMaterial color="#5d7fa3" />
      </mesh>
      <mesh position={[0.45, 0.88, -0.5]} scale={[1, 0.35, 1]}>
        <sphereGeometry args={[0.1, 14, 10]} />
        <meshStandardMaterial color="#f2c94c" />
      </mesh>
      <mesh position={[0.7, 0.85, -0.25]} castShadow>
        <boxGeometry args={[0.18, 0.07, 0.12]} />
        <meshStandardMaterial color="#f4a7a7" />
      </mesh>
      {Array.from({ length: n }, (_, i) => (
        <BanhChung key={i} position={[0.8, 0.81 + i * 0.17, -0.6]} size={0.26} rotY={i * 0.2} />
      ))}
      <Stove position={[-1.5, 0, -1.0]} />
      <DynamicStickman2D
        position={[-0.32, 0, 0.15]}
        scale={ADULT}
        costume="tunic"
        shirtColor="#a0522d"
        pantsColor="#5c4033"
        trimColor="#e9d8a6"
        holdItem="banhchung"
        expression={done ? 'happy' : 'determined'}
        mouthShape={done ? 'grin' : 'flat'}
        bodyLean={done ? -0.02 : 0.17}
        kneeBend={done ? 0 : 0.15}
        lookX={0.8}
        rightShoulderAngle={done ? -0.75 : 0.55 + Math.sin(lf * 0.25) * 0.15}
        rightElbowAngle={done ? -0.5 : -1.1}
        leftShoulderAngle={done ? 1.9 : 0.4 + Math.sin(lf * 0.25 + 1) * 0.15}
        leftElbowAngle={done ? -0.3 : -0.9}
        seed={30}
      />
    </>
  );
};

/* ================= S08: GIÃ BÁNH GIẦY ================= */
const S08: React.FC<SP> = ({ lf, p, T, cue }) => {
  const cCk = cue('cake', 0.6);
  const cyc = (lf % 18) / 18;
  const up = cyc < 0.7 ? easeOut(cyc / 0.7) : 1 - (cyc - 0.7) / 0.3;
  const impact = cyc > 0.92 || cyc < 0.08;
  const puff = (lf % 18) / 18;
  const n = p < cCk ? 1 : Math.min(4, 2 + Math.floor(seg(p, cCk, 1) * 3));
  return (
    <>
      <Lights sky="#ffe8c7" ground="#9c5b3a" hemi={1.15} keyColor="#ffd59a" keyPos={[-2.5, 4.5, 3]} keyInt={1.9} fill="#ffb37a" fillPos={[1.5, 2, 1.5]} />
      <fog attach="fog" args={['#f7d3a6', 6, 15]} />
      <CameraDirector
        p={p}
        shake={impact ? 0.012 : 0}
        shots={[{ at: 0, from: [0.7, 1.3, 2.8], to: [0.3, 1.15, 2.35], lookFrom: [0.05, 0.85, -0.2], lookTo: [0.0, 0.9, -0.2] }]}
      />
      <Backdrop map={T.day} />
      <Floor map={T.tileBrick} />
      <Wall position={[-0.5, 1.5, -1.8]} w={4} h={3} map={T.woodDark} />
      <TiledRoof position={[-0.5, 3.1, -1.6]} w={4.2} d={1.0} map={T.thatch} />
      <Bamboo position={[2.0, 0, -1.8]} count={5} seed={13} />
      <LeafyTree position={[2.4, 0, -3.2]} seed={17} color="#5cb85c" />
      <Mortar position={[0.15, 0, -0.2]} />
      {impact && (
        <group position={[0.15, 0.55, -0.2]}>
          {[0, 1, 2, 3, 4].map((i) => (
            <mesh key={i} position={[Math.cos(i * 1.3) * 0.15 * (1 + puff), 0.05 + puff * 0.1, Math.sin(i * 1.3) * 0.1]}>
              <sphereGeometry args={[0.035, 8, 6]} />
              <meshStandardMaterial color="#ffffff" transparent opacity={0.8} />
            </mesh>
          ))}
        </group>
      )}
      <Table position={[1.0, 0, -0.7]} w={0.8} d={0.5} h={0.5} map={T.woodTable} />
      {Array.from({ length: n }, (_, i) => (
        <BanhGiay key={i} position={[0.78 + (i % 2) * 0.32, 0.53, -0.82 + Math.floor(i / 2) * 0.25]} size={0.1} />
      ))}
      <DynamicStickman2D
        position={[-0.25, 0, 0.0]}
        scale={ADULT}
        costume="tunic"
        shirtColor="#a0522d"
        pantsColor="#5c4033"
        trimColor="#e9d8a6"
        holdItem="pestle"
        expression="determined"
        mouthShape={impact ? 'grin' : 'flat'}
        kneeBend={0.15 + (1 - up) * 0.3}
        bodyLean={0.08 + (1 - up) * 0.1}
        rightShoulderAngle={lerp(0.35, -0.75, up)}
        rightElbowAngle={lerp(-0.6, -0.9, up)}
        leftShoulderAngle={lerp(0.6, -0.4, up)}
        leftElbowAngle={-0.8}
        lookX={0.9}
        sweat={p > 0.5}
        seed={30}
      />
    </>
  );
};

/* ================= S09: DÂNG LỄ ================= */
const S09: React.FC<SP> = ({ lf, p, T, cue }) => {
  const cSu = cue('surprised', 0.45);
  const cHp = cue('happy', 0.7);
  const phase = p < cSu ? 0 : p < cHp ? 1 : 2;
  return (
    <>
      <Lights sky="#ffd59a" ground="#7a0f14" hemi={1.05} keyColor="#ffcc80" keyPos={[1.5, 5, 3]} keyInt={1.8} fill="#ffb347" fillPos={[0.5, 2.5, -0.5]} fillInt={3} />
      <fog attach="fog" args={['#7a2a1a', 8, 18]} />
      <CameraDirector
        p={p}
        shots={[
          { at: 0, from: [-0.3, 1.45, 3.5], to: [-0.05, 1.3, 3.0], lookFrom: [0.2, 1.0, -1.0], lookTo: [0.2, 1.05, -1.0] },
          { at: cSu, from: [0.45, 1.75, 0.35], to: [0.55, 1.68, 0.05], lookFrom: [0.85, 1.55, -1.7], lookTo: [0.85, 1.55, -1.7], fov: 46 },
        ]}
      />
      <PalaceSet T={T} throneX={0.85} />
      {/* mâm cỗ xa hoa của các hoàng tử */}
      <Table position={[-1.2, 0, -1.4]} w={0.9} d={0.5} h={0.6} color="#7a0f14" />
      {[
        [-1.45, '#f4c430'],
        [-1.2, '#e9ecef'],
        [-0.95, '#f4c430'],
      ].map(([x, c], i) => (
        <mesh key={i} position={[x as number, 0.72, -1.4]} castShadow>
          <boxGeometry args={[0.18, 0.18, 0.18]} />
          <meshStandardMaterial color={c as string} metalness={0.6} roughness={0.25} />
        </mesh>
      ))}
      <mesh position={[-1.2, 0.86, -1.45]}>
        <sphereGeometry args={[0.07, 12, 10]} />
        <meshStandardMaterial color="#f1faee" metalness={0.3} roughness={0.2} />
      </mesh>
      <DynamicStickman2D
        position={[-1.55, 0, -2.0]}
        scale={ADULT}
        hat="topknot"
        costume="robe"
        shirtColor="#3a86ff"
        trimColor="#ffd166"
        expression={phase === 2 ? 'worried' : 'happy'}
        mouthShape={phase === 2 ? 'frown' : 'grin'}
        seed={50}
      />
      <King
        position={[0.85, 0.5, -2.3]}
        facing={-1}
        lf={lf}
        expression={phase === 0 ? 'skeptical' : phase === 1 ? 'surprised' : 'happy'}
        mouth={phase === 0 ? 'flat' : phase === 1 ? 'o' : 'grin'}
        arm={phase === 2 ? -0.6 : 1.1}
        elbow={phase === 2 ? -0.4 : 0.2}
      />
      <DynamicStickman2D
        position={[-0.35, 0, -0.5]}
        scale={ADULT}
        costume="tunic"
        shirtColor="#a0522d"
        pantsColor="#5c4033"
        trimColor="#e9d8a6"
        holdItem="tray"
        expression={phase === 2 ? 'happy' : 'default'}
        mouthShape={phase === 2 ? 'smile' : 'flat'}
        kneeBend={0.85}
        bodyLean={0.12}
        lookX={0.9}
        rightShoulderAngle={0.15}
        rightElbowAngle={-0.35}
        leftShoulderAngle={0.4}
        leftElbowAngle={-0.4}
        seed={30}
      />
      {phase >= 1 && <Sparkles center={[-0.05, 1.0, -0.5]} radius={0.4} count={12} />}
    </>
  );
};

/* ================= S10: TRUYỀN NGÔI – TRỜI TRÒN ĐẤT VUÔNG ================= */
const S10: React.FC<SP> = ({ lf, p, T, cue }) => {
  const f = lf;
  const cC = cue('crown', 0.2);
  const crowned = p > cC;
  const hop = Math.max(0, Math.sin(seg(p, cC, cC + 0.18) * Math.PI)) * 0.25;
  const ang = lerp(-0.35, 0.3, easeOut(p));
  const r = 2.4;
  return (
    <>
      <Lights sky="#fff1c4" ground="#a8841e" hemi={1.25} keyColor="#ffe08a" keyPos={[0, 5, 3]} keyInt={2} fill="#ffd166" fillPos={[0, 2.5, 0.5]} fillInt={4} />
      <fog attach="fog" args={['#c98f2c', 7, 16]} />
      <CameraDirector
        p={p}
        shots={[
          {
            at: 0,
            from: [0.3 + Math.sin(ang - 0.15) * r, 1.4, -0.4 + Math.cos(ang - 0.15) * r],
            to: [0.3 + Math.sin(ang) * r, 1.3, -0.4 + Math.cos(ang) * r],
            lookFrom: [0.3, 1.2, -0.5],
            lookTo: [0.3, 1.15, -0.5],
          },
        ]}
      />
      <PalaceSet T={T} glow />
      {/* biểu tượng Trời tròn – Đất vuông */}
      <group position={[-0.2, 2.25, -1.6]} rotation={[0, 0, f * 0.02]}>
        <mesh>
          <torusGeometry args={[0.38, 0.05, 10, 48]} />
          <meshStandardMaterial color="#ffffff" emissive="#fff3b0" emissiveIntensity={2.2} />
        </mesh>
      </group>
      <group position={[0.85, 2.25, -1.6]} rotation={[0, 0, -f * 0.02]}>
        {[
          [0, 0.36, 0.78, 0.1],
          [0, -0.36, 0.78, 0.1],
          [0.36, 0, 0.1, 0.78],
          [-0.36, 0, 0.1, 0.78],
        ].map(([x, y, w, h], i) => (
          <mesh key={i} position={[x, y, 0]}>
            <boxGeometry args={[w, h, 0.08]} />
            <meshStandardMaterial color="#52b788" emissive="#2d6a4f" emissiveIntensity={1.8} />
          </mesh>
        ))}
      </group>
      <Sparkles center={[0, 1.4, -0.5]} radius={1.2} count={30} />
      <DynamicStickman2D
        position={[0.05, 0, -0.3]}
        scale={ADULT}
        hat={crowned ? 'crown' : 'none'}
        costume={crowned ? 'robe' : 'tunic'}
        shirtColor={crowned ? '#f4c430' : '#a0522d'}
        pantsColor="#5c4033"
        trimColor={crowned ? '#c1121f' : '#e9d8a6'}
        expression={crowned ? 'happy' : 'surprised'}
        mouthShape={crowned ? 'grin' : 'o'}
        jumpY={hop}
        rightShoulderAngle={crowned ? -1.3 : 1.1}
        rightElbowAngle={crowned ? -0.2 : 0.3}
        leftShoulderAngle={crowned ? -1.85 : 1.9}
        leftElbowAngle={crowned ? 0.2 : -0.3}
        seed={30}
      />
      <DynamicStickman2D
        position={[0.85, 0, -0.75]}
        scale={ADULT}
        costume="robe"
        shirtColor="#e9c46a"
        trimColor="#c1121f"
        hairColor="#d9d9d9"
        mustache
        facing={-1}
        expression="happy"
        mouthShape="smile"
        rightShoulderAngle={0.3 + Math.sin(f * 0.6) * 0.25}
        rightElbowAngle={-1.5}
        leftShoulderAngle={0.6 + Math.sin(f * 0.6) * 0.25}
        leftElbowAngle={-1.2}
        seed={7}
      />
    </>
  );
};

/* ================= S11: PHỐ TẾT ================= */
const S11: React.FC<SP> = ({ lf, p, T }) => {
  const t = seg(p, 0, 1);
  return (
    <>
      <Lights sky="#ffc9a8" ground="#6b4c7a" hemi={1.1} keyColor="#ffd59a" keyPos={[-2, 5, 3]} keyInt={1.6} fill="#ff4d6d" fillPos={[0, 2.4, -1]} fillInt={3} />
      <fog attach="fog" args={['#c2477e', 7, 18]} />
      <CameraDirector
        p={p}
        shots={[{ at: 0, from: [0.0, 1.55, 3.9], to: [0.1, 1.3, 2.6], lookFrom: [0, 1.25, -3], lookTo: [0, 1.05, -1.5] }]}
      />
      <Backdrop map={T.evening} />
      <Floor map={T.pavement} size={60} />
      {[-1, 1].map((side) =>
        [-5, -2.5, 0].map((z, i) => (
          <group key={side + '_' + z} position={[side * 2.3, 0, z]}>
            <mesh position={[0, 1.6, 0]} castShadow receiveShadow>
              <boxGeometry args={[1.2, 3.2, 2.4]} />
              <meshStandardMaterial map={(i + (side > 0 ? 1 : 0)) % 2 ? T.wallShop1 : T.wallShop2} />
            </mesh>
            <mesh position={[-side * 0.85, 2.05, 0]} rotation={[0, 0, side * 0.45]} castShadow>
              <boxGeometry args={[0.6, 0.05, 2.2]} />
              <meshStandardMaterial map={T.awning} />
            </mesh>
            <mesh position={[-side * 0.61, 1.0, 0]} rotation={[0, -side * Math.PI / 2, 0]}>
              <planeGeometry args={[1.6, 1.3]} />
              <meshStandardMaterial color="#ffd27f" emissive="#ffb347" emissiveIntensity={0.6} />
            </mesh>
          </group>
        ))
      )}
      <mesh position={[0, 2.85, -3.2]}>
        <planeGeometry args={[3.2, 0.6]} />
        <meshStandardMaterial map={T.bannerTet} emissive="#ffd166" emissiveIntensity={0.35} />
      </mesh>
      <LanternString x0={-1.7} x1={1.7} y={2.65} z={-0.8} count={5} seed={1} />
      <LanternString x0={-1.7} x1={1.7} y={2.65} z={-2.4} count={5} seed={2} />
      <LanternString x0={-1.7} x1={1.7} y={2.65} z={-4.4} count={5} seed={3} />
      <BlossomTree position={[-1.25, 0, -1.9]} color="#ffd60a" seed={8} />
      <BlossomTree position={[1.3, 0, -3.3]} color="#ffd60a" seed={9} />
      <BlossomTree position={[1.35, 0, -0.6]} color="#ff8fab" seed={10} scale={0.85} />
      <FlowerPot position={[-1.3, 0, 0.3]} color="#ffd60a" scale={1.2} seed={11} />
      <FlowerPot position={[-1.5, 0, -0.4]} color="#ff8fab" scale={1.1} seed={12} />
      <DynamicStickman2D
        position={[lerp(-0.9, 0.25, t), 0, 0.25]}
        scale={ADULT}
        shirtColor="#e63946"
        pantsColor="#1d3557"
        holdItem="lantern"
        walkPhase={lf * 0.36}
        expression="happy"
        mouthShape="smile"
        rightShoulderAngle={0.4}
        rightElbowAngle={-0.6}
        seed={60}
      />
      <DynamicStickman2D
        position={[lerp(-1.45, -0.35, t), 0, -0.45]}
        scale={ADULT}
        costume="aodai"
        hairStyle="long"
        shirtColor="#ffb703"
        pantsColor="#ffffff"
        trimColor="#e63946"
        walkPhase={lf * 0.36 + 1.6}
        expression="happy"
        mouthShape="grin"
        seed={61}
      />
      <DynamicStickman2D
        position={[lerp(1.0, 0.6, t), 0, -1.4]}
        scale={KID}
        shirtColor="#06d6a0"
        pantsColor="#073b4c"
        facing={-1}
        expression="happy"
        mouthShape="grin"
        jumpY={Math.abs(Math.sin(lf * 0.2)) * 0.1}
        rightShoulderAngle={-1.1}
        rightElbowAngle={-0.4 + Math.sin(lf * 0.4) * 0.4}
        seed={62}
      />
    </>
  );
};

/* ================= S12: SUM VẦY ================= */
const S12: React.FC<SP> = ({ lf, p, T, cue }) => {
  const cCh = cue('cheer', 0.5);
  const cheer = p >= cCh;
  const hopAll = cheer ? Math.max(0, Math.sin(seg(p, cCh, cCh + 0.15) * Math.PI)) * 0.15 : 0;
  return (
    <>
      <Lights sky="#fff0d6" ground="#9c5b3a" hemi={1.15} keyColor="#ffd59a" keyPos={[1.5, 4.5, 3]} keyInt={1.6} fill="#ff9f43" fillPos={[0, 2.4, -0.3]} fillInt={3.2} />
      <fog attach="fog" args={['#f2b880', 6, 15]} />
      <CameraDirector
        p={p}
        shots={[{ at: 0, from: [0.05, 1.2, 1.8], to: [0.0, 1.75, 3.9], lookFrom: [0, 1.0, -0.8], lookTo: [0, 1.0, -0.8] }]}
      />
      <Floor map={T.wood} />
      <Wall position={[0, 2, -2.0]} w={9} h={4.5} map={T.wallWarm} />
      <WindowFrame position={[0.95, 1.9, -1.97]} w={1.2} h={1.0} map={T.fireworks} />
      <mesh position={[-0.85, 1.95, -1.97]}>
        <planeGeometry args={[0.55, 1.1]} />
        <meshStandardMaterial map={T.tet} />
      </mesh>
      <LanternString x0={-1.8} x1={1.8} y={3.0} z={-1.2} count={4} seed={5} />
      <FlowerPot position={[-1.75, 0, -1.4]} color="#ff8fab" scale={1.7} seed={13} />
      <FlowerPot position={[1.85, 0, -1.4]} color="#ffd60a" scale={1.7} seed={14} />
      <Table position={[0, 0, -0.8]} w={1.5} h={0.7} map={T.woodTable} round />
      <BanhChung position={[-0.15, 0.74, -0.8]} size={0.26} rotY={0.5} />
      <FruitTray position={[0.3, 0.74, -0.9]} scale={0.9} />
      {[
        [-0.45, -0.55, '#f4a261'],
        [0.4, -0.5, '#e9c46a'],
        [0.05, -0.45, '#e76f51'],
        [-0.35, -1.1, '#90be6d'],
      ].map(([x, z, c], i) => (
        <group key={i} position={[x as number, 0.74, z as number]}>
          <mesh>
            <cylinderGeometry args={[0.1, 0.07, 0.06, 16]} />
            <meshStandardMaterial color="#ffffff" />
          </mesh>
          <mesh position={[0, 0.03, 0]} scale={[1, 0.4, 1]}>
            <sphereGeometry args={[0.08, 12, 8]} />
            <meshStandardMaterial color={c as string} />
          </mesh>
        </group>
      ))}
      <Sparkles center={[0, 1.6, -1]} radius={1.3} count={20} color="#ffd166" />
      <DynamicStickman2D
        position={[-0.95, 0, -1.15]}
        scale={ADULT}
        costume="robe"
        hat="khan"
        shirtColor="#8d6e63"
        trimColor="#ffd166"
        hairColor="#e0e0e0"
        mustache
        expression="happy"
        mouthShape="smile"
        kneeBend={0.4}
        seed={70}
      />
      <DynamicStickman2D
        position={[0.95, 0, -1.15]}
        scale={ADULT}
        shirtColor="#457b9d"
        pantsColor="#1d3557"
        facing={-1}
        expression="happy"
        mouthShape="grin"
        jumpY={hopAll}
        rightShoulderAngle={cheer ? -0.9 : 1.1}
        rightElbowAngle={cheer ? -0.5 + Math.sin(lf * 0.15) * 0.15 : 0.3}
        seed={71}
      />
      <DynamicStickman2D
        position={[-0.75, 0, 0.05]}
        scale={ADULT}
        costume="aodai"
        hairStyle="long"
        shirtColor="#e63946"
        pantsColor="#ffffff"
        trimColor="#ffd166"
        expression="happy"
        mouthShape="smile"
        lookX={0.6}
        rightShoulderAngle={0.8}
        rightElbowAngle={-1.5}
        seed={72}
      />
      <DynamicStickman2D
        position={[0.7, 0, 0.1]}
        scale={KID}
        shirtColor="#ffb703"
        pantsColor="#1d3557"
        facing={-1}
        holdItem="lantern"
        expression="happy"
        mouthShape="grin"
        jumpY={cheer ? Math.abs(Math.sin(lf * 0.18)) * 0.14 : 0}
        rightShoulderAngle={cheer ? -1.0 : -0.4}
        rightElbowAngle={-0.6}
        seed={73}
      />
    </>
  );
};

const SCENE_COMPONENTS = [S01, S02, S03, S04, S05, S06, S07, S08, S09, S10, S11, S12];

/* ================= PHỤ ĐỀ ================= */
const Caption: React.FC<{ frame: number }> = ({ frame }) => {
  const c = CAPTIONS.find((x) => frame >= x.startFrame && frame < x.endFrame);
  if (!c) return null;
  const k = frame - c.startFrame;
  const pop = interpolate(k, [0, 3, 6], [0.78, 1.08, 1], { extrapolateRight: 'clamp' });
  const text = c.text.toUpperCase();
  return (
    <svg
      width={1080}
      height={300}
      viewBox="0 0 1080 300"
      style={{ position: 'absolute', left: 0, top: 1230, overflow: 'visible' }}
    >
      <g transform={`translate(540 150) scale(${pop})`}>
        <text
          x={0}
          y={0}
          textAnchor="middle"
          dominantBaseline="middle"
          fontFamily="Arial, 'Segoe UI', sans-serif"
          fontWeight={900}
          fontSize={96}
          fill="#ffffff"
          stroke="#000000"
          strokeWidth={18}
          strokeLinejoin="round"
          paintOrder="stroke"
          style={{ letterSpacing: 1 }}
        >
          {text}
        </text>
      </g>
    </svg>
  );
};

/* ================= COMPOSITION ================= */
export const TetStorySceneV3: React.FC = () => {
  const { width, height } = useVideoConfig();
  const frame = useCurrentFrame();
  const T = useTextures();

  let idx = SCENES.findIndex((s) => frame >= s.startFrame && frame < s.endFrame);
  if (idx < 0) idx = SCENES.length - 1;
  const cur = SCENES[idx];
  const dur = cur.endFrame - cur.startFrame;
  const lf = frame - cur.startFrame;
  const p = clamp01(lf / Math.max(1, dur));
  const Scene = SCENE_COMPONENTS[idx];
  const cue = (name: string, fallback: number) => {
    const f = CUES[cur.id]?.[name];
    return f === undefined ? fallback : clamp01(f / Math.max(1, dur));
  };
  const mouth = MOUTH[frame] ?? 0;

  return (
    <AbsoluteFill style={{ backgroundColor: '#000' }}>
      <Audio src={staticFile('audio/tet_vo_v4.wav')} />
      <Audio src={staticFile('audio/tet_bgm.wav')} volume={0.12} />
      {SCENES.slice(1).map((s) => (
        <Sequence key={s.id} from={s.startFrame - 4} durationInFrames={14}>
          <Audio src={staticFile('audio/whoosh_soft.wav')} volume={0.2} />
        </Sequence>
      ))}

      <AbsoluteFill style={{ filter: 'saturate(1.18) contrast(1.06)' }}>
        <ThreeCanvas
          width={width}
          height={height}
          shadows
          camera={{ fov: 50, near: 0.05, far: 100, position: [0, 1.4, 4] }}
          gl={{ toneMapping: THREE.NeutralToneMapping, toneMappingExposure: 1.12, antialias: true }}
        >
          <Suspense fallback={null}>
            <Scene lf={lf} p={p} T={T} dur={dur} cue={cue} mouth={mouth} />
          </Suspense>
        </ThreeCanvas>
      </AbsoluteFill>

      {/* viền tối nhẹ */}
      <AbsoluteFill
        style={{
          pointerEvents: 'none',
          background: 'radial-gradient(ellipse at center, rgba(0,0,0,0) 60%, rgba(0,0,0,0.28) 100%)',
        }}
      />
      <Caption frame={frame} />
    </AbsoluteFill>
  );
};

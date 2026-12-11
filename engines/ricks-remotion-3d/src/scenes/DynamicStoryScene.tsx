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
import { DynamicStickman2D, DynamicExpression, HoldItem, CostumeType, HatType } from '../components/DynamicStickman2D';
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
  Hut,
  Lantern,
  LanternString,
  LeafyTree,
  Pillar,
  Rock,
  Sparkles,
  Stove,
  Table,
  Throne,
  Wall,
  WindowFrame,
} from '../components/TetProps';
import {
  createAwningTexture,
  createBackdrop,
  createBannerTexture,
  createGrassTexture,
  createLacquerTexture,
  createPavementTexture,
  createRoofTileTexture,
  createSignTexture,
  createThatchTexture,
  createTileFloorTexture,
  createWallTexture,
  createWaterTexture,
  createWoodTexture,
} from '../utils/proceduralTextures';

export type DynamicSceneItem = {
  id: string;
  startFrame: number;
  endFrame: number;
  voiceEndFrame: number;
  setting: 'village' | 'interior' | 'palace' | 'forest' | 'sea' | 'night' | 'kitchen' | 'street';
  expression: DynamicExpression;
  holdItem?: HoldItem;
  costume?: CostumeType;
  hat?: HatType;
  shirtColor?: string;
  secondaryPresent?: boolean;
  bannerText?: string;
};

export type DynamicCaptionItem = {
  text: string;
  startFrame: number;
  endFrame: number;
};

export type DynamicStoryProps = {
  aspectRatio: '9:16' | '16:9';
  totalFrames: number;
  voFile?: string;
  bgmFile?: string;
  sfxFile?: string;
  bgmVolume?: number;
  scenes: DynamicSceneItem[];
  captions: DynamicCaptionItem[];
  mouth: number[];
};

export const DEFAULT_DYNAMIC_STORY: DynamicStoryProps = {
  aspectRatio: '9:16',
  totalFrames: 150,
  voFile: '',
  bgmFile: '',
  sfxFile: '',
  bgmVolume: 0.14,
  scenes: [
    {
      id: 'S01',
      startFrame: 0,
      endFrame: 150,
      voiceEndFrame: 140,
      setting: 'street',
      expression: 'happy',
      holdItem: 'lantern',
      costume: 'tunic',
      hat: 'none',
      shirtColor: '#e63946',
      secondaryPresent: true,
      bannerText: '1 CLICK VIDEO 3D',
    },
  ],
  captions: [
    { text: 'RICKS CLIPS', startFrame: 0, endFrame: 75 },
    { text: '3D STUDIO', startFrame: 75, endFrame: 150 },
  ],
  mouth: Array.from({ length: 150 }, (_, i) => (i % 10 < 6 ? 0.5 : 0.1)),
};

const easeOut = Easing.out(Easing.cubic);
const clamp01 = (x: number) => Math.max(0, Math.min(1, x));

const DynamicCamera: React.FC<{ sceneIdx: number; p: number; isPortrait: boolean }> = ({
  sceneIdx,
  p,
  isPortrait,
}) => {
  const { camera } = useThree();
  const frame = useCurrentFrame();
  const e = easeOut(p) * 0.85 + p * 0.15;
  const mode = sceneIdx % 3;
  const baseDist = isPortrait ? 1.0 : 0.85;

  let pos: [number, number, number];
  let look: [number, number, number];
  if (mode === 0) {
    pos = [interpolate(e, [0, 1], [-0.4, 0.25]), interpolate(e, [0, 1], [1.85, 1.25]), interpolate(e, [0, 1], [4.9, 3.3]) * baseDist];
    look = [0, 1.15, -0.3];
  } else if (mode === 1) {
    pos = [interpolate(e, [0, 1], [0.55, -0.35]), 1.38, 3.45 * baseDist];
    look = [0, 1.12, -0.2];
  } else {
    pos = [0.1, 1.35, interpolate(e, [0, 1], [2.65, 3.35]) * baseDist];
    look = [-0.08, 1.22, -0.1];
  }

  const dx = Math.sin(frame * 0.045) * 0.03;
  const dy = Math.cos(frame * 0.037) * 0.02;
  camera.position.set(pos[0] + dx, pos[1] + dy, pos[2]);
  camera.lookAt(look[0], look[1], look[2]);
  return null;
};

export const DynamicStoryScene: React.FC<DynamicStoryProps> = (props) => {
  const { width, height } = useVideoConfig();
  const frame = useCurrentFrame();

  const scenes = props.scenes?.length ? props.scenes : DEFAULT_DYNAMIC_STORY.scenes;
  const captions = props.captions || [];
  const mouth = props.mouth || [];
  const isPortrait = (props.aspectRatio || '9:16') === '9:16';

  let idx = scenes.findIndex((s) => frame >= s.startFrame && frame < s.endFrame);
  if (idx < 0) idx = scenes.length - 1;
  const cur = scenes[idx];
  const dur = Math.max(1, cur.endFrame - cur.startFrame);
  const lf = frame - cur.startFrame;
  const p = clamp01(lf / dur);

  const T = useMemo(
    () => ({
      sunrise: createBackdrop({
        stops: [
          [0, '#5b8fe0'],
          [0.45, '#ff9e7a'],
          [1, '#ffe9b5'],
        ],
        sun: { x: 560, y: 820, r: 80, color: '#fff2c2' },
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
      wood: createWoodTexture('#b07a48', '#8a5a2f'),
      woodDark: createWoodTexture('#7a4f2c', '#5c3a1e'),
      grass: createGrassTexture(),
      pavement: createPavementTexture(),
      tileWarm: createTileFloorTexture('#f6d7a7', '#e8c18c'),
      tileGold: createTileFloorTexture('#f2c14e', '#d9a43a'),
      wallWarm: createWallTexture('#ffe2b8', '#f7cf9a'),
      wallShop: createWallTexture('#ffd6a5', '#fbc68a'),
      lacquer: createLacquerTexture('#b5121b', '#f4c430'),
      roof: createRoofTileTexture('#c0392b'),
      thatch: createThatchTexture(),
      water: createWaterTexture(),
      awning: createAwningTexture(),
      sign: createSignTexture(cur.bannerText || 'RICKS CLIPS 3D'),
      banner: createBannerTexture(cur.bannerText || '1 CLICK VIDEO'),
    }),
    [cur.bannerText]
  );

  const isSpeaking = frame < cur.voiceEndFrame;
  const mouthAmp = mouth[frame] ?? (isSpeaking ? 0.5 : 0);
  const walkPhase = cur.setting === 'forest' || cur.setting === 'street' ? lf * 0.32 : undefined;
  const armWave = Math.sin(lf * 0.16) * 0.25;
  const activeCap = captions.find((c) => frame >= c.startFrame && frame < c.endFrame);
  const capPop = activeCap
    ? interpolate(frame - activeCap.startFrame, [0, 3, 6], [0.8, 1.08, 1], { extrapolateRight: 'clamp' })
    : 1;

  return (
    <AbsoluteFill style={{ backgroundColor: '#1a2035' }}>
      {props.voFile ? <Audio src={staticFile(props.voFile)} /> : null}
      {props.bgmFile ? <Audio src={staticFile(props.bgmFile)} volume={props.bgmVolume ?? 0.14} /> : null}
      {props.sfxFile
        ? scenes.slice(1).map((s) => (
            <Sequence key={s.id} from={Math.max(0, s.startFrame - 4)} durationInFrames={14}>
              <Audio src={staticFile(props.sfxFile!)} volume={0.2} />
            </Sequence>
          ))
        : null}

      <AbsoluteFill style={{ filter: 'saturate(1.18) contrast(1.06)' }}>
        <ThreeCanvas
          width={width}
          height={height}
          shadows
          camera={{ fov: 50, near: 0.05, far: 100, position: [0, 1.4, 4] }}
          gl={{ toneMapping: THREE.NeutralToneMapping, toneMappingExposure: 1.12, antialias: true }}
        >
          <Suspense fallback={null}>
            <DynamicCamera sceneIdx={idx} p={p} isPortrait={isPortrait} />
            <hemisphereLight
              args={[cur.setting === 'night' ? '#8fb3ff' : '#ffe8c2', cur.setting === 'night' ? '#1d2d50' : '#6c584c', 1.15]}
            />
            <directionalLight position={[2.5, 5.5, 4]} intensity={1.7} color="#ffe0a3" castShadow />
            <pointLight
              position={[-1.5, 2.4, 1.2]}
              intensity={cur.setting === 'night' ? 3.5 : 2.2}
              distance={9}
              color={cur.setting === 'night' ? '#72efdd' : '#ffb347'}
            />

            {cur.setting === 'village' && (
              <>
                <Backdrop map={T.sunrise} />
                <Floor map={T.grass} size={50} />
                <Pillar position={[-1.15, 0, -2.2]} h={2.6} map={T.lacquer} />
                <Pillar position={[1.15, 0, -2.2]} h={2.6} map={T.lacquer} />
                <Lantern position={[-0.75, 2.25, -2.0]} phase={0} />
                <Lantern position={[0.75, 2.25, -2.0]} phase={1.4} />
                <Bamboo position={[-2.2, 0, -1.8]} count={6} />
                <BlossomTree position={[1.55, 0, -0.8]} color="#ff8fab" />
              </>
            )}

            {cur.setting === 'interior' && (
              <>
                <Floor map={T.tileWarm} />
                <Wall position={[0, 2, -1.8]} w={9} h={4.5} map={T.wallWarm} />
                <WindowFrame position={[0.95, 1.85, -1.75]} w={1.1} h={1.0} map={T.day} />
                <Table position={[0.4, 0, -0.7]} w={1.4} d={0.6} h={0.78} map={T.wood} />
                <BanhChung position={[0.1, 0.81, -0.68]} size={0.26} />
                <BanhGiay position={[0.5, 0.81, -0.65]} size={0.12} />
                <FruitTray position={[0.85, 0.81, -0.75]} scale={0.9} />
                <FlowerPot position={[-1.3, 0, -1.1]} color="#ffd60a" scale={1.4} />
              </>
            )}

            {cur.setting === 'palace' && (
              <>
                <Floor map={T.tileGold} />
                <Wall position={[0, 2.4, -3.0]} w={10} h={5} map={T.lacquer} />
                <Pillar position={[-1.6, 0, -2.0]} h={4.2} map={T.lacquer} />
                <Pillar position={[1.6, 0, -2.0]} h={4.2} map={T.lacquer} />
                <Throne position={[0.2, 0, -2.2]} />
                <Lantern position={[-1.0, 2.9, -1.8]} color="#f4a300" />
                <Lantern position={[1.0, 2.9, -1.8]} color="#f4a300" />
              </>
            )}

            {cur.setting === 'forest' && (
              <>
                <Backdrop map={T.day} />
                <Floor map={T.grass} size={50} />
                <LeafyTree position={[-1.6, 0, -1.6]} seed={1} />
                <LeafyTree position={[1.4, 0, -1.8]} seed={2} />
                <LeafyTree position={[-0.2, 0, -2.8]} seed={3} />
                <Bamboo position={[-2.1, 0, -0.9]} count={5} />
                <Rock position={[1.0, 0.08, -0.4]} scale={0.8} />
              </>
            )}

            {cur.setting === 'sea' && (
              <>
                <Backdrop map={T.sea} />
                <Floor color="#f2d49b" size={50} />
                <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.01, -5]}>
                  <planeGeometry args={[36, 9]} />
                  <meshStandardMaterial map={T.water} roughness={0.25} metalness={0.1} />
                </mesh>
                <Boat position={[1.1, 0.12, -2.2]} rotY={0.4} />
                <Rock position={[-1.4, 0.1, -0.8]} scale={1.0} color="#a1887f" />
              </>
            )}

            {cur.setting === 'night' && (
              <>
                <Backdrop map={T.night} />
                <Floor map={T.woodDark} />
                <Wall position={[-1.6, 1.6, -1.7]} w={2.4} h={3.2} map={T.woodDark} />
                <WindowFrame position={[0.6, 1.7, -1.6]} w={1.2} h={1.0} map={T.night} />
                <Halo position={[0.7, 1.5, -0.68]} size={0.42} />
                <Sparkles center={[0.65, 1.2, -0.5]} radius={0.8} count={20} color="#fff3b0" />
              </>
            )}

            {cur.setting === 'kitchen' && (
              <>
                <Floor map={T.wood} />
                <Wall position={[0, 2, -1.8]} w={9} h={4.5} map={T.wallWarm} />
                <Hut position={[1.7, 0, -2.2]} wallMap={T.woodDark} roofMap={T.thatch} scale={0.6} />
                <Stove position={[-1.25, 0, -0.9]} />
                <Table position={[0.35, 0, -0.4]} w={1.4} d={0.7} h={0.78} map={T.wood} />
                <BanhChung position={[0.55, 0.81, -0.45]} size={0.25} />
              </>
            )}

            {cur.setting === 'street' && (
              <>
                <Backdrop map={T.evening} />
                <Floor map={T.pavement} size={50} />
                <mesh position={[0, 2.75, -2.8]}>
                  <planeGeometry args={[2.8, 0.72]} />
                  <meshStandardMaterial map={T.banner} emissive="#ffd166" emissiveIntensity={0.4} />
                </mesh>
                <mesh position={[0, 2.15, -2.5]} rotation={[0.45, 0, 0]} castShadow>
                  <boxGeometry args={[3.2, 0.1, 0.9]} />
                  <meshStandardMaterial map={T.awning} />
                </mesh>
                <LanternString x0={-1.6} x1={1.6} y={2.55} z={-1.1} count={5} />
                <BlossomTree position={[-1.25, 0, -1.4]} color="#ffd60a" />
                <BlossomTree position={[1.35, 0, -1.6]} color="#ff8fab" />
              </>
            )}

            <DynamicStickman2D
              position={[-0.28, 0, 0.2]}
              scale={1.88}
              costume={cur.costume || 'shirt'}
              hat={cur.hat || 'none'}
              shirtColor={cur.shirtColor || '#E05A47'}
              pantsColor="#1D3557"
              holdItem={cur.holdItem || 'none'}
              isSpeaking={isSpeaking}
              mouthOpen={mouthAmp}
              expression={cur.expression || 'default'}
              walkPhase={walkPhase}
              rightShoulderAngle={cur.holdItem && cur.holdItem !== 'none' ? 0.45 + armWave * 0.4 : 1.0 + armWave}
              rightElbowAngle={cur.holdItem && cur.holdItem !== 'none' ? -0.9 : 0.3}
              seed={idx + 1}
            />

            {cur.secondaryPresent && (
              <DynamicStickman2D
                position={[0.66, 0, 0.05]}
                scale={1.82}
                costume="aodai"
                hairStyle="long"
                shirtColor="#457B9D"
                pantsColor="#ffffff"
                isSpeaking={false}
                mouthShape="smile"
                expression="happy"
                facing={-1}
                seed={idx + 20}
              />
            )}
          </Suspense>
        </ThreeCanvas>
      </AbsoluteFill>

      {activeCap && (
        <svg
          width={width}
          height={260}
          viewBox={`0 0 ${width} 260`}
          style={{
            position: 'absolute',
            left: 0,
            top: isPortrait ? 1230 : 780,
            overflow: 'visible',
            pointerEvents: 'none',
          }}
        >
          <g transform={`translate(${width / 2} 130) scale(${capPop})`}>
            <text
              x={0}
              y={0}
              textAnchor="middle"
              dominantBaseline="middle"
              fontFamily="Arial, 'Segoe UI', sans-serif"
              fontWeight={900}
              fontSize={isPortrait ? 90 : 68}
              fill="#ffffff"
              stroke="#000000"
              strokeWidth={16}
              strokeLinejoin="round"
              paintOrder="stroke"
            >
              {activeCap.text.toUpperCase()}
            </text>
          </g>
        </svg>
      )}
    </AbsoluteFill>
  );
};

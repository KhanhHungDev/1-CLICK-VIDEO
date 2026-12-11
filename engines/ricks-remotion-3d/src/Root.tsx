import React from 'react';
import { Composition } from 'remotion';
import { Ricks3DScene } from './scenes/Ricks3DScene';
import { ActionCutScene } from './scenes/ActionCutScene';
import { TetStoryScene } from './scenes/TetStoryScene';
import { TetStorySceneV2 } from './scenes/TetStorySceneV2';
import { TetStorySceneV3 } from './scenes/TetStorySceneV3';
import {
  DEFAULT_DYNAMIC_STORY,
  DynamicStoryProps,
  DynamicStoryScene,
} from './scenes/DynamicStoryScene';
import timingV3 from './data/timing_v4.json';

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="DynamicRicksStory"
        component={DynamicStoryScene}
        durationInFrames={DEFAULT_DYNAMIC_STORY.totalFrames}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={DEFAULT_DYNAMIC_STORY}
        calculateMetadata={({ props }) => {
          const p = props as DynamicStoryProps;
          const isLandscape = p.aspectRatio === '16:9';
          return {
            durationInFrames: Math.max(30, Number(p.totalFrames) || 150),
            width: isLandscape ? 1920 : 1080,
            height: isLandscape ? 1080 : 1920,
          };
        }}
      />
      <Composition
        id="RicksShort3D"
        component={Ricks3DScene}
        durationInFrames={150}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={{
          title: 'RicksClips3000 3D Demo',
          ambientLuma: 0.42,
        }}
      />
      <Composition
        id="RicksActionCut"
        component={ActionCutScene}
        durationInFrames={120}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="TetNguyenDan"
        component={TetStoryScene}
        durationInFrames={7429}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="TetNguyenDanV2"
        component={TetStorySceneV2}
        durationInFrames={1096}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="TetNguyenDanV3"
        component={TetStorySceneV3}
        durationInFrames={timingV3.totalFrames}
        fps={30}
        width={1080}
        height={1920}
      />
    </>
  );
};

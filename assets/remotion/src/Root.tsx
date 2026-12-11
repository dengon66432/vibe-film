import React from 'react';
import { Composition } from 'remotion';
import { VibeComposition, VibeProps, EMPTY_PROPS } from './VibeComposition';
import vibeProps from './vibe-props.json';

export const Root: React.FC = () => {
  const props = (vibeProps || EMPTY_PROPS) as VibeProps;
  return (
    <Composition
      id="VibeFilm"
      component={VibeComposition}
      defaultProps={props}
      durationInFrames={props.endFrame}
      fps={props.fps}
      width={1920}
      height={1080}
    />
  );
};

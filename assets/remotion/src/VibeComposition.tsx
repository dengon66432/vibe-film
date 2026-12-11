import React from 'react';
import { AbsoluteFill, useCurrentFrame, interpolate, Easing } from 'remotion';

export type Line = { at: number; dur: number; text: string };
export type Scene = {
  name: string;
  startFrame: number;
  endFrame: number;
  title: string;
  no: string;
  lines: Line[];
  accent?: string;
};
export type VibeProps = {
  fps: number;
  endFrame: number;
  title: string;
  brand: string;
  style: string;
  bg0: string;
  bg1: string;
  accent: string;
  text: string;
  muted: string;
  font: string;
  cardStyle: string; // shotcraft 镜头卡 id，如 blur-slide
  scenes: Scene[];
};

export const EMPTY_PROPS: VibeProps = {
  fps: 60, endFrame: 60, title: 'Vibe Film', brand: 'VIBE', style: 'vibe',
  bg0: '#050b16', bg1: '#09162b', accent: '#5ce1ff', text: '#eaf6ff',
  muted: 'rgba(150,195,240,.78)', font: 'sans-serif', cardStyle: 'blur-slide', scenes: [],
};

// 三个通道共用同一进度 p：blur-slide 镜头卡的核心语法（来自 video-shotcraft）
const ramp = (f: number, start: number, dur: number) =>
  interpolate(f, [start, start + dur], [0, 1], {
    extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.out(Easing.cubic),
  });

const WordReveal: React.FC<{
  text: string; frame: number; start: number; color: string; font: string;
  size: number; dy: number; blur: number; stagger: number; window: number;
}> = ({ text, frame, start, color, font, size, dy, blur, stagger, window }) => {
  // 中文按语义切段（video-shotcraft blur-slide 已知坑：split(' ') 对中文无效）
  const words = text.split(/(?<=[，。！？、；])|(?=\d)| /).filter(Boolean);
  return (
    <div style={{ display: 'flex', gap: '0.12em', flexWrap: 'wrap', fontFamily: font, fontSize: size }}>
      {words.map((w, i) => {
        const p = ramp(frame, start + i * stagger, window);
        return (
          <span key={i} style={{
            opacity: p,
            transform: `translateY(${(1 - p) * dy}px)`,
            filter: `blur(${(1 - p) * blur}px)`,
            color,
          }}>{w}</span>
        );
      })}
    </div>
  );
};

export const VibeComposition: React.FC<VibeProps> = (props) => {
  const frame = useCurrentFrame();
  const { fps, bg0, bg1, accent, text, muted, font, scenes, title, brand, cardStyle } = props;

  let si = scenes.length - 1;
  for (let i = 0; i < scenes.length; i++) if (frame >= scenes[i].startFrame) si = i;
  const scene = scenes[si];

  let li = -1;
  if (scene) {
    for (let i = 0; i < scene.lines.length; i++) {
      const f = scene.lines[i].at * fps;
      if (frame >= f) li = i;
    }
  }
  const line = scene && li >= 0 ? scene.lines[li] : null;
  const lineStart = line ? line.at * fps : 0;

  return (
    <AbsoluteFill style={{ background: `linear-gradient(160deg, ${bg0}, ${bg1})`, fontFamily: font }}>
      {/* 角标：品牌与幕标题 */}
      <div style={{ position: 'absolute', left: 72, top: 70, color: text, fontSize: 40, fontWeight: 500 }}>
        {scene ? scene.title : title}
      </div>
      <div style={{ position: 'absolute', left: 72, top: 120, color: muted, fontSize: 22, letterSpacing: 2 }}>
        {scene ? `${scene.no} / ${String(scenes.length).padStart(2, '0')}` : ''}
      </div>
      <div style={{ position: 'absolute', right: 70, top: 72, color: muted, fontSize: 18, letterSpacing: 3 }}>
        {brand}
      </div>

      {/* 主体：当前句（shotcraft 镜头卡语法，三通道同步收敛） */}
      {line && (
        <div style={{ position: 'absolute', left: 120, top: 420, maxWidth: 1680 }}>
          <WordReveal
            text={line.text} frame={frame} start={lineStart}
            color={text} font={font} size={64} dy={52} blur={14}
            stagger={cardStyle === 'blur-slide' ? 5 : 0} window={26}
          />
        </div>
      )}

      {/* 字幕底部渐变条 */}
      <div style={{
        position: 'absolute', left: 0, right: 0, bottom: 0, height: 180,
        background: 'linear-gradient(to top, rgba(0,0,0,.55), rgba(0,0,0,0))',
      }} />
      {line && (
        <div style={{
          position: 'absolute', left: 0, right: 0, bottom: 96, textAlign: 'center',
          color: '#fff', fontSize: 34, textShadow: '0 2px 8px rgba(0,0,0,.9)',
          opacity: ramp(frame, lineStart, 12),
        }}>{line.text}</div>
      )}
    </AbsoluteFill>
  );
};

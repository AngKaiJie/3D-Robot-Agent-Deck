import { Video } from "@remotion/media";
import { AbsoluteFill, Easing, Interactive, interpolate, Sequence, staticFile, useCurrentFrame } from "remotion";
import { BG, INK, sans } from "./theme";

// public/footage.mp4 is the example app recorded live by record.mjs: one whole run, t = 0 when the run starts. The scene
// plays it from 2 s (the models have loaded) at 1.5x, so a run moment T seconds in is at frame (T - 2) * 20.
const Caption: React.FC<{ children: React.ReactNode; durationInFrames: number }> = ({ children, durationInFrames }) => {
  const frame = useCurrentFrame();
  return (
    <Interactive.Div
      name="Caption"
      style={{
        position: "absolute",
        top: 0,
        left: 0,
        right: 0,
        height: 200,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        fontSize: 78,
        fontWeight: 600,
        color: INK,
        opacity: interpolate(frame, [0, 10, durationInFrames - 8, durationInFrames], [0, 1, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }),
        translate: `0 ${interpolate(frame, [0, 12], [24, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.bezier(0.16, 1, 0.3, 1) })}px`,
      }}
    >
      {children}
    </Interactive.Div>
  );
};

export const DeckScene: React.FC = () => {
  return (
    <AbsoluteFill name="Deck" style={{ background: BG, fontFamily: sans }}>
      <AbsoluteFill style={{ top: 200, alignItems: "center" }}>
        <Video name="Live deck" src={staticFile("footage.mp4")} trimBefore={60} playbackRate={1.5} muted style={{ height: 880, borderRadius: 12 }} />
      </AbsoluteFill>
      <Sequence name="Dispatch" durationInFrames={220} layout="none">
        <Caption durationInFrames={220}>The lead sends cases down the spokes</Caption>
      </Sequence>
      <Sequence name="Returns" from={220} durationInFrames={240} layout="none">
        <Caption durationInFrames={240}>Results run back to the lead</Caption>
      </Sequence>
      <Sequence name="Follow" from={460} durationInFrames={140} layout="none">
        <Caption durationInFrames={140}>Click any agent to follow it</Caption>
      </Sequence>
      <Sequence name="Report" from={600} durationInFrames={220} layout="none">
        <Caption durationInFrames={220}>Every plate shows status and tool, live</Caption>
      </Sequence>
      <Sequence name="Deliver" from={820} durationInFrames={65} layout="none">
        <Caption durationInFrames={65}>The result goes to the analyst</Caption>
      </Sequence>
    </AbsoluteFill>
  );
};

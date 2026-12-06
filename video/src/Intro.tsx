import { AbsoluteFill, Easing, Interactive, interpolate, useCurrentFrame } from "remotion";
import { BG, INK, INK2, ROLES, sans } from "./theme";

export const Intro: React.FC = () => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill name="Intro" style={{ background: BG, fontFamily: sans, alignItems: "center", justifyContent: "center", gap: 36 }}>
      <Interactive.Div
        name="Role dots"
        style={{ display: "flex", gap: 28, opacity: interpolate(frame, [0, 20], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) }}
      >
        {ROLES.map((color) => (
          <div key={color} style={{ width: 34, height: 34, borderRadius: 17, background: color }} />
        ))}
      </Interactive.Div>
      <Interactive.Div
        name="Title"
        style={{
          fontSize: 150,
          fontWeight: 600,
          color: INK,
          opacity: interpolate(frame, [6, 30], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }),
          translate: `0 ${interpolate(frame, [6, 30], [40, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.bezier(0.16, 1, 0.3, 1) })}px`,
        }}
      >
        3D Robot Agent Deck
      </Interactive.Div>
      <Interactive.Div
        name="Subtitle"
        style={{ fontSize: 78, color: INK2, opacity: interpolate(frame, [20, 44], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) }}
      >
        Your AI agents, working live in 3D
      </Interactive.Div>
    </AbsoluteFill>
  );
};

import { AbsoluteFill, Interactive, interpolate, useCurrentFrame } from "remotion";
import { BG, INK, INK2, sans } from "./theme";

export const Outro: React.FC = () => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill name="Outro" style={{ background: BG, fontFamily: sans, alignItems: "center", justifyContent: "center", gap: 40 }}>
      <Interactive.Div name="Title" style={{ fontSize: 120, fontWeight: 600, color: INK }}>
        3D Robot Agent Deck
      </Interactive.Div>
      <Interactive.Div
        name="Repository"
        style={{ fontSize: 78, color: INK2, opacity: interpolate(frame, [8, 26], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) }}
      >
        github.com/AngKaiJie/3D-Robot-Agent-Deck
      </Interactive.Div>
    </AbsoluteFill>
  );
};

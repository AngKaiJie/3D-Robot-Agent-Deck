import { AbsoluteFill, Interactive, interpolate, useCurrentFrame } from "remotion";
import { BG, INK, INK2, ROLES, mono, sans } from "./theme";

const KEY = ROLES[0], TEXT = ROLES[3], TAG = ROLES[2];

export const CodeScene: React.FC = () => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill name="Code" style={{ background: BG, fontFamily: sans, padding: "110px 120px", gap: 56 }}>
      <Interactive.Div name="Heading" style={{ fontSize: 96, fontWeight: 600, color: INK }}>
        Drop it into your React app
      </Interactive.Div>
      <Interactive.Div
        name="Code block"
        style={{
          fontFamily: mono,
          fontSize: 40,
          lineHeight: 1.5,
          color: INK2,
          whiteSpace: "pre",
          padding: "44px 52px",
          borderRadius: 18,
          background: "#151514",
          border: "1px solid rgba(255, 255, 255, 0.08)",
          opacity: interpolate(frame, [6, 24], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }),
        }}
      >
        <span style={{ color: ROLES[4] }}>npm install github:AngKaiJie/3D-Robot-Agent-Deck</span>
        {"\n\n"}
        <span style={{ color: KEY }}>import</span>
        {" { AgentDeck3D } "}
        <span style={{ color: KEY }}>from</span>
        <span style={{ color: TEXT }}> &quot;3d-robot-agent-deck&quot;</span>
        {"\n"}
        <span style={{ color: KEY }}>import</span>
        <span style={{ color: TEXT }}> &quot;3d-robot-agent-deck/style.css&quot;</span>
        {"\n\n<"}
        <span style={{ color: TAG }}>AgentDeck3D</span>
        {" run={{ id: "}
        <span style={{ color: TEXT }}>&quot;run-1&quot;</span>
        {", status: "}
        <span style={{ color: TEXT }}>&quot;running&quot;</span>
        {",\n  calls: [{ id: "}
        <span style={{ color: TEXT }}>&quot;c1&quot;</span>
        {", role: "}
        <span style={{ color: TEXT }}>&quot;judge&quot;</span>
        {", status: "}
        <span style={{ color: TEXT }}>&quot;running&quot;</span>
        {" }] }} />"}
      </Interactive.Div>
    </AbsoluteFill>
  );
};

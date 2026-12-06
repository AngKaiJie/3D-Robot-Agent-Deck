import { Composition, Folder } from "remotion";
import { CodeScene } from "./CodeScene";
import { DeckScene } from "./DeckScene";
import { DemoVideo } from "./DemoVideo";
import { Intro } from "./Intro";
import { Outro } from "./Outro";

const size = { width: 1920, height: 1080, fps: 30 };

export const RemotionRoot: React.FC = () => (
  <>
    <Composition id="DemoVideo" component={DemoVideo} durationInFrames={1260} {...size} />
    <Folder name="DemoVideo-Scenes">
      <Composition id="Intro" component={Intro} durationInFrames={90} {...size} />
      <Composition id="Deck" component={DeckScene} durationInFrames={885} {...size} />
      <Composition id="Code" component={CodeScene} durationInFrames={240} {...size} />
      <Composition id="Outro" component={Outro} durationInFrames={90} {...size} />
    </Folder>
  </>
);

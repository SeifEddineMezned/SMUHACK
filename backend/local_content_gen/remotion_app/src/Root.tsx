import { Composition } from "remotion";
import { Main, MainProps } from "./Main";

export const RemotionVideo: React.FC = () => {
  return (
    <>
      <Composition
        id="Main"
        component={Main as any}
        durationInFrames={300}
        calculateMetadata={({ props }) => {
          const p = props as MainProps;
          if (!p || !p.storyboard) return { durationInFrames: 300 };
          const duration = p.storyboard.reduce((acc: number, curr: any) => acc + curr.durationInFrames, 0);
          return {
            durationInFrames: Math.max(1, Math.floor(duration)),
          };
        }}
        fps={30}
        width={1920}
        height={1080}
        defaultProps={{
          audioPath: "../temp_audio_0.wav",
          storyboard: [
            { text: "Loading Error", durationInFrames: 300 }
          ],
          theme: {
            background_color: "#1e1b4b",
            text_color: "#ffffff",
            accent_color: "#fcd34d",
            font_family: "sans-serif"
          }
        }}
      />
    </>
  );
};

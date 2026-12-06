import { loadFont as loadSans } from "@remotion/google-fonts/IBMPlexSans";
import { loadFont as loadMono } from "@remotion/google-fonts/IBMPlexMono";

export const sans = loadSans("normal", { weights: ["400", "600"], subsets: ["latin"] }).fontFamily;
export const mono = loadMono("normal", { weights: ["400", "500"], subsets: ["latin"] }).fontFamily;
// The deck's own colours: its dark frame, ink and the five roles.
export const BG = "#0c0c0b";
export const INK = "#f4f3ee";
export const INK2 = "#c3c2b7";
export const ROLES = ["#c3a8ff", "#b698ff", "#62d9f4", "#ffc65a", "#a6d77b"];

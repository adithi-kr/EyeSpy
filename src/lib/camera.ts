import { MEASURE_WIDTH, findProblem, measure, type Problem, type Quality } from "./frame-quality";

const LONGEST_SIDE = 1920; // small print needs a sharp picture
const FRAME_GAP_MS = 120;
const FIRST_LOOK_MS = 500; // a few frames, to choose the sharpest
const GIVE_UP_MS = 2500;

export type Photo = { dataUrl: string; problem: Problem };

function draw(video: HTMLVideoElement, canvas: HTMLCanvasElement, longestSide: number) {
  const scale = Math.min(1, longestSide / Math.max(video.videoWidth, video.videoHeight));
  canvas.width = Math.round(video.videoWidth * scale);
  canvas.height = Math.round(video.videoHeight * scale);
  const context = canvas.getContext("2d", { willReadFrequently: longestSide <= MEASURE_WIDTH });
  context?.drawImage(video, 0, 0, canvas.width, canvas.height);
  return context;
}

/**
 * Look at several frames and keep the sharpest. If none is good after half a
 * second, call `onUnsteady` and keep looking for a while. It always returns a
 * photo, with the problem if there still is one, so the user is never stuck.
 */
export async function takePhoto(
  video: HTMLVideoElement,
  use: "scene" | "text",
  onUnsteady: (problem: Problem) => void,
): Promise<Photo | null> {
  if (!video.videoWidth) return null;

  const small = document.createElement("canvas");
  const best = document.createElement("canvas");
  let bestQuality: Quality | null = null;
  let warned = false;
  const started = performance.now();

  for (;;) {
    const context = draw(video, small, MEASURE_WIDTH);
    if (!context) return null;
    const { data } = context.getImageData(0, 0, small.width, small.height);
    const quality = measure(data, small.width, small.height);
    if (!bestQuality || quality.sharpness > bestQuality.sharpness) {
      bestQuality = quality;
      draw(video, best, LONGEST_SIDE);
    }

    const elapsed = performance.now() - started;
    const problem = findProblem(bestQuality, use);
    if ((elapsed >= FIRST_LOOK_MS && !problem) || elapsed >= GIVE_UP_MS) {
      return { dataUrl: best.toDataURL("image/jpeg", 0.85), problem };
    }
    if (elapsed >= FIRST_LOOK_MS && !warned) {
      warned = true;
      onUnsteady(problem);
    }
    await new Promise((resolve) => setTimeout(resolve, FRAME_GAP_MS));
  }
}

/**
 * Is a camera frame good enough to use? A blind user can't see that the picture
 * is blurry or dark, so the app has to notice.
 *
 * Sharpness here is edge steepness. In a sharp picture, an edge goes from dark
 * to light within a pixel or two; blur spreads the same change over many. So
 * for the strongest edges: biggest jump between two neighbours, divided by the
 * whole change nearby. 1 is a perfect edge.
 *
 * The usual variance of the Laplacian was tried first, but it rated blurry
 * pages of text above sharp photos of rooms, so no limit worked for both.
 */

export type Quality = { sharpness: number; brightness: number };
export type Problem = "dark" | "blurry" | null;

/** Pictures are measured at this width, so every camera is judged the same way. */
export const MEASURE_WIDTH = 320;

// Chosen by blurring sample photos and pages of text by known amounts.
// Reading needs a sharper picture than describing a room.
const MIN_SHARPNESS = { scene: 0.35, text: 0.55 };
const MIN_CHANGE = 20; // smaller changes are camera noise, not edges
const REACH = 4;
const MIN_BRIGHTNESS = 30; // 0 is black, 255 is white

export function measure(rgba: Uint8ClampedArray, width: number, height: number): Quality {
  const gray = new Float32Array(width * height);
  for (let i = 0; i < gray.length; i++) {
    gray[i] = 0.299 * rgba[4 * i]! + 0.587 * rgba[4 * i + 1]! + 0.114 * rgba[4 * i + 2]!;
  }

  const jump = new Float32Array(gray.length);
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const i = y * width + x;
      const right = x + 1 < width ? Math.abs(gray[i + 1]! - gray[i]!) : 0;
      const below = y + 1 < height ? Math.abs(gray[i + width]! - gray[i]!) : 0;
      jump[i] = Math.max(right, below);
    }
  }

  const brightest = nearby(gray, width, height, Math.max);
  const darkest = nearby(gray, width, height, Math.min);
  const biggestJump = nearby(jump, width, height, Math.max);
  const change = brightest.map((value, i) => value - darkest[i]!);

  const strong = Math.max(
    MIN_CHANGE,
    [...change].sort((a, b) => a - b)[Math.floor(change.length * 0.9)]!,
  );
  const steepness: number[] = [];
  change.forEach((value, i) => {
    if (value >= strong) steepness.push(biggestJump[i]! / value);
  });
  steepness.sort((a, b) => a - b);

  return {
    // Nothing but plain wall: there are no edges to judge, so don't call it blurry
    sharpness: steepness.length ? steepness[steepness.length >> 1]! : 1,
    brightness: gray.reduce((sum, value) => sum + value, 0) / gray.length,
  };
}

/** The largest (or smallest) value within REACH pixels, for every pixel. */
function nearby(
  values: Float32Array,
  width: number,
  height: number,
  pick: (a: number, b: number) => number,
) {
  // Rows first, then columns: 2 x 9 steps per pixel instead of 9 x 9
  const rows = new Float32Array(values.length);
  const result = new Float32Array(values.length);
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      let best = values[y * width + x]!;
      const end = Math.min(width - 1, x + REACH);
      for (let i = Math.max(0, x - REACH); i <= end; i++) best = pick(best, values[y * width + i]!);
      rows[y * width + x] = best;
    }
  }
  for (let y = 0; y < height; y++) {
    const end = Math.min(height - 1, y + REACH);
    for (let x = 0; x < width; x++) {
      let best = rows[y * width + x]!;
      for (let i = Math.max(0, y - REACH); i <= end; i++) best = pick(best, rows[i * width + x]!);
      result[y * width + x] = best;
    }
  }
  return result;
}

export function findProblem(quality: Quality, use: "scene" | "text"): Problem {
  if (quality.brightness < MIN_BRIGHTNESS) return "dark";
  if (quality.sharpness < MIN_SHARPNESS[use]) return "blurry";
  return null;
}

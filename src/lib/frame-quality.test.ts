// Run with: npm test
import assert from "node:assert/strict";
import { test } from "node:test";
import { findProblem, measure } from "./frame-quality.ts";

const W = 160;
const H = 120;

function picture(value: (x: number, y: number) => number) {
  const rgba = new Uint8ClampedArray(W * H * 4);
  for (let y = 0; y < H; y++) {
    for (let x = 0; x < W; x++) rgba.fill(value(x, y), 4 * (y * W + x), 4 * (y * W + x) + 3);
  }
  return rgba;
}

const squares = (x: number, y: number) => (((x >> 3) + (y >> 3)) % 2 ? 220 : 40);
const blurred = (size: number) => (x: number, y: number) => {
  let sum = 0;
  for (let i = 0; i < size; i++) for (let j = 0; j < size; j++) sum += squares(x + i, y + j);
  return sum / size ** 2;
};
const quality = (value: (x: number, y: number) => number) => measure(picture(value), W, H);

test("more blur always means less sharpness", () => {
  const levels = [1, 2, 3, 5, 7].map((size) => quality(blurred(size)).sharpness);
  assert.deepEqual(
    levels,
    [...levels].sort((a, b) => b - a),
  );
});

test("a sharp picture is fine and a blurry one is noticed", () => {
  assert.equal(findProblem(quality(squares), "text"), null);
  assert.equal(findProblem(quality(blurred(7)), "text"), "blurry");
});

test("dim light does not make a sharp picture blurry", () => {
  const dim = quality((x, y) => squares(x, y) / 2);
  assert.ok(Math.abs(dim.sharpness / quality(squares).sharpness - 1) < 0.1);
});

test("darkness is reported before blur", () => {
  assert.equal(
    findProblem(
      quality(() => 8),
      "scene",
    ),
    "dark",
  );
});

test("a plain wall is not called blurry", () => {
  assert.equal(
    findProblem(
      quality(() => 180),
      "scene",
    ),
    null,
  );
});

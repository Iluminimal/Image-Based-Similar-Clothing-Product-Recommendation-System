import { describe, expect, it } from "vitest";
import { MIN_SIDE, moveBox, resizeBox, toPixels } from "./crop-box";

const box = { x: 0.2, y: 0.2, width: 0.5, height: 0.5 };
const close = (actual: object, expected: Record<string, number>) => {
  for (const [key, value] of Object.entries(expected)) expect(actual).toHaveProperty(key, expect.closeTo(value, 6));
};

describe("moveBox", () => {
  it("moves without changing the size", () => {
    close(moveBox(box, 0.1, -0.05), { x: 0.3, y: 0.15, width: 0.5, height: 0.5 });
  });

  it("stops at the edges of the photo", () => {
    close(moveBox(box, 9, 9), { x: 0.5, y: 0.5, width: 0.5, height: 0.5 });
    close(moveBox(box, -9, -9), { x: 0, y: 0, width: 0.5, height: 0.5 });
  });
});

describe("resizeBox", () => {
  it.each([
    ["nw", { x: 0.3, y: 0.3, width: 0.4, height: 0.4 }],
    ["ne", { x: 0.2, y: 0.3, width: 0.6, height: 0.4 }],
    ["sw", { x: 0.3, y: 0.2, width: 0.4, height: 0.6 }],
    ["se", { x: 0.2, y: 0.2, width: 0.6, height: 0.6 }],
  ] as const)("drags the %s corner while the opposite corner stays", (corner, expected) => {
    close(resizeBox(box, corner, 0.1, 0.1), expected);
  });

  it("never gets smaller than the minimum, even when dragged past the other corner", () => {
    close(resizeBox(box, "se", -9, -9), { x: 0.2, y: 0.2, width: MIN_SIDE, height: MIN_SIDE });
    close(resizeBox(box, "nw", 9, 9), { x: 0.6, y: 0.6, width: MIN_SIDE, height: MIN_SIDE });
  });

  it("never leaves the photo", () => {
    close(resizeBox(box, "nw", -9, -9), { x: 0, y: 0, width: 0.7, height: 0.7 });
    close(resizeBox(box, "se", 9, 9), { x: 0.2, y: 0.2, width: 0.8, height: 0.8 });
  });
});

describe("toPixels", () => {
  it("turns the fractions into whole pixels of the photo", () => {
    expect(toPixels(box, 1200, 1600)).toEqual({ sx: 240, sy: 320, sw: 600, sh: 800 });
  });

  it("stays inside the photo after rounding and keeps at least one pixel", () => {
    expect(toPixels({ x: 0.5, y: 0.5, width: 0.5, height: 0.5 }, 3, 3)).toEqual({ sx: 2, sy: 2, sw: 1, sh: 1 });
    expect(toPixels({ x: 0, y: 0, width: 0.001, height: 0.001 }, 100, 100)).toEqual({ sx: 0, sy: 0, sw: 1, sh: 1 });
  });
});

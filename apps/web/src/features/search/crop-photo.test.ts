import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cropPhoto } from "./crop-photo";

const drawImage = vi.fn();
const canvases: HTMLCanvasElement[] = [];

beforeEach(() => {
  drawImage.mockClear();
  // jsdom-д canvas байхгүй.
  canvases.length = 0;
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockImplementation(function (this: HTMLCanvasElement) {
    canvases.push(this);
    return { drawImage } as unknown as CanvasRenderingContext2D;
  } as never);
  vi.spyOn(HTMLCanvasElement.prototype, "toBlob").mockImplementation((done, type) =>
    done(new Blob(["jpeg"], { type: type ?? "" })),
  );
});
afterEach(() => vi.restoreAllMocks());

const bitmap = () => ({ width: 1000, height: 800, close: vi.fn() }) as unknown as ImageBitmap;

describe("cropPhoto", () => {
  it("draws only the chosen part, at its own size, and returns a JPEG", async () => {
    const source = bitmap();

    const file = await cropPhoto(new Blob(["x"]), { x: 0.1, y: 0.25, width: 0.5, height: 0.5 }, async () => source);

    expect([canvases[0]!.width, canvases[0]!.height]).toEqual([500, 400]);
    expect(drawImage).toHaveBeenCalledWith(source, 100, 200, 500, 400, 0, 0, 500, 400);
    expect([file.name, file.type]).toEqual(["photo.jpg", "image/jpeg"]);
    expect(source.close).toHaveBeenCalled();
  });

  it("releases the decoded photo even when encoding fails", async () => {
    vi.mocked(HTMLCanvasElement.prototype.toBlob).mockImplementation((done) => done(null));
    const source = bitmap();

    await expect(cropPhoto(new Blob(["x"]), { x: 0, y: 0, width: 1, height: 1 }, async () => source)).rejects.toThrow();
    expect(source.close).toHaveBeenCalled();
  });
});

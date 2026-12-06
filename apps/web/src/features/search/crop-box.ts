/** Зураг тайрах хүрээний тооцоо. Бүх хэмжээ зургийн өргөн, өндөрт харьцуулсан 0..1. */

export type CropBox = { x: number; y: number; width: number; height: number };
export type Corner = "nw" | "ne" | "sw" | "se";

export const CORNERS: readonly Corner[] = ["nw", "ne", "sw", "se"];
/** Хүрээний тал бүр зургийн талын энэ хэсгээс жижиг болохгүй. */
export const MIN_SIDE = 0.1;
/** Эхний хүрээ: ирмэгээс бага зэрэг дотогш тул дөрвөн булан тод харагдана. */
export const INITIAL_BOX: CropBox = { x: 0.08, y: 0.08, width: 0.84, height: 0.84 };

const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value));

/** Хэмжээг нь өөрчлөхгүй зөөнө; зургаас гарахгүй. */
export function moveBox(box: CropBox, dx: number, dy: number): CropBox {
  return { ...box, x: clamp(box.x + dx, 0, 1 - box.width), y: clamp(box.y + dy, 0, 1 - box.height) };
}

/** Нэг булангаас чирнэ; эсрэг булан байрандаа үлдэнэ. */
export function resizeBox(box: CropBox, corner: Corner, dx: number, dy: number): CropBox {
  let left = box.x;
  let top = box.y;
  let right = box.x + box.width;
  let bottom = box.y + box.height;
  if (corner.endsWith("w")) left = clamp(left + dx, 0, right - MIN_SIDE);
  else right = clamp(right + dx, left + MIN_SIDE, 1);
  if (corner.startsWith("n")) top = clamp(top + dy, 0, bottom - MIN_SIDE);
  else bottom = clamp(bottom + dy, top + MIN_SIDE, 1);
  return { x: left, y: top, width: right - left, height: bottom - top };
}

/** `drawImage`-д өгөх бүхэл pixel; зургаас гарахгүй, дор хаяж 1 pixel. */
export function toPixels(box: CropBox, width: number, height: number) {
  const sx = clamp(Math.round(box.x * width), 0, width - 1);
  const sy = clamp(Math.round(box.y * height), 0, height - 1);
  return {
    sx,
    sy,
    sw: clamp(Math.round(box.width * width), 1, width - sx),
    sh: clamp(Math.round(box.height * height), 1, height - sy),
  };
}

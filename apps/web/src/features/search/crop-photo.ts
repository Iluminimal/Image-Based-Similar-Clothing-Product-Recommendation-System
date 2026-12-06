import { toPixels, type CropBox } from "./crop-box";

const JPEG_QUALITY = 0.92;

/** Зургийн сонгосон хэсгийг шинэ JPEG болгоно. Бүгд browser-т хийгдэнэ, хаашаа ч илгээхгүй. */
export async function cropPhoto(
  photo: Blob,
  box: CropBox,
  decode: (blob: Blob) => Promise<ImageBitmap> = createImageBitmap,
): Promise<File> {
  const bitmap = await decode(photo);
  try {
    const { sx, sy, sw, sh } = toPixels(box, bitmap.width, bitmap.height);
    const canvas = document.createElement("canvas");
    canvas.width = sw;
    canvas.height = sh;
    const context = canvas.getContext("2d");
    if (!context) throw new Error("canvas is not available");
    context.drawImage(bitmap, sx, sy, sw, sh, 0, 0, sw, sh);
    const jpeg = await new Promise<Blob>((resolve, reject) =>
      canvas.toBlob(
        (blob) => (blob ? resolve(blob) : reject(new Error("the browser could not encode the photo"))),
        "image/jpeg",
        JPEG_QUALITY,
      ),
    );
    return new File([jpeg], "photo.jpg", { type: "image/jpeg" });
  } finally {
    bitmap.close();
  }
}

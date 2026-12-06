"use client";

import { useTranslations } from "next-intl";
import dynamic from "next/dynamic";
import Image from "next/image";
import "./zoom.css";
import { useRef, useState, type PointerEvent } from "react";
import { cn } from "@/lib/utils";
import type { Product } from "./product";

type Photo = Product["image"];
type Props = {
  product: Pick<Product, "name" | "image">;
  /** Бүтээгдэхүүний бүх зураг, эхнийх нь харагдана. Одоогоор нэг бүтээгдэхүүнд нэг зураг. */
  images?: Photo[];
};

const SWIPE = 45; // хуудас эргүүлэхэд хэрэгтэй хэвтээ зайн px

const loadZoom = () => import("./photo-zoom-dialog");
const PhotoZoomDialog = dynamic(() => loadZoom().then((m) => m.PhotoZoomDialog), { ssr: false });

/**
 * Барааны зургууд. Том зургууд хооронд аажмаар солигдоно (cross-fade). Swipe (touch) эсвэл жижиг зургаар
 * сольж болно. Хулгана том зураг дээр очвол заагчийн орчмыг томруулна (globals.css дахь `.zoom-stage`-г үзнэ
 * үү). Товшвол бүтэн хэмжээгээр нээгдэнэ. Нэг зурагтай бол жижиг зургийн мөр, swipe байхгүй.
 */
export function ProductGallery({ product, images: given }: Props) {
  const t = useTranslations("catalog");
  const images = given?.length ? given : [product.image];
  const [index, setIndex] = useState(0);
  const [zoomed, setZoomed] = useState(false);
  // Dialog-ийг анх нээснээс хойш хадгална, ингэснээр хаагдах animation нь харагдана.
  const [askedToZoom, setAskedToZoom] = useState(false);
  const stage = useRef<HTMLButtonElement>(null);
  const touchStart = useRef<number | null>(null);
  const current = images[index] ?? images[0]!;
  const go = (to: number) => setIndex((to + images.length) % images.length);

  // Заагч секундэд олон удаа хөдөлдөг тул state-ээр дамжуулалгүй том зурагт шууд бичнэ.
  function zoomAt(event: PointerEvent<HTMLButtonElement>) {
    const box = stage.current;
    if (!box || event.pointerType !== "mouse") return;
    const rect = box.getBoundingClientRect();
    box.style.setProperty("--zx", `${((event.clientX - rect.left) / rect.width) * 100}%`);
    box.style.setProperty("--zy", `${((event.clientY - rect.top) / rect.height) * 100}%`);
    box.dataset.zoom = "true";
  }

  return (
    <div className="flex flex-col gap-3 lg:flex-row-reverse">
      <button
        ref={stage}
        type="button"
        aria-label={t("enlargePhoto", { name: product.name })}
        aria-haspopup="dialog"
        aria-expanded={zoomed}
        onClick={() => {
          setAskedToZoom(true);
          setZoomed(true);
        }}
        onFocus={() => void loadZoom()}
        className="zoom-stage tile focus-visible:ring-ring/50 relative aspect-[3/4] flex-1 cursor-zoom-in touch-pan-y outline-none focus-visible:ring-3 dark:bg-white"
        onPointerMove={zoomAt}
        onPointerEnter={(event) => {
          void loadZoom();
          zoomAt(event);
        }}
        onPointerLeave={() => {
          if (stage.current) stage.current.dataset.zoom = "false";
        }}
        onPointerDown={(event) => {
          touchStart.current = event.pointerType === "touch" ? event.clientX : null;
        }}
        onPointerUp={(event) => {
          const from = touchStart.current;
          touchStart.current = null;
          if (from === null || images.length < 2) return;
          const travelled = event.clientX - from;
          if (Math.abs(travelled) > SWIPE) go(index + (travelled < 0 ? 1 : -1));
        }}
      >
        {images.map((photo, i) => (
          <Image
            key={photo.thumb_800}
            src={photo.thumb_800}
            alt={i === index ? product.name : ""}
            aria-hidden={i === index ? undefined : true}
            width={800}
            height={1067}
            sizes="(min-width: 1024px) 40vw, 100vw"
            priority={i === 0}
            loading={i === 0 ? undefined : "lazy"}
            placeholder={photo.blur_data_url ? "blur" : "empty"}
            blurDataURL={photo.blur_data_url ?? undefined}
            data-active={i === index}
            className={cn(
              "zoom-image absolute inset-0 size-full object-cover mix-blend-multiply dark:mix-blend-normal",
              i === index ? "opacity-100" : "pointer-events-none opacity-0",
            )}
          />
        ))}
      </button>
      {askedToZoom && (
        <PhotoZoomDialog
          open={zoomed}
          onOpenChange={setZoomed}
          name={product.name}
          src={current.thumb_800}
          returnFocusTo={stage}
        />
      )}

      {images.length > 1 && (
        <ul className="flex gap-2 lg:flex-col" aria-label={t("photos")}>
          {images.map((img, i) => (
            <li key={img.thumb_400}>
              <button
                type="button"
                aria-label={t("showPhoto", { number: i + 1 })}
                aria-current={i === index}
                onClick={() => setIndex(i)}
                className={cn(
                  "relative block aspect-[3/4] w-16 overflow-hidden rounded-xl border-2 transition-[opacity,border-color] duration-300 outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                  i === index ? "border-foreground" : "border-transparent opacity-60 hover:opacity-100",
                )}
              >
                <Image src={img.thumb_400} alt="" width={64} height={85} className="size-full object-cover" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

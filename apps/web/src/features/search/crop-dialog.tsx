"use client";

import { Loader2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { cn } from "@/lib/utils";
import { CORNERS, INITIAL_BOX, moveBox, resizeBox, type Corner, type CropBox } from "./crop-box";
import { cropPhoto } from "./crop-photo";

type Props = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** Тайрах эх зураг (өмнө тайрсан бол ч эх нь). */
  photo: File;
  /** Өмнө сонгосон хүрээ. */
  initial?: CropBox;
  onCrop: (cropped: File, box: CropBox) => void;
};

// Сум товч нэг даралтаар хэр хол явах вэ; Shift-тэй бол их.
const STEP = 0.02;
const BIG_STEP = 0.1;
const ARROWS: Record<string, [number, number]> = {
  ArrowLeft: [-1, 0],
  ArrowRight: [1, 0],
  ArrowUp: [0, -1],
  ArrowDown: [0, 1],
};
// Булангийн дарах талбай 44px бөгөөд хүрээн дотогш чиглэнэ (зургийн ирмэг дээр тайрагдахгүй). Харагдах тэмдэг нь
// яг хүрээний буланд байна.
const PLACE: Record<Corner, string> = {
  nw: "top-0 left-0 items-start justify-start cursor-nwse-resize [&>span]:border-t-4 [&>span]:border-l-4",
  ne: "top-0 right-0 items-start justify-end cursor-nesw-resize [&>span]:border-t-4 [&>span]:border-r-4",
  sw: "bottom-0 left-0 items-end justify-start cursor-nesw-resize [&>span]:border-b-4 [&>span]:border-l-4",
  se: "right-0 bottom-0 items-end justify-end cursor-nwse-resize [&>span]:border-b-4 [&>span]:border-r-4",
};

/**
 * Хайхаас өмнө зургийг тайрах цонх. Хүрээг чирж зөөнө, буланг чирж хэмжээг нь өөрчилнө (хулгана, хуруу).
 * Гараас: хүрээ эсвэл булан дээр focus аваад сум дарна (Shift-тэй бол том алхмаар).
 */
export function CropDialog({ open, onOpenChange, photo, initial = INITIAL_BOX, onCrop }: Props) {
  const t = useTranslations("search.crop");
  const [box, setBox] = useState(initial);
  const [url, setUrl] = useState<string>();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const stage = useRef<HTMLDivElement>(null);
  const drag = useRef<{ target: Corner | "move"; x: number; y: number; box: CropBox } | null>(null);

  useEffect(() => {
    const created = URL.createObjectURL(photo);
    // eslint-disable-next-line react-hooks/set-state-in-effect -- blob URL-ийг effect-д үүсгэж, effect-д нь чөлөөлнө
    setUrl(created);
    return () => URL.revokeObjectURL(created);
  }, [photo]);

  const apply = (target: Corner | "move", from: CropBox, dx: number, dy: number) =>
    setBox(target === "move" ? moveBox(from, dx, dy) : resizeBox(from, target, dx, dy));

  const startDrag = (target: Corner | "move", event: PointerEvent) => {
    event.preventDefault();
    event.stopPropagation();
    event.currentTarget.setPointerCapture?.(event.pointerId);
    drag.current = { target, x: event.clientX, y: event.clientY, box };
  };
  const onPointerMove = (event: PointerEvent) => {
    const current = drag.current;
    const area = stage.current?.getBoundingClientRect();
    if (!current || !area?.width || !area.height) return;
    apply(current.target, current.box, (event.clientX - current.x) / area.width, (event.clientY - current.y) / area.height);
  };
  const endDrag = () => {
    drag.current = null;
  };

  const onKey = (target: Corner | "move", event: KeyboardEvent) => {
    const arrow = ARROWS[event.key];
    if (!arrow) return;
    event.preventDefault();
    event.stopPropagation();
    const step = event.shiftKey ? BIG_STEP : STEP;
    apply(target, box, arrow[0] * step, arrow[1] * step);
  };

  const confirm = async () => {
    setBusy(true);
    setFailed(false);
    try {
      onCrop(await cropPhoto(photo, box), box);
      onOpenChange(false);
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };

  const percent = (value: number) => `${(value * 100).toFixed(2)}%`;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-[min(94vw,40rem)]">
        <DialogHeader>
          <DialogTitle>{t("title")}</DialogTitle>
          <DialogDescription>{t("hint")}</DialogDescription>
        </DialogHeader>
        <div className="flex justify-center">
          <div ref={stage} className="relative w-fit max-w-full overflow-hidden select-none">
            {url && (
              // eslint-disable-next-line @next/next/no-img-element -- локал blob URL, optimize хийх боломжгүй
              <img src={url} alt={t("photo")} draggable={false} className="block max-h-[56dvh] w-auto max-w-full" />
            )}
            <div
              role="group"
              tabIndex={0}
              aria-label={t("area")}
              data-testid="crop-area"
              style={{ left: percent(box.x), top: percent(box.y), width: percent(box.width), height: percent(box.height) }}
              className="focus-visible:ring-ring absolute cursor-move touch-none border-2 border-white shadow-[0_0_0_100vmax_rgb(0_0_0/0.55)] outline-none focus-visible:ring-3"
              onPointerDown={(event) => startDrag("move", event)}
              onPointerMove={onPointerMove}
              onPointerUp={endDrag}
              onPointerCancel={endDrag}
              onKeyDown={(event) => onKey("move", event)}
            >
              {CORNERS.map((corner) => (
                <button
                  key={corner}
                  type="button"
                  aria-label={t(`corner.${corner}`)}
                  className={cn(
                    "focus-visible:ring-ring absolute flex size-11 touch-none outline-none focus-visible:ring-3",
                    PLACE[corner],
                  )}
                  onPointerDown={(event) => startDrag(corner, event)}
                  onPointerMove={onPointerMove}
                  onPointerUp={endDrag}
                  onPointerCancel={endDrag}
                  onKeyDown={(event) => onKey(corner, event)}
                >
                  <span aria-hidden className="size-5 border-white drop-shadow-[0_0_2px_rgb(0_0_0/0.8)]" />
                </button>
              ))}
            </div>
          </div>
        </div>
        <p role="status" className="sr-only">
          {t("size", { width: Math.round(box.width * 100), height: Math.round(box.height * 100) })}
        </p>
        {failed && (
          <p role="alert" className="text-destructive type-caption">
            {t("failed")}
          </p>
        )}
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {t("cancel")}
          </Button>
          <Button disabled={busy} onClick={() => void confirm()}>
            {busy && <Loader2 aria-hidden className="animate-spin" />} {t("apply")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

"use client";

import { useTranslations } from "next-intl";
import Image from "next/image";
import type { RefObject } from "react";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";

type Props = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  name: string;
  src: string;
  /** Хаахад focus буцаж очих товч. */
  returnFocusTo: RefObject<HTMLButtonElement | null>;
};

/** Барааны зургийг бүтэн хэмжээгээр харуулна. Dialog library хэрэгтэй тул `ProductGallery` анх дарахад л ачаална. */
export function PhotoZoomDialog({ open, onOpenChange, name, src, returnFocusTo }: Props) {
  const t = useTranslations("catalog");

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        className="max-h-[92dvh] w-auto max-w-[min(92vw,640px)] p-2"
        onCloseAutoFocus={(event) => {
          event.preventDefault();
          returnFocusTo.current?.focus();
        }}
      >
        <DialogTitle className="sr-only">{name}</DialogTitle>
        <DialogDescription className="sr-only">{t("fullSizePhoto")}</DialogDescription>
        <Image
          src={src}
          alt={name}
          width={800}
          height={1067}
          sizes="(min-width: 640px) 640px, 92vw"
          className="max-h-[84dvh] w-auto rounded-xl object-contain"
        />
      </DialogContent>
    </Dialog>
  );
}

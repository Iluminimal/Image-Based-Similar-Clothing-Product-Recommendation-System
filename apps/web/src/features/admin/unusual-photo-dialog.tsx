"use client";

import { Loader2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

type Props = {
  open: boolean;
  pending: boolean;
  onCancel: () => void;
  onConfirm: () => void;
};

/**
 * API зураг каталогийн бараатай төстэй биш гэж үзэхэд ажилтнаас асууна. Хориглохгүй: зөв зураг бол
 * баталгаажуулж хадгална, ингэснээ үйлдлийн журналд бичнэ.
 */
export function UnusualPhotoDialog({ open, pending, onCancel, onConfirm }: Props) {
  const t = useTranslations("admin.unusualPhoto");

  return (
    <Dialog open={open} onOpenChange={(next) => !next && onCancel()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{t("title")}</DialogTitle>
          <DialogDescription>{t("description")}</DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <Button variant="outline" onClick={onCancel}>
            {t("change")}
          </Button>
          <Button disabled={pending} onClick={onConfirm}>
            {pending && <Loader2 aria-hidden className="animate-spin" />} {t("keep")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

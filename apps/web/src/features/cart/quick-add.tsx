"use client";

import { Loader2, Plus } from "lucide-react";
import { useTranslations } from "next-intl";
import { lazy, Suspense, useRef, useState } from "react";
import { flyToBag } from "@/components/motion/fly-to-bag";
import { useIsStaff } from "@/features/auth/use-role";
import type { Product } from "@/features/catalog/product";
import { sizesFor } from "@/features/catalog/sizes";
import { cn } from "@/lib/utils";
import { useBagPanel } from "./cart-ui-store";
import { useAddToCart } from "./use-cart";

// Popover library болон хэмжээ сонгогчийг хуудас нээхэд биш, товчийг анх дарахад ачаална.
const loadSizes = () => import("./quick-add-sizes");
const QuickAddSizes = lazy(() => loadSizes().then((m) => ({ default: m.QuickAddSizes })));

/**
 * Картаас шууд сагсанд нэмэх: хэмжээгүй бараа нэг товшилтоор нэмэгдэнэ. Хэмжээтэй бол хэмжээний жижиг цонх
 * нээгдэж, сонгомогц нэмэгдэнэ. Нэмсний дараа bag panel нээгдэж, юу нэмэгдсэнийг харуулна (барааны хуудастай
 * адил). Ажилтанд (худалдан авалт хийдэггүй) болон дууссан бараанд харагдахгүй. Хулганагүй дэлгэц дээр (утас)
 * үргэлж харагдана, хулганатай бол карт дээр очиход гарна.
 */
export function QuickAdd({ product, className }: { product: Product; className?: string }) {
  const t = useTranslations("catalog.quickAdd");
  const isStaff = useIsStaff();
  const add = useAddToCart();
  const openBag = useBagPanel((state) => state.setOpen);
  const setAdded = useBagPanel((state) => state.setAdded);
  const [open, setOpen] = useState(false);
  const [requested, setRequested] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  const sizes = sizesFor(product);
  if (isStaff || !product.in_stock) return null;

  const submit = (size: string) => {
    add.mutate(
      { product_id: product.id, size, quantity: 1 },
      {
        onSuccess: () => {
          flyToBag(trigger.current?.closest("article")?.querySelector("[data-card-photo] img"));
          setOpen(false);
          setAdded({ productId: product.id, size });
          openBag(true);
        },
      },
    );
  };

  const button = (onClick?: () => void) => (
    <button
      ref={trigger}
      type="button"
      aria-label={t("open", { name: product.name })}
      aria-haspopup={sizes ? "dialog" : undefined}
      disabled={add.isPending}
      onClick={onClick}
      // Хулгана ойртох эсвэл focus очих үед урьдчилан ачаалж эхэлнэ. Ингэснээр дарахад хүлээлгэхгүй.
      onPointerEnter={sizes ? () => void loadSizes() : undefined}
      onFocus={sizes ? () => void loadSizes() : undefined}
      className={cn(
        "bg-background/90 text-foreground hover:bg-background focus-visible:ring-ring/50 grid size-10 place-items-center rounded-full shadow-sm backdrop-blur outline-none transition-[opacity,background-color] focus-visible:ring-3 disabled:opacity-60",
        // Hover дэмждэг төхөөрөмж дээр карт дээр очих эсвэл focus авахад харагдана; утсан дээр үргэлж
        // харагдана.
        "opacity-0 group-focus-within:opacity-100 group-hover:opacity-100 pointer-coarse:opacity-100 data-[state=open]:opacity-100",
        className,
      )}
    >
      {add.isPending ? <Loader2 aria-hidden className="size-4 animate-spin" /> : <Plus aria-hidden className="size-5" />}
    </button>
  );

  if (!sizes) return button(() => submit(""));
  const first = button(() => {
    setRequested(true);
    setOpen(true);
  });
  if (!requested) return first;
  // Ачаалж дуустал ижил товч хэвээр харагдана, тиймээс анивчихгүй.
  return (
    <Suspense fallback={first}>
      <QuickAddSizes
        open={open}
        onOpenChange={setOpen}
        trigger={button()}
        label={t("chooseSize", { name: product.name })}
        sizes={sizes.sizes}
        onChoose={submit}
      />
    </Suspense>
  );
}

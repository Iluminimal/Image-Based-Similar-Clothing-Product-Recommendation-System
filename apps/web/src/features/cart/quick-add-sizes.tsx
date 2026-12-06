"use client";

import type { ReactElement } from "react";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { SizeSelector } from "@/features/catalog/size-selector";

type Props = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** Цонхыг нээдэг товч. */
  trigger: ReactElement;
  label: string;
  sizes: string[];
  onChoose: (size: string) => void;
};

/** Картын "+" товчны хэмжээний цонх. Popover library хэрэгтэй тул `QuickAdd` анх товшиход л ачаална. */
export function QuickAddSizes({ open, onOpenChange, trigger, label, sizes, onChoose }: Props) {
  return (
    <Popover open={open} onOpenChange={onOpenChange}>
      <PopoverTrigger asChild>{trigger}</PopoverTrigger>
      <PopoverContent align="end" side="top" className="w-auto max-w-[min(20rem,calc(100vw-2rem))] gap-0 p-4">
        <SizeSelector label={label} sizes={sizes} value={null} onChange={onChoose} />
      </PopoverContent>
    </Popover>
  );
}

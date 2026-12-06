"use client";

import { useTranslations } from "next-intl";
import type { ReactElement } from "react";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { HTML_LANG, LOCALES, NATIVE_NAME, isLocale, type Locale } from "@/i18n/config";

type Props = {
  /** Цэсийг нээдэг товч. */
  trigger: ReactElement;
  active: Locale;
  onPick: (locale: Locale) => void;
};

/** Хэлний жагсаалт. Dropdown library хэрэгтэй тул `LanguageSwitcher` анх товшиход л ачаална. */
export function LanguageMenu({ trigger, active, onPick }: Props) {
  const t = useTranslations("layout");

  return (
    <DropdownMenu modal={false} defaultOpen>
      <DropdownMenuTrigger asChild>{trigger}</DropdownMenuTrigger>
      <DropdownMenuContent side="top" align="end" className="w-56">
        <DropdownMenuLabel>{t("language.label")}</DropdownMenuLabel>
        <DropdownMenuRadioGroup
          value={active}
          onValueChange={(value) => isLocale(value) && value !== active && onPick(value)}
          aria-label={t("language.label")}
        >
          {LOCALES.map((locale) => (
            <DropdownMenuRadioItem key={locale} value={locale} lang={HTML_LANG[locale]}>
              {NATIVE_NAME[locale]}
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

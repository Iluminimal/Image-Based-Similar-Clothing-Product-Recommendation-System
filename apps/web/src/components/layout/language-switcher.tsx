"use client";

import { ChevronDown, Globe } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { lazy, Suspense, useState, useTransition, type ComponentProps } from "react";
import { setLocale } from "@/i18n/actions";
import { HTML_LANG, NATIVE_NAME, type Locale } from "@/i18n/config";

const loadMenu = () => import("./language-menu");
const LanguageMenu = lazy(() => loadMenu().then((m) => ({ default: m.LanguageMenu })));

/**
 * Footer дээрх бөмбөрцөг icon, одоогийн хэлтэй. Дарахад хэлний жагсаалт дээшээ нээгдэнэ. Сонголтыг cookie-д
 * хадгалж, одоогийн хуудсыг шинэ хэлээр дахин зурна: URL, scroll, сагс хэвээр үлдэнэ.
 */
export function LanguageSwitcher() {
  const t = useTranslations("layout");
  const active = useLocale() as Locale;
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const [requested, setRequested] = useState(false);

  function apply(save: () => Promise<void>) {
    startTransition(async () => {
      await save();
      router.refresh();
    });
  }

  const button = (props: ComponentProps<"button">) => (
    <button
      {...props}
      type="button"
      aria-label={`${t("language.menu")}: ${NATIVE_NAME[active]}`}
      aria-busy={pending}
      disabled={pending}
      className="text-foreground/80 hover:text-foreground focus-visible:ring-ring/50 data-[state=open]:text-foreground flex items-center gap-1.5 rounded-sm transition-colors outline-none focus-visible:ring-3 disabled:opacity-60"
    >
      <Globe aria-hidden="true" className="size-3.5" />
      <span lang={HTML_LANG[active]}>{NATIVE_NAME[active]}</span>
      <ChevronDown aria-hidden="true" className="size-3" />
    </button>
  );

  const first = button({
    "aria-haspopup": "menu",
    onClick: () => setRequested(true),
    onPointerEnter: () => void loadMenu(),
    onFocus: () => void loadMenu(),
  });
  if (!requested) return first;
  return (
    <Suspense fallback={first}>
      <LanguageMenu trigger={button({})} active={active} onPick={(locale) => apply(() => setLocale(locale))} />
    </Suspense>
  );
}

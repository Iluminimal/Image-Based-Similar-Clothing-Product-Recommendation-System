"use client";

import { AsYouType, getCountryCallingCode, parsePhoneNumberFromString, type CountryCode } from "libphonenumber-js/min";
import { ChevronDown } from "lucide-react";
import { useTranslations } from "next-intl";
import type { ComponentProps } from "react";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";

/** Утасны талбарт анхнаасаа сонгогдсон улс. */
export const DEFAULT_REGION: CountryCode = "MN";

/**
 * Санал болгох улсууд: бүх улсын оронд гол улсуудын богино жагсаалт, Монгол нэгдүгээрт. Өөр улсын
 * дугаарыг бүтнээр нь ("+39 ...") бичихэд бас ажиллана: сонгогч тэр улсыг бас харуулна.
 */
const MAIN_COUNTRIES = ["MN", "US", "GB", "CN", "RU", "KR", "JP", "KZ", "CA", "AU", "DE", "FR"] as const satisfies CountryCode[];
type MainCountry = (typeof MAIN_COUNTRIES)[number];

function isMainCountry(code: CountryCode): code is MainCountry {
  return (MAIN_COUNTRIES as readonly string[]).includes(code);
}

function flag(code: string) {
  return String.fromCodePoint(...[...code].map((c) => 0x1f1a5 + c.charCodeAt(0)));
}

/** Хүчинтэй харагдаж байвал олон улсын форматтай дугаар ("+97688112233"), үгүй бол null. */
export function toE164(text: string, region: CountryCode): string | null {
  const parsed = parsePhoneNumberFromString(text, region);
  return parsed?.isValid() ? parsed.number : null;
}

export type PhoneValue = { text: string; region: CountryCode };

/**
 * Улс сонгогч. Хаалттай үед туг, утасны код ("🇲🇳 +976"), нээхэд улсын нэртэй жагсаалт. Browser-ийн
 * өөрийн `<select>`-ийг харагдахгүй болгож дээр нь тавьсан: утсан дээр системийн сонгогч нээгдэж,
 * keyboard, screen reader ажиллана. `field`: маягтын талбар (хүрээтэй). `inline`: өөр талбар дотор.
 */
export function CountrySelect({
  value,
  onChange,
  variant = "field",
  className,
}: {
  value: CountryCode;
  onChange: (region: CountryCode) => void;
  variant?: "field" | "inline";
  className?: string;
}) {
  const t = useTranslations("auth.phone");
  // Богино жагсаалтад байхгүй ч бүтнээр нь ("+39 ...") бичсэн улсыг сонгох боломжтой байх ёстой.
  const codes: CountryCode[] = isMainCountry(value) ? [...MAIN_COUNTRIES] : [...MAIN_COUNTRIES, value];
  const countries = codes.map((code) => ({ code, name: isMainCountry(code) ? t(`countries.${code}`) : code }));
  return (
    <span
      className={cn(
        "text-foreground has-[select:focus-visible]:ring-ring/50 type-body relative inline-flex shrink-0 items-center justify-between gap-1.5 whitespace-nowrap has-[select:focus-visible]:ring-3",
        variant === "field"
          ? "border-field bg-card has-[select:focus-visible]:border-ring h-11 rounded-xl border pr-3 pl-4"
          : "rounded-lg px-2.5",
        className,
      )}
    >
      <span aria-hidden className="flex items-center gap-1.5">
        <span>{flag(value)}</span>
        <span className="tabular-nums">+{getCountryCallingCode(value)}</span>
      </span>
      <ChevronDown aria-hidden className="text-muted-foreground size-4 shrink-0" />
      <select
        aria-label={t("country")}
        value={value}
        onChange={(event) => onChange(event.target.value as CountryCode)}
        className="absolute inset-0 size-full cursor-pointer appearance-none opacity-0"
      >
        {countries.map(({ code, name }) => (
          <option key={code} value={code} aria-label={`${name} +${getCountryCallingCode(code)}`}>
            {flag(code)} {name} +{getCountryCallingCode(code)}
          </option>
        ))}
      </select>
    </span>
  );
}

/** Утасны талбарт бичсэнийг боловсруулна: бичих тусам форматлаж, "+"-аар эхэлсэн дугаараас улсыг сонгоно. */
export function typePhone(raw: string, region: CountryCode): PhoneValue {
  const typed = new AsYouType(region);
  const text = typed.input(raw);
  const country = typed.getCountry();
  return { text, region: raw.trim().startsWith("+") && country ? country : region };
}

/**
 * Утасны дугаарын талбар: улс сонгогч ба дугаар, бичихийн хэрээр форматлагдана. Бүтэн "+976 ..."
 * дугаар буулгавал сонгогч юу ч байсан ажиллана. Илгээх утгыг `toE164`-өөр авна.
 */
export function PhoneInput({
  value,
  onChange,
  invalid,
  ...props
}: {
  value: PhoneValue;
  onChange: (value: PhoneValue) => void;
  invalid?: boolean;
} & Omit<ComponentProps<typeof Input>, "value" | "onChange" | "type">) {
  const t = useTranslations("auth.phone");
  return (
    <div className="flex gap-2">
      <CountrySelect
        value={value.region}
        onChange={(region) => onChange({ text: value.text, region })}
        className="w-[7.25rem]"
      />
      <Input
        type="tel"
        inputMode="tel"
        autoComplete="tel"
        placeholder={t("number")}
        value={value.text}
        aria-invalid={invalid}
        onChange={(event) => onChange(typePhone(event.target.value, value.region))}
        className="min-w-0 flex-1"
        {...props}
      />
    </div>
  );
}

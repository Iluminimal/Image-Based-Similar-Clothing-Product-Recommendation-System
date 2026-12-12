"use client";

import type { CountryCode } from "libphonenumber-js/min";
import { useTranslations } from "next-intl";
import { FloatingLabel, floatingInputClass } from "@/components/forms/floating-label";
import { cn } from "@/lib/utils";
import { CountrySelect } from "./phone-input";

/**
 * Нэвтрэх хуудасны цорын ганц талбар: имэйл эсвэл утасны дугаар. Талбарт юм бичмэгц label дээш
 * хөвнө. Утасны дугаар бол талбар дотор улс сонгогч гарна.
 */
export function IdentifierField({
  value,
  onChange,
  phone,
  region,
  onRegionChange,
  error,
}: {
  value: string;
  onChange: (value: string) => void;
  /** Бичсэн зүйл утасны дугаар бол улс сонгогчийг харуулна. */
  phone: boolean;
  region: CountryCode;
  onRegionChange: (region: CountryCode) => void;
  error?: string;
}) {
  const t = useTranslations("auth.identifier");
  return (
    <div className="space-y-2">
      <div className={cn("group relative", error && "animate-shake")}>
        {phone && (
          <div className="absolute inset-y-0 left-0 z-10 flex items-center gap-2 pl-2">
            <CountrySelect variant="inline" value={region} onChange={onRegionChange} className="h-10 w-[6.25rem]" />
            <span aria-hidden className="bg-border h-6 w-px" />
          </div>
        )}
        <input
          id="identifier"
          name="identifier"
          type="text"
          value={value}
          onChange={(event) => onChange(event.target.value)}
          // "username webauthn" нь password manager болон passkey-д энд өөрсдийгөө санал болгох
          // боломж өгнө.
          autoComplete="username webauthn"
          inputMode={phone ? "tel" : "email"}
          autoCapitalize="none"
          autoCorrect="off"
          spellCheck={false}
          autoFocus
          placeholder=" "
          aria-invalid={Boolean(error)}
          aria-describedby={error ? "identifier-error" : undefined}
          className={cn(floatingInputClass, phone && "pl-[8.25rem]")}
        />
        <FloatingLabel htmlFor="identifier" className={phone ? "left-[8.25rem]" : undefined}>
          {t("label")}
        </FloatingLabel>
      </div>
      {error && (
        <p id="identifier-error" role="alert" className="text-destructive animate-in fade-in slide-in-from-top-1 type-caption duration-300">
          {error}
        </p>
      )}
    </div>
  );
}

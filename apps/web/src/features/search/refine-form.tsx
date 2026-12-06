"use client";

import { Wand2, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

const MAX_LENGTH = 200;

type Props = {
  /** Үр дүнд одоо хэрэглэгдэж буй нарийсгалт. */
  applied: string;
  onSubmit: (text: string) => void;
};

/**
 * "Like this but in blue": зурагт үг нэмнэ (hybrid search). Хоосон текст зөвхөн зургийн хайлт руу
 * буцна. Ганц талбартай тул form-ын library ашиглахгүй: энэ хайрцаг барааны хуудсанд гардаг бөгөөд
 * тэр хуудсыг хөнгөн байлгах хэрэгтэй.
 */
export function RefineForm({ applied, onSubmit }: Props) {
  const t = useTranslations("search.refine");
  const [draft, setDraft] = useState(applied);
  // Гаднаас `applied` солигдвол талбар түүнийг дагана.
  const [followed, setFollowed] = useState(applied);
  if (followed !== applied) {
    setFollowed(applied);
    setDraft(applied);
  }

  function send(text: string) {
    setDraft(text);
    onSubmit(text);
  }

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        send(draft.trim());
      }}
      className="space-y-2"
      aria-label={t("label")}
    >
      <label htmlFor="refine" className="type-caption font-medium">
        {t("heading")}
      </label>
      <div className="flex gap-2">
        <div className="relative flex-1">
          <Input
            id="refine"
            name="text"
            autoComplete="off"
            enterKeyHint="search"
            placeholder={t("placeholder")}
            maxLength={MAX_LENGTH}
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            className="h-10 rounded-xl pr-9"
          />
          {applied && (
            <button
              type="button"
              aria-label={t("clear")}
              onClick={() => send("")}
              className="text-muted-foreground hover:text-foreground absolute top-1/2 right-2 grid size-6 -translate-y-1/2 place-items-center rounded-full"
            >
              <X className="size-4" />
            </button>
          )}
        </div>
        <Button type="submit" size="lg" className="h-10 px-4">
          <Wand2 /> {t("submit")}
        </Button>
      </div>
    </form>
  );
}

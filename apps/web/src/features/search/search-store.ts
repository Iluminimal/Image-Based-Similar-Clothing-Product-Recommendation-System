import { create } from "zustand";
import { emptyFilters, type CatalogFilters } from "@/features/catalog/filters";
import type { CropBox } from "./crop-box";

export type PickedImage = {
  /** Шинэ зураг бүрд өөрчлөгдөнө. Query key-д ордог тул өөр зургуудын үр дүн холилдохгүй. */
  id: number;
  file: File;
  /** Preview-ийн Object URL. Зургийг солих, устгах үед revoke хийнэ. */
  previewUrl: string;
  /** Тайрсан зураг бол эх зураг ба сонгосон хүрээ: дахин тайрах, буцаахад хэрэгтэй. */
  crop?: { original: File; box: CropBox };
};

type SearchState = {
  image: PickedImage | null;
  filters: CatalogFilters;
  /** Хэрэглэгчийн сонгосон ангилал (null = аль ч). Илрүүлсэн ангилал зөвхөн санал. */
  articleType: string | null;
  refinement: string;
  /** Зураг дээр олдсон хувцасны аль нь хайгдах вэ (API-ийн `regions` дахь индекс, 0 = хамгийн тод). */
  regionIndex: number;
  /** true бол нэг хувцасны (`regionIndex`) дэлгэрэнгүй харагдац; false бол бүх хувцас нэг дор. */
  focused: boolean;
  setImage: (file: File) => void;
  /** Одоогийн зургийг тайрсан хэсгээр нь солино. */
  applyCrop: (cropped: File, box: CropBox) => void;
  /** Тайрахаас өмнөх зураг руу буцна. */
  restorePhoto: () => void;
  clearImage: () => void;
  setFilters: (filters: CatalogFilters) => void;
  setArticleType: (articleType: string | null) => void;
  setRefinement: (text: string) => void;
  /** Нэг хувцас руу шилжиж, түүнийг л хайна. */
  focusRegion: (index: number) => void;
  /** Бүх хувцасны нэгдсэн харагдац руу буцна. */
  showAllGarments: () => void;
};

let nextId = 1;

/**
 * Зургаар хайлтын жижиг client state. Зургийг зөвхөн энд, санах ойд хадгална (localStorage, server-т хэзээ ч
 * хадгалахгүй). Нүүр хуудас зургаа /search руу үүгээр дамжуулна.
 */
export const useSearchStore = create<SearchState>((set, get) => ({
  image: null,
  filters: emptyFilters(),
  articleType: null,
  refinement: "",
  regionIndex: 0,
  focused: false,
  setImage: (file) => {
    const previous = get().image;
    if (previous) URL.revokeObjectURL(previous.previewUrl);
    set({
      image: { id: nextId++, file, previewUrl: URL.createObjectURL(file) },
      articleType: null,
      refinement: "",
      regionIndex: 0,
      focused: false,
    });
  },
  applyCrop: (cropped, box) => {
    const previous = get().image;
    if (!previous) return;
    URL.revokeObjectURL(previous.previewUrl);
    // Зураг өөр болсон тул олдсон хувцас, ангилал дахин тодорхойлогдоно. Бичсэн үг, шүүлтүүр хэвээр.
    set({
      image: {
        id: nextId++,
        file: cropped,
        previewUrl: URL.createObjectURL(cropped),
        crop: { original: previous.crop?.original ?? previous.file, box },
      },
      articleType: null,
      regionIndex: 0,
      focused: false,
    });
  },
  restorePhoto: () => {
    const previous = get().image;
    if (!previous?.crop) return;
    URL.revokeObjectURL(previous.previewUrl);
    const { original } = previous.crop;
    set({
      image: { id: nextId++, file: original, previewUrl: URL.createObjectURL(original) },
      articleType: null,
      regionIndex: 0,
      focused: false,
    });
  },
  clearImage: () => {
    const previous = get().image;
    if (previous) URL.revokeObjectURL(previous.previewUrl);
    set({ image: null, articleType: null, refinement: "", regionIndex: 0, focused: false });
  },
  setFilters: (filters) => set({ filters }),
  setArticleType: (articleType) => set({ articleType }),
  setRefinement: (refinement) => set({ refinement }),
  focusRegion: (regionIndex) => set({ regionIndex, focused: true }),
  showAllGarments: () => set({ regionIndex: 0, focused: false }),
}));

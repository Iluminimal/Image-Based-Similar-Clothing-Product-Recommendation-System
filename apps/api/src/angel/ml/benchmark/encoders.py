"""Зургийн embedding гаргадаг загваруудын нийтлэг интерфейс, харьцуулалтад зориулсан.

Production-ийн `EmbeddingService` нь текст шаарддаг (ResNet-д байхгүй) ба 224x224/512 хэмжээсийг
шууд тооцдог тул харьцуулалт өөр жижиг интерфейс ашиглана. Бүх загвар ЯГ ИЖИЛ оролт авна:
`to_clip_array`-ийн гаргасан 224x224 uint8 массив (ingestion-ийн бодсон тэр). Ингэснээр зөрүү нь
загвараас гарна, preprocessing-ээс биш. Загвар бүр зөвхөн өөрийн mean/std-ээр normalize хийнэ.
Текст хэсэгтэй загвар (`TextEncoder`) текст хайлт, тодруулга, ангилал танихад мөн оролцоно.
"""

import json
from collections.abc import Callable, Sequence
from typing import Any, Protocol, runtime_checkable

import numpy as np
import torch

from angel.ml.embeddings import Embeddings, ImageArrays
from angel.ml.fashion_clip import MODEL_REVISION as FASHION_CLIP_REVISION
from angel.ml.fashion_clip import FashionClipEmbedder
from angel.ml.gpu import GPU_LOCK
from angel.ml.preprocess import CLIP_SIZE

MARQO_REPO = "Marqo/marqo-fashionSigLIP"
# Weights-ийг тогтсон commit-оос л авна (өөр машин, өөр өдөр ижил embedding гаргахын тулд).
MARQO_REVISION = "c56244cc94f92419e8369fa71efdaf403b124ce8"
# FashionCLIP 2.0 яг энэ checkpoint-оос эхэлж хувцасны өгөгдөл дээр сургагдсан (model card).
CLIP_LAION_REPO = "laion/CLIP-ViT-B-32-laion2B-s34B-b79K"
CLIP_LAION_REVISION = "1a25a446712ba5ee05982a381eed697ef9b435cf"
_MARQO_TOKENIZER_FILES = (
    "special_tokens_map.json",
    "spiece.model",
    "tokenizer.json",
    "tokenizer_config.json",
)
_IMAGENET_MEAN = (0.485, 0.456, 0.406)
_IMAGENET_STD = (0.229, 0.224, 0.225)


class ImageEncoder(Protocol):
    name: str
    version: str
    dimension: int

    def load(self) -> None: ...

    def encode(self, arrays: ImageArrays) -> Embeddings:
        """(n, 224, 224, 3) uint8 -> (n, dimension) float32, мөр бүр L2-normalize хийгдсэн."""
        ...

    def parameters(self) -> int:
        """Зургийн хэсгийн (vision tower) параметрийн тоо."""
        ...

    def close(self) -> None: ...


@runtime_checkable
class TextEncoder(ImageEncoder, Protocol):
    """Зураг, текстийг нэг орон зайд буулгадаг загвар (CLIP маягийн)."""

    def encode_texts(self, texts: Sequence[str]) -> Embeddings:
        """Текст бүрийн embedding (n, dimension), зурагтай ижил орон зайд, L2-normalize хийгдсэн."""
        ...

    def text_parameters(self) -> int:
        """Текстийн хэсгийн (text tower) параметрийн тоо."""
        ...


def text_encoder(encoder: ImageEncoder) -> TextEncoder | None:
    """Текст хэсэгтэй загвар бол түүнийг, ResNet шиг зөвхөн зургийнх бол None."""
    return encoder if isinstance(encoder, TextEncoder) else None


def _normalize(features: torch.Tensor) -> Embeddings:
    features = features.float()
    features = features / features.norm(dim=-1, keepdim=True).clamp_min(1e-12)
    return features.cpu().numpy().astype(np.float32, copy=False)


def _to_pixels(
    arrays: ImageArrays, device: torch.device, mean: tuple[float, ...], std: tuple[float, ...]
) -> torch.Tensor:
    if arrays.ndim != 4 or arrays.shape[1:] != (CLIP_SIZE, CLIP_SIZE, 3):
        raise ValueError(f"expected (n, {CLIP_SIZE}, {CLIP_SIZE}, 3) uint8, got {arrays.shape}")
    pixels = torch.from_numpy(np.ascontiguousarray(arrays)).to(device)
    pixels = pixels.permute(0, 3, 1, 2).float().div_(255.0)
    mean_t = torch.tensor(mean, device=device).view(1, 3, 1, 1)
    std_t = torch.tensor(std, device=device).view(1, 3, 1, 1)
    return (pixels - mean_t) / std_t


class FashionClipEncoder:
    """Production-д ажиллаж буй FashionCLIP (ViT-B/32): тэр л класс, өөрчлөлтгүй."""

    name = "fashion-clip"
    dimension = 512

    def __init__(self, device: torch.device) -> None:
        self._embedder = FashionClipEmbedder(device=device)
        self.version = f"fashion-clip@{FASHION_CLIP_REVISION[:8]}"

    def load(self) -> None:
        self._embedder.load()

    def encode(self, arrays: ImageArrays) -> Embeddings:
        return self._embedder.embed_arrays(arrays)

    def encode_texts(self, texts: Sequence[str]) -> Embeddings:
        return self._embedder.embed_texts(texts)

    def parameters(self) -> int:
        model = self._embedder._require_model()
        return sum(p.numel() for p in model.vision_model.parameters())

    def text_parameters(self) -> int:
        model = self._embedder._require_model()
        return sum(p.numel() for p in model.text_model.parameters())

    def close(self) -> None:
        self._embedder.close()


class MarqoSigLipEncoder:
    """Marqo-FashionSigLIP: fashion-д fine-tune хийсэн SigLIP ViT-B/16 (open_clip)."""

    name = "marqo-fashion-siglip"

    def __init__(self, device: torch.device) -> None:
        self._device = device
        self.version = f"marqo-fashion-siglip@{MARQO_REVISION[:8]}"
        self.dimension = 0  # load() дээр загвараас уншина
        self._model: Any = None
        self._tokenizer: Any = None
        self._mean: tuple[float, ...] = (0.5, 0.5, 0.5)
        self._std: tuple[float, ...] = (0.5, 0.5, 0.5)

    def load(self) -> None:
        import open_clip
        from huggingface_hub import snapshot_download
        from open_clip.tokenizer import HFTokenizer

        path = snapshot_download(
            MARQO_REPO,
            revision=MARQO_REVISION,
            allow_patterns=[
                "open_clip_config.json",
                "open_clip_model.safetensors",
                *_MARQO_TOKENIZER_FILES,
            ],
        )
        model, _, preprocess = open_clip.create_model_and_transforms(f"local-dir:{path}")
        # Config-д заасан tokenizer-ийг (timm/ViT-B-16-SigLIP) hub-аас revision-гүй татахын оронд
        # Marqo-гийн тогтсон commit дахь хуулбарыг нь ижил тохиргоогоор уншина.
        with open(f"{path}/open_clip_config.json", encoding="utf-8") as handle:
            text_cfg = json.load(handle)["model_cfg"]["text_cfg"]
        self._tokenizer = HFTokenizer(
            path, context_length=text_cfg["context_length"], **text_cfg.get("tokenizer_kwargs", {})
        )
        model = model.to(self._device).eval()
        config = getattr(model.visual, "preprocess_cfg", {})
        self._mean = tuple(config.get("mean", self._mean))
        self._std = tuple(config.get("std", self._std))
        size = config.get("size", CLIP_SIZE)
        side = tuple(size) if isinstance(size, (tuple, list)) else (size, size)
        if side != (CLIP_SIZE, CLIP_SIZE):
            raise RuntimeError(f"{MARQO_REPO} expects {size} input, benchmark feeds {CLIP_SIZE}")
        self._model = model
        del preprocess  # оролтыг бид өөрсдөө бэлддэг (бүх загварт ижил)
        with torch.inference_mode():
            probe = _to_pixels(
                np.zeros((1, CLIP_SIZE, CLIP_SIZE, 3), np.uint8),
                self._device,
                self._mean,
                self._std,
            )
            self.dimension = int(model.encode_image(probe).shape[-1])

    def encode(self, arrays: ImageArrays) -> Embeddings:
        model = self._require()
        with GPU_LOCK, torch.inference_mode():
            pixels = _to_pixels(arrays, self._device, self._mean, self._std)
            return _normalize(model.encode_image(pixels))

    def encode_texts(self, texts: Sequence[str]) -> Embeddings:
        model = self._require()
        with GPU_LOCK, torch.inference_mode():
            tokens = self._tokenizer(list(texts)).to(self._device)
            return _normalize(model.encode_text(tokens))

    def parameters(self) -> int:
        return int(sum(p.numel() for p in self._require().visual.parameters()))

    def text_parameters(self) -> int:
        return int(sum(p.numel() for p in self._require().text.parameters()))

    def close(self) -> None:
        self._model = None

    def _require(self) -> Any:
        if self._model is None:
            raise RuntimeError("model not loaded: call load() first")
        return self._model


class ClipLaionEncoder:
    """Хувцсанд тохируулаагүй энгийн CLIP ViT-B/32 (LAION-2B): FashionCLIP 2.0-ийн эхлэл.

    FashionCLIP-тэй ижил бүтэцтэй бөгөөд ижил кодоор (`CLIPModel.get_image_features`) ажиллана.
    Тиймээс хоёрын зөрүү нь зөвхөн хувцасны нэмэлт сургалтаас гарна."""

    name = "clip-laion2b"
    dimension = 512

    def __init__(self, device: torch.device) -> None:
        self._device = device
        self.version = f"clip-laion2b@{CLIP_LAION_REVISION[:8]}"
        self._model: Any = None
        self._tokenizer: Any = None
        self._mean: tuple[float, ...] = ()
        self._std: tuple[float, ...] = ()

    def load(self) -> None:
        from huggingface_hub import hf_hub_download
        from transformers import AutoTokenizer, CLIPModel

        config_path = hf_hub_download(
            CLIP_LAION_REPO, "preprocessor_config.json", revision=CLIP_LAION_REVISION
        )
        with open(config_path, encoding="utf-8") as handle:
            config = json.load(handle)
        size = config.get("crop_size", CLIP_SIZE)
        side = size.get("height", CLIP_SIZE) if isinstance(size, dict) else size
        if side != CLIP_SIZE:
            raise RuntimeError(
                f"{CLIP_LAION_REPO} expects {size} input, benchmark feeds {CLIP_SIZE}"
            )
        self._mean = tuple(config["image_mean"])
        self._std = tuple(config["image_std"])
        model = CLIPModel.from_pretrained(
            CLIP_LAION_REPO, revision=CLIP_LAION_REVISION, use_safetensors=True
        )
        torch.nn.Module.to(model, self._device)
        model.eval()  # type: ignore[no-untyped-call]
        self._tokenizer = AutoTokenizer.from_pretrained(
            CLIP_LAION_REPO, revision=CLIP_LAION_REVISION
        )
        self._model = model

    def encode(self, arrays: ImageArrays) -> Embeddings:
        model = self._require()
        with GPU_LOCK, torch.inference_mode():
            pixels = _to_pixels(arrays, self._device, self._mean, self._std)
            return _normalize(model.get_image_features(pixel_values=pixels).pooler_output)

    def encode_texts(self, texts: Sequence[str]) -> Embeddings:
        """FashionCLIP-ийн `embed_texts`-тэй ижил tokenization (max 77 token)."""
        model = self._require()
        tokens = self._tokenizer(
            list(texts), padding=True, truncation=True, max_length=77, return_tensors="pt"
        ).to(self._device)
        with GPU_LOCK, torch.inference_mode():
            return _normalize(model.get_text_features(**tokens).pooler_output)

    def parameters(self) -> int:
        return int(sum(p.numel() for p in self._require().vision_model.parameters()))

    def text_parameters(self) -> int:
        return int(sum(p.numel() for p in self._require().text_model.parameters()))

    def close(self) -> None:
        self._model = None

    def _require(self) -> Any:
        if self._model is None:
            raise RuntimeError("model not loaded: call load() first")
        return self._model


class ResNet50Encoder:
    """ImageNet-ээр сургасан ResNet-50 (fashion-ийн талаар юу ч мэдэхгүй CNN baseline).

    Embedding нь сүүлийн global average pooling-ийн гаралт (2048)."""

    name = "resnet50-imagenet"
    dimension = 2048

    def __init__(self, device: torch.device) -> None:
        self._device = device
        self.version = "resnet50-imagenet1k-v2"
        self._model: Any = None

    def load(self) -> None:
        from torchvision.models import ResNet50_Weights, resnet50

        model = resnet50(weights=ResNet50_Weights.IMAGENET1K_V2)
        model.fc = torch.nn.Identity()
        self._model = model.to(self._device).eval()

    def encode(self, arrays: ImageArrays) -> Embeddings:
        model = self._require()
        with GPU_LOCK, torch.inference_mode():
            pixels = _to_pixels(arrays, self._device, _IMAGENET_MEAN, _IMAGENET_STD)
            return _normalize(model(pixels))

    def parameters(self) -> int:
        return int(sum(p.numel() for p in self._require().parameters()))

    def close(self) -> None:
        self._model = None

    def _require(self) -> Any:
        if self._model is None:
            raise RuntimeError("model not loaded: call load() first")
        return self._model


ENCODERS: dict[str, Callable[[torch.device], ImageEncoder]] = {
    "fashion-clip": FashionClipEncoder,
    "clip-laion2b": ClipLaionEncoder,
    "marqo-fashion-siglip": MarqoSigLipEncoder,
    "resnet50-imagenet": ResNet50Encoder,
}


def build_encoder(name: str, device: torch.device) -> ImageEncoder:
    try:
        return ENCODERS[name](device)
    except KeyError:
        raise ValueError(f"unknown encoder {name!r}; choose from {sorted(ENCODERS)}") from None

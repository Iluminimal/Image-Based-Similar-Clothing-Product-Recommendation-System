### Image search (catalogue queries)

| Model | Dim | Vision params (M) | ms/image (batch 32) | mAP@10 category | mAP@10 colour | mAP@10 strict | P@10 category | nDCG@10 category |
|---|---|---|---|---|---|---|---|---|
| fashion-clip | 512 | 87.5 | 8.2 | 0.830 | 0.281 | 0.256 | 0.866 | 0.875 |
| clip-laion2b | 512 | 87.5 | 7.8 | 0.830 | 0.264* | 0.241* | 0.866 | 0.875 |
| marqo-fashion-siglip | 768 | 92.9 | 29.3 | 0.842* | 0.268* | 0.247* | 0.875 | 0.885 |
| resnet50-imagenet | 2048 | 23.5 | 11.4 | 0.750* | 0.183* | 0.162* | 0.799 | 0.811 |
| random ranking | - | - | - | 0.021 | 0.002 | 0.001 | 0.057 | 0.057 |

`*` = the 95% paired-bootstrap interval of the mAP@10 difference to `fashion-clip` excludes 0. 41885 queries over 41885 products.

### Image search: other metrics at K = 10

| Model | P@10 category | nDCG@10 category | hit@10 category | P@10 strict | nDCG@10 strict | hit@10 strict |
|---|---|---|---|---|---|---|
| fashion-clip | 0.866 | 0.875 | 0.988 | 0.348 | 0.372 | 0.843 |
| clip-laion2b | 0.866 | 0.875 | 0.988 | 0.333* | 0.357* | 0.836* |
| marqo-fashion-siglip | 0.875* | 0.885* | 0.990* | 0.342* | 0.365* | 0.846 |
| resnet50-imagenet | 0.799* | 0.811* | 0.977* | 0.239* | 0.260* | 0.725* |

`*` = the paired-bootstrap interval of that metric's difference excludes 0.

### Image search: mAP at each K

| Model | mAP@5 category | mAP@10 category | mAP@20 category | mAP@5 strict | mAP@10 strict | mAP@20 strict |
|---|---|---|---|---|---|---|
| fashion-clip | 0.857 | 0.830 | 0.803 | 0.299 | 0.256 | 0.220 |
| clip-laion2b | 0.857 | 0.830 | 0.803 | 0.284 | 0.241 | 0.205 |
| marqo-fashion-siglip | 0.869 | 0.842 | 0.815 | 0.287 | 0.247 | 0.213 |
| resnet50-imagenet | 0.785 | 0.750 | 0.719 | 0.201 | 0.162 | 0.133 |

### Image search by master category (mAP@10 category)

| Model | Accessories (n=11274) | Apparel (n=21392) | Footwear (n=9219) |
|---|---|---|---|
| fashion-clip | 0.917 | 0.828 | 0.728 |
| clip-laion2b | 0.917 | 0.829 | 0.726 |
| marqo-fashion-siglip | 0.917 | 0.841 | 0.751 |
| resnet50-imagenet | 0.866 | 0.753 | 0.602 |

### Text search (English label queries, no filters)

| Model | mAP@10 category | mAP@10 colour | mAP@10 strict | P@10 category | P@10 colour | P@10 strict |
|---|---|---|---|---|---|---|
| fashion-clip | 0.606 | 0.441 | 0.379 | 0.669 | 0.545 | 0.482 |
| clip-laion2b | 0.618 | 0.424* | 0.361* | 0.694 | 0.537 | 0.470 |
| marqo-fashion-siglip | 0.676* | 0.464* | 0.414* | 0.739 | 0.572 | 0.529 |
| resnet50-imagenet | n/a | n/a | n/a | n/a | n/a | n/a |
| random ranking | 0.004 | 0.001 | 0.001 | 0.011 | 0.002 | 0.002 |

Queries: category 85, colour 524, strict 633.

### Refine with a colour word: P@10 of the same type in the requested colour

| Model | w = 0 | w = 0.3 | w = 0.5 | w = 0.65 | w = 0.8 | w = 0.9 |
|---|---|---|---|---|---|---|
| fashion-clip | 0.038 | 0.086 | 0.209 | 0.362 | 0.494 | 0.358 |
| clip-laion2b | 0.039 | 0.090 | 0.206 | 0.352* | 0.475 | 0.375 |
| marqo-fashion-siglip | 0.042 | 0.110 | 0.262 | 0.401* | 0.448 | 0.296 |
| resnet50-imagenet | n/a | n/a | n/a | n/a | n/a | n/a |

w = text weight in `combine_vectors` (0 = photo only, app uses 0.65). 3000 queries.

### Refine at the app weight 0.65

| Model | P@10 type+colour | hit@10 type+colour | P@10 same type | P@10 requested colour |
|---|---|---|---|---|
| fashion-clip | 0.362 | 0.826 | 0.840 | 0.446 |
| clip-laion2b | 0.352* | 0.829 | 0.836 | 0.439 |
| marqo-fashion-siglip | 0.401* | 0.856 | 0.825 | 0.508 |
| resnet50-imagenet | n/a | n/a | n/a | n/a |

### Zero-shot category (article type) from the photo

| Model | top-1 | top-3 | macro top-1 |
|---|---|---|---|
| fashion-clip | 0.662 | 0.856 | 0.579 |
| clip-laion2b | 0.547* | 0.770 | 0.540 |
| marqo-fashion-siglip | 0.653* | 0.916 | 0.654 |
| resnet50-imagenet | n/a | n/a | n/a |

107 labels, prompt "a photo of {label}".

### Cost

| Model | Dim | Vision (M) | Text (M) | Load (s) | Image mps b1 (ms) | Image mps b32 (ms/img) | Image CPU b1 (ms) | Text mps (ms) | Text CPU (ms) | Embeddings (MB) | pgvector HNSW |
|---|---|---|---|---|---|---|---|---|---|---|---|
| fashion-clip | 512 | 87.5 | 63.2 | 2.3 | 22.5 | 8.2 | 37.5 | 11.2 | 17.7 | 86 | yes |
| clip-laion2b | 512 | 87.5 | 63.2 | 1.5 | 22.8 | 7.8 | 38.5 | 11.8 | 16.9 | 86 | yes |
| marqo-fashion-siglip | 768 | 92.9 | 110.3 | 5.2 | 48.7 | 29.3 | 87.8 | 22.2 | 36.4 | 129 | yes |
| resnet50-imagenet | 2048 | 23.5 | n/a | 0.5 | 27.4 | 11.4 | 32.0 | n/a | n/a | 343 | halfvec |

Embeddings = catalogue vectors in float32. pgvector HNSW indexes `vector` up to 2000 dimensions; larger ones need `halfvec`.

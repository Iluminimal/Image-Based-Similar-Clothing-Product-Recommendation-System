# scripts

Командын мөрөөс ажиллуулах скриптүүд. `ingest.py`, `seed_*.py`, `clean_test_data.py`-ийн гол код `angel`
package-д бий тул тэдгээр зөвхөн дуудна; хэмжилтийн скриптүүд өөрийн кодтой. `make`-ээр эсвэл `apps/api`
folder-оос `uv run python ../../scripts/<нэр>.py` гэж ажиллуулна.

| Скрипт | Make команд | Юу хийдэг вэ |
| --- | --- | --- |
| `ingest.py` | `make ingest` | Kaggle датасетийг ачаална: цэвэрлэх, thumbnail, embedding, үнэ, нөөц |
| `seed_demo.py` | `make seed-demo` (`seed-demo-clean`) | Админ самбарт зориулсан demo хэрэглэгч, бүх төлөвтэй захиалга, сэтгэгдэл (зөвхөн хөгжүүлэлтэд) |
| `seed_e2e.py` | `make seed-e2e` | End-to-end тестэд зориулсан 60 барааны хиймэл каталог (датасет, загвар хэрэггүй) |
| `e2e_clean.py` | `make e2e-clean` | End-to-end тестийн үлдээсэн өгөгдлийг dev өгөгдлийн сангаас цэвэрлэнэ |
| `check_recall.py` | | HNSW индексийн үр дүн яг (exact) хайлтынхтай хэр таарахыг (recall) хэмжинэ |
| `evaluate_map.py` | | Хайлтын чанар: mAP@K, P@K, recall, hit rate, nDCG; санамсаргүй эрэмбэтэй харьцуулна (`docs/ml-pipeline.md`, үр дүн `docs/perf/map*.json`) |
| `benchmark_models.py` | `make benchmark` | FashionCLIP, энгийн CLIP, Marqo-FashionSigLIP, ResNet-50-ийг апп-ын ажлуудаар харьцуулна: зургаар, текстээр хайх, тодруулах, ангилал таних, хурд, bootstrap завсар (`docs/ml-comparison.md`) |
| `benchmark_real_photos.py` | | Ижил загваруудыг бодит гэрэл зураг (Fashionpedia) дээр харьцуулна (`docs/ml-comparison.md`, үр дүн `docs/perf/real-photos.*`) |
| `visual_judgement.py` | | Хоёр загварын үр дүнг нүдээр, сохроор харьцуулах зураг гаргаж, сонголтыг тоолно (`docs/perf/visual-judgement.*`) |
| `evaluate_detection.py` | `make evaluate-detection` | Олон хувцастай синтетик зураг дээр YOLO detector хайлтыг хэр сайжруулдгийг хэмжинэ (`docs/ml-comparison.md`) |
| `evaluate_single_item.py` | | Ганц бүтээгдэхүүнтэй зураг дээр YOLO хайлтад яаж нөлөөлөх, detector барааны төрлийг зөв таних эсэхийг хэмжинэ (`docs/ml-comparison.md`, үр дүн `docs/perf/single-item.json`) |
| `evaluate_upload_check.py` | | Агуулахын зургийн шалгалтын босгыг хэмжинэ: бараа ба бараа биш зураг, каталогийн хэмжээний нөлөө (`docs/admin.md`, үр дүн `docs/perf/upload-check.json`) |
| `measure_latency.py`, `measure_api_latency.py` | | Хайлтын query болон бүтэн endpoint-ийн хугацааг хэмжинэ |
| `benchmark_ml.py` | | Зураг боловсруулалт болон embedding загварын хурдыг хэмжинэ |

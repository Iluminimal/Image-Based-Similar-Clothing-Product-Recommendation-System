# Баримт бичиг

Төсөл хэрхэн ажилладгийг тайлбарласан баримтууд. Төслийг ажиллуулахад үндсэн [README](../README.md) хангалттай.
Эхлээд [`architecture.md`](architecture.md)-ийг уншина уу.

## Эхлэх

| Баримт | Юуны тухай |
| --- | --- |
| [`architecture.md`](architecture.md) | Төслийн зураглал: юу хаана байдаг, backend, frontend-ийн бүтэц, шинэ зүйлийг хаана нэмэх |
| [`development.md`](development.md) | Бүх тушаал, тохиргоо, API-ийн дүрэм, асуудал шийдэх, CI |

## Системийн хэсгүүд

| Баримт | Юуны тухай |
| --- | --- |
| [`search-api.md`](search-api.md) | Зураг, текст, холимог хайлт ба барааны API |
| [`frontend.md`](frontend.md) | Хуудсууд, загвар, хөдөлгөөн, хүртээмж, хурд, аюулгүй байдлын header |
| [`accounts.md`](accounts.md) | Утас, имэйлээр нэвтрэх, нэг удаагийн код, имэйл, өгөгдөл хадгалах, ажилтны нэвтрэлт |
| [`commerce.md`](commerce.md) | Session, Google нэвтрэлт, сэтгэгдэл, сагс, захиалга, төлбөр (QPay), хүргэлт |
| [`admin.md`](admin.md) | Админ ба агуулахын ажилтны хэсэг: самбар, захиалга, үлдэгдэл, бараа, demo өгөгдөл |

## ML (машин сургалт)

| Баримт | Юуны тухай |
| --- | --- |
| [`ml-pipeline.md`](ml-pipeline.md) | FashionCLIP, датасет ачаалах, embedding, векторын index, mAP хэмжилт, YOLO |
| [`ml-comparison.md`](ml-comparison.md) | Model-уудын харьцуулалт ба YOLO-гийн нөлөө (дипломын туршилтын хэсэг) |
| [`perf/models.md`](perf/models.md) | Харьцуулалтын хүснэгт. `make benchmark` автоматаар үүсгэдэг тул гараар засахгүй |

## Тест, сервер

| Баримт | Юуны тухай |
| --- | --- |
| [`e2e.md`](e2e.md) | Browser дээр бүтэн урсгалыг шалгах тест |
| [`deploy.md`](deploy.md) | Серверт байршуулах, backup, шинэчлэх |
| [`production-checklist.md`](production-checklist.md) | Жинхэнэ захиалга авахаас өмнө бүрдүүлэх зүйлс |

## Бусад

| Баримт | Юуны тухай |
| --- | --- |
| [`SPEC.md`](SPEC.md) | Төслийн эхэнд тавьсан шаардлага ба хэрэгжилтээс зөрж буй зүйлс |
| [`data-inventory.md`](data-inventory.md) | Апп ямар хувийн өгөгдөл хадгалдаг тухай (хуульчид өгөх) |
| [`glossary-mn.md`](glossary-mn.md) | Монгол нэр томьёоны толь |
| `openapi.json` | API-ийн OpenAPI баримт. `make openapi` үүсгэдэг, git-д ордоггүй |
| `perf/`, `screenshots/` | Хурд, mAP хэмжилтийн үр дүн; README-ийн зургууд |

`../README.en.md` бол үндсэн README-ийн англи хувилбар.

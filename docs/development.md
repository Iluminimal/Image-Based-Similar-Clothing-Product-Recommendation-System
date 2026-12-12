# Хөгжүүлэлтийн заавар

[README](../README.md)-ийн эхний алхмуудаас цааш хэрэгтэй зүйлс: бүх тушаал, тохиргоо, API-ийн дүрэм, асуудал шийдэх,
CI.

API ба вэб Docker дотор биш, компьютер дээр шууд ажиллана. Ингэснээр Mac дээр PyTorch Apple GPU (MPS) ашиглаж чадна.
Windows, Linux дээр суудаг PyTorch хувилбар CPU дээр ажиллана. Docker-ийг зөвхөн өгөгдлийн үйлчилгээнд (Postgres,
Redis, Mailpit) ашиглана. Систем бүрийн суулгах заавар ба `make`-гүй PowerShell тушаалууд
[README](../README.md#1-хэрэгтэй-программуудыг-суулгах)-д бий.

## Тушаалууд

Бүтэн жагсаалт: `make help`.

| Тушаал | Юу хийдэг |
| --- | --- |
| `make infra` / `make infra-down` / `make infra-reset` | асаах / зогсоох / зогсоогоод **өгөгдлийг устгах** |
| `make migrate` | Alembic migration ажиллуулна |
| `make ingest` | dataset ачаална (`ARGS="--limit 500"`, [`ml-pipeline.md`](ml-pipeline.md)) |
| `make api` / `make web` | хөгжүүлэлтийн server асаана |
| `make lint` | Ruff (шалгалт ба форматын шалгалт), ESLint |
| `make typecheck` | mypy (strict), `tsc` |
| `make test` | API-ийн тест (pytest), вэбийн тест (Vitest) |
| `make test-ml` | жинхэнэ FashionCLIP, YOLO model ачаалдаг тест (анх удаа ~800 MB татна) |
| `make format` | API-ийн кодыг автоматаар форматлаж, засна |
| `make create-admin EMAIL=...` | админ үүсгэнэ эсвэл хэрэглэгчийг админ болгоно ([`admin.md`](admin.md)) |
| `make create-warehouse EMAIL=...` | агуулахын ажилтан үүсгэнэ эсвэл хэрэглэгчийг ажилтан болгоно. Ажилтан бараа нэмж, хасаж, үлдэгдэл тохируулж, захиалга илгээнэ ([`admin.md`](admin.md)) |
| `make seed-demo` / `make seed-demo-clean` | demo өгөгдөл нэмнэ / устгана: хэрэглэгчид (`demo-*@example.com`, нууц үг `DemoPass12345`), бүх төлөвийн захиалга, сэтгэгдэл. Админы самбарт харуулах зүйлтэй болно (зөвхөн хөгжүүлэлтэд) |
| `make web-prod` | вэбийг production хэлбэрээр build хийж :3000 дээр асаана (e2e, Lighthouse үүнийг хэмждэг) |
| `make e2e` / `make e2e-clean` | ажиллаж буй stack дээр Playwright end-to-end тест / тестийн үлдээсэн өгөгдлийг устгана ([`e2e.md`](e2e.md)) |
| `make clean-test-data KEEP=you@example.com` | хөгжүүлэлтийн өгөгдлийн сангаас **бүх** туршилтын өгөгдлийг устгана: e2e, demo, туршилтын account, бүх захиалга, сэтгэгдэл, сагс, гараар нэмсэн бараа ба зураг. Заасан account болон dataset-ийн бараа үлдэнэ. `ARGS=--yes` нэмэх хүртэл юу ч устгахгүй, зөвхөн тоолно. `APP_ENV=prod` үед ажиллахгүй (`scripts/clean_test_data.py`) |
| `make outbox` / `make outbox-retry` | мэдэгдлийн хэдэн имэйл хүлээж байгаа, илгээгдсэн, амжилтгүй болсныг харуулна (хаяг нуугдсан, бичвэргүй) / амжилтгүй болсныг дахин дараалалд оруулна |
| `make reset-2fa EMAIL=...` | утсаа алдсан ажилтны хоёр шатлалт нэвтрэлтийг арилгана |
| `make deploy-check` / `make backup DIR=...` | deploy хийхийн өмнө `.env.prod`, production compose-ийг шалгана / production-ий өгөгдлийн сан, зургийн backup хийнэ ([`deploy.md`](deploy.md)) |
| `make seed-e2e` | CI-д зориулсан 60 хиймэл бараа (`EMBEDDER=fake`, `LOCALIZER=fake`) |
| `make benchmark` | embedding model-уудыг харьцуулна: FashionCLIP, энгийн CLIP, Marqo-FashionSigLIP, ResNet-50 ([`ml-comparison.md`](ml-comparison.md)) |
| `make evaluate-detection` | олон хувцастай зураг дээр YOLO хайлтыг хэр сайжруулдгийг хэмжинэ ([`ml-comparison.md`](ml-comparison.md)) |
| `make qpay-check` | QPay-ийн credential, холболтыг жинхэнэ сүлжээгээр шалгана |
| `make lighthouse` | production build дээр Lighthouse. Нүүр, жагсаалт, барааны хуудасны аль нэг 90-ээс доош бол унана |
| `make openapi` / `make api-types` | OpenAPI schema-г `docs/openapi.json`-д бичнэ / түүнээс вэбийн TypeScript төрлийг үүсгэнэ |

Ажилтны account урьдчилан үүсдэггүй. `make create-admin EMAIL=...`, `make create-warehouse EMAIL=...`-ээр үүсгэнэ.
Скриптээс үүсгэх бол нууц үгийг `ADMIN_PASSWORD=<10-аас доошгүй тэмдэгт>` хувьсагчаар өгнө. E2e тест
`admin@example.com`, `warehouse@example.com` ашигладаг ([`e2e.md`](e2e.md)). Хэрэглэгч `/login` дээр өөрөө
бүртгүүлнэ, кодыг Mailpit-ээс харна.

Бараа бичдэг тестүүд түр `angel_test` өгөгдлийн сан ашигладаг: тест эхлэхэд үүсгэж, дуусахад устгана. Тиймээс
`make test` ачаалсан бараанд хүрэхгүй. Харин API-ийн integration тест хөгжүүлэлтийн Postgres, Redis дээр ажиллана.
Тиймээс эхлээд `make infra`, `make migrate` хийнэ. Үйлчилгээ асаагүй бол тест алгасахгүй, шалтгааныг хэлээд унана.

## Тохиргоо

Бүх тохиргоо орчны хувьсагчаас ирнэ. `.env.example`-д тус бүрийг тайлбартай нь жагсаасан. `make infra` эхний удаа
үүнийг `.env` болгож хуулна (`.env` git-д ордоггүй). Хөгжүүлэлтэд хэрэгтэй хэдэн газар `.env.example` кодын анхдагч
утгаас ялгаатай: `PAYMENTS_MODE=offline`, имэйл SMTP-ээр Mailpit рүү явна.

API repo-гийн үндсэн folder дахь `.env`-ийг уншина. **Вэб апп уншдаггүй.** Вэб `apps/web/.env.local`-ийг уншина
(`apps/web/.env.example`). Хөгжүүлэлтэд энэ файл огт хэрэггүй.

| Хувьсагч | Кодын анхдагч утга | Тайлбар |
| --- | --- | --- |
| `DATABASE_URL` | `postgresql+asyncpg://angel:angel@localhost:5433/angel` | |
| `REDIS_URL` | `redis://localhost:6379/0` | |
| `CORS_ORIGINS` | `http://localhost:3000` | таслалаар тусгаарлана |
| `LOG_LEVEL` / `LOG_JSON` | `INFO` / `true` | console дээр уншихад амар болгох бол `LOG_JSON=false` |
| `DATASET_DIR` | заагаагүй | Kaggle-ийн `styles.csv`, `images/` бүхий folder (зөвхөн ingestion-д) |
| `MEDIA_DIR` / `MEDIA_URL_PATH` | `../../data/media` / `/media` | ingestion-ий бичсэн жижиг зургийг API эндээс өгнө |
| `EMBEDDER` | `fashion-clip` | `fake` нь CI-ийн end-to-end тестэд зориулсан хиймэл хувилбар. `APP_ENV=prod` үед хориотой |
| `LOCALIZER` / `LOCALIZER_DEVICE` | `yolo` / `auto` | `yolo` зураг дээрх хувцас бүрийг олно (анх асахад ~200 MB татна). `whole` бүтэн зургаар хайна. `fake` нь CI-д, `APP_ENV=prod` үед хориотой |
| `YOLO_CONFIDENCE` / `YOLO_MAX_REGIONS` / `YOLO_MIN_AREA` / `YOLO_PADDING` | `0.25` / `5` / `0.01` / `0.05` | итгэлийн босго, нэг зургаас авах хэсгийн тоо, хамгийн жижиг хайрцаг (зургийн хувиар), хайрцгийг томруулах хувь |
| `EMBEDDING_DEVICE` / `EMBEDDING_FP16` / `EMBEDDING_RESIZE_MODE` | `auto` / `false` / `pad` | өөрчлөхийн өмнө [`ml-pipeline.md`](ml-pipeline.md)-ийг уншина |
| `RATE_LIMIT_DETECT` | `300/60` | камерын шууд харагдацын кадр (`/search/detect`). Тусдаа тоолдог тул `RATE_LIMIT_IMAGE`-ийг дуусгахгүй |
| `STAFF_REFRESH_TTL_HOURS` | `12` | админ, агуулахын ажилтан ийм олон цаг идэвхгүй байвал нэвтрэлт дуусна (хэрэглэгч: `REFRESH_TOKEN_TTL_DAYS`) |
| `CSP_MODE` (вэб) | production-д `enforce`, хөгжүүлэлтэд `report-only` | `enforce` нь Content-Security-Policy зөрчсөнийг хориглоно. `report-only` нь зөвхөн `/api/v1/security/csp-report` руу мэдээлнэ. Асуудал гарвал `report-only` болгож түр буцна |
| `RATE_LIMIT_LOGIN_EMAIL_DAILY`, `RATE_LIMIT_CSP_REPORT` | `20/86400`, `30/60` | нэг имэйлийн өдрийн амжилтгүй нэвтрэлт; нэг хаягаас ирэх CSP мэдээлэл |
| `RATE_LIMIT_ENABLED`, `RATE_LIMIT_*` | асаалттай | хэрэглэгчийн хаяг тус бүрээр. E2e тестэд `RATE_LIMIT_ENABLED=false` хэрэгтэй. `RATE_LIMIT_ADMIN` удирдлагын хэсгийг хязгаарлана |
| `LOW_STOCK_THRESHOLD` | `5` | үлдэгдэл энэ тоо ба түүнээс бага барааг самбар, агуулахад "үлдэгдэл бага" гэж тооцно |
| `SHIP_SLA_HOURS` | `24` | төлөгдсөнөөс хойш энэ олон цагт илгээгээгүй захиалга самбар дээр "хугацаа хэтэрсэн" болно |
| `OUTBOX_POLL_SECONDS` / `HOUSEKEEPING_INTERVAL_SECONDS` | `5` / `3600` | API дараалалд буй мэдэгдлийн имэйлийг (`make outbox`) илгээх, хугацаа дууссан өгөгдлийг устгах давтамж |
| `OTP_RETENTION_HOURS`, `REFRESH_TOKEN_RETENTION_DAYS`, `SECURITY_EVENT_RETENTION_DAYS`, `EMAIL_SENT_RETENTION_DAYS`, `EMAIL_FAILED_RETENTION_DAYS` | `24`, `30`, `180`, `7`, `30` | хугацаа дууссан хувийн өгөгдлийг хэр удаан хадгалах ([`accounts.md`](accounts.md)) |
| `RETURN_WINDOW_DAYS` / `RATE_LIMIT_ORDER_REQUEST` | `14` / `10/3600` | хүргэснээс хойш буцаах хүсэлт гаргаж болох хоног (дэлгүүрийн бодлого: нээхийн өмнө хэрэглэгчийн эрхийн хуультай тулгана); цуцлах, буцаах хүсэлтийн хязгаар |
| `PAYMENTS_MODE` | `qpay` | `offline` нь апп дотор ажиллах туршилтын gateway (prod-д хориотой). `make qpay-check` эхлээд `QPAY_*` утгыг шалгана |
| `CURRENCY` / `SHIPPING_*` / `FREE_SHIPPING_THRESHOLD_CENTS` / `PICKUP_ADDRESS` | `MNT` / `.env.example`-ийг үзнэ | дэлгүүрийн валют ба хүргэлтийн үнэ, бүгд бага нэгжээр (төгрөг x 100) |
| `DEFAULT_PHONE_REGION` | `MN` | улсын кодгүй бичсэн дугаарыг энэ улсынх гэж уншина |
| `NEXT_PUBLIC_API_URL` / `NEXT_PUBLIC_SITE_URL` | `http://localhost:8000` / `http://localhost:3000` | вэб асахдаа шалгана (`apps/web/.env.example`). Сайтын хаягийг canonical холбоос, sitemap-д ашиглана |

Жинхэнэ нууц утгыг хэзээ ч commit хийхгүй. `*.example`-ээс бусад `.env*` файл git-д ордоггүй.

## API-ийн дүрэм

- Хувилбар `/api/v1` дор. `/healthz`, `/readyz` хоёрыг orchestrator шалгадаг тул хувилбаргүй.
- Алдаа [RFC 7807](https://www.rfc-editor.org/rfc/rfc7807)-ийн `application/problem+json` хэлбэртэй, үргэлж
  `request_id`-тай. Санаандгүй алдаа дотоод мэдээллийг гаргахгүй.
- Хариу бүр `X-Request-ID` header-тэй (хүсэлтэд зөв утга ирвэл түүнийг дахин ашиглана). Log нь JSON. Хүсэлт бүрт нэг
  мөр бичигдэж, мөр бүрд request ID орно.
- Давхарга: `api/` -> `services` -> `repositories` -> `models`. Pydantic `schemas` ORM model-оос тусдаа. ML нь `ml/`
  interface-ийн ард ([`architecture.md`](architecture.md)).

## Асуудал шийдэх

- **5432 порт эзлэгдсэн** (компьютерт суусан Postgres): тийм учраас compose Postgres-ийг **5433** дээр нээдэг. 5433 ч
  эзлэгдсэн бол `.env`-д `POSTGRES_PORT` (мөн `DATABASE_URL`)-ыг солино.
- **`/readyz` 503 буцаана:** хариунаас аль шалгалт унасныг харна. Ихэвчлэн `make infra` ажиллаагүй байдаг.
- **Хоосон өгөгдлийн сангаас дахин эхлэх:** `make infra-reset && make infra && make migrate`.

## CI

GitHub Actions (`.github/workflows/ci.yml`) `main` ба `ci/...` branch-д push хийх бүрд, мөн pull request бүрд
ажиллана:

- **API:** API ба скриптийн lint, форматын шалгалт, mypy, migration-ийг ажиллуулж, буцааж, дахин ажиллуулах,
  `alembic check`, pytest (model ачаалдаг тестээс бусад). Жинхэнэ Postgres + pgvector, Redis ашиглана.
- **Вэб:** lint, typecheck, Vitest, production build.
- **End-to-end:** хиймэл барaa, хиймэл embedder, production-ий вэб дээр Playwright. Унавал тайланг нь хадгална.
- **Infra:** compose файлуудыг шалгаж, production image-үүдийг build хийнэ.
- **Windows, macOS:** суулгалт, lint, typecheck, өгөгдлийн сан ба Redis шаарддаггүй тестүүд, API асаах, вэбийн тест,
  build.

Өөрчлөлтийг `main`-д оруулахаас өмнө шалгах бол `ci/...` нэртэй branch руу push хийнэ.

## Лиценз

[MIT](../LICENSE)

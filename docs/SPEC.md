# Angel: бүтээгдэхүүн ба техникийн шаардлага

Production-ий чанартай онлайн дэлгүүрийн вэб апп. Хэрэглэгч хувцасны зураг upload хийх эсвэл камераар авахад апп
харагдах байдлаараа төстэй бараануудыг санал болгоно (Amazon-ы "зургаар хайх" шиг), бүрэн, энгийн, орчин үеийн дэлгүүр
дотор.

Энэ бол төслийн эхэнд тавьсан шаардлага. Хэрэгжилт үүнээс зөрж буй зүйлсийг [төгсгөлд](#хэрэгжилтээс-зөрж-буй-зүйлс)
тэмдэглэв.

## 1. Технологи

**Frontend** (`/apps/web`)

- Next.js (сүүлийн хувилбар, App Router), React 19, TypeScript strict
- Tailwind CSS v4 + shadcn/ui (Radix) + lucide-react
- TanStack Query (server state), Zustand (жижиг client state)
- React Hook Form + Zod
- next/image зөв `sizes`, blur placeholder-тай; next/font
- Анхдагчаар Server Component; Client Component зөвхөн харилцан үйлдэл шаардсан газар
- Motion (Framer Motion)-ыг хэмнэлттэй

**Backend** (`/apps/api`)

- Python 3.12+, FastAPI, Pydantic v2, uvicorn
- SQLAlchemy 2.0 async + asyncpg + Alembic
- PostgreSQL 16+ ба pgvector (HNSW, cosine зай)
- uv, Ruff, pytest + httpx
- ML: PyTorch + Hugging Face transformers, `patrickjohncyh/fashion-clip` (512 хэмжээст, L2-normalized). Асахад нэг удаа
  ачаална (lifespan). Inference-ийг threadpool-д ажиллуулж event loop-ийг хэзээ ч гацаахгүй.
- Нэвтрэлт: богино настай JWT access token + httpOnly secure cookie дахь refresh token, argon2 нууц үгийн hash
- Cache, rate limit, session-д Redis

**Infra**

- Docker + docker-compose (web, api, postgres+pgvector, redis)
- `.env.example`, Makefile, GitHub Actions CI (lint, typecheck, test, build)

## 2. Dataset

Kaggle "Fashion Product Images Dataset" (`styles.csv` + `images/`).

- `styles.csv`-д эвдэрсэн мөр бий: `on_bad_lines="skip"`-ээр уншаад шалгана.
- Зураг нь байхгүй эсвэл уншигдахгүй мөрийг хасна.
- Өгөгдөлд үнэ, үлдэгдэл байхгүй: seed скрипт бодитой, тогтвортой (seed-тэй, ангиллаар) үнэ ба үлдэгдэл үүсгэнэ.
- Талбарууд: id, gender, masterCategory, subCategory, articleType, baseColour, season, year, usage, productDisplayName.
- `scripts/ingest.py`: давтахад аюулгүй, тасарсан газраасаа үргэлжилдэг; багцаар embed хийх (багцын хэмжээ тохируулах,
  GPU байвал ашиглах, GPU дээр fp16), явцын мөр, bulk insert. Орон нутагт GPU байхгүй бол хүнд алхмыг Colab/Kaggle дээр
  ажиллуулахын тулд embedding export/import (.npy эсвэл parquet) дэмжинэ.
- Ingestion үед WebP thumbnail (400px, 800px) үүсгэж, storage abstraction-ийн ард static файлаар өгнө (хөгжүүлэлтэд
  локал диск, prod-д S3-той нийцтэй).

## 3. Өгөгдлийн сангийн загвар

Зөв index, FK, constraint, цагийн тэмдэгтэй хүснэгтүүд:

- `products` (metadata, үнэ, валют, үлдэгдэл, slug, is_active, `embedding vector(512)`)
- `categories` (эсвэл index хийсэн dataset-ийн ангиллын баганууд)
- `users`, `addresses`
- `carts`, `cart_items`
- `orders`, `order_items` (үнийн хуулбар), `payments`
- `wishlist_items`
- `reviews` (заавал биш)
- `search_logs` (хайлтын төрөл, хугацаа, үр дүнгийн тоо; хэрэглэгчийн зургийг хэзээ ч биш)

pgvector:

- `embedding` дээр `vector_cosine_ops` HNSW index; `m`, `ef_construction`-ийг тааруулж, `hnsw.ef_search`-ийг query тус
  бүрд тавина.
- Шүүлтүүртэй төстэй байдлын хайлт (хүйс, ангилал, үнийн хязгаар, үлдэгдэлтэй) хурдан хэвээр байх ёстой: суусан
  pgvector iterative scan дэмжвэл ашиглана, эс бөгөөс илүү олон авч шүүнэ. Сонголтыг баримтжуулна.
- Текст хайлтад барааны нэр дээр Postgres full-text index (tsvector).

## 4. Гол боломж: зургаар хайх

`POST /api/v1/search/image` (multipart upload). Дамжлага:

1. Content-type, хэмжээг шалгах (~8 MB хүртэл); Pillow-оор аюулгүй decode хийх; EXIF хасах; эргэлт засах;
   decompression bomb татгалзах.
2. Цэвэр interface-ийн ард хувцасны хэсэг олох (`GarmentLocalizer`; YOLO нь `ml/yolo.py`-д,
   [`search-api.md`](search-api.md)). Таньсан ангиллыг буцааж, UI "Таньсан: цамц" гэж харуулаад хэрэглэгч солих
   боломжтой байна.
3. FashionCLIP зургийн embedding тооцож L2-normalize хийх.
4. pgvector-оос cosine төстэй байдлаар эхний K-г авах, заавал биш шүүлтүүртэй (хүйс, articleType, үнийн хязгаар, өнгө);
   төстэй байдлын оноог буцаах.
5. Барааны DTO + оноо + хугацаа буцаах.

Мөн:

- `POST /api/v1/search/text` (FashionCLIP текстийн embedding, жишээ нь "red floral dress")
- `POST /api/v1/search/hybrid` (normalize хийсэн embedding-үүдийн жинлэсэн нийлбэрээр зураг + текст тодруулах, жишээ нь
  "үүнтэй адил, гэхдээ цэнхэр")
- `GET /api/v1/products/{id}/similar` (хадгалсан embedding, inference-гүй; заавал биш `query` текст холино, "үүнтэй адил,
  гэхдээ улаан")
- Текст, hybrid, similar хайлтад `interpret=true` текстээс (монгол, англи) өнгө, хүйс, улирал, зориулалт, үнэ ("under
  $50", "50 мянгаас доош"), "үлдэгдэлтэй" гэдгийг шүүлтүүр болгоно

Хурдны зорилт: CPU дээр зургийн хайлтын p95 ~400 мс-ээс доош (өгөгдлийн сан + inference, халаасан model; хэмжсэн тоог
баримтжуулна); төстэй бараа 50 мс-ээс доош. Текстийн embedding ба төстэй барааны үр дүнг cache хийнэ (санах ой эсвэл
Redis LRU).

## 5. Онлайн дэлгүүрийн боломжууд (бүгд заавал)

- Нүүр: зураг оруулах товчтой hero, ангилал, шинэ бараа, эрэлттэй бараа
- Жагсаалт: шүүлтүүр (хүйс, ангилал, төрөл, өнгө, үнэ, улирал, зориулалт), эрэмбэ, хуудаслалт эсвэл төгсгөлгүй гүйлгэх,
  URL-тай синхрон шүүлтүүр
- Барааны хуудас: зургийн цомог, үнэ, үлдэгдлийн төлөв, хэмжээ сонгогч (ангиллаар), сагсанд нэмэх, хадгалсан бараанд нэмэх, төстэй
  барааны carousel, breadcrumb, SEO metadata + JSON-LD Product
- Зургаар хайх хуудас: чирж тавих, clipboard-оос paste, камер (компьютерт `getUserMedia`, утсанд `capture`), тайрах
  боломжтой урьдчилсан харагдац, skeleton, төстэй байдлын тэмдэгтэй үр дүнгийн тор, шүүлтүүрийн chip, текстээр тодруулах
  талбар
- Сагс: зочинд хадгалагдана, нэвтрэхэд нэгтгэнэ; сагсны панель; тоо өөрчлөх; үлдэгдэл шалгах
- Checkout: хаягийн form, хүргэлтийн арга, хураангуй, idempotent webhook боловсруулалттай QPay (sandbox), баталгаажуулах
  хуудас
- Нэвтрэлт: бүртгүүлэх, нэвтрэх, гарах, refresh, хамгаалсан route, account хуудас
- Account: захиалгын түүх, захиалгын дэлгэрэнгүй, хадгалсан хаяг, хадгалсан бараа
- Debounce хийсэн текст хайлт ба саналтай хайлтын мөр
- Хоёр ажилтны эрхтэй back office: агуулахын ажилтан (өөрийн нэвтрэлттэй) бараа жагсаах, үүсгэх, засах, идэвхгүй
  болгох, үлдэгдэл тохируулах, захиалга илгээх; админ бараа, захиалга харах, цуцлах, төлбөр буцаах, хэрэглэгч,
  сэтгэгдэл, тоон үзүүлэлт харах. Upload хийсэн зургаас бараа үүсгэхэд embedding-ийг тооцож хадгална
- Interface-ийн ард гүйлгээний имэйл: SMTP (хөгжүүлэлтэд Mailpit барина; prod-д аль ч SMTP үйлчилгээ), нөөц хувилбар
  нь console log

## 6. Дизайны чиглэл

Цэвэр, энгийн, орчин үеийн: Vercel, Linear, Apple Store, COS, Zara шиг.

- Төв өнгөний хослол (бараг цагаан, бараг хар, ганц намуун онцлох өнгө), өргөн зай, тод typography (next/font-оор Geist
  эсвэл Inter), том барааны зураг
- Зөөлөн хүрээ, нарийн сүүдэр, 12-16px дугуйрал, нийцтэй зайн хэмжээс
- CSS хувьсагч + `prefers-color-scheme` + гараар солих харанхуй горим
- Responsive, утас эхэндээ; мэдрэгчид тохиромжтой камер, upload
- Skeleton, сагс ба хадгалсан барааны optimistic UI, утгатай хоосон ба алдааны төлөв
- Хүртээмж: semantic HTML, гараар удирдах, focus төлөв, alt бичвэр, WCAG AA, `prefers-reduced-motion`-ийг хүндэтгэх
- Хурд: нүүр, жагсаалт, барааны хуудсанд Lighthouse 90+; streaming/Suspense, зургийн оновчлол, route-аар code
  splitting, client JS хамгийн бага

## 7. Архитектурын шаардлага

Backend-ийн давхарга (route-д бизнесийн дүрэм байхгүй): `api/routes` -> `services` -> `repositories` -> `models`;
`schemas` (Pydantic DTO) ORM model-оос тусдаа; `core` (config, аюулгүй байдал, log); `ml` (model солигдож болохуйц
interface-ийн ард embedding service).

- FastAPI `Depends`-ээр dependency injection
- pydantic-settings-ээр тохиргоо; кодонд нууц утга байхгүй
- Бүтэцтэй JSON log, request ID, ерөнхий exception handler (RFC 7807 маягийн)
- Хувилбартай API (`/api/v1`), OpenAPI баримт, зөв CORS
- Хайлт, нэвтрэлтийн endpoint-д rate limit
- `/healthz`, `/readyz` (readiness өгөгдлийн сан ба model ачаалагдсаныг шалгана)
- Frontend: feature-ээр folder, OpenAPI-аас үүсгэсэн төрөлтэй API client (openapi-typescript), нэг газар алдаа
  боловсруулах, env шалгах
- Аюулгүй байдал: бүх оролтыг шалгах, зөвхөн параметржүүлсэн SQL, upload-ийн хамгаалалт, secure cookie, CSRF-ээс
  аюулгүй загвар, security header; хэрэглэгч зөвшөөрөөгүй бол зургийг нь хадгалахгүй

## 8. Тест

- Backend: service-ийн pytest unit тест; жинхэнэ Postgres дээрх integration тест (testcontainers эсвэл compose); fixture
  зургаар хайлтын дамжлагын тест; recall шалгалт (барааны зураг өөрийг нь 1-р байранд буцаана)
- Frontend: гол компонентуудын Vitest + Testing Library; зургаар хайх, сагсанд нэмэх, checkout (QPay sandbox /
  туршилтын төлбөр), нэвтрэлтийн Playwright e2e
- CI дээрх бүгдийг ажиллуулна

## 9. Дууссанд тооцох шалгуур

- Баримтжуулсан ганц тушаалаар ажиллана
- Lint, typecheck, тест тэнцэнэ
- Товч тайлан: юу бүтээсэн, гол шийдвэр ба буулт, яаж шалгах, дараа нь юу

## Хэрэгжилтээс зөрж буй зүйлс

2026 оны 12-р сарын байдлаар кодтой тулгахад:

| Шаардлага | Одоогийн байдал |
| --- | --- |
| Prod-д S3-той нийцтэй storage (2) | Байхгүй, зөвхөн локал диск (`storage.py`) |
| Харанхуй горимд `prefers-color-scheme` (6) | Анхдагч цайвар. OS-ийн тохиргоог зөвхөн хэрэглэгч "System" сонговол дагана |
| Нүүр, жагсаалт, барааны хуудсанд Lighthouse 90+ (6) | **Хэсэгчлэн.** 2026-12-01-ний хэмжилт: нүүр 90, бараа 93, жагсаалт **87** ([`frontend.md`](frontend.md), "Хурд") |

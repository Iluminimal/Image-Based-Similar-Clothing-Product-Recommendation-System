# Архитектур: юу хаана байдаг

Angel нэг repo дотор (monorepo) дараах хэсгүүдтэй: Next.js дэлгүүр ба удирдлагын хэсэг (`apps/web`), FastAPI backend
(`apps/api`), өгөгдөл ба векторын хайлтад PostgreSQL + pgvector, cache ба rate limit-д Redis. Энэ хуудас бол төслийн
зураг. Хэсэг тус бүрийн дэлгэрэнгүйг бусад баримтаас үзнэ ([жагсаалт](README.md)).

```
angel/
├── apps/
│   ├── api/                 backend (`angel` нэртэй Python package)
│   │   ├── src/angel/       код (доорх "Backend" хэсгийг үзнэ)
│   │   ├── tests/           pytest, кодтой ижил бүтэцтэй
│   │   └── migrations/      Alembic (өгөгдлийн сангийн өөрчлөлт бүрт нэг файл)
│   └── web/                 frontend (Next.js App Router)
│       ├── messages/        дэлгэц дээрх бичвэр: mn/, en/
│       ├── src/app/         хуудсууд: URL бүрт нэг folder (дэлгүүр, /account, /checkout, /admin)
│       ├── src/features/    дэлгэцүүдийн ард байгаа код, боломж бүрт нэг folder
│       ├── src/components/  олон газар ашигладаг UI
│       ├── src/lib/         API client (төрлүүд нь үүсгэгддэг), env, туслах функц
│       ├── src/i18n/        хэлний тохиргоо
│       ├── src/styles/      тусгай CSS
│       └── e2e/             Playwright тест (e2e.md)
├── scripts/                 command line-аас ажиллуулах скрипт (dataset ачаалах, demo өгөгдөл, хэмжилт)
├── infra/                   Docker Compose: хөгжүүлэлтийн Postgres, Redis, Mailpit; production-ий бүтэн stack, Caddy
├── docs/                    эдгээр баримт
└── Makefile                 өдөр тутмын бүх тушаал (`make help`)
```

## Backend (`apps/api/src/angel`)

Хүсэлт давхаргуудаар дээрээс доош нэг чиглэлд явна. Давхарга бүр зөвхөн доод давхаргатайгаа харьцана:

```
HTTP хүсэлт
   ▼
api/            route: хүсэлтийг шалгаж, service дуудаж, schema буцаана. Бизнесийн дүрэм энд байхгүй.
   ▼
services/       дүрмүүд: checkout, төлбөрийн буцаалт, эрэмбэлэлт, хэн сэтгэгдэл бичих. Шийдэж, зохицуулж, имэйл илгээнэ.
   ▼
repositories/   SQL бичдэг цорын ганц код (SQLAlchemy query, мөрийн lock).
   ▼
models/         ORM хүснэгтүүд (Product, Order, User …). Engine, Base class нь db/-д.
```

Эдгээрийн хажууд:

| Folder, файл | Юу хийдэг |
| --- | --- |
| `schemas/` | Pydantic-ийн хүсэлт, хариуны хэлбэр. ORM model-оос тусдаа |
| `core/` | тохиргоо, аюулгүй байдал, алдаа, rate limit; dependency-г `deps.py` холбоно |
| `ml/` | FashionCLIP ба YOLO-гоор хувцас олох хэсэг, interface-ийн ард. `ml/benchmark/` model-уудыг харьцуулна |
| `ingestion/` | dataset ачаалах дамжлага |
| `oauth/` | Google нэвтрэлт |
| `payments/` | төлбөрийн gateway-ийн interface: QPay ба QPay-гүй турших offline хувилбар |
| `storage.py` | зургийг диск дээр хадгална, interface-ийн ард |
| `cli/` | command line хэрэгслүүд |

### Domain-ууд

`api/v1`, `services`, `repositories`, `schemas` дөрөв **ижил зургаан folder-т** хуваагдсан. Тиймээс нэг боломжийн код
давхарга бүрд ижил нэртэй газар байна.

| Domain | Юуг хамаарах | Жишээ |
| --- | --- | --- |
| `catalog` | үзэж, хайдаг бараа | жагсаалт, шүүлтүүр, ангиллын мод, зураг ба үгээр хайх, хэмжээ, sitemap |
| `accounts` | хэрэглэгч | бүртгэл, нэвтрэлт, «Миний мэдээлэл», хаяг, Google нэвтрэлт |
| `commerce` | худалдан авалт | сагс, хадгалсан бараа, checkout, захиалга, төлбөр, хүргэлт, webhook, захиалгын явц (илгээх, хүргэх, цуцлах, буцаах) |
| `reviews` | сэтгэгдэл | бичих, засах, жагсаах, барааны үнэлгээ |
| `admin` | удирдлагын хэсэг | админ: самбарын тоо, CSV тайлан, хэрэглэгч, захиалга ба сэтгэгдэл хянах, ажилтны үйлдлийн журнал. Агуулахын ажилтан: бараа, үлдэгдэл, илгээх, агуулахын самбар |
| `system` | үйлчилгээ өөрөө | health, readiness |

Аль нэг domain-д хамаарахгүй нийтлэг хэсэг тухайн давхаргынхаа үндсэн түвшинд байна: `services/mappers.py` (ORM-оос
schema), `services/cache.py`, `repositories/patterns.py`, `schemas/problem.py` (RFC 7807 алдаа).

Ихэнх folder-т тэнд юу байдаг, шинэ код хаана орохыг тайлбарласан богино `README.md` бий
([`apps/api/src/angel/README.md`](../apps/api/src/angel/README.md), [`apps/web/src/README.md`](../apps/web/src/README.md)).

Тестүүд ижил бүтэцтэй: `tests/{accounts,admin,catalog,commerce,core,ingestion,ml,reviews,system}/`. Нийтлэг туслах код
нь `tests/support/`-д.

### Нэг хүсэлтийн зам: "захиалга илгээх"

1. `api/v1/admin/orders.py`: `POST /api/v1/admin/orders/{number}/ship`. Admin package (`api/v1/admin/__init__.py`) бүх
   admin route-ийн өмнө rate limit, ажилтан эсэхийн шалгалт (админ эсвэл агуулахын ажилтан), `no-store` тавина. Дараа
   нь endpoint бүр өөрт хэрэгтэй эрхийг заана (`AdminDep`, `WarehouseDep`, `StaffDep`).
2. `services/commerce/order_fulfillment.py`: захиалгыг lock хийж, төлөгдсөн эсэхийг шалгаад, илгээлтийг бүртгэж, event
   бичиж, худалдан авагчид имэйл илгээнэ.
3. `repositories/commerce/orders.py`: query-үүд (`get_for_update`, `add_event`).
4. `models/order.py`: `Order`, `OrderEvent` хүснэгт. `schemas/admin/orders.py`: хүсэлт, хариуны хэлбэр.

## Frontend (`apps/web/src`)

* `app/`: зөвхөн чиглүүлэлт ба хуудасны metadata. Хуудас нь `features/`-ийн нэг компонентыг харуулах хэдхэн мөр.
* `features/<нэр>/`: аппын нэг хэсгийн бүх код (`account`, `admin`, `auth`, `cart`, `catalog`, `checkout`,
  `home`, `orders`, `reviews`, `search`, `seo`, `wishlist`): компонент, өгөгдөл авах hook (TanStack Query), API дуудлага,
  тест нэг дор.
* `components/`: хэд хэдэн feature ашигладаг UI. `ui/` нь shadcn; `layout/` нь header, footer, цэс, хайлтын талбар;
  `product/` нь барааны карт, үнэ, од; `forms/` нь form-ын талбар; `motion/` нь хөдөлгөөн; `theme/` нь цайвар, харанхуй
  горим; `admin/` нь удирдлагын хэсгийн дахин ашиглах UI.
* `lib/api/`: backend-ийн OpenAPI баримтаас үүсгэсэн төрөлтэй client (`make api-types`). Тиймээс хоёр тал зөрвөл
  typecheck алдаа өгнө.

Компонент анхдагчаар Server Component байна. State, effect эсвэл browser API хэрэгтэй файл л client component болно.

## Юуг хаана нэмэх вэ?

| Хийх зүйл | Яаж |
| --- | --- |
| endpoint нэмэх | route-ийг `api/v1/<domain>/`, дүрмийг `services/<domain>/`, query-г `repositories/<domain>/`, хэлбэрийг `schemas/<domain>/`, тестийг `tests/<domain>/`-д бичээд `make openapi api-types` ажиллуулна |
| хүснэгт эсвэл багана нэмэх | model-ийг `models/`-д бичээд `cd apps/api && uv run alembic revision --autogenerate -m "…"` ажиллуулна. Үүссэн файлыг уншаад `make migrate`. Дараа нь `uv run alembic check` нь "No new upgrade operations" гэж хариулах ёстой |
| тохиргоо нэмэх | `core/config.py` (анхдагч утгатай нь) ба `.env.example` |
| хуудас нэмэх | `apps/web/src/app/<url>/page.tsx` нь `features/<feature>/`-ийн компонентыг харуулна |
| command нэмэх | `angel/cli/`-д бичээд `Makefile`-д target нэмнэ |
| имэйлийн бичвэр өөрчлөх | тэр имэйлийг илгээдэг service (захиалгын имэйл: `services/commerce/order_fulfillment.py`). Илгээлт нь `core/mail.py`-ийн `Mailer`-ээр явна. Хөгжүүлэлтэд `SmtpMailer` имэйлийг Mailpit рүү илгээнэ (http://localhost:8025) |

## Кодыг ойлгомжтой байлгах дүрэм

* Route-д бизнесийн дүрэм бичихгүй. Service SQL бичихгүй. Repository HTTP-ийн тухай мэдэхгүй.
* Schema нь ORM model-оос тусдаа. ORM объектыг client руу шууд буцаахгүй.
* Мөнгийг бүхэл тоогоор, бага нэгжээр хадгална (төгрөг x 100; талбарын нэр нь `*_cents`). Цаг UTC. Алдаа RFC 7807
  хэлбэртэй (`urn:angel:problem:*`).
* Хэд хэдэн хүснэгтийг өөрчилдөг үйлдлийг нэг transaction-д хийнэ. Гадны үйлчилгээтэй (төлбөр) харьцдаг кодыг алдаа
  гарахад өгөгдөл өөрчлөгдөхгүй байхаар бичнэ.
* Шинэ код тесттэй байна. Commit-ийн өмнө `make lint typecheck test` тэнцэх ёстой.

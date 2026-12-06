# Серверт байршуулах

Нэг сервер (аль ч үйлчилгээний VPS) дээр Docker Compose ажиллуулна: **Caddy** (HTTPS-ийг автоматаар) -> **web**
(Next.js) -> **api** (FastAPI) -> **Postgres + pgvector**, **Redis**. Интернетээс зөвхөн Caddy (80/443 порт) хүсэлт
хүлээж авна. Бусад нь compose-ийн дотоод сүлжээнд байна. Image-үүд `linux/amd64`, `linux/arm64` дээр build хийгдэнэ.
Холбогдох файлууд: `infra/docker-compose.prod.yml`, `infra/Caddyfile`, `apps/api/Dockerfile`, `apps/web/Dockerfile`,
`.env.prod.example`. (`infra/docker-compose.dev.yml` зөвхөн хөгжүүлэлтэд.)

## Эхлэхийн өмнө

Эхлээд [`production-checklist.md`](production-checklist.md)-ийг уншина. Тэнд нээхийн өмнө засах ёстой зүйлс, зөвхөн
таны өгч чадах зүйлс (account, хуулийн бичвэр, өөрийн бараа) жагсаасан.

* Docker ба Compose plugin-тэй, **4 GB-аас багагүй санах ойтой** сервер (model ~2 GB авна; 4 GB-тай машин дээр swap
  нэмнэ), **~15 GB диск** (image-үүд, каталогийн жижиг зураг 1.3 GB, model-ийн cache ~1 GB).
* A/AAAA бичлэг нь тэр серверийг заасан домэйн, нээлттэй 80 ба 443 порт (сертификатыг Caddy өөрөө авч, шинэчилнэ).
* `.env.prod`-д бөглөх account-ууд: **QPay** merchant (`QPAY_*`; production-д sandbox хориотой), **Twilio** (SMS код),
  **SMTP** үйлчилгээ (захиалга, кодын имэйл), **Google OAuth client** (redirect URI
  `https://<домэйн>/api/v1/auth/google/callback`). Хөгжүүлэлтийн орлуулагчийн аль нэг (`PAYMENTS_MODE=offline`,
  `OAUTH_MODE=fake`, `SMS_MODE=console`, `MAIL_MODE=console`, `EMBEDDER=fake`, `LOCALIZER=fake`, `OTP_DEV_CODE`)
  тохируулсан бол API `APP_ENV=prod` горимд асахгүй (`core/config.py`).
* Сервер дээр код (`git clone`). **Build-д хэрэгтэй бүх зүйл commit хийгдсэн байна**, тэр дотор орчуулгын
  `apps/web/messages/`.

## Анхны deploy

```bash
cp .env.prod.example .env.prod      # бүх CHANGE_ME-г бөглөнө: SITE_ADDRESS, SITE_URL, нууц утгууд, QPay, Twilio, SMTP, Google
openssl rand -hex 24                # POSTGRES_PASSWORD (URL-д ордог тул тусгай тэмдэгтгүй)
openssl rand -base64 48             # JWT_SECRET
make deploy-check                   # хоосон, CHANGE_ME, хориотой утга бүрийн нэрийг хэлнэ (утгыг хэзээ ч хэвлэхгүй)

docker compose -f infra/docker-compose.prod.yml --env-file .env.prod up -d --build
docker compose -f infra/docker-compose.prod.yml --env-file .env.prod ps
docker compose -f infra/docker-compose.prod.yml --env-file .env.prod logs -f api
```

Асах дараалал:

1. Postgres, Redis.
2. `migrate` (`alembic upgrade head`, нэг удаа ажиллана).
3. `api` (model ачаална; ачаалж дуустал `/readyz` бэлэн биш гэж хариулна. **Анх асахад ~1 GB татаж** `hf-cache`
   volume-д хадгалдаг тул хэдэн минут болж магадгүй).
4. `web`, дараа нь `caddy`.

Дараа нь `https://<домэйн>/` хаягийг нээнэ. API-ийн `/healthz` (амьд эсэх), `/readyz` (өгөгдлийн сан, Redis, model)
хоёрыг гадагш нээдэггүй. Container дотроос шалгана:
`docker compose ... exec api python -c "import urllib.request as u; print(u.urlopen('http://127.0.0.1:8000/readyz').read())"`.

`SITE_URL`, `NEXT_PUBLIC_*`, API-ийн хаяг **вэбийг build хийх үед тогтдог**. Тиймээс `SITE_URL`-ийг сольсны дараа
`up -d --build`-ийг дахин ажиллуулна. `SHOP_TIMEZONE` (анхдагч `Asia/Ulaanbaatar`) мөн адил: самбар, CSV тайлан,
агуулахын самбар дээр өдөр хэзээ эхлэхийг, вэб аль өдрийг "өнөөдөр" гэхийг тогтоодог.

## Каталог ба анхны админ

Шинэ өгөгдлийн сан хоосон байна. Дүүргэх хоёр арга:

1. **Энэ компьютерийн цэвэр өгөгдлийн санг зөөх** (хурдан, зөвлөмж). Эдгээрийг bash дээр (macOS, Linux, WSL2)
   ажиллуулна: Windows PowerShell 5.1-ийн `>` binary dump-ийг эвддэг. Эхлээд хөгжүүлэлтийн компьютер дээр
   туршилтын account, захиалга, бараа явуулахгүйн тулд `make clean-test-data KEEP=<таны имэйл>` ажиллуулна
   (`ARGS=--yes` нэмэх хүртэл зөвхөн тоолно). Дараа нь:
   ```bash
   docker exec angel-postgres-1 pg_dump -U angel -d angel -Fc > angel.dump
   tar czf media.tgz -C data/media .
   ```
   Сервер дээр (анхны `up` хийсний дараа, ингэснээр schema үүссэн байна; dump түүнийг солино):
   ```bash
   docker compose -f infra/docker-compose.prod.yml --env-file .env.prod stop api
   docker compose -f infra/docker-compose.prod.yml --env-file .env.prod exec -T postgres \
     sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner' < angel.dump
   docker run --rm -v angel-prod_media:/media -v "$PWD:/in:ro" alpine tar xzf /in/media.tgz -C /media
   docker compose -f infra/docker-compose.prod.yml --env-file .env.prod start api
   ```
2. **Сервер дээр dataset ачаалах** (CPU дээр удаан): Kaggle-ийн `styles.csv`, `images/`-ийг сервер рүү хуулаад
   `docker compose ... run --rm -v /path/to/fashion:/dataset:ro -e DATASET_DIR=/dataset api python scripts/ingest.py`.

Анхны админ (нууц үгийг command line-аар биш, орчны хувьсагчаас уншина):

```bash
docker compose -f infra/docker-compose.prod.yml --env-file .env.prod run --rm \
  -e ADMIN_PASSWORD='<10-аас доошгүй тэмдэгт>' api python -m angel.cli.admin create-admin --email you@example.com
```

Агуулахын ажилтанд ижил аргументтай `create-warehouse` ашиглана. Дараа нь `/login` дээр нэвтэрч `/admin` руу орно.

Production-д ажилтан бүр удирдлагын хэсэг нээгдэхээс өмнө **заавал** хоёр шатлалт нэвтрэлт тохируулна (утсан дээрх
баталгаажуулагч апп). Account үүсгэмэгц тэр даруй тохируулуулж, сэргээх кодыг нь найдвартай хадгалуулна. `JWT_SECRET`-ийг
солихгүй байна: хоёр шатлалт нэвтрэлтийн нууц түлхүүрүүд түүгээр шифрлэгддэг. Солибол ажилтан бүрд
`python -m angel.cli.admin reset-2fa --email ...` ажиллуулна.

## QPay

`QPAY_CALLBACK_BASE_URL`-ийг compose файл `SITE_URL` болгож тохируулдаг. Төлбөрийн дараа QPay
`https://<домэйн>/api/v1/webhooks/qpay` руу мэдэгддэг тул сайт интернетээс нээгддэг байх ёстой. Мэдэгдэл алдагдвал
худалдан авагч захиалга дээрээ "Төлбөрөө шалгах" дарна. Credential-ийг
`docker compose ... run --rm api python scripts/qpay_smoke.py`-ээр шалгана (100 ₮-ийн нэхэмжлэх үүсгээд цуцална).

## Backup ба restore

```bash
make backup DIR=/var/backups/angel          # pg_dump (custom format) + media volume; тус бүрийн сүүлийн 14-ийг үлдээнэ (KEEP=n)
# cron:  0 3 * * *  cd /opt/angel && scripts/backup.sh /var/backups/angel
```

Сэргээхдээ **эхлээд API-г зогсооно**. Backup файлууд байгаа folder-оос:

```bash
dc() { docker compose -f /opt/angel/infra/docker-compose.prod.yml --env-file /opt/angel/.env.prod "$@"; }
dc stop api
dc exec -T postgres sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner' < db-<stamp>.dump
docker run --rm -v angel-prod_media:/media -v "$PWD:/in:ro" alpine tar xzf /in/media-<stamp>.tgz -C /media
dc start api
```

Сэргээхэд өгөгдлийн сангийн `vector` төрөл шинээр үүсдэг. API асаалттай үлдвэл холболтууд нь хуучин төрлийг санасаар
байх тул **`/readyz` ногоон хэвээр атлаа** зургаар хайлт 500 алдаа (`cache lookup failed for type ...`) өгнө.
Зогсоовол өгөгдөл солигдох зуур юу ч бичигдэхгүй. Backup-аа серверээс гадна хуулж хадгална. Redis-д зөвхөн cache, rate limit-ийн тоолуур байдаг
тул backup хийх зүйл байхгүй.

## Имэйл илгээлт

Мэдэгдлийн имэйл өгөгдлийн санд дараалалд хүлээж, ойролцоогоор 35 цагийн турш дахин оролдогдоно
([`accounts.md`](accounts.md), "Имэйлийн дараалал"). Тиймээс SMTP богино хугацаанд унахад юу ч алдагдахгүй.
**Log дээр `email_gave_up` гарахыг ажиглана.** Үйлчилгээгээ зассаны дараа:

```bash
docker compose -f infra/docker-compose.prod.yml --env-file .env.prod exec api python -m angel.cli.outbox status
docker compose -f infra/docker-compose.prod.yml --env-file .env.prod exec api python -m angel.cli.outbox retry
```

Хуучин хувийн өгөгдлийг API өөрөө цаг тутам устгана. Хугацаануудыг `*_RETENTION_*` тохиргоо тогтооно (нэр, анхдагч
утга `.env.example`-д; өөрчлөх бол `.env.prod`-д мөр нэмнэ). Нээхийн өмнө эдгээр хугацаа болон захиалгын бичлэгийг
хэр удаан хадгалах ёстойг хүчин төгөлдөр хуультай тулгана. Устгасан өгөгдөл өгөгдлийн сангийн backup-д
тэр backup солигдох хүртэл үлдэнэ.

## Шинэчлэх ба буцаах

```bash
git pull
make deploy-check
TAG=$(git rev-parse --short HEAD) docker compose -f infra/docker-compose.prod.yml --env-file .env.prod up -d --build
```

`api` дахин асахаас өмнө `migrate` service шинэ migration-ийг ажиллуулна. Кодыг буцаах бол өмнөх commit руу очоод
тэр commit-ийн tag-аар ижил тушаалыг ажиллуулна (image-ийн tag: `angel-api:<TAG>`, `angel-web:<TAG>`; өмнөх image-үүд
машин дээр үлддэг). Migration автоматаар буцахгүй тул migration-тай хувилбар гаргахаас өмнө `make backup` хийнэ.

## Ажиллуулах үеийн тэмдэглэл

* **Log:** stdout дээр бүтэцтэй JSON (`docker compose ... logs -f api`). CSP зөрчил `csp_violation` гэж бичигдэнэ.
  Бодлогоос болж production дээр хуудас гацвал `web` service-д `CSP_MODE=report-only` тавина. Засах хооронд бодлого
  хориглохгүй, зөвхөн мэдээлнэ.
* **Аюулгүй байдал:** порт зөвхөн Caddy нээнэ; Postgres, Redis гаднаас хүрэхгүй. Cookie `Secure`. API Caddy болон
  вэб server-ийн ард байдаг тул л `X-Forwarded-For`-т итгэнэ (compose `TRUST_PROXY_HEADERS=true` тавина).
  `.env.prod`-ийг зөвхөн өөрөө уншиж чаддаг болгож (`chmod 600`), git-д бүү оруул.
* **API нэг process:** model process тус бүрд нэг удаа ачаалагдаж, inference thread pool дээр явдаг тул `--workers` бүү
  нэм. Ачааллыг даах бол load balancer-ийн ард хэд хэдэн сервер ажиллуулна.
* **Ачаалал:** `docker stats`. Хамгийн их ашигладаг нь `api` container (model санах ойд байдаг).
* **Жинхэнэ deploy-ийн өмнө локалдаа шалгах:** түр `.env.prod`-д `SITE_ADDRESS=localhost`,
  `SITE_URL=https://localhost` болон sandbox биш хиймэл утга бичнэ (QPay, SMTP-ийн host-д `.invalid` төгсгөлтэй нэр
  ашиглавал юу ч компьютерээс гарахгүй). `up -d --build` хийгээд `curl -k https://localhost/` ажиллуулна. Ажиллах
  хугацаанд Caddy бүх сүлжээний interface дээр 80, 443 порт нээнэ. Дараа нь `down -v`-ээр цэвэрлэнэ. Энэ тушаал
  **бүх volume-ийг, өгөгдлийн санг ч устгадаг тул жинхэнэ сервер дээр хэзээ ч бүү ажиллуул.**

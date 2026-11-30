# Angel — Image-Based Similar Clothing Product Recommendation System

[![CI](https://github.com/Iluminimal/Image-Based-Similar-Clothing-Product-Recommendation-System/actions/workflows/ci.yml/badge.svg)](https://github.com/Iluminimal/Image-Based-Similar-Clothing-Product-Recommendation-System/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Монгол** · [English](README.en.md)

Хувцасны зураг оруулахад төстэй барааг олж харуулдаг онлайн дэлгүүр. Дипломын төсөл.

![Angel нүүр хуудас](docs/screenshots/home.jpg)

| Ангиллын цэс | Сагс | Утсан дээрх хайлт |
| --- | --- | --- |
| ![Ангиллын цэс](docs/screenshots/category-menu.jpg) | ![Сагс](docs/screenshots/bag.jpg) | <img src="docs/screenshots/search-phone.jpg" width="220" alt="Утсан дээрх хайлт"> |

- **Хэрэглэгч:** зургаар болон үгээр хайх, сагс, захиалга, QPay төлбөр.
- **Агуулахын ажилтан:** бараа нэмэх, засах, устгах, захиалга илгээх.
- **Админ:** захиалга, төлбөр буцаах, хэрэглэгч, сэтгэгдэл, тайлан.

**Технологи:** Next.js, FastAPI, PostgreSQL + pgvector, Redis, FashionCLIP, YOLOv8.

## Шаардлага

| Систем | Төлөв |
| --- | --- |
| macOS (Apple Silicon) | Туршсан. ML нь Apple GPU (MPS) дээр ажиллана |
| Linux | Туршсан (x86_64: CI, arm64: цоо шинэ Ubuntu 24.04). ML нь CPU дээр ажиллана |
| Windows (WSL2) | Алхам нь Linux-тэй ижил. Windows компьютер дээр туршаагүй |
| Windows (WSL-гүй) | [Тушаалууд нь өөр](#windows-wsl-гүй). CI дээр суулгалт, build, database шаарддаггүй тестүүд тэнцдэг. Database-тэй нь туршаагүй |
| macOS (Intel) | Суухгүй: энэ төслийн PyTorch хувилбар Intel Mac-д гараагүй |

8 GB буюу түүнээс их санах ой, датасетгүй горимд 10 GB орчим сул зай хэрэгтэй. Linux, Windows дээр суудаг PyTorch нь CPU
хувилбар тул NVIDIA GPU ашиглагдахгүй.

### macOS

| Хэрэгсэл | Суулгах тушаал |
| --- | --- |
| git, make | `xcode-select --install` |
| Node.js 24 буюу түүнээс шинэ | `brew install node@24` |
| uv (Python-ийг өөрөө татна) | `brew install uv` |
| Docker Desktop | `brew install --cask docker-desktop` |

`brew` байхгүй бол эхлээд [Homebrew](https://brew.sh) суулгана. `node@24`-ийг `PATH`-д нэмээд терминалаа дахин нээнэ:

```bash
echo "export PATH=\"$(brew --prefix node@24)/bin:\$PATH\"" >> ~/.zshrc
```

### Linux (Ubuntu)

```bash
sudo apt update
sudo apt install -y git make curl libgl1 libglib2.0-0
curl -LsSf https://astral.sh/uv/install.sh | sh
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.3/install.sh | bash
```

Терминалаа дахин нээгээд `nvm install 24` ажиллуулна. Дараа нь [Docker Engine](https://docs.docker.com/engine/install/)-ийг
Compose plugin-тэй суулгана. `sudo`-гүй ажиллуулахын тулд `sudo usermod -aG docker $USER` ажиллуулаад, системээс гарч
дахин нэвтэрнэ.

### Windows (WSL2, энэ замыг зөвлөж байна)

1. PowerShell-ийг administrator эрхээр нээж `wsl --install -d Ubuntu-24.04` ажиллуулаад компьютерээ дахин асаана.
2. [Docker Desktop](https://www.docker.com/products/docker-desktop/) суулгаж, Settings → Resources → WSL integration
   хэсэгт Ubuntu-г асаана.
3. Ubuntu терминалд дээрх Linux-ийн тушаалуудыг ажиллуулна. Docker Engine-ийг тусад нь суулгахгүй.

Төслөө `/mnt/c` дотор биш, Ubuntu-гийн home folder (`~`) дотор clone хийнэ. `/mnt/c` дотор маш удаан ажиллаж, кодын
өөрчлөлт мэдрэгдэхгүй байж болно. Дэлгүүрийг Windows-ийн browser дээр нээнэ.

## Ажиллуулах (датасетгүй)

Датасет, ML загвар татахгүй, 60 хиймэл бараатай ажиллана. Энэ горимд **зургаар хайлтын үр дүн утгагүй**.

**1.** Docker-ийг асаагаад:

```bash
git clone https://github.com/Iluminimal/Image-Based-Similar-Clothing-Product-Recommendation-System.git
cd Image-Based-Similar-Clothing-Product-Recommendation-System
make install
make infra   # өгөгдлийн сан асааж, .env файл үүсгэнэ
```

> [!IMPORTANT]
> Нэг компьютер дээрх энэ төслийн хоёр хуулбар **нэг өгөгдлийн санг** ашиглана. Тусад нь байлгах бол хоёр дахь
> хуулбарт `make infra`-аас өмнө `cp .env.example .env` хийж, `.env`-д `COMPOSE_PROJECT_NAME=angel2` нэмээд портуудыг
> солино.

**2.** `.env` файлд (macOS: `open -e .env`, Linux ба WSL: `nano .env`) эдгээр хоёр мөрийн утгыг солино:

```bash
EMBEDDER=fake
LOCALIZER=whole
```

**3.** Бараа үүсгээд API-г асаана:

```bash
make migrate
make seed-e2e   # жинхэнэ бараатай санд бүү ажиллуул
make api
```

**4.** Хоёр дахь терминалд, мөн төслийн folder-оос:

```bash
make web
```

Дэлгүүр: <http://localhost:3000>

## Жинхэнэ датасеттэй ажиллуулах

> [!WARNING]
> Өмнө нь датасетгүй горимоор ажиллуулсан бол **эхлээд** вэб, API-г зогсоогоод доорх тушаалуудыг ажиллуулна.
> `make infra-reset` өгөгдлийн санг **бүхэлд нь устгана**.
>
> ```bash
> make infra-reset
> rm -rf apps/web/.next
> make infra
> ```

1. [Fashion Product Images Dataset](https://www.kaggle.com/datasets/paramaggarwal/fashion-product-images-dataset)-ийг
   татна (том: ойролцоогоор 25 GB). Лиценз, ашиглах нөхцөлийг нь уншина.
2. «Ажиллуулах» хэсгийн 1-р алхмыг хийсэн байх ёстой. `.env`-д (`DATASET_DIR`-ийн өмнөх `#`-ийг арилгана):

   ```bash
   DATASET_DIR=/home/your-name/my-dataset   # styles.csv ба images/ байгаа folder-ийн бүтэн зам
   EMBEDDER=fashion-clip
   LOCALIZER=yolo
   ```

   macOS дээр зам `/Users/your-name/...`, Windows дээр WSL-гүй бол `C:/Users/your-name/...` хэлбэртэй.

3. Барааг ачаална. 8 GB санах ойтой M1 дээр 16–25 минут болно, CPU дээр илүү удна. Турших бол
   `make ingest ARGS="--limit 500"`.

   ```bash
   make migrate
   make ingest
   ```

4. `make api`, `make web`-ийг хоёр терминалд ажиллуулна. ML загваруудыг (ойролцоогоор 0.8 GB) эхний удаа автоматаар
   татна.

## Нэвтрэх

Нэвтрэх хуудас: <http://localhost:3000/login>

- **Шинэ хэрэглэгч:** имэйлээ бичээд «Үргэлжлүүлэх», дараа нь «Имэйлээр код авах» дарна. Кодыг
  <http://localhost:8025> дээрээс харна. Утасны дугаараар бүртгүүлбэл код `make api` ажиллаж буй терминалын `sms_sent`
  мөрөнд гарна.
- **Админ, агуулахын ажилтан:** терминалаас үүсгэнэ. Нууц үгээ мартвал тушаалыг дахин ажиллуулна.

  ```bash
  make create-admin EMAIL=admin@example.com
  make create-warehouse EMAIL=warehouse@example.com
  ```

Хөгжүүлэлтэд жинхэнэ мөнгө авахгүй, туршилтын төлбөр гарна.

## Зогсоох, шинэчлэх, тест

**Зогсоох:** терминал бүрд `Ctrl+C`, дараа нь `make infra-down` (өгөгдөл үлдэнэ).

**Шинэчлэх** (вэб, API-г зогсоосны дараа):

```bash
git pull
make install
make infra
make migrate
```

**Тест** (`make infra`, `make migrate` хийсэн байх):

```bash
make test
make lint
make typecheck
```

## Windows (WSL-гүй)

`make` байхгүй тул тушаалуудыг PowerShell дээр шууд ажиллуулна. Хэрэгслүүдийг суулгаад PowerShell-ийг дахин нээнэ:

```powershell
winget install --id Git.Git -e
winget install --id OpenJS.NodeJS.LTS -e
winget install --id astral-sh.uv -e
winget install --id Docker.DockerDesktop -e
```

Дээрх `make` тушаалуудын оронд эхний хүснэгтийнхийг төслийн үндсэн folder-оос ажиллуулна:

| `make` | PowerShell |
| --- | --- |
| `install` | `cd apps/api; uv sync; cd ../web; npm ci; cd ../..` |
| `infra` | `if (!(Test-Path .env)) { Copy-Item .env.example .env }; docker compose -f infra/docker-compose.dev.yml --env-file .env up -d --wait` |
| `infra-down` | `docker compose -f infra/docker-compose.dev.yml --env-file .env down` |
| `infra-reset` (өгөгдлийг устгана) | `docker compose -f infra/docker-compose.dev.yml --env-file .env down -v` |
| `web` | `cd apps/web; npm run dev` |

Дараах тушаалуудыг `apps/api` folder-оос:

| `make` | PowerShell |
| --- | --- |
| `migrate` | `uv run alembic upgrade head` |
| `seed-e2e` | `uv run python ../../scripts/seed_e2e.py` |
| `api` | `uv run uvicorn angel.main:create_app --factory --reload --reload-dir src --host 127.0.0.1 --port 8000 --no-access-log` |
| `ingest` | `uv run python ../../scripts/ingest.py` (турших бол `--limit 500` нэмнэ) |
| `create-admin` | `uv run python -m angel.cli.admin create-admin --email admin@example.com` |
| `create-warehouse` | `uv run python -m angel.cli.admin create-warehouse --email warehouse@example.com` |

`.env`-ийг `notepad .env` гэж нээнэ. `rm -rf apps/web/.next`-ийн оронд `Remove-Item -Recurse -Force apps/web/.next`.
Бусад тушаалын жинхэнэ хэлбэрийг [`Makefile`](Makefile)-аас харна.

## Түгээмэл асуудал

| Асуудал | Шийдэл |
| --- | --- |
| `make infra` Docker-той холбогдохгүй | Docker Desktop-ийг нээж, бүрэн асахыг хүлээнэ |
| `ImportError: libGL.so.1` (Linux, WSL) | `sudo apt install -y libgl1 libglib2.0-0` |
| `permission denied ... docker.sock` (Linux) | `sudo usermod -aG docker $USER` ажиллуулаад, системээс гарч дахин нэвтэрнэ |
| `forbidden by its access permissions` (Windows) | Windows тэр портыг нөөцөлсөн байна. Дараагийн мөрийн дагуу портыг солино |
| `port is already allocated` | `.env`-д портыг (`POSTGRES_PORT`, `REDIS_PORT`, `MAILPIT_SMTP_PORT`) сольж, `DATABASE_URL`, `REDIS_URL`, `SMTP_PORT`-ыг тааруулна. Имэйл үзэх порт: `MAILPIT_UI_PORT` |
| <http://localhost:8000/readyz> 503 буцаана | Хариунаас аль шалгалт `fail` болсныг харна. Ихэвчлэн `make infra` ажиллаагүй байдаг |
| Бараа харагдахгүй, хуучин бараа харагдана эсвэл 500 алдаа гарна | Вэбийг зогсоож, `rm -rf apps/web/.next` хийгээд дахин асаана |
| API дахин асах бүрд системээс гарна | `.env`-ийн `JWT_SECRET`-д 32 ба түүнээс урт санамсаргүй утга өгнө |

Бусад тохиргоо: [`.env.example`](.env.example). Серверт байршуулах: [`docs/deploy.md`](docs/deploy.md). Бусад баримт:
[`docs/`](docs/README.md). Кодын тайлбарыг folder бүрийн `README.md`-ээс үзнэ.

## Лиценз

Энэ repo-ийн код [MIT](LICENSE) лицензтэй.

- Датасет repo-д ороогүй. Дэлгэцийн зургуудад түүний (Kaggle, paramaggarwal) барааны зураг харагдана. Ашиглахын өмнө
  нөхцөлийг нь шалгана.
- Нийтлэгчдийнх нь зааснаар FashionCLIP загвар MIT, YOLOv8m_fashion загвар Apache-2.0 лицензтэй.
- Ultralytics сан AGPL-3.0 эсвэл арилжааны лицензтэй.

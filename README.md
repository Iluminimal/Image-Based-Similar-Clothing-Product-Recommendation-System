# Angel — Image-Based Similar Clothing Product Recommendation System

[![CI](https://github.com/Iluminimal/Image-Based-Similar-Clothing-Product-Recommendation-System/actions/workflows/ci.yml/badge.svg)](https://github.com/Iluminimal/Image-Based-Similar-Clothing-Product-Recommendation-System/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Монгол** · [English](README.en.md)

Хувцасны зураг оруулахад төстэй барааг олж харуулдаг онлайн дэлгүүр. Дипломын төсөл.

![Angel нүүр хуудас](docs/screenshots/home.jpg)

| Ангиллын цэс | Сагс | Утсан дээрх хайлт |
| --- | --- | --- |
| ![Ангиллын цэс](docs/screenshots/category-menu.jpg) | ![Сагс](docs/screenshots/bag.jpg) | <img src="docs/screenshots/search-phone.jpg" width="220" alt="Утсан дээрх хайлт"> |

- **Хэрэглэгч:** зургаар болон үгээр хайх, сагслах, захиалах, QPay-ээр төлөх.
- **Агуулахын ажилтан:** бараа нэмэх, засах, устгах, захиалга илгээх.
- **Админ:** захиалга, төлбөрийн буцаалт, хэрэглэгч, сэтгэгдэл, тайлан.

**Технологи:** Next.js, FastAPI, PostgreSQL + pgvector, Redis, FashionCLIP, YOLOv8.

## 1. Хэрэгтэй программуудыг суулгах

macOS (Apple Silicon), Linux, Windows дээр ажиллуулна. **Intel Mac дээр суухгүй.** 8 GB-аас багагүй санах ой, 10 GB орчим
сул зай хэрэгтэй. Жинхэнэ датасет ашиглавал илүү их зай хэрэгтэй.

Зөвхөн өөрийн системийн хэсгийг хийнэ.

### macOS

Эхлээд [Homebrew](https://brew.sh) суулгана. Дараа нь:

```bash
xcode-select --install   # git, make. "already installed" гэж гарвал зүгээр
brew install node@24 uv
brew install --cask docker-desktop
echo "export PATH=\"$(brew --prefix node@24)/bin:\$PATH\"" >> ~/.zshrc
```

Терминалаа хаагаад дахин нээнэ.

### Windows

WSL2 (Windows дотор ажиллах Linux) ашиглахыг зөвлөж байна. Энэ замыг Windows компьютер дээр хараахан туршаагүй.
WSL ашиглахгүй бол [WSL-гүй Windows](#wsl-гүй-windows) хэсгийг харна.

1. PowerShell-ийг administrator эрхээр нээж `wsl --install -d Ubuntu-24.04` ажиллуулна. Дараа нь компьютерээ дахин асаана.
2. [Docker Desktop](https://www.docker.com/products/docker-desktop/) суулгана. **Settings → Resources → WSL integration**
   хэсэгт Ubuntu-г идэвхжүүлнэ.
3. Ubuntu терминалд доорх **Linux** хэсгийг хийнэ.

Цаашдын бүх тушаалыг Ubuntu терминалд бичнэ. Төслөө Ubuntu-гийн home folder (`~`) дотор татна, `/mnt/c` дотор маш удаан
ажилладаг. Дэлгүүрийг Windows дээрх browser-оор нээнэ.

### Linux (Ubuntu)

```bash
sudo apt update
sudo apt install -y git make curl libgl1 libglib2.0-0
curl -LsSf https://astral.sh/uv/install.sh | sh
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.3/install.sh | bash
```

Терминалаа дахин нээгээд Node.js суулгана:

```bash
nvm install 24
```

**WSL ашиглаж байвал Linux хэсэг энд дуусна.** Жинхэнэ Linux дээр
[Docker Engine](https://docs.docker.com/engine/install/)-ийг Compose plugin-тэй суулгана. Дараа нь
`sudo usermod -aG docker $USER` ажиллуулаад, системээс гарч дахин нэвтэрнэ. Ингэснээр Docker `sudo`-гүй ажиллана.

## 2. Төслийг ажиллуулах

Эхлээд датасетгүйгээр 60 хиймэл бараатай туршина. **Энэ үед зургаар хайхад утгагүй үр дүн гарна.** Жинхэнэ хайлтад
[датасет](#жинхэнэ-датасеттэй-ажиллуулах) хэрэгтэй.

Эхлэхийн өмнө Docker-ийг асаана.

**1. Төслийг татаж суулгах**

```bash
git clone https://github.com/Iluminimal/Image-Based-Similar-Clothing-Product-Recommendation-System.git
cd Image-Based-Similar-Clothing-Product-Recommendation-System
make install
make infra   # өгөгдлийн санг асааж, .env файл үүсгэнэ
```

**2. `.env` файлыг тохируулах**

Файлыг нээнэ (macOS: `open -e .env`, Linux ба WSL: `nano .env`). Файлын эхэнд байгаа хоёр мөрийн утгыг сольж
хадгална:

```bash
EMBEDDER=fake
LOCALIZER=whole
```

**3. API асаах**

```bash
make migrate    # өгөгдлийн сангийн хүснэгтүүдийг үүсгэнэ
make seed-e2e   # хиймэл бараа нэмнэ. Жинхэнэ бараатай санд бүү ажиллуул
make api
```

**4. Вэб асаах**

Шинэ терминал нээж, төслийн folder дотроо:

```bash
make web
```

Дэлгүүр <http://localhost:3000> хаяг дээр нээгдэнэ.

## Нэвтрэх

Нэвтрэх хуудас: <http://localhost:3000/login>

**Хэрэглэгч**

1. Имэйлээ бичээд **Үргэлжлүүлэх** дарна.
2. **Имэйлээр код авах** дарна.
3. Кодыг <http://localhost:8025> дээрээс харна. Жинхэнэ имэйл илгээгдэхгүй.

Утасны дугаараар бүртгүүлбэл код `make api` ажиллаж буй терминалын `sms_sent` мөрөнд гарна.

**Админ ба агуулахын ажилтан**

Шинэ терминалаас үүсгэнэ. Нууц үгийг (10-аас доошгүй тэмдэгт) хоёр удаа асууна.

```bash
make create-admin EMAIL=admin@example.com
make create-warehouse EMAIL=warehouse@example.com
```

Нэвтэрсний дараа <http://localhost:3000/admin> руу орно. Нууц үгээ мартвал тушаалыг дахин ажиллуулна.

Төлбөр туршилтынх тул жинхэнэ мөнгө авахгүй.

## Жинхэнэ датасеттэй ажиллуулах

Эхлээд **2. Төслийг ажиллуулах** хэсгийн 1-р алхмыг хийсэн байна. Вэб, API ажиллаж байвал зогсооно.

**1.** [Fashion Product Images Dataset](https://www.kaggle.com/datasets/paramaggarwal/fashion-product-images-dataset)-ийг
татаж задална (ойролцоогоор 25 GB). Ашиглах нөхцөлийг нь уншина.

**2.** Өмнө нь хиймэл бараа нэмсэн бол өгөгдлийн санг цэвэрлэнэ.

> [!WARNING]
> `make infra-reset` өгөгдлийн санг **бүхэлд нь устгана**.

```bash
make infra-reset
rm -rf apps/web/.next
make infra
```

**3.** `.env` файлд доорх гурван мөрийг тохируулна. `DATASET_DIR`-ийн өмнөх `#`-ийг арилгана.

```bash
DATASET_DIR=/home/your-name/my-dataset   # styles.csv, images/ хоёр байгаа folder
EMBEDDER=fashion-clip
LOCALIZER=yolo
```

macOS дээр зам `/Users/your-name/...` хэлбэртэй байна.

**4.** Барааг ачаална:

```bash
make infra
make migrate
make ingest
```

Бүх барааг ачаалахад удна. Эхлээд цөөн бараагаар туршиж болно: `make ingest ARGS="--limit 500"`.

**5.** Нэг терминалд `make api`, нөгөөд нь `make web` ажиллуулна.

Эхний удаа ML model-уудыг (ойролцоогоор 0.8 GB) автоматаар татна.

## Зогсоох, дахин асаах, шинэчлэх

- **Зогсоох:** терминал бүрд `Ctrl+C` дараад `make infra-down` ажиллуулна. Өгөгдөл устахгүй.
- **Дахин асаах:** Docker-ийг асааж `make infra` ажиллуулна. Дараа нь хоёр терминалд `make api`, `make web`.
- **Шинэчлэх:** вэб, API-г зогсоогоод:

  ```bash
  git pull
  make install
  make infra
  make migrate
  ```

## Асуудал гарвал

| Асуудал | Шийдэл |
| --- | --- |
| `make infra` Docker-той холбогдохгүй | Docker-ийг асааж, бүрэн ачаалахыг нь хүлээнэ |
| `ImportError: libGL.so.1` | `sudo apt install -y libgl1 libglib2.0-0` |
| `permission denied ... docker.sock` | `sudo usermod -aG docker $USER` ажиллуулаад, системээс гарч дахин нэвтэрнэ |
| `port is already allocated` эсвэл `forbidden by its access permissions` | Тэр порт эзлэгдсэн байна. `.env`-д тухайн портыг солино: `POSTGRES_PORT` (хамт `DATABASE_URL`), `REDIS_PORT` (хамт `REDIS_URL`), `MAILPIT_SMTP_PORT` (хамт `SMTP_PORT`), `MAILPIT_UI_PORT` |
| Бараа харагдахгүй, хуучин бараа харагдана эсвэл 500 алдаа гарна | Вэбийг зогсоож, `rm -rf apps/web/.next` ажиллуулаад дахин асаана |
| API асаалттай боловч алдаа өгнө | <http://localhost:8000/readyz> хаягийг нээж, аль нь `fail` болсныг харна. Ихэвчлэн `make infra` ажиллуулаагүй байдаг |
| API-г дахин асаах бүрд нэвтрэлт тасарна | `.env`-ийн `JWT_SECRET`-д 32-оос доошгүй тэмдэгттэй санамсаргүй утга бичнэ |
| Нэг компьютерт төслийн хоёр хуулбар байна | Хоёулаа **нэг өгөгдлийн санг** ашиглана. Салгах бол хоёр дахь хуулбарт `make infra`-аас өмнө `cp .env.example .env` хийнэ. Дараа нь `.env`-д `COMPOSE_PROJECT_NAME=angel2` нэмж, портуудыг солино |

## WSL-гүй Windows

Windows дээр `make` байхгүй тул тушаалуудыг PowerShell-д шууд бичнэ. Энэ замыг өгөгдлийн сантай нь бүтнээр нь хараахан
туршаагүй.

<details>
<summary><b>PowerShell тушаалуудыг харах</b></summary>

**Программуудыг суулгах.** Дараа нь PowerShell-ийг дахин нээнэ.

```powershell
winget install --id Git.Git -e
winget install --id OpenJS.NodeJS.LTS -e
winget install --id astral-sh.uv -e
winget install --id Docker.DockerDesktop -e
```

**Төслийг татаж суулгах.** Эхлээд Docker Desktop-ийг асаана.

```powershell
git clone https://github.com/Iluminimal/Image-Based-Similar-Clothing-Product-Recommendation-System.git
cd Image-Based-Similar-Clothing-Product-Recommendation-System
cd apps/api; uv sync
cd ../web; npm ci
cd ../..
if (!(Test-Path .env)) { Copy-Item .env.example .env }
docker compose -f infra/docker-compose.dev.yml --env-file .env up -d --wait
notepad .env
```

`.env` дотор `EMBEDDER=fake`, `LOCALIZER=whole` болгож хадгална.

**API асаах**

```powershell
cd apps/api
uv run alembic upgrade head
uv run python ../../scripts/seed_e2e.py
uv run uvicorn angel.main:create_app --factory --reload --reload-dir src --host 127.0.0.1 --port 8000 --no-access-log
```

**Вэб асаах.** Шинэ PowerShell нээж, төслийн folder дотроо:

```powershell
cd apps/web
npm run dev
```

**Бусад тушаал.** Дээрх хэсгүүдэд `make` гарвал оронд нь эдгээрийг бичнэ.

Төслийн үндсэн folder дотор:

| `make` | PowerShell |
| --- | --- |
| `infra` | `docker compose -f infra/docker-compose.dev.yml --env-file .env up -d --wait` |
| `infra-down` | `docker compose -f infra/docker-compose.dev.yml --env-file .env down` |
| `infra-reset` (өгөгдлийг устгана) | `docker compose -f infra/docker-compose.dev.yml --env-file .env down -v` |

`apps/api` folder дотор:

| `make` | PowerShell |
| --- | --- |
| `create-admin` | `uv run python -m angel.cli.admin create-admin --email admin@example.com` |
| `create-warehouse` | `uv run python -m angel.cli.admin create-warehouse --email warehouse@example.com` |
| `ingest` | `uv run python ../../scripts/ingest.py` (цөөнөөр туршвал `--limit 500` нэмнэ) |

- `rm -rf apps/web/.next`-ийн оронд `Remove-Item -Recurse -Force apps/web/.next` бичнэ.
- `.env` дэх замыг `/` ашиглан бичнэ: `C:/Users/your-name/my-dataset`.

</details>

## Дэлгэрэнгүй

- Бүх тохиргоо: [`.env.example`](.env.example)
- Хөгжүүлэлт ба тест: [`docs/development.md`](docs/development.md)
- Серверт байршуулах: [`docs/deploy.md`](docs/deploy.md)
- Бусад баримт: [`docs/`](docs/README.md). Кодын тайлбар folder бүрийн `README.md`-д бий.

## Лиценз

Энэ repo-ийн код [MIT](LICENSE) лицензтэй.

- Датасет repo-д ороогүй. Дэлгэцийн зургуудад тэр датасетын (Kaggle, paramaggarwal) барааны зураг харагдана. Ашиглахын
  өмнө нөхцөлийг нь шалгана.
- Нийтлэгчдийнх нь зааснаар FashionCLIP model MIT, YOLOv8m_fashion model Apache-2.0 лицензтэй.
- Ultralytics сан AGPL-3.0 эсвэл арилжааны лицензтэй.

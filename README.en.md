# Angel — Image-Based Similar Clothing Product Recommendation System

[![CI](https://github.com/Iluminimal/Image-Based-Similar-Clothing-Product-Recommendation-System/actions/workflows/ci.yml/badge.svg)](https://github.com/Iluminimal/Image-Based-Similar-Clothing-Product-Recommendation-System/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

[Монгол](README.md) · **English**

An online shop that finds similar products when you upload a photo of clothing. A diploma project.

![Angel home page](docs/screenshots/home.jpg)

| Category menu | Bag | Search on a phone |
| --- | --- | --- |
| ![Category menu](docs/screenshots/category-menu.jpg) | ![Bag](docs/screenshots/bag.jpg) | <img src="docs/screenshots/search-phone.jpg" width="220" alt="Search on a phone"> |

- **Shoppers:** search with a photo or words, bag, orders, QPay payment.
- **Warehouse workers:** add, edit and delete products, ship orders.
- **Administrators:** orders, refunds, customers, reviews, reports.

**Tech:** Next.js, FastAPI, PostgreSQL + pgvector, Redis, FashionCLIP, YOLOv8.

## Requirements

| System | Status |
| --- | --- |
| macOS (Apple Silicon) | Tested. ML runs on the Apple GPU (MPS) |
| Linux | Tested (x86_64: CI, arm64: a fresh Ubuntu 24.04). ML runs on the CPU |
| Windows (WSL2) | Same steps as Linux. Not tested on a Windows computer |
| Windows (without WSL) | [Different commands](#windows-without-wsl). CI passes the install, the build and the tests that need no database. Not tested with the database |
| macOS (Intel) | Will not install: this project's PyTorch version was not released for Intel Macs |

You need 8 GB of RAM or more and, without the dataset, about 10 GB of free disk space. On Linux and Windows the
installed PyTorch is the CPU build, so an NVIDIA GPU is not used.

### macOS

| Tool | Install command |
| --- | --- |
| git, make | `xcode-select --install` |
| Node.js 24 or newer | `brew install node@24` |
| uv (downloads Python itself) | `brew install uv` |
| Docker Desktop | `brew install --cask docker-desktop` |

If you do not have `brew`, install [Homebrew](https://brew.sh) first. Add `node@24` to your `PATH`, then open a new
terminal:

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

Open a new terminal and run `nvm install 24`. Then install [Docker Engine](https://docs.docker.com/engine/install/) with
the Compose plugin. To use it without `sudo`, run `sudo usermod -aG docker $USER`, then log out and log in again.

### Windows (WSL2, recommended)

1. Open PowerShell as administrator, run `wsl --install -d Ubuntu-24.04` and restart the computer.
2. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) and turn Ubuntu on under Settings →
   Resources → WSL integration.
3. Run the Linux commands above in the Ubuntu terminal. Do not install Docker Engine separately.

Clone the project into your Ubuntu home folder (`~`), not under `/mnt/c`: there it is very slow and code changes may go
unnoticed. Open the shop in a browser on Windows.

## Run it (without the dataset)

No dataset or ML model download: it runs with 60 made-up products. In this mode **photo search results are
meaningless**.

**1.** Start Docker, then:

```bash
git clone https://github.com/Iluminimal/Image-Based-Similar-Clothing-Product-Recommendation-System.git
cd Image-Based-Similar-Clothing-Product-Recommendation-System
make install
make infra   # starts the database and creates the .env file
```

> [!IMPORTANT]
> Two copies of this project on one computer use **the same database**. To keep them apart, in the second copy run
> `cp .env.example .env` before `make infra`, add `COMPOSE_PROJECT_NAME=angel2` to `.env` and change the ports.

**2.** In `.env` (macOS: `open -e .env`, Linux and WSL: `nano .env`), change the values of these two lines:

```bash
EMBEDDER=fake
LOCALIZER=whole
```

**3.** Create the products and start the API:

```bash
make migrate
make seed-e2e   # never run this on a database with real products
make api
```

**4.** In a second terminal, also in the project folder:

```bash
make web
```

Shop: <http://localhost:3000>

## Run it with the real dataset

> [!WARNING]
> If you ran the no-dataset mode before, **first** stop the web and the API and run the commands below.
> `make infra-reset` **deletes the whole database**.
>
> ```bash
> make infra-reset
> rm -rf apps/web/.next
> make infra
> ```

1. Download the
   [Fashion Product Images Dataset](https://www.kaggle.com/datasets/paramaggarwal/fashion-product-images-dataset)
   (large: about 25 GB). Read its license and terms of use.
2. Step 1 of "Run it" must be done. Set this in `.env` (remove the `#` in front of `DATASET_DIR`):

   ```bash
   DATASET_DIR=/home/your-name/my-dataset   # full path of the folder with styles.csv and images/
   EMBEDDER=fashion-clip
   LOCALIZER=yolo
   ```

   On macOS the path looks like `/Users/your-name/...`, on Windows without WSL like `C:/Users/your-name/...`.

3. Load the products. It takes 16–25 minutes on an M1 with 8 GB and longer on a CPU. To try it first, use
   `make ingest ARGS="--limit 500"`.

   ```bash
   make migrate
   make ingest
   ```

4. Run `make api` and `make web` in two terminals. The ML models (about 0.8 GB) are downloaded automatically the first
   time.

## Sign in

Sign-in page: <http://localhost:3000/login>. The site opens in Mongolian; switch to English at the bottom of a shop page.

- **New shoppers:** type your email, press **Continue**, then **Email me a code instead**. Find the code at
  <http://localhost:8025>. If you sign up with a phone number, the code is in the `sms_sent` line of the terminal running
  `make api`.
- **Administrator, warehouse worker:** create them from the terminal. If you forget a password, run the command again.

  ```bash
  make create-admin EMAIL=admin@example.com
  make create-warehouse EMAIL=warehouse@example.com
  ```

In development no real money is charged: you get a test payment.

## Stop, update, test

**Stop:** press `Ctrl+C` in each terminal, then run `make infra-down` (data is kept).

**Update** (after stopping the web and the API):

```bash
git pull
make install
make infra
make migrate
```

**Test** (after `make infra` and `make migrate`):

```bash
make test
make lint
make typecheck
```

## Windows (without WSL)

There is no `make`, so run the commands directly in PowerShell. Install the tools, then open PowerShell again:

```powershell
winget install --id Git.Git -e
winget install --id OpenJS.NodeJS.LTS -e
winget install --id astral-sh.uv -e
winget install --id Docker.DockerDesktop -e
```

In place of the `make` commands above, run those in the first table from the project folder:

| `make` | PowerShell |
| --- | --- |
| `install` | `cd apps/api; uv sync; cd ../web; npm ci; cd ../..` |
| `infra` | `if (!(Test-Path .env)) { Copy-Item .env.example .env }; docker compose -f infra/docker-compose.dev.yml --env-file .env up -d --wait` |
| `infra-down` | `docker compose -f infra/docker-compose.dev.yml --env-file .env down` |
| `infra-reset` (deletes the data) | `docker compose -f infra/docker-compose.dev.yml --env-file .env down -v` |
| `web` | `cd apps/web; npm run dev` |

Run these from the `apps/api` folder:

| `make` | PowerShell |
| --- | --- |
| `migrate` | `uv run alembic upgrade head` |
| `seed-e2e` | `uv run python ../../scripts/seed_e2e.py` |
| `api` | `uv run uvicorn angel.main:create_app --factory --reload --reload-dir src --host 127.0.0.1 --port 8000 --no-access-log` |
| `ingest` | `uv run python ../../scripts/ingest.py` (add `--limit 500` to try it first) |
| `create-admin` | `uv run python -m angel.cli.admin create-admin --email admin@example.com` |
| `create-warehouse` | `uv run python -m angel.cli.admin create-warehouse --email warehouse@example.com` |

Open `.env` with `notepad .env`. In place of `rm -rf apps/web/.next`, use `Remove-Item -Recurse -Force apps/web/.next`.
The [`Makefile`](Makefile) shows what every other command runs.

## Common problems

| Problem | Fix |
| --- | --- |
| `make infra` cannot connect to Docker | Open Docker Desktop and wait until it has fully started |
| `ImportError: libGL.so.1` (Linux, WSL) | `sudo apt install -y libgl1 libglib2.0-0` |
| `permission denied ... docker.sock` (Linux) | Run `sudo usermod -aG docker $USER`, then log out and log in again |
| `forbidden by its access permissions` (Windows) | Windows has reserved that port. Change it as in the next row |
| `port is already allocated` | In `.env`, change the port (`POSTGRES_PORT`, `REDIS_PORT`, `MAILPIT_SMTP_PORT`) and match `DATABASE_URL`, `REDIS_URL`, `SMTP_PORT`. The email viewer's port is `MAILPIT_UI_PORT` |
| <http://localhost:8000/readyz> returns 503 | The answer shows which check is `fail`. Usually `make infra` is not running |
| No products, old products or error 500 | Stop the web app, run `rm -rf apps/web/.next` and start it again |
| Signed out every time the API restarts | Set `JWT_SECRET` in `.env` to a random value of 32 characters or more |

Other settings: [`.env.example`](.env.example). Deploying to a server: [`docs/deploy.md`](docs/deploy.md). Other
documents: [`docs/`](docs/README.md). Code guides are in each folder's `README.md` (in Mongolian).

## License

The code in this repository is under the [MIT](LICENSE) license.

- The dataset is not in the repository. The screenshots show its product photos (Kaggle, paramaggarwal). Check its
  terms before using it.
- The FashionCLIP model is labelled MIT, and the YOLOv8m_fashion model Apache-2.0.
- The Ultralytics library is licensed under AGPL-3.0 or a commercial license.

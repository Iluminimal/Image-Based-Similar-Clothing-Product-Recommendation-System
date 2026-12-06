# Angel — Image-Based Similar Clothing Product Recommendation System

[![CI](https://github.com/Iluminimal/Image-Based-Similar-Clothing-Product-Recommendation-System/actions/workflows/ci.yml/badge.svg)](https://github.com/Iluminimal/Image-Based-Similar-Clothing-Product-Recommendation-System/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

[Монгол](README.md) · **English**

An online shop that finds similar products when you upload a photo of clothing. A diploma project.

![Angel home page](docs/screenshots/home.jpg)

| Category menu | Bag | Search on a phone |
| --- | --- | --- |
| ![Category menu](docs/screenshots/category-menu.jpg) | ![Bag](docs/screenshots/bag.jpg) | <img src="docs/screenshots/search-phone.jpg" width="220" alt="Search on a phone"> |

- **Shoppers:** search with a photo or words, fill a bag, order, pay with QPay.
- **Warehouse workers:** add, edit and delete products, ship orders.
- **Administrators:** orders, refunds, customers, reviews, reports.

**Tech:** Next.js, FastAPI, PostgreSQL + pgvector, Redis, FashionCLIP, YOLOv8.

## 1. Install the tools

Runs on macOS (Apple Silicon), Linux and Windows. **It does not install on an Intel Mac.** You need at least 8 GB of RAM
and about 10 GB of free disk space. The real dataset needs more space.

Follow only the part for your system.

### macOS

Install [Homebrew](https://brew.sh) first. Then:

```bash
xcode-select --install   # git, make. An "already installed" message is fine
brew install node@24 uv
brew install --cask docker-desktop
echo "export PATH=\"$(brew --prefix node@24)/bin:\$PATH\"" >> ~/.zshrc
```

Close the terminal and open it again.

### Windows

We recommend WSL2 (Linux running inside Windows). This path has not been tried on a Windows computer yet. If you do not
want WSL, see [Windows without WSL](#windows-without-wsl).

1. Open PowerShell as administrator and run `wsl --install -d Ubuntu-24.04`. Then restart the computer.
2. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/). Under **Settings → Resources → WSL
   integration**, turn Ubuntu on.
3. Follow the **Linux** part below in the Ubuntu terminal.

Type all later commands in the Ubuntu terminal. Download the project into your Ubuntu home folder (`~`): under `/mnt/c`
it is very slow. Open the shop in a browser on Windows.

### Linux (Ubuntu)

```bash
sudo apt update
sudo apt install -y git make curl libgl1 libglib2.0-0
curl -LsSf https://astral.sh/uv/install.sh | sh
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.3/install.sh | bash
```

Open a new terminal and install Node.js:

```bash
nvm install 24
```

**With WSL you are done here.** On a real Linux system, install [Docker Engine](https://docs.docker.com/engine/install/)
with the Compose plugin. Then run `sudo usermod -aG docker $USER`, log out and log in again. Docker now works without
`sudo`.

## 2. Run the project

Start without the dataset, with 60 made-up products. **Photo search gives meaningless results in this mode.** For real
search you need the [dataset](#run-it-with-the-real-dataset).

Start Docker first.

**1. Download and install the project**

```bash
git clone https://github.com/Iluminimal/Image-Based-Similar-Clothing-Product-Recommendation-System.git
cd Image-Based-Similar-Clothing-Product-Recommendation-System
make install
make infra   # starts the database and creates the .env file
```

**2. Set up the `.env` file**

Open it (macOS: `open -e .env`, Linux and WSL: `nano .env`). Change the values of these two lines, near the top of the
file, and save:

```bash
EMBEDDER=fake
LOCALIZER=whole
```

**3. Start the API**

```bash
make migrate    # creates the database tables
make seed-e2e   # adds made-up products. Never run it on a database with real products
make api
```

**4. Start the web app**

Open a second terminal in the project folder:

```bash
make web
```

The shop is at <http://localhost:3000>.

## Sign in

Sign-in page: <http://localhost:3000/login>. The site opens in Mongolian; switch to English at the bottom of a shop page.

**Shoppers**

1. Type your email and press **Continue**.
2. Press **Email me a code instead**.
3. Find the code at <http://localhost:8025>. No real email is sent.

If you sign up with a phone number, the code is in the `sms_sent` line of the terminal running `make api`.

**Administrator and warehouse worker**

Create them from a new terminal. It asks for a password (at least 10 characters) twice.

```bash
make create-admin EMAIL=admin@example.com
make create-warehouse EMAIL=warehouse@example.com
```

After signing in, go to <http://localhost:3000/admin>. If you forget a password, run the command again.

Payments are test payments: no real money is charged.

## Run it with the real dataset

First do step 1 of **2. Run the project**. Stop the web app and the API if they are running.

**1.** Download and unpack the
[Fashion Product Images Dataset](https://www.kaggle.com/datasets/paramaggarwal/fashion-product-images-dataset) (about
25 GB). Read its terms of use.

**2.** If you added the made-up products before, clear the database.

> [!WARNING]
> `make infra-reset` **deletes the whole database**.

```bash
make infra-reset
rm -rf apps/web/.next
make infra
```

**3.** Set these three lines in `.env`. Remove the `#` in front of `DATASET_DIR`.

```bash
DATASET_DIR=/home/your-name/my-dataset   # the folder that holds styles.csv and images/
EMBEDDER=fashion-clip
LOCALIZER=yolo
```

On macOS the path looks like `/Users/your-name/...`.

**4.** Load the products:

```bash
make infra
make migrate
make ingest
```

Loading every product takes a while. To try a few first: `make ingest ARGS="--limit 500"`.

**5.** Run `make api` in one terminal and `make web` in another.

The first time, the ML models (about 0.8 GB) are downloaded automatically.

## Stop, start again, update

- **Stop:** press `Ctrl+C` in each terminal, then run `make infra-down`. Your data is kept.
- **Start again:** start Docker and run `make infra`. Then run `make api` and `make web` in two terminals.
- **Update:** stop the web app and the API, then:

  ```bash
  git pull
  make install
  make infra
  make migrate
  ```

## Common problems

| Problem | Fix |
| --- | --- |
| `make infra` cannot connect to Docker | Start Docker and wait until it has fully started |
| `ImportError: libGL.so.1` | `sudo apt install -y libgl1 libglib2.0-0` |
| `permission denied ... docker.sock` | Run `sudo usermod -aG docker $USER`, then log out and log in again |
| `port is already allocated` or `forbidden by its access permissions` | The port is taken. Change it in `.env`: `POSTGRES_PORT` (with `DATABASE_URL`), `REDIS_PORT` (with `REDIS_URL`), `MAILPIT_SMTP_PORT` (with `SMTP_PORT`), `MAILPIT_UI_PORT` |
| No products, old products or error 500 | Stop the web app, run `rm -rf apps/web/.next` and start it again |
| The API runs but returns errors | Open <http://localhost:8000/readyz> and see which check is `fail`. Usually `make infra` was not run |
| Signed out every time the API restarts | Set `JWT_SECRET` in `.env` to a random value of at least 32 characters |
| Two copies of the project on one computer | Both use **the same database**. To keep them apart, in the second copy run `cp .env.example .env` before `make infra`. Then add `COMPOSE_PROJECT_NAME=angel2` to `.env` and change the ports |

## Windows without WSL

Windows has no `make`, so you type the commands in PowerShell. This path has not been tried end to end with the database
yet.

<details>
<summary><b>Show the PowerShell commands</b></summary>

**Install the tools.** Then open PowerShell again.

```powershell
winget install --id Git.Git -e
winget install --id OpenJS.NodeJS.LTS -e
winget install --id astral-sh.uv -e
winget install --id Docker.DockerDesktop -e
```

**Download and install the project.** Start Docker Desktop first.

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

In `.env`, set `EMBEDDER=fake` and `LOCALIZER=whole`, then save.

**Start the API**

```powershell
cd apps/api
uv run alembic upgrade head
uv run python ../../scripts/seed_e2e.py
uv run uvicorn angel.main:create_app --factory --reload --reload-dir src --host 127.0.0.1 --port 8000 --no-access-log
```

**Start the web app.** Open a second PowerShell in the project folder:

```powershell
cd apps/web
npm run dev
```

**Other commands.** Where the parts above say `make`, type these instead.

In the project folder:

| `make` | PowerShell |
| --- | --- |
| `infra` | `docker compose -f infra/docker-compose.dev.yml --env-file .env up -d --wait` |
| `infra-down` | `docker compose -f infra/docker-compose.dev.yml --env-file .env down` |
| `infra-reset` (deletes the data) | `docker compose -f infra/docker-compose.dev.yml --env-file .env down -v` |

In the `apps/api` folder:

| `make` | PowerShell |
| --- | --- |
| `create-admin` | `uv run python -m angel.cli.admin create-admin --email admin@example.com` |
| `create-warehouse` | `uv run python -m angel.cli.admin create-warehouse --email warehouse@example.com` |
| `ingest` | `uv run python ../../scripts/ingest.py` (add `--limit 500` to try a few first) |

- In place of `rm -rf apps/web/.next`, type `Remove-Item -Recurse -Force apps/web/.next`.
- Write paths in `.env` with `/`: `C:/Users/your-name/my-dataset`.

</details>

## More

The documents in `docs/`, the comments in the code and the folder guides are in Mongolian.

- All settings: [`.env.example`](.env.example)
- Development and tests: [`docs/development.md`](docs/development.md)
- Deploying to a server: [`docs/deploy.md`](docs/deploy.md)
- Other documents: [`docs/`](docs/README.md). Each code folder has a guide in its `README.md`.

## License

The code in this repository is under the [MIT](LICENSE) license.

- The dataset is not in the repository. The screenshots show product photos from it (Kaggle, paramaggarwal). Check its
  terms before using it.
- According to their publishers, the FashionCLIP model is licensed MIT and the YOLOv8m_fashion model Apache-2.0.
- The Ultralytics library is licensed under AGPL-3.0 or a commercial license.

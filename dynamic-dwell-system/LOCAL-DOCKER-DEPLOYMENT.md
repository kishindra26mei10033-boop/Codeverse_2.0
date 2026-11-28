# Local Docker deployment add-on

The existing `docker-compose.yml` starts PostgreSQL, Redis, and FastAPI. Add
this optional override file and frontend Dockerfile to run the Vite operations
website on port 5173 in Docker as well.

## Files to copy into the repository

- Copy `docker-compose.override.yml` into `dynamic-dwell-system/` beside the
  existing `docker-compose.yml`.
- Copy `web-ops-crm/Dockerfile` into `dynamic-dwell-system/web-ops-crm/`.
- Copy `web-ops-crm/.dockerignore` into the same frontend folder.

Docker Compose automatically merges `docker-compose.override.yml` with the
existing `docker-compose.yml` when run from that folder.

## Start

```bash
docker compose up --build -d
docker compose ps
```

Open:

- Vite operations UI: http://localhost:5173
- FastAPI Swagger: http://localhost:8000/docs
- FastAPI health endpoint: http://localhost:8000/healthz

The compose project already has PostgreSQL and Redis ports exposed on 5432 and
6379. The database and Redis data are persisted in named Docker volumes.

## Logs and shutdown

```bash
docker compose logs -f backend
docker compose logs -f web-ops-crm
docker compose down
```

`docker compose down` preserves named data volumes. `docker compose down -v`
removes the local database and Redis volumes too.

## Mobile app

The Expo app is not included as a Docker web service because it needs the Expo
Metro development server plus a native Expo Go client or emulator. Run it from
the host:

```bash
cd mobile-public-app
cp .env.example .env
npx expo install --fix
npx expo start
```

For a physical phone, set `EXPO_PUBLIC_API_BASE_URL` in `mobile-public-app/.env`
to the computer's LAN IPv4 address, e.g. `http://192.168.1.25:8000`; do not use
`127.0.0.1` on a physical phone. Android emulator commonly uses
`http://10.0.2.2:8000` to reach the host computer. iOS Simulator can generally
use `http://127.0.0.1:8000`.

## Demo data

On first startup, the backend seeds `TST` and `TEST12951` plus one schedule.
The passenger public Redis snapshot is not created merely by seeding the DB.
Call `POST /api/ops/trigger-calculation/TEST12951/TST` in Swagger with the
local operations API key to create a dwell decision and populate the public
Redis snapshot. Then `GET /api/public/train/TEST12951` should return the cached
five-field passenger status.

## Local-only security

The frontend VITE variables are included in browser JavaScript. The API keys in
the compose defaults are development placeholders and must only be used on a
private local demo machine. Do not expose these ports or credentials publicly.

# Integrated Dynamic Dwell Time and Passenger Alert System

A local development guide for running the complete prototype: FastAPI
backend, PostgreSQL, Redis, React operations/CRM dashboard, and Expo
passenger mobile app.

> **Important safety boundary:** This is a development and demonstration
> prototype only. It does not operate railway signals, brakes, doors, or
> train movement. All included train, station, timetable,
> passenger-flow, and telemetry values are synthetic. Do not connect
> this software to live railway operations or use its recommendations as
> operating instructions.

## 1. What runs where

  ---------------------------------------------------------------------------------
  Component               Technology              Local address / run method
  ----------------------- ----------------------- ---------------------------------
  Backend API             FastAPI                 `http://localhost:8000`

  API documentation       Swagger UI              `http://localhost:8000/docs`

  Backend health          FastAPI                 `http://localhost:8000/healthz`

  Database                PostgreSQL 16           `localhost:5432`

  Cache / public snapshot Redis 7                 `localhost:6379`

  Operations and CRM web  React + Vite            `http://localhost:5173`
  app                                             

  Passenger app           Expo / React Native     Run separately with Expo; open in
                                                  Expo Go or a development build
  ---------------------------------------------------------------------------------

Docker Compose runs PostgreSQL, Redis, FastAPI, and the React/Vite
dashboard. The Expo passenger app is a native mobile client and is
started separately on the development computer.

## 2. Prerequisites

Install these before starting:

-   Git
-   Docker Desktop for Windows, with the WSL 2 backend enabled
-   Node.js and npm (use a supported Node.js LTS release for your
    installed Expo toolchain)
-   Expo Go on a compatible phone, or an Android/iOS simulator

On Windows, use **PowerShell** for the commands below.

Check the tools:

``` powershell
git --version
docker --version
docker compose version
node --version
npm --version
```

Make sure Docker Desktop is open and its engine is running before
continuing.

## 3. Get the project

If you have not cloned the repository yet:

``` powershell
cd $HOME
git clone https://github.com/kishindra26mei10033-boop/Codeverse_2.0.git
```

If you already have the project, use its existing folder instead. For
the example path below:

``` powershell
cd C:\Users\Kishindra\Codeverse_2.0\dynamic-dwell-system
```

Confirm that this folder contains `docker-compose.yml`, `Dockerfile`,
`backend`, `web-ops-crm`, and `mobile-public-app`.

## 4. Configure local Docker deployment

The base `docker-compose.yml` starts PostgreSQL, Redis, and FastAPI. The
additional `docker-compose.override.yml` adds the React/Vite dashboard.

The project folder should contain:

``` text
dynamic-dwell-system/
├── docker-compose.yml
├── docker-compose.override.yml
├── Dockerfile
├── .env.example
├── backend/
├── web-ops-crm/
│   ├── Dockerfile
│   └── .dockerignore
└── mobile-public-app/
```

If `docker-compose.override.yml`, `web-ops-crm/Dockerfile`, or
`web-ops-crm/.dockerignore` are missing, add the corresponding
deployment files before running Compose.

Create the local environment file:

``` powershell
Copy-Item .env.example .env
```

The Compose configuration has development-only fallback API keys, so a
local `.env` is not strictly required for the default demonstration.
Keep `.env` private and never commit it.

Validate the combined Compose configuration:

``` powershell
docker compose config -q
```

No output means the Compose configuration passed validation. If an error
appears, fix that error before starting the services.

## 5. Build and start the web application

From `dynamic-dwell-system/`, run:

``` powershell
docker compose up --build -d
```

The first build can take several minutes while Docker downloads base
images and installs dependencies.

Check the containers:

``` powershell
docker compose ps
```

Expected services:

-   `postgres`
-   `redis`
-   `backend`
-   `web-ops-crm`

PostgreSQL and Redis should become healthy. The backend and web
dashboard should show as running.

If a service is not running, inspect its logs:

``` powershell
docker compose logs --tail 100 backend
docker compose logs --tail 100 web-ops-crm
docker compose logs --tail 100 postgres
docker compose logs --tail 100 redis
```

Open these addresses in a browser:

-   Operations / CRM dashboard: <http://localhost:5173>
-   Swagger API: <http://localhost:8000/docs>
-   Health check: <http://localhost:8000/healthz>

The health endpoint should return:

``` json
{"status":"ok"}
```

## 6. Demo records created by the backend

When `SEED_DEMO_DATA=true`, backend startup creates a synthetic demo
station, train, and timetable if they do not already exist:

  Field                        Demo value
  ---------------------------- ---------------------------------------
  Station code                 `TST`
  Station name                 `Demo Test Station`
  Train number                 `TEST12951`
  Train name                   `Synthetic Demonstration Train`
  Platform                     `1`
  Coach composition            `ENG`, `GEN1`, `S1`, `S2`, `B1`, `B2`
  Minimum safety dwell floor   `120` seconds
  Unreserved multiplier        `1.2`
  Static dwell                 `180` seconds

The seed timetable arrival is generated relative to backend startup
time. Do not reuse old example timestamps from documentation; use
current timezone-aware timestamps for each test.

## 7. API keys for local demonstration

The default Compose configuration uses these development-only keys:

  --------------------------------------------------------------------------------------------------
  Role                    Header                   Local demonstration value
  ----------------------- ------------------------ -------------------------------------------------
  Operations              `X-Ops-API-Key`          `local-ops-secret-change-before-use`

  Loco Pilot WebSocket    WebSocket `?token=`      `local-cab-secret-change-before-use`

  CRM / Section           `X-CRM-API-Key`          `local-crm-secret-change-before-use`
  Controller                                       

  Station Master          `X-Station-Master-Key`   `local-station-master-secret-change-before-use`

  Guard                   `X-Guard-Key`            `local-guard-secret-change-before-use`
  --------------------------------------------------------------------------------------------------

Use the exact header names shown in Swagger. These values are for a
local demonstration only. Do not expose this deployment to the public
internet with these keys.

The web dashboard receives Vite environment variables at build/runtime.
`VITE_*` values are visible to browser users; therefore these demo keys
are not suitable for a public deployment.

## 8. Run the first end-to-end demo

### 8.1 Trigger a synthetic dwell calculation

1.  Open <http://localhost:8000/docs>.
2.  Expand
    `POST /api/ops/trigger-calculation/{train_no}/{station_code}`.
3.  Click **Try it out**.
4.  Enter:
    -   `train_no`: `TEST12951`
    -   `station_code`: `TST`
5.  Add the `X-Ops-API-Key` header with the local operations key above.
6.  Use this synthetic request body, replacing timestamps with
    current/future UTC values:

``` json
{
  "official_feed": {
    "train_no": "TEST12951",
    "lat": 23.25,
    "lng": 77.40,
    "timestamp": "2026-11-29T10:00:00Z",
    "speed_kmph": 60,
    "next_station_code": "TST",
    "predicted_arrival": "2026-11-29T10:05:00Z",
    "current_delay_sec": 0
  },
  "onboard_app_pings": [],
  "coach_loads": [
    {
      "coach_id": "GEN1",
      "boarding_count": 45,
      "deboarding_count": 12,
      "senior_citizen_count": 4,
      "divyangjan_count": 2
    },
    {
      "coach_id": "S1",
      "boarding_count": 15,
      "deboarding_count": 8,
      "senior_citizen_count": 2,
      "divyangjan_count": 1
    },
    {
      "coach_id": "S2",
      "boarding_count": 12,
      "deboarding_count": 7,
      "senior_citizen_count": 1,
      "divyangjan_count": 0
    },
    {
      "coach_id": "B1",
      "boarding_count": 8,
      "deboarding_count": 5,
      "senior_citizen_count": 1,
      "divyangjan_count": 0
    },
    {
      "coach_id": "B2",
      "boarding_count": 6,
      "deboarding_count": 4,
      "senior_citizen_count": 0,
      "divyangjan_count": 0
    }
  ]
}
```

7.  Click **Execute** and inspect the response. Save the returned
    `decision_id` for any later approval/audit test.

The API uses the timetable stored in PostgreSQL as the schedule
reference. The schedule timestamp supplied by the client is not
authoritative.

### 8.2 Verify the public passenger snapshot

After a successful calculation, open:

<http://localhost:8000/api/public/train/TEST12951>

The response contains only the allow-listed public fields:

-   `public_doors_closing_at`
-   `crowd_level`
-   `coach_composition`
-   `platform_no`
-   `predicted_arrival`

A `404` before the first successful calculation is expected because the
public endpoint reads Redis only and does not fall back to PostgreSQL.

### 8.3 Verify the staff dashboards

Open <http://localhost:5173> and use the available Operations, Station
Master, Loco Pilot, and CRM views. Use the seeded demo identifiers:

-   Station: `TST`
-   Train: `TEST12951`

The staff views receive operational updates through WebSockets. Keep the
backend and dashboard running while testing. If a view does not update,
inspect the browser console and backend logs.

## 9. Start the Passenger Expo app

The passenger app is not started by Docker Compose. Keep Docker running,
open a **second PowerShell window**, and run:

``` powershell
cd C:\Users\Kishindra\Codeverse_2.0\dynamic-dwell-system\mobile-public-app
```

Install dependencies:

``` powershell
npm install
```

Create the mobile environment file if it does not exist:

``` powershell
Copy-Item .env.example .env
```

Edit it:

``` powershell
notepad .env
```

Set the API URL according to where the app will run.

### Physical Android/iPhone on the same Wi-Fi

Find the laptop's Wi-Fi IPv4 address:

``` powershell
ipconfig
```

Use the IPv4 address under the **Wireless LAN adapter Wi-Fi** section,
for example:

``` env
EXPO_PUBLIC_API_BASE_URL=http://192.168.1.25:8000
```

The example address is only illustrative. Use the actual laptop Wi-Fi
IPv4 address. The phone and laptop must be on the same Wi-Fi network.
Allow Docker Desktop / backend traffic through Windows Firewall on
private networks if prompted.

Do not use `localhost` in the phone's `.env`: on a phone, `localhost`
refers to the phone itself, not the laptop.

### Android emulator

For the standard Android emulator, use:

``` env
EXPO_PUBLIC_API_BASE_URL=http://10.0.2.2:8000
```

### Start Expo

Run:

``` powershell
npx expo start
```

If the development server needs a clean cache:

``` powershell
npx expo start --clear
```

Scan the QR code using Expo Go if the installed Expo Go version is
compatible with the project's SDK. Otherwise use a matching Expo
development build or simulator. Keep the terminal running while testing.

If the phone cannot reach the backend: 1. Confirm Docker is running:
`docker compose ps`. 2. On the laptop, open
`http://localhost:8000/healthz`. 3. Confirm the phone and laptop are on
the same Wi-Fi. 4. Confirm the `.env` contains the laptop's Wi-Fi IPv4
address, not `localhost`. 5. Check Windows Firewall and any VPN / guest
Wi-Fi isolation. 6. Restart Expo after changing `.env`.

## 10. Important API endpoint groups

Open Swagger at <http://localhost:8000/docs> for the complete schemas
and interactive requests.

  ----------------------------------------------------------------------------------------------------------
  Method                  Endpoint                                                   Purpose
  ----------------------- ---------------------------------------------------------- -----------------------
  `POST`                  `/api/ops/trigger-calculation/{train_no}/{station_code}`   Fuse telemetry,
                                                                                     calculate dwell, save
                                                                                     decision, update Redis,
                                                                                     broadcast staff update

  `POST`                  `/api/ops/depart-confirm/{train_no}/{station_code}`        Record a dual-role
                                                                                     departure confirmation
                                                                                     audit

  `POST`                  `/api/public/telemetry/ping`                               Receive a short-lived
                                                                                     anonymous telemetry
                                                                                     observation

  `GET`                   `/api/public/train/{train_no}`                             Read sanitized
                                                                                     passenger status from
                                                                                     Redis

  `GET`                   `/api/crm/pending-approvals`                               List controller-pending
                                                                                     decisions

  `POST`                  `/api/crm/approve-extension/{decision_id}`                 Approve or cap a
                                                                                     pending extension

  `POST`                  `/api/crm/deny-extension/{decision_id}`                    Deny excess extension
                                                                                     while retaining bounded
                                                                                     allowance

  `POST`                  `/api/crm/incidents`                                       Create an incident

  `GET`                   `/api/crm/incidents`                                       Query incidents

  `PATCH`                 `/api/crm/incidents/{incident_id}`                         Update incident notes /
                                                                                     resolution

  `GET`                   `/api/crm/stations`                                        List station
                                                                                     configuration

  `PATCH`                 `/api/crm/stations/{station_code}`                         Update station
                                                                                     configuration
  ----------------------------------------------------------------------------------------------------------

CRM endpoints require `X-CRM-API-Key`. Operations endpoints require
`X-Ops-API-Key`. Departure confirmation requires the operations, Station
Master, and Guard role keys. Public endpoints do not require an API key.

Approval and denial tests require an existing decision whose status is
`PENDING_CONTROLLER`. Use the actual `decision_id` returned by the
calculation; do not assume it is `1`. A decision can only be resolved
once. Departure confirmation is an audit-only demonstration and is not a
train-control command.

## 11. Troubleshooting

### Docker command is not recognized

Start Docker Desktop, wait for the engine to become ready, then retry:

``` powershell
docker --version
docker compose version
```

### Dashboard is unavailable

``` powershell
docker compose ps
docker compose logs --tail 100 web-ops-crm
```

### Backend is unavailable

``` powershell
docker compose ps
docker compose logs --tail 100 backend
```

Check <http://localhost:8000/healthz>.

### Database or Redis is unhealthy

``` powershell
docker compose logs --tail 100 postgres
docker compose logs --tail 100 redis
```

### Port already in use

Another application may already be using ports `5173`, `5432`, `6379`,
or `8000`. Stop the conflicting local service or change the host-side
port mapping in Compose, then restart the stack.

### Mobile app cannot connect

Use the laptop's Wi-Fi IPv4 address in the phone's `.env`, not
`localhost`. Confirm both devices are on the same network and Windows
Firewall allows the connection.

### Restart the stack

``` powershell
docker compose down
docker compose up --build -d
```

### Stop the stack

``` powershell
docker compose down
```

This preserves the named PostgreSQL and Redis volumes.

### Reset demo database and cache

**Warning: this deletes the local PostgreSQL and Redis data volumes.**

``` powershell
docker compose down -v
docker compose up --build -d
```

## 12. Git hygiene

Do not commit:

-   `.env` or any file containing real secrets
-   `node_modules/`
-   `.expo/`
-   local build output
-   local database files or runtime data

Commit the dependency lockfile (`package-lock.json`) so other developers
can reproduce the JavaScript dependency installation.

## 13. Prototype limitations and production boundary

-   All seeded records and sample request bodies are synthetic.
-   Passenger GPS is anonymous, untrusted, short-lived supporting
    telemetry. It is not proof of train identity or position and must
    not be used as a train-control signal.
-   Public status is read from a sanitized Redis snapshot only. It
    intentionally does not expose internal decision data.
-   The WebSocket manager is process-local; multi-worker or
    multi-replica deployment requires a shared message broker.
-   PostgreSQL and Redis writes are not one atomic transaction. A
    production system needs a transactional outbox and
    retry/reconciliation process.
-   Static API keys and development Compose defaults are not production
    identity or authorization.
-   The model coefficients and thresholds are not certified railway
    operating values.
-   Production use would require railway authority approval, validated
    official data feeds, field-calibrated models, safety case and hazard
    analysis, load and security testing, monitoring, audit retention,
    TLS, network segmentation, strong role-based identity, and approved
    human procedures.

**This guide runs the local prototype for development and demonstration.
It does not certify the system for real railway operation.**

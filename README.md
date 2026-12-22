# DevOps Final Project - Notes Manager

Multi-tier web app for **Muhammad Muneeb Azhar (SP23-BSE-125)** built with **nginx:alpine** (frontend), **Flask + Gunicorn** (backend), and **PostgreSQL 15** (database).

- **Docker Hub user:** `moneb`
- **Images:** `moneb/final-frontend`, `moneb/final-backend`, `moneb/final-db`
- **DB credentials:** `appdb` / `appuser` / `apppass`
- **Kubernetes namespace:** `final-app` (NodePort `30080`)

## Features
- **Minimal UI:** light/dark theme (`#theme-btn`, CSS variables, `localStorage` + `prefers-color-scheme`), sticky top bar, 4 stat cards, pure-CSS category bar chart, responsive note card grid, toast notifications (`#toast`).
- **Auth & Account:** `POST /api/register`, `POST /api/login` (rate-limited: `429` after 10 failed attempts/min per IP), `GET /api/me`, `PUT /api/me/password`, `DELETE /api/me`.
- **Notes:** `GET /api/notes` (`?q=` title/content/tags, `?category=`, `?sort=newest|oldest|title`, `?archived=true|false`, `?page=`, `?limit=`, pinned first), `POST /api/notes`, `GET /api/notes/<id>`, `PUT /api/notes/<id>`, `DELETE /api/notes/<id>`, `POST /api/notes/<id>/pin`, `POST /api/notes/<id>/archive`, `GET /api/export`.
- **Activity & Info:** `GET /api/activity` (last 20 actions), `GET /api/stats` (users, notes, visits, pinned, archived, per category), `GET /api/version`, `GET /api/health`, `GET /api/visits`, `GET/POST /api/messages`.

## 1. Rebuild & Run with Docker Compose (PowerShell)

```powershell
docker compose down
docker compose up --build -d
docker compose ps
```

Open http://localhost:8080.

## 2. Push Updated Images to Docker Hub

```powershell
docker login
docker push moneb/final-frontend:latest
docker push moneb/final-backend:latest
docker push moneb/final-db:latest
```

## 3. Redeploy to Kubernetes (Docker Desktop)

```powershell
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/
kubectl rollout restart deployment/backend deployment/frontend -n final-app
kubectl rollout status deployment/db -n final-app
kubectl rollout status deployment/backend -n final-app
kubectl rollout status deployment/frontend -n final-app
kubectl get pods,svc -n final-app
```

Open http://localhost:30080.

## 4. Run Backend Unit Tests (no Postgres required)

```powershell
pip install -r backend/requirements.txt pytest
pytest backend/test_app.py -v
```

## 5. Run Selenium Tests (10 tests)

```powershell
pip install -r requirements-selenium.txt
$env:BASE_URL = "http://localhost:30080"
pytest tests/selenium_tests.py -v
```

Screenshots are saved to `tests/screenshots/`.

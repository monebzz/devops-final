# DevOps Final Project - Muhammad Muneeb Azhar (SP23-BSE-125)

Multi-tier continuation of `mid-project/` split into **frontend** (`nginx:alpine`), **backend** (Flask + Gunicorn JSON API), and **database** (PostgreSQL 15).

- **Docker Hub user:** `moneb`
- **Images:** `moneb/final-frontend`, `moneb/final-backend`, `moneb/final-db`
- **DB credentials:** `appdb` / `appuser` / `apppass`

## 1. Run with Docker Compose (PowerShell)

```powershell
docker compose up --build -d
docker compose ps
```

Open http://localhost:8080 in your browser.

## 2. Docker Login and Push

```powershell
docker login
docker push moneb/final-frontend:latest
docker push moneb/final-backend:latest
docker push moneb/final-db:latest
```

## 3. Enable Kubernetes in Docker Desktop

Open **Docker Desktop** -> **Settings** -> **Kubernetes** -> check **Enable Kubernetes** -> **Apply & Restart**.

Verify it is running:

```powershell
kubectl get nodes
```

## 4. Deploy to Kubernetes (`kubectl apply`)

```powershell
kubectl apply -f k8s/
kubectl rollout status deployment/db -n final-app
kubectl rollout status deployment/backend -n final-app
kubectl rollout status deployment/frontend -n final-app
kubectl get pods,svc -n final-app
```

## 5. Check the NodePort Link

Open http://localhost:30080 in your browser, or test from PowerShell:

```powershell
Invoke-WebRequest http://localhost:30080/api/health | Select-Object -ExpandProperty Content
```

## 6. Run Selenium Tests

```powershell
pip install -r requirements-selenium.txt
$env:BASE_URL = "http://localhost:30080"
pytest tests/selenium_tests.py -v
```

Screenshots are saved in `tests/screenshots/`.

## Backend Unit Tests (no Postgres required)

```powershell
pip install -r backend/requirements.txt pytest
pytest backend/test_app.py -v
```

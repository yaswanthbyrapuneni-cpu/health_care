# AarogyaAI - Co-Developer Run Guide

This guide explains how to run the AarogyaAI project locally after receiving the code files.

## 1. Prerequisites

- Python 3.11
- Node.js 20 or newer
- npm
- Windows PowerShell or any terminal

## 2. Project Folder

Open a terminal in the project root:

```powershell
cd C:\Users\yaswa\Downloads\health_care
```

## 3. Backend Setup

Install backend dependencies:

```powershell
pip install -r backend\requirements.txt
```

Optional but recommended: copy `.env.example` to `.env` and fill secrets:

```powershell
copy .env.example .env
```

Required local/demo environment values:

```text
AAROGYA_TOKEN_SECRET=replace-with-long-random-token-secret
AAROGYA_DATA_KEY=replace-with-long-random-data-key
GROQ_API_KEY=your_groq_key_if_using_chatbot_llm
GROQ_MODEL=llama-3.1-8b-instant
```

Start backend:

```powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Backend URL:

```text
http://127.0.0.1:8000
```

API health check:

```text
http://127.0.0.1:8000/health
```

## 4. Frontend Setup

Open another terminal:

```powershell
cd C:\Users\yaswa\Downloads\health_care\frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

Frontend URL:

```text
http://127.0.0.1:5173
```

## 5. Demo Login Accounts

These accounts are seeded automatically by the backend startup migration.

| Role | Email | Password |
| --- | --- | --- |
| CHW worker | `chw@aarogya.ai` | `Chw@12345` |
| Medical Officer | `medical.officer@aarogya.ai` | `Doctor@12345` |
| District Officer | `district.officer@aarogya.ai` | `Officer@12345` |
| Health Administrator | `health.admin@aarogya.ai` | `Admin@12345` |

## 6. Recommended Demo Flow

1. Login as CHW.
2. Open Patient Assessment and run a demo scenario.
3. Show AI diagnosis, risk level, recommended tests, and cost savings.
4. Open Device Capture and simulate portable diagnostic readings.
5. Open Facility Finder and show low-cost PHC/UPHC recommendations.
6. Open Referrals and queue a teleconsult.
7. Open Offline Sync, add a draft, and sync it.
8. Login as Medical Officer or Health Admin.
9. Open Analytics and Population Health dashboards.
10. Use Aarogya Copilot chatbot for CHW and officer-level questions.

## 7. Testing

Run backend tests:

```powershell
python -m pytest tests
```

Compile backend:

```powershell
python -m compileall backend tests
```

Run frontend lint:

```powershell
cd frontend
npm run lint
```

Run frontend production build:

```powershell
cd frontend
npm run build
```

Check npm vulnerabilities:

```powershell
cd frontend
npm audit --audit-level=moderate
```

## 8. Docker Run

From project root:

```powershell
docker compose up --build
```

Docker frontend:

```text
http://127.0.0.1:5173
```

Docker backend:

```text
http://127.0.0.1:8000
```

## 9. Important Notes

- Real ABDM/ABHA sync requires official sandbox credentials.
- Real eSanjeevani appointment creation requires official API credentials.
- Portable hardware integration is demo-ready through simulation and browser APIs; certified physical devices are required for production.
- Groq chatbot works only when `GROQ_API_KEY` is configured.
- Do not commit `.env`, `aarogya.db`, `uploads`, `node_modules`, or `frontend/dist`.

## 10. Common Issues

If frontend dependencies break on Windows:

```powershell
cd frontend
npm install
```

If backend login accounts are missing:

```powershell
python -m backend.migrations
```

If port is already in use, stop the old process or use another port.

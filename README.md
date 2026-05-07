# AarogyaAI

AI-enabled affordable healthcare and early diagnosis platform for rural screening workflows.

## Run Locally

Backend:

```powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Frontend:

```powershell
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

Open `http://127.0.0.1:5173`.

## Demo Logins

Use these seeded accounts:

| Role | Email | Password |
| --- | --- | --- |
| CHW worker | `chw@aarogya.ai` | `Chw@12345` |
| Medical Officer | `medical.officer@aarogya.ai` | `Doctor@12345` |
| District Officer | `district.officer@aarogya.ai` | `Officer@12345` |
| Health Administrator | `health.admin@aarogya.ai` | `Admin@12345` |

## Test

```powershell
pytest
cd frontend
npm run build
```

## Docker

```powershell
docker compose up --build
```

## External Integrations

Live ABDM/ABHA sync requires:

- `ABDM_GATEWAY_URL`
- `ABDM_CLIENT_ID`
- `ABDM_CLIENT_SECRET`

Live eSanjeevani sync requires:

- `ESANJEEVANI_BASE_URL`
- `ESANJEEVANI_API_KEY`

Without credentials, the platform returns `pending_credentials` and keeps a local auditable record.

## Aarogya Copilot with Groq

The Copilot works locally with deterministic platform tools. To enable Groq-powered natural language responses, set:

```powershell
$env:GROQ_API_KEY="your_key"
$env:GROQ_MODEL="llama-3.1-8b-instant"
```

Then restart the backend.

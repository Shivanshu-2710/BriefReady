# BriefReady Frontend

React + TypeScript + Vite frontend for the BriefReady FastAPI application.

## Requirements

- Node.js 22.12+ recommended for the configured Vite 8 toolchain.
- The FastAPI backend running at `http://127.0.0.1:8000` during local development.

## Install

```bash
npm install
```

Optional local environment file:

```bash
cp .env.example .env
```

Keep `VITE_API_BASE_URL` empty for the recommended same-origin setup. Vite proxies `/api` and `/health` to FastAPI at `http://127.0.0.1:8000`. Set an absolute URL only if the backend is on a separate origin; configure backend `CORS_ORIGINS` to include the frontend origin in that case.

## Run locally

Start FastAPI from `../backend` in a separate terminal:

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Then from this directory:

```bash
npm run dev
```

Open http://localhost:5173.

## Validate

```bash
npm run typecheck
npm run build
```

## API and security

The browser calls the same-origin `/api/v1/analyze` endpoint by default. It does not call the AI provider directly. `VITE_API_BASE_URL` is a public build-time URL only; never put AI credentials in a `VITE_` variable. Provider keys belong in the backend environment.

The browser holds the active analysis, brief edits and checklist completion state in memory. There are no accounts, database, integrations or persistent project history.

# BriefReady Gemini provider migration

## Changes
- Added `GeminiProvider` using the official `google-genai` SDK's asynchronous `client.aio.models.generate_content` API.
- Configured Gemini structured output with the existing `AIAnalysisDraft` Pydantic schema and JSON response mode.
- Added provider selection in `app/main.py`; `AI_PROVIDER=gemini` selects Gemini and `AI_PROVIDER=openai` retains the existing OpenAI adapter.
- Made the existing provider-neutral `Settings.ai_api_key` and `Settings.ai_model` read the correct environment variables for the selected provider.
- Added `.env.example` for Gemini setup.
- Moved the one-off Gemini connectivity check into `scripts/check_gemini_connection.py` so pytest does not mistakenly collect it as a test module.
- Left analysis orchestration, contextual missing detection, evidence validation, output validation, brief generation, and clarification-question generation unchanged.

## Local configuration

```env
AI_PROVIDER=gemini
GEMINI_API_KEY=your_actual_key
GEMINI_MODEL=gemini-helium
```

Install/update dependencies from the backend directory:

```powershell
pip install -r requirements-dev.txt
```

Run tests:

```powershell
python -m pytest -q
```

Run the API:

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

## Verification status
- Python compilation: passed.
- Automated backend tests: 60 passed.
- Live Gemini integration from this environment: not run. This environment could not reach the Python package index (DNS/network failure), and the user's API key is intentionally not included in the uploaded project. The user already verified their separate `test_gemini.py` API connectivity test locally; the integrated `/api/v1/analyze` flow still needs to be tested on their machine.

## Security
- Do not put the API key in frontend files or commit `.env`.
- The migration archive excludes `.env`, virtual environments, and Python bytecode caches.

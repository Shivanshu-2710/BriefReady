# BriefReady Architecture

## Runtime topology

BriefReady is a single-service web application for the MVP. A multi-stage Docker build compiles the React/Vite frontend and copies its static output into a Python runtime. FastAPI serves the HTML, Vite assets, API routes and health check from the same origin.

```mermaid
flowchart TD
  Browser[Browser] -->|GET /| FastAPI[FastAPI application]
  Browser -->|GET /assets/*| Assets[Vite build assets]
  Browser -->|POST /api/v1/analyze| API[Analysis route]
  API --> RequestSchema[Pydantic request validation]
  RequestSchema --> Service[AnalysisService]
  Service --> Provider[OpenAI Responses API adapter]
  Provider --> Draft[Structured AI draft]
  Draft --> Evidence[Evidence validator]
  Evidence --> Context[Contextual uncertainty rules]
  Context --> Brief[Brief and confirmed-only checklist builders]
  Context --> Questions[Deterministic clarification question builder]
  Brief --> OutputValidation[Cross-reference output validation]
  Questions --> OutputValidation
  OutputValidation --> Browser
```

## Request flow

1. FastAPI validates `request_text` for type, whitespace and length.
2. The provider submits bounded, untrusted source text to the configured AI model using a Pydantic structured-output schema.
3. The AI draft contains source-grounded Confirmed and Unclear candidates, vague expressions and candidate question context. The proposed default is `gpt-6-luna`, selected because the current official model catalog lists Structured Outputs support; the model remains configurable through `OPENAI_MODEL`. The backend does not accept model-generated Missing findings as authoritative.
4. Evidence validation checks exact quotations, source spans, phrase support and relevant numeric/negation constraints.
5. Contextual rules add only supported project-context Missing decisions and supported page-count conflicts.
6. Brief and checklist builders derive content from validated findings. Only Confirmed `deliverables` enter the checklist.
7. Clarification questions are generated from unresolved findings and assigned deterministic scope, estimation, delivery and dependency factors.
8. Output validation verifies IDs, statuses, evidence, question references, priority factors and checklist references.
9. The response returns with a human-review disclaimer.

## Data and privacy boundary

The MVP has no application database. The backend does not intentionally persist submitted text. The request is sent to the external AI provider for inference. `store=False` is set on the OpenAI Responses request, but data handling remains subject to the provider's current policies and settings. Application logs must not contain raw request text or credentials.

## Static serving

The built frontend is expected at `frontend/dist` relative to the repository root. FastAPI serves the root index and `/assets/*`. Unknown non-API paths fall back to the SPA index. Unknown `/api/*` paths remain HTTP 404 and are not rewritten to HTML. During local development, Vite proxies `/api` and `/health` to `127.0.0.1:8000`.

## External dependencies

- OpenAI Responses API: natural-language extraction (backend only).
- Google Fonts: frontend font CSS and font files at browser runtime, unless the import is removed or self-hosted.
- Render: planned host/runtime. The repository contains deployment configuration; this document does not assert that a live deployment exists.

## Key design decisions

- Modular monolith rather than microservices.
- One AI extraction request plus deterministic application logic.
- Pydantic schemas at the model/API boundary.
- No database or user accounts in the MVP.
- Human approval remains mandatory; no client messages are sent automatically.
- Evidence matching verifies provenance, not the semantic truth of an interpretation.

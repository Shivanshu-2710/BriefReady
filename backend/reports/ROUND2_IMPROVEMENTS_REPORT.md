# BriefReady Round 2 — Improvement and Release Evaluation

**Evaluation date:** 20 December 2026  
**Method:** Automated backend tests, manually annotated synthetic requests, local HTTP smoke checks, source/configuration review. The synthetic integration uses a fake AI provider; no real customer request or live-model semantic result is represented.

## 1. Backend automated tests

Command: `cd backend && pytest -q`

**Result: 57 passed, 0 failed.** Raw test output: [`pytest-results.txt`](pytest-results.txt).

Coverage includes API validation, missing API credentials, provider errors/timeouts, malformed input, evidence and span checks, contextual Missing rules, page-count conflict handling, prioritisation, output references, integrated analysis, static frontend serving and response security headers.

## 2. Context-aware Missing detection

The manually annotated fixture contains 20 synthetic requests across business websites, e-commerce, portfolios, landing pages, mobile apps, software features, design deliverables, deadlines, responsibilities and page-count conflicts.

| Measure | Result |
|---|---:|
| Synthetic requests | 20 |
| Predicted Missing decisions | 25 |
| True positives | 25 |
| False positives | 0 |
| False negatives | 0 |
| Precision | **100% (25/25)** |
| Recall | **100% (25/25)** |

The 90% precision target was met on this curated set only. It is not a guarantee of performance on arbitrary requests, and the rules are not independently validated by users.

Machine-readable result: [`missing-detection-evaluation.json`](missing-detection-evaluation.json).

## 3. Evidence Integrity Engine

| Check | Cases | Passed |
|---|---:|---:|
| Accepted quotation/source spans match | 10 | 10 |
| Invented quotation rejected | 1 | 1 |
| Invalid source position rejected | 1 | 1 |
| Missing findings use null evidence plus unanswered decision | 26 | 26 |

Accepted quotation/source-span match rate: **100% (10/10)**. This verifies location and exact text only; it does not prove semantic entailment.

## 4. Decision-Prioritised Clarification System

| Check | Cases | Passed |
|---|---:|---:|
| Questions reference valid unresolved findings | 31 | 31 |
| Question wording matches approved category/context templates | 31 | 31 |
| Priority scores equal deterministic impact-factor sums | 31 | 31 |
| Checklist items reference Confirmed deliverables with matching evidence | 4 | 4 |

No broken question or checklist references were observed in this fixture evaluation.

Machine-readable aggregate: [`round2_improvements_evaluation.json`](round2_improvements_evaluation.json).

## 5. Integrated e-commerce demonstration request

A dedicated backend test uses the judge demonstration request with a synthetic structured AI response. It verifies source-linked confirmed/unclear findings, exact evidence positions, context-aware Missing decisions (payment, delivery and order management), suppression of a redundant product-catalogue omission because product listings are stated, and valid checklist/question traceability. The provider is a fake test double; this does not claim live-model accuracy.

## 6. Local HTTP smoke checks

A Uvicorn process was started with `OPENAI_API_KEY` explicitly unset.

| Request | Observed result |
|---|---|
| `GET /health` | HTTP 200, service status `ok`, AI not configured |
| `GET /` without built frontend assets | HTTP 503 with explicit `frontend=not_built` response |
| `POST /api/v1/analyze` without an API key | HTTP 503, safe `AI_CONFIGURATION_ERROR` |
| `GET /docs` | HTTP 200 |

The root 503 is expected in this workspace because the frontend build could not be created; the Docker image is configured to build and copy `frontend/dist` before starting FastAPI.

## 7. Frontend checks

- TypeScript/TSX syntax parser: **9/9 source files parsed without syntax diagnostics**.
- `npm install` was attempted but failed because DNS could not resolve `registry.npmjs.org` (`EAI_AGAIN`).
- Full `npm run typecheck` and `npm run build` remain unverified because React/Vite dependencies are not installed.
- Browser-based E2E against the actual frontend bundle was not performed.

## 8. Deployment and repository status

- Dockerfile and Render Blueprint are prepared and `render.yaml` parses with the expected single Docker web service, `/health` check and unsynchronised secret variable.
- Docker is not installed in this workspace; image build was not run.
- Render has not been connected or deployed.
- The workspace has no `.git` metadata. GitHub DNS/network access was unavailable, so no commit or push was performed.
- No live OpenAI request was made because no API key was present.

## 9. Security review scope

A limited source/config review found no actual `.env` files and no obvious embedded API-key pattern. `.gitignore` and `.dockerignore` exclude environment files and local build/dependency caches. A test confirms that client request text placed inside an unexpected exception message is not written to the application error log. API credentials remain backend-only in the code design. This is not a formal security audit, penetration test, or certification.

## 10. Remaining limitations

1. Context-aware Missing decisions are a finite deterministic rule set.
2. Conflict detection currently handles the supported page-count contradiction pattern, not arbitrary contradictions.
3. Exact quotation and lexical safeguards do not prove semantic correctness.
4. Priority values are category-based and have not been calibrated through real-user research.
5. Live AI output, full frontend build/browser journey, Docker build, Render deployment and GitHub publication still require verification in a network-enabled environment with appropriate credentials.

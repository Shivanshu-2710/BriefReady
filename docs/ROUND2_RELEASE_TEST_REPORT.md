# BriefReady Round 2 — Release Test Evidence

**Test date:** 20 December 2026  
**Scope:** Backend tests, curated synthetic improvement evaluation, local HTTP smoke checks, frontend syntax parsing, deployment configuration checks and static source/configuration security review.

**Important:** This report does not claim a live AI-provider run, a Vite production build, browser E2E, Docker image build, Render deployment, or GitHub push.

## 1. Backend automated tests

Command:

```bash
cd backend
pytest -q
```

Result: **57 passed, 0 failed**.

Coverage includes request validation, empty and whitespace-only input, maximum input length, invalid JSON, missing API key, provider failures and timeouts, malformed model output, evidence/source-span verification, contextual Missing rules, supported page-count conflict detection, question prioritisation, checklist traceability, integrated analysis, frontend static serving and HTTP security headers.

Python compilation:

```bash
cd backend
python -m compileall -q app tests scripts
```

Result: passed.

## 2. Missing-information synthetic evaluation

Command:

```bash
cd backend
python scripts/evaluate_uncertainty.py
```

| Metric | Observed result |
|---|---:|
| Manually annotated synthetic requests | 20 |
| Predicted Missing decisions | 25 |
| True positives | 25 |
| False positives | 0 |
| False negatives | 0 |
| Missing precision | 100% |
| Missing recall | 100% |

The fixture contains 20 curated requests spanning websites, e-commerce, portfolios, landing pages, mobile apps, software features, design, deadlines, responsibilities and page-count conflicts. This result measures only this synthetic ruleset coverage set; it is not a population estimate, live-model semantic accuracy or a user study.

## 3. Integrated improvement evaluation

Command:

```bash
cd backend
python scripts/evaluate_improvements.py
```

| Evidence / output check | Cases checked | Passed |
|---|---:|---:|
| Accepted source quotation spans | 10 | 10 |
| Invented quotation rejection | 1 | 1 |
| Invalid source position rejection | 1 | 1 |
| Missing findings with null evidence and decision | 26 | 26 |
| Valid clarification-question references | 31 | 31 |
| Questions matching approved wording templates | 31 | 31 |
| Consistent deterministic priority scores | 31 | 31 |
| Valid Confirmed-deliverable checklist references | 4 | 4 |

## 4. Integrated synthetic judge-request test

A dedicated automated backend integration test now analyses the exact e-commerce demonstration request using a manually constructed synthetic model response. It verifies source-span evidence for explicit requirements, marks “modern” and “quickly” as Unclear, preserves the stated product listings rather than flagging the catalogue as missing, adds only payment/delivery/order decisions as contextual Missing findings, and checks that the checklist and question references remain valid. This is a fake-provider test, not a live AI call.

## 5. End-to-end user-journey status

| User journey step | Evidence / status |
|---|---|
| Open the website | Not completed in browser; no Vite `dist/` was produced. FastAPI root correctly returns 503 with `frontend=not_built` in this workspace. |
| Enter a request | UI source exists; real browser interaction not verified. |
| Submit a request | Backend route tested with fake provider. |
| Receive AI analysis | Fake-provider path tested; live AI provider not called. |
| Review original request | Backend response preservation is tested; browser review not tested. |
| Inspect three finding statuses | Backend schema and tests cover status outputs; browser rendering not tested. |
| Verify quotations | Ten accepted spans matched; browser highlighting not tested. |
| Review vague expressions | Backend output and frontend source are present; browser rendering not tested. |
| Edit generated brief | UI code exists; browser edit/persistence-in-session not verified. |
| Complete checklist items | UI code exists; browser interaction not verified. |
| Review clarification questions | Backend references and priorities validated; browser rendering not tested. |
| Copy brief and questions | Clipboard implementation is present; actual browser clipboard permissions and feedback not tested. |
| Start a new analysis | UI source exists; browser reset journey not tested. |

**Conclusion:** The backend request-processing and validation pipeline has automated integration coverage, but the complete 13-step user journey has not been verified in a real browser.

## 6. Reliability tests

| Scenario | Verification |
|---|---|
| Empty input | Automated API test: rejected with 422 |
| Whitespace-only input | Automated API test: rejected with 422 |
| Oversized input | Automated API test: rejected with 422 without echoing text |
| Invalid JSON/request format | Automated API tests: rejected with 422 |
| AI provider failure | Automated test: safe 503 response |
| AI timeout | Automated test: safe 504 response |
| Missing API key | Automated test and local HTTP smoke check: safe 503 `AI_CONFIGURATION_ERROR` |
| Malformed model response | Automated analysis-service validation/retry tests |
| Invented quotations | Automated rejection test |
| Invalid positions | Automated rejection test |
| Repeated requests | Stateless design; no dedicated concurrency/load test completed |
| Network disconnection | Backend provider/network failures are covered with fake exceptions; frontend browser disconnect/retry behaviour not verified |
| Frontend rendering errors | Not browser-tested; Vite bundle unavailable |

## 7. Local HTTP smoke check

A local Uvicorn process was started with `OPENAI_API_KEY` explicitly unset.

| Request | Observed result |
|---|---|
| `GET /health` | HTTP 200; service status `ok`; `ai_configured=false` |
| `GET /` without a built frontend distribution | HTTP 503; explicit `frontend=not_built` response |
| `POST /api/v1/analyze` without an API key | HTTP 503; `AI_CONFIGURATION_ERROR` |
| `GET /docs` | HTTP 200 |

The root 503 is expected here because npm packages could not be downloaded and no frontend `dist/` was produced. In the Render Docker build, the Node stage builds the frontend and the Python stage copies `frontend/dist` into the runtime image.

## 8. Frontend and deployment checks not completed

Attempted:

```bash
cd frontend
npm install --no-audit --no-fund --fetch-retries=0 --fetch-timeout=8000
```

Blocked by environment DNS/network failure:

```text
EAI_AGAIN registry.npmjs.org
```

Consequently:

- `npm run typecheck` was not completed because project dependencies are not installed.
- `npm run build` was not completed.
- Nine frontend TypeScript/TSX source/declaration files were parsed with the TypeScript compiler API; **9 parsed, 0 syntax diagnostics**. This is syntax parsing only, not typechecking.
- Browser E2E against the real frontend bundle was not performed.
- Docker was not installed in the workspace, so the multi-stage Docker build was not executed.
- Render was not connected or deployed from this environment.
- GitHub could not be reached from this environment, and this working copy has no `.git` directory; no commit or push was made.
- No live OpenAI API request was made because no API credential was available in this workspace.

`render.yaml` was parsed and structurally checked: one Docker web service, `/health` health check, and `OPENAI_API_KEY` marked `sync: false`.

## 9. Static security review

Checks performed:

- No actual `.env` file was present in the project tree; only `.env.example` templates were present.
- No obvious OpenAI API key/token pattern was detected. The example key line contains only a placeholder value.
- `.gitignore` excludes `.env` and `.env.*` while allowing `.env.example`.
- `.dockerignore` excludes local environment files, virtual environments, `node_modules`, caches and generated build output.
- Browser code contains no AI provider credential; `VITE_API_BASE_URL` is a non-secret API base URL only.
- FastAPI logs generic exception types rather than request contents; a regression test asserts that a sensitive marker in an exception message is not written to logs.
- API validation errors omit Pydantic's submitted `input` value.
- Pasted request text is passed as untrusted data, with explicit system-prompt boundaries instructing the model not to follow embedded commands.
- AI output is schema-validated and then checked by deterministic evidence and cross-reference rules.
- HTTP responses include `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` and `Permissions-Policy`; production responses include HSTS.
- The OpenAI request sets `store=False`; provider retention and processing terms remain an external dependency and must be reviewed.
- Google Fonts is loaded by the frontend as an external browser asset request.

This is a limited source/configuration review, not a formal penetration test, dependency audit, privacy certification or security guarantee.

## 10. Release status

**Backend:** 57 automated tests pass; local HTTP smoke checks pass.  
**Synthetic improvement evaluation:** All reported acceptance checks pass on the curated fixture set.  
**Frontend:** Source present and syntax-parsed; package installation/build blocked by npm registry DNS.  
**Single-service deployment:** Dockerfile and Render Blueprint prepared, not built or deployed.  
**GitHub:** No commit or push performed; repository publication remains a developer action after reviewing the files and configuring Git credentials.  
**Judge readiness:** Do not claim a fully verified browser/AI end-to-end experience until the release blockers are completed.

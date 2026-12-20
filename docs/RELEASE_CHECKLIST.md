# BriefReady Round 2 Release Checklist

## Before pushing to GitHub

- [ ] Review `git status` and `git diff`.
- [ ] Confirm `.env`, credentials, tokens, local caches and build output are not staged.
- [ ] Run backend tests and synthetic evaluation scripts.
- [ ] Run frontend `npm install`, `npm run typecheck` and `npm run build` in a network-enabled development environment.
- [ ] Confirm frontend uses same-origin `/api/v1/analyze` for the single-service deployment.
- [ ] Record the exact dependency versions and commit the generated `frontend/package-lock.json` after a successful local install.
- [ ] Confirm the Docker build succeeds.
- [ ] Confirm unknown API routes return 404 and frontend fallback does not swallow API paths.

## Render setup

- [ ] Connect the GitHub repository to Render as a Blueprint.
- [ ] Confirm Render detects `render.yaml` and the root `Dockerfile`.
- [ ] Enter `OPENAI_API_KEY` using Render's secret environment-variable control.
- [ ] Confirm `APP_ENV=production`, `AI_PROVIDER=openai`, and a model available to the API account.
- [ ] Wait for `/health` to pass.
- [ ] Open the service URL and verify the frontend, `/health`, `/docs` and `/api/v1/analyze`.
- [ ] Run one real live analysis and record the observed result, latency and errors.
- [ ] Verify no secrets appear in logs, page source or repository files.

## Before judge demonstration

- [ ] Rehearse `docs/DEMO_SCRIPT.md` within 2–3 minutes.
- [ ] Use only synthetic example text unless consent and redaction allow otherwise.
- [ ] Verify one valid evidence quote and one Missing finding with null evidence.
- [ ] Verify checklist items link to Confirmed deliverables.
- [ ] Verify questions link to unresolved findings and priorities are visible.
- [ ] Edit a brief field and copy the final brief/questions.
- [ ] Prepare to explain known limitations honestly.

## Contribution and disclosure

- [ ] Enter the sole human developer's registered name and truthful contribution statement.
- [ ] Disclose ChatGPT and any other AI tools used in planning, code drafting, debugging, tests or documentation, as required by event rules.
- [ ] Identify AI provider/model, frameworks, libraries, external services and reused resources.
- [ ] Do not list an AI system as a human team member.

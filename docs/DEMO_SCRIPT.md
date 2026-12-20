# BriefReady — 2–3 Minute Judge Demonstration

**Scenario:** Synthetic example only; not real client data.

**Client request to paste:**

> Build a modern e-commerce website quickly. Include product listings and a shopping cart. I will provide the logo but need help with the remaining content.

## Suggested 2:30 walkthrough

### 0:00–0:20 — Introduce the problem

"Clients often describe the outcome they want without settling every project decision. BriefReady helps a freelancer separate what was actually said from what still needs clarification. It does not try to invent a complete scope."

### 0:20–0:40 — Paste and analyse

Paste the synthetic request and select **Analyse Request**. Explain that the browser sends the text to the FastAPI backend; the AI model proposes structured findings and the backend validates them before display.

### 0:40–1:20 — Show the three statuses and evidence

Point to the original request panel and show source-linked findings:

- **Confirmed:** e-commerce website, product listings, shopping cart, and the client's offer to provide the logo.
- **Unclear:** "modern" (visual direction is subjective) and "quickly" (urgency is not a calendar date).
- **Missing:** payment arrangements, delivery/collection and order-management decisions may be identified if the live analysis confirms they were not stated. Because the request explicitly mentions product listings, do not present the product catalogue as missing.

The phrase about helping with the remaining content may appear as an Unclear responsibility/content finding, depending on the AI extraction. The logo responsibility is explicitly stated.

Clarify that Missing findings have no source quotation: their evidence field is null, and each item states the unanswered decision and why it matters. Only describe findings that actually appear in the live response.

### 1:20–1:45 — Demonstrate the Evidence Integrity Engine

Show one Confirmed item and its exact highlighted quotation. Explain that the backend checks the original text at the source start/end positions. If a model invents a quote or unsupported detail, validation rejects the draft rather than presenting it as confirmed. Exact matching is not proof of semantic correctness, so the result still requires human review.

### 1:45–2:05 — Demonstrate the editable brief and checklist

Open the generated brief. Edit one section and point out that the original request remains unchanged. Show that the deliverables checklist contains only confirmed deliverables, each linked to its originating finding. Check off one item.

### 2:05–2:25 — Demonstrate prioritised questions and copy

Show client questions, their related finding IDs and priority factors (scope, estimation, delivery and dependencies). Copy a question or the brief and show the success feedback. Explain that no question is sent automatically.

### 2:25–2:40 — Close

"BriefReady turns an informal request into a reviewable starting brief. Its core principle is simple: make every requirement traceable, make every uncertainty visible, and never invent what the client has not agreed to."

## Demo preparation checklist

- Start the deployed application or local FastAPI/Vite services before presenting.
- Verify `/health` and make one real analysis request before the judges arrive.
- Use a working backend API key stored only in the deployment environment or backend `.env`.
- Keep this synthetic example ready to paste; do not present its output as a customer result.
- If live AI is unavailable, explain the blocker. Do not substitute fabricated results or claim a live request succeeded.
- Do not claim the system generally detects all contradictions; current automatic conflict handling is limited to the supported page-count pattern.

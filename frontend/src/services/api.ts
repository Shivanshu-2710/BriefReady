
import type { AnalysisRequest, AnalysisResponse, ApiErrorPayload } from '../types/api';

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '');
const REQUEST_TIMEOUT_MS = 70_000;

export class ApiRequestError extends Error {
  status: number;
  code?: string;

  constructor(message: string, status: number, code?: string) {
    super(message);
    this.name = 'ApiRequestError';
    this.status = status;
    this.code = code;
  }
}

function getErrorMessage(payload: ApiErrorPayload | null, status: number): { message: string; code?: string } {
  if (payload?.error?.message) {
    return { message: payload.error.message, code: payload.error.code };
  }

  if (Array.isArray(payload?.detail)) {
    const first = payload.detail[0];
    if (first?.message) return { message: first.message };
  }

  if (typeof payload?.detail === 'string') return { message: payload.detail };
  if (payload?.detail && !Array.isArray(payload.detail) && typeof payload.detail === 'object' && payload.detail.message) {
    return { message: payload.detail.message, code: payload.detail.code };
  }
  if (status === 502) return { message: 'The analysis response could not be validated. Please retry with the same request or simplify its wording.' };
  if (status === 503) return { message: 'The AI service is unavailable or not configured. Check the backend configuration and try again.' };
  if (status === 504) return { message: 'The AI service took too long to respond. Your request is still available; please retry.' };
  return { message: `The request could not be completed (HTTP ${status}). Please try again.` };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return Boolean(value) && typeof value === 'object' && !Array.isArray(value);
}

const BRIEF_SECTION_KEYS = [
  'project_overview',
  'confirmed_deliverables',
  'confirmed_features',
  'confirmed_design',
  'confirmed_content',
  'confirmed_dates',
  'confirmed_responsibilities',
  'confirmed_constraints',
  'acceptance_criteria',
  'unresolved_decisions',
] as const;

const FINDING_STATUSES = new Set(['CONFIRMED', 'UNCLEAR', 'MISSING']);
const REQUIREMENT_CATEGORIES = new Set([
  'deliverables', 'features', 'design', 'content', 'dates_deadlines',
  'responsibilities', 'constraints', 'acceptance_criteria',
]);

function isAnalysisResponse(value: unknown): value is AnalysisResponse {
  if (!isRecord(value)) return false;
  const original = value.original_request;
  if (typeof value.analysis_id !== 'string' || typeof original !== 'string') return false;
  if (!Array.isArray(value.findings) || !Array.isArray(value.relationships) || !Array.isArray(value.vague_expressions)) return false;
  if (!isRecord(value.brief) || !Array.isArray(value.deliverables_checklist) || !Array.isArray(value.clarification_questions)) return false;
  if (!isRecord(value.evidence_validation) || typeof value.requires_human_review !== 'boolean' || typeof value.disclaimer !== 'string') return false;

  const sourceCharacters = Array.from(original);
  const findingsById = new Map<string, Record<string, unknown>>();
  let observedQuotationCount = 0;
  let observedMissingCount = 0;
  let observedConflictCount = 0;

  for (const rawFinding of value.findings) {
    if (!isRecord(rawFinding)) return false;
    const finding = rawFinding;
    if (typeof finding.finding_id !== 'string' || findingsById.has(finding.finding_id)) return false;
    if (typeof finding.requirement_description !== 'string' || !finding.requirement_description.trim()) return false;
    if (typeof finding.category !== 'string' || !REQUIREMENT_CATEGORIES.has(finding.category)) return false;
    if (typeof finding.status !== 'string' || !FINDING_STATUSES.has(finding.status)) return false;
    if (typeof finding.explanation !== 'string' || typeof finding.relevance_reason !== 'string') return false;
    if (typeof finding.evidence_validated !== 'boolean' || typeof finding.requires_human_review !== 'boolean') return false;

    if (!Array.isArray(finding.additional_evidence)) return false;
    if (finding.status === 'MISSING') {
      observedMissingCount += 1;
      if (finding.evidence_validated !== true) return false;
      if (finding.evidence_quote !== null || finding.source_start !== null || finding.source_end !== null) return false;
      if (finding.additional_evidence.length !== 0) return false;
      if (typeof finding.unanswered_decision !== 'string' || !finding.unanswered_decision.trim()) return false;
    } else {
      if (finding.evidence_validated !== true) return false;
      if (typeof finding.evidence_quote !== 'string' || !finding.evidence_quote) return false;
      observedQuotationCount += 1;
      if (finding.additional_evidence.length > 0) observedConflictCount += 1;
      if (typeof finding.source_start !== 'number' || !Number.isInteger(finding.source_start)) return false;
      if (typeof finding.source_end !== 'number' || !Number.isInteger(finding.source_end)) return false;
      const start = finding.source_start;
      const end = finding.source_end;
      if (start < 0 || end <= start || end > sourceCharacters.length) return false;
      if (sourceCharacters.slice(start, end).join('') !== finding.evidence_quote) return false;
      for (const citation of finding.additional_evidence) {
        if (!isRecord(citation) || typeof citation.quote !== 'string' || !citation.quote) return false;
        observedQuotationCount += 1;
        if (typeof citation.source_start !== 'number' || !Number.isInteger(citation.source_start)) return false;
        if (typeof citation.source_end !== 'number' || !Number.isInteger(citation.source_end)) return false;
        if (citation.source_start < 0 || citation.source_end <= citation.source_start || citation.source_end > sourceCharacters.length) return false;
        if (sourceCharacters.slice(citation.source_start, citation.source_end).join('') !== citation.quote) return false;
      }
      if (finding.status === 'CONFIRMED' && finding.unanswered_decision !== null) return false;
      if (finding.status === 'UNCLEAR' && (typeof finding.unanswered_decision !== 'string' || !finding.unanswered_decision.trim())) return false;
    }
    findingsById.set(finding.finding_id, finding);
  }

  // Validate relationships and count their evidence quotations too.
  // The backend includes these quotations in evidence_validation.quotations_checked.
  const relationshipIds = new Set<string>();

  for (const rawRelationship of value.relationships) {
    if (!isRecord(rawRelationship)) return false;
    const relationship = rawRelationship;

    if (typeof relationship.relationship_id !== 'string' || !relationship.relationship_id.trim()) return false;
    if (relationshipIds.has(relationship.relationship_id)) return false;
    relationshipIds.add(relationship.relationship_id);

    if (!['CONFLICT', 'DEPENDENCY'].includes(String(relationship.relationship_type))) return false;
    if (typeof relationship.description !== 'string' || !relationship.description.trim()) return false;
    if (typeof relationship.explanation !== 'string' || !relationship.explanation.trim()) return false;
    if (!Array.isArray(relationship.evidence) || relationship.evidence.length === 0) return false;
    if (!Array.isArray(relationship.related_finding_ids)) return false;

    if (relationship.prerequisite !== null && typeof relationship.prerequisite !== 'string') return false;
    if (relationship.dependent !== null && typeof relationship.dependent !== 'string') return false;
    if (relationship.clarification_question !== null && typeof relationship.clarification_question !== 'string') return false;

    if (
      relationship.relationship_type === 'DEPENDENCY' &&
      (
        typeof relationship.prerequisite !== 'string' ||
        !relationship.prerequisite.trim() ||
        typeof relationship.dependent !== 'string' ||
        !relationship.dependent.trim()
      )
    ) return false;

    for (const findingId of relationship.related_finding_ids) {
      if (typeof findingId !== 'string' || !findingsById.has(findingId)) return false;
    }

    for (const rawEvidence of relationship.evidence) {
      if (!isRecord(rawEvidence)) return false;
      if (typeof rawEvidence.quote !== 'string' || !rawEvidence.quote) return false;
      if (typeof rawEvidence.source_start !== 'number' || !Number.isInteger(rawEvidence.source_start)) return false;
      if (typeof rawEvidence.source_end !== 'number' || !Number.isInteger(rawEvidence.source_end)) return false;

      const start = rawEvidence.source_start;
      const end = rawEvidence.source_end;

      if (start < 0 || end <= start || end > sourceCharacters.length) return false;
      if (sourceCharacters.slice(start, end).join('') !== rawEvidence.quote) return false;

      observedQuotationCount += 1;
    }
  }

  for (const rawExpression of value.vague_expressions) {
    if (!isRecord(rawExpression)) return false;
    const related = findingsById.get(String(rawExpression.related_finding_id));
    if (typeof rawExpression.phrase !== 'string' || !rawExpression.phrase) return false;
    if (typeof rawExpression.reason !== 'string' || !related || related.status !== 'UNCLEAR') return false;
    if (typeof rawExpression.source_start !== 'number' || !Number.isInteger(rawExpression.source_start)) return false;
    if (typeof rawExpression.source_end !== 'number' || !Number.isInteger(rawExpression.source_end)) return false;
    const start = rawExpression.source_start;
    const end = rawExpression.source_end;
    if (start < 0 || end <= start || end > sourceCharacters.length) return false;
    if (sourceCharacters.slice(start, end).join('') !== rawExpression.phrase) return false;
    const relatedQuotes = [related.evidence_quote, ...(Array.isArray(related.additional_evidence) ? related.additional_evidence.map((item) => (isRecord(item) ? item.quote : null)) : [])];
    if (!relatedQuotes.some((quote) => typeof quote === 'string' && quote.includes(rawExpression.phrase as string))) return false;
  }

  for (const sectionKey of BRIEF_SECTION_KEYS) {
    const section = value.brief[sectionKey];
    if (!isRecord(section) || typeof section.title !== 'string' || !Array.isArray(section.items)) return false;
    if (!['CONFIRMED', 'TO_BE_CONFIRMED', 'UNRESOLVED', 'NONE'].includes(String(section.status))) return false;
    if (section.note !== null && typeof section.note !== 'string') return false;
    for (const rawItem of section.items) {
      if (!isRecord(rawItem) || typeof rawItem.finding_id !== 'string' || typeof rawItem.text !== 'string') return false;
      const sourceFinding = findingsById.get(rawItem.finding_id);
      if (!sourceFinding || rawItem.status !== sourceFinding.status) return false;
      if (rawItem.evidence_quote !== sourceFinding.evidence_quote) return false;
    }
  }

  for (const rawItem of value.deliverables_checklist) {
    if (!isRecord(rawItem) || typeof rawItem.item_id !== 'string' || typeof rawItem.deliverable_text !== 'string') return false;
    if (typeof rawItem.source_finding_id !== 'string' || typeof rawItem.source_quote !== 'string' || typeof rawItem.completed !== 'boolean') return false;
    const sourceFinding = findingsById.get(rawItem.source_finding_id);
    if (!sourceFinding || sourceFinding.status !== 'CONFIRMED' || sourceFinding.category !== 'deliverables') return false;
    if (sourceFinding.evidence_quote !== rawItem.source_quote) return false;
  }

  const questionIds = new Set<string>();
  const questionFindingIds = new Set<string>();
  for (const rawQuestion of value.clarification_questions) {
    if (!isRecord(rawQuestion) || typeof rawQuestion.question_id !== 'string' || typeof rawQuestion.related_finding_id !== 'string') return false;
    if (typeof rawQuestion.question_text !== 'string' || !rawQuestion.question_text.trim() || typeof rawQuestion.reason_for_asking !== 'string' || !rawQuestion.reason_for_asking.trim()) return false;
    if (questionIds.has(rawQuestion.question_id) || questionFindingIds.has(rawQuestion.related_finding_id)) return false;
    questionIds.add(rawQuestion.question_id);
    questionFindingIds.add(rawQuestion.related_finding_id);
    if (!['CRITICAL', 'HIGH', 'NORMAL'].includes(String(rawQuestion.priority))) return false;
    if (typeof rawQuestion.priority_score !== 'number' || !Number.isInteger(rawQuestion.priority_score) || rawQuestion.priority_score < 0 || rawQuestion.priority_score > 12) return false;
    if (!isRecord(rawQuestion.priority_factors)) return false;
    let factorTotal = 0;
    for (const factor of ['scope_impact', 'estimation_impact', 'delivery_impact', 'dependency_impact']) {
      const factorValue = rawQuestion.priority_factors[factor];
      if (typeof factorValue !== 'number' || !Number.isInteger(factorValue) || factorValue < 0 || factorValue > 3) return false;
      factorTotal += factorValue;
    }
    if (rawQuestion.priority_score !== factorTotal) return false;
    const related = findingsById.get(rawQuestion.related_finding_id);
    if (!related || !['UNCLEAR', 'MISSING'].includes(String(related.status))) return false;
  }

  const unresolvedFindingIds = new Set(
    [...findingsById.entries()]
      .filter(([, finding]) => finding.status === 'UNCLEAR' || finding.status === 'MISSING')
      .map(([findingId]) => findingId),
  );
  if (questionFindingIds.size !== unresolvedFindingIds.size) return false;
  for (const findingId of unresolvedFindingIds) if (!questionFindingIds.has(findingId)) return false;

  const summary = value.evidence_validation;
  if (summary.validation_status !== 'PASSED') return false;
  for (const field of ['quotations_checked', 'quotations_passed', 'missing_findings_checked', 'missing_findings_valid']) {
    if (typeof summary[field] !== 'number' || !Number.isInteger(summary[field]) || summary[field] < 0) return false;
  }
  for (const field of ['invalid_draft_attempts_rejected', 'contextual_missing_findings_added', 'conflicts_detected']) {
    if (typeof summary[field] !== 'number' || !Number.isInteger(summary[field]) || summary[field] < 0) return false;
  }
  if (summary.quotations_passed !== summary.quotations_checked || summary.quotations_checked !== observedQuotationCount) return false;
  if (summary.missing_findings_valid !== summary.missing_findings_checked || summary.missing_findings_checked !== observedMissingCount) return false;
  if (summary.contextual_missing_findings_added !== observedMissingCount) return false;
  if (summary.conflicts_detected !== observedConflictCount) return false;
  if (typeof summary.semantic_correctness_note !== 'string') return false;
  return true;
}

export async function analyzeRequest(requestText: string): Promise<AnalysisResponse> {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  try {
    const body: AnalysisRequest = { request_text: requestText };
    const response = await fetch(`${API_BASE_URL}/api/v1/analyze`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(body),
      signal: controller.signal,
    });

    const payload = await response.json().catch(() => null);
    if (!response.ok) {
      const error = getErrorMessage(payload as ApiErrorPayload | null, response.status);
      throw new ApiRequestError(error.message, response.status, error.code);
    }

    if (!isAnalysisResponse(payload)) {
      throw new ApiRequestError('The backend returned a response that does not match the BriefReady analysis contract.', response.status, 'INVALID_RESPONSE');
    }
    if (payload.original_request !== requestText) {
      throw new ApiRequestError('The backend response did not preserve the original request exactly. The result was not displayed.', response.status, 'SOURCE_MISMATCH');
    }
    return payload;
  } catch (error) {
    if (error instanceof ApiRequestError) throw error;
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw new ApiRequestError('The request timed out while waiting for the backend. Please try again.', 0, 'CLIENT_TIMEOUT');
    }
    if (error instanceof TypeError) {
      throw new ApiRequestError('Could not reach the BriefReady backend. Make sure FastAPI is running and the API URL is correct.', 0, 'NETWORK_ERROR');
    }
    throw new ApiRequestError('An unexpected network error occurred. Please try again.', 0, 'UNKNOWN_NETWORK_ERROR');
  } finally {
    window.clearTimeout(timeout);
  }
}

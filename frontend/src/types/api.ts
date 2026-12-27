
export type FindingStatus = 'CONFIRMED' | 'UNCLEAR' | 'MISSING';

export type RequirementCategory =
  | 'deliverables'
  | 'features'
  | 'design'
  | 'content'
  | 'dates_deadlines'
  | 'responsibilities'
  | 'constraints'
  | 'acceptance_criteria';

export type QuestionPriority = 'CRITICAL' | 'HIGH' | 'NORMAL';
export type SectionStatus = 'CONFIRMED' | 'TO_BE_CONFIRMED' | 'UNRESOLVED' | 'NONE';

export type RelationshipType = 'CONFLICT' | 'DEPENDENCY';

export interface AnalysisRequest {
  request_text: string;
}

export interface SourceEvidence {
  quote: string;
  source_start: number;
  source_end: number;
}

export interface RequirementRelationship {
  relationship_id: string;
  relationship_type: RelationshipType;
  description: string;
  explanation: string;
  evidence: SourceEvidence[];
  prerequisite: string | null;
  dependent: string | null;
  related_finding_ids: string[];
  clarification_question: string | null;
}

export interface RequirementFinding {
  finding_id: string;
  requirement_description: string;
  category: RequirementCategory;
  status: FindingStatus;
  evidence_quote: string | null;
  source_start: number | null;
  source_end: number | null;
  additional_evidence: SourceEvidence[];
  explanation: string;
  unanswered_decision: string | null;
  relevance_reason: string;
  evidence_validated: boolean;
  requires_human_review: boolean;
}

export interface VagueExpression {
  phrase: string;
  related_finding_id: string;
  source_start: number;
  source_end: number;
  reason: string;
}

export interface BriefItem {
  finding_id: string;
  text: string;
  status: FindingStatus;
  evidence_quote: string | null;
}

export interface BriefSection {
  title: string;
  status: SectionStatus;
  items: BriefItem[];
  note: string | null;
}

export interface GeneratedBrief {
  project_overview: BriefSection;
  confirmed_deliverables: BriefSection;
  confirmed_features: BriefSection;
  confirmed_design: BriefSection;
  confirmed_content: BriefSection;
  confirmed_dates: BriefSection;
  confirmed_responsibilities: BriefSection;
  confirmed_constraints: BriefSection;
  acceptance_criteria: BriefSection;
  unresolved_decisions: BriefSection;
}

export interface ChecklistItem {
  item_id: string;
  deliverable_text: string;
  source_finding_id: string;
  source_quote: string;
  completed: boolean;
}

export interface PriorityFactors {
  scope_impact: number;
  estimation_impact: number;
  delivery_impact: number;
  dependency_impact: number;
}

export interface ClarificationQuestion {
  question_id: string;
  related_finding_id: string;
  question_text: string;
  priority: QuestionPriority;
  priority_score: number;
  priority_factors: PriorityFactors;
  reason_for_asking: string;
}

export interface EvidenceValidationSummary {
  validation_status: 'PASSED';
  quotations_checked: number;
  quotations_passed: number;
  missing_findings_checked: number;
  missing_findings_valid: number;
  invalid_draft_attempts_rejected: number;
  contextual_missing_findings_added: number;
  conflicts_detected: number;
  semantic_correctness_note: string;
}

export interface AnalysisResponse {
  analysis_id: string;
  original_request: string;
  findings: RequirementFinding[];
  relationships: RequirementRelationship[];
  vague_expressions: VagueExpression[];
  brief: GeneratedBrief;
  deliverables_checklist: ChecklistItem[];
  clarification_questions: ClarificationQuestion[];
  evidence_validation: EvidenceValidationSummary;
  requires_human_review: boolean;
  disclaimer: string;
}

export interface ApiErrorPayload {
  error?: {
    code?: string;
    message?: string;
  };
  detail?: Array<{
    location?: Array<string | number>;
    message?: string;
    type?: string;
  }> | string | { code?: string; message?: string };
}

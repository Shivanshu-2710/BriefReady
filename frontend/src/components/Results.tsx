import { useEffect, useMemo, useState } from 'react';
import type {
  AnalysisResponse,
  BriefSection,
  ClarificationQuestion,
  FindingStatus,
  GeneratedBrief,
  RequirementFinding,
  RequirementRelationship,
  VagueExpression,
} from '../types/api';
import {
  Button,
  Icon,
  PriorityBadge,
  SectionHeading,
  StatusBadge,
  StatusMark,
  categoryLabel,
} from './ui';

type BriefSectionKey = keyof GeneratedBrief;

interface FindingCorrection {
  originalDescription: string;
  originalStatus: FindingStatus;
  correctedDescription: string;
  correctedStatus: FindingStatus;
  markedIncorrect: boolean;
  updatedAt: string;
}

const BRIEF_SECTIONS: BriefSectionKey[] = [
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
];

interface ResultsProps {
  analysis: AnalysisResponse;
  brief: GeneratedBrief;
  onBriefChange: (brief: GeneratedBrief) => void;
  checkedItems: Record<string, boolean>;
  onChecklistChange: (itemId: string, checked: boolean) => void;
  onCopy: (text: string, label: string) => void;
  onStartNew: () => void;
}

function codePointToUtf16Offset(value: string, codePointOffset: number): number {
  return Array.from(value).slice(0, codePointOffset).join('').length;
}

function SourceText({
  original,
  findings,
  expressions,
  relationships,
  selectedFindingId,
  selectedRelationshipId,
}: {
  original: string;
  findings: RequirementFinding[];
  expressions: VagueExpression[];
  relationships: RequirementRelationship[];
  selectedFindingId: string | null;
  selectedRelationshipId: string | null;
}) {
  const segments = useMemo(() => {
    const findingRanges = findings.flatMap((finding) => {
      if (finding.status === 'MISSING') return [];

      const primary =
        finding.evidence_quote &&
        finding.source_start !== null &&
        finding.source_end !== null
          ? [{
              start: finding.source_start,
              end: finding.source_end,
              status: finding.status,
              findingId: finding.finding_id,
            }]
          : [];

      const additional = finding.additional_evidence.map((citation) => ({
        start: citation.source_start,
        end: citation.source_end,
        status: finding.status,
        findingId: finding.finding_id,
      }));

      return [...primary, ...additional].map((range) => ({
        ...range,
        start: codePointToUtf16Offset(original, range.start),
        end: codePointToUtf16Offset(original, range.end),
        relationshipId: null as string | null,
        relationshipType: null as 'CONFLICT' | 'DEPENDENCY' | null,
      }));
    });

    const relationshipRanges = relationships.flatMap((relationship) =>
      relationship.evidence.map((evidence) => ({
        start: codePointToUtf16Offset(original, evidence.source_start),
        end: codePointToUtf16Offset(original, evidence.source_end),
        status: relationship.relationship_type === 'CONFLICT'
          ? 'UNCLEAR' as FindingStatus
          : 'CONFIRMED' as FindingStatus,
        findingId: null as string | null,
        relationshipId: relationship.relationship_id,
        relationshipType: relationship.relationship_type,
      }))
    );

    const ranges = [...findingRanges, ...relationshipRanges].filter((range) =>
      range.start >= 0 &&
      range.end > range.start &&
      range.end <= original.length
    );

    const vagueRanges = expressions.map((expression) => ({
      start: codePointToUtf16Offset(original, expression.source_start),
      end: codePointToUtf16Offset(original, expression.source_end),
    })).filter((range) =>
      range.start >= 0 &&
      range.end > range.start &&
      range.end <= original.length
    );

    if (ranges.length === 0 && vagueRanges.length === 0) {
      return [{
        text: original,
        status: null as FindingStatus | null,
        isVague: false,
        isSelected: false,
        isRelationship: false,
        isSelectedRelationship: false,
        relationshipType: null as 'CONFLICT' | 'DEPENDENCY' | null,
      }];
    }

    const boundaries = new Set<number>([0, original.length]);

    ranges.forEach((range) => {
      boundaries.add(range.start);
      boundaries.add(range.end);
    });

    vagueRanges.forEach((range) => {
      boundaries.add(range.start);
      boundaries.add(range.end);
    });

    const points = [...boundaries].sort((a, b) => a - b);

    return points.slice(0, -1).map((start, index) => {
      const end = points[index + 1];

      const covering = ranges.filter(
        (range) => range.start < end && range.end > start
      );

      const status = covering.some(
        (range) => range.status === 'UNCLEAR'
      )
        ? 'UNCLEAR'
        : covering.some((range) => range.status === 'CONFIRMED')
          ? 'CONFIRMED'
          : null;

      const isVague = vagueRanges.some(
        (range) => range.start <= start && range.end >= end
      );

      const isSelected = covering.some(
        (range) => range.findingId === selectedFindingId
      );

      const selectedRelationship = covering.find(
        (range) => range.relationshipId === selectedRelationshipId
      );

      const relationship = covering.find(
        (range) => range.relationshipId !== null
      );

      return {
        text: original.slice(start, end),
        status,
        isVague,
        isSelected,
        isRelationship: Boolean(relationship),
        isSelectedRelationship: Boolean(selectedRelationship),
        relationshipType: relationship?.relationshipType ?? null,
      };
    });
  }, [
    original,
    findings,
    expressions,
    relationships,
    selectedFindingId,
    selectedRelationshipId,
  ]);

  return (
    <p className="source-text">
      {segments.map((segment, index) =>
        segment.status ||
        segment.isVague ||
        segment.isSelected ||
        segment.isRelationship ? (
          <mark
            key={`${index}-${segment.status ?? 'vague'}`}
            data-selected-evidence={
              segment.isSelected || segment.isSelectedRelationship
                ? 'true'
                : undefined
            }
            className={`source-highlight ${
              segment.status
                ? `source-highlight-${segment.status.toLowerCase()}`
                : ''
            } ${
              segment.isVague ? 'source-highlight-vague' : ''
            } ${
              segment.isSelected ? 'source-highlight-selected' : ''
            } ${
              segment.isRelationship
                ? `source-highlight-relationship source-highlight-${segment.relationshipType?.toLowerCase()}`
                : ''
            } ${
              segment.isSelectedRelationship
                ? 'source-highlight-selected'
                : ''
            }`}
          >
            {segment.text}
          </mark>
        ) : (
          <span key={index}>{segment.text}</span>
        )
      )}
    </p>
  );
}

function FindingCard({
  finding,
  correction,
  onViewSource,
  onSaveCorrection,
}: {
  finding: RequirementFinding;
  correction?: FindingCorrection;
  onViewSource: (finding: RequirementFinding) => void;
  onSaveCorrection: (
    finding: RequirementFinding,
    description: string,
    status: FindingStatus,
    markedIncorrect: boolean
  ) => void;
}) {
  const [isEditing, setIsEditing] = useState(false);
  const [description, setDescription] = useState(finding.requirement_description);
  const [status, setStatus] = useState<FindingStatus>(finding.status);
  const [markedIncorrect, setMarkedIncorrect] = useState(
    correction?.markedIncorrect ?? false
  );

  const evidenceStatus = correction?.originalStatus ?? finding.status;

  function startEditing() {
    setDescription(finding.requirement_description);
    setStatus(finding.status);
    setMarkedIncorrect(correction?.markedIncorrect ?? false);
    setIsEditing(true);
  }

  function saveCorrection() {
    if (!description.trim()) return;

    onSaveCorrection(
      finding,
      description.trim(),
      status,
      markedIncorrect
    );

    setIsEditing(false);
  }

  return (
    <article
      className={`finding-card finding-${finding.status.toLowerCase()} ${
        correction?.markedIncorrect ? 'finding-marked-incorrect' : ''
      }`}
      id={`finding-${finding.finding_id}`}
    >
      <div className="finding-card-top">
        <div className="finding-id">{finding.finding_id}</div>
        <StatusBadge status={finding.status} />
        {correction?.markedIncorrect && (
          <span className="incorrect-finding-badge">
            <Icon name="alert" size={13} />
            AI INTERPRETATION INCORRECT
          </span>
        )}
      </div>

      {isEditing ? (
        <div className="finding-correction-editor">
          <label>
            Corrected requirement
            <textarea
              value={description}
              rows={3}
              onChange={(event) => setDescription(event.target.value)}
            />
          </label>

          <label>
            Corrected status
            <select
              value={status}
              onChange={(event) =>
                setStatus(event.target.value as FindingStatus)
              }
            >
              <option value="CONFIRMED">Confirmed</option>
              <option value="UNCLEAR">Unclear</option>
              <option value="MISSING">Missing</option>
            </select>
          </label>

          <label className="finding-incorrect-toggle">
            <input
              type="checkbox"
              checked={markedIncorrect}
              onChange={(event) =>
                setMarkedIncorrect(event.target.checked)
              }
            />
            The AI interpretation is incorrect
          </label>

          <div className="finding-correction-actions">
            <button
              type="button"
              className="text-action"
              onClick={() => setIsEditing(false)}
            >
              Cancel
            </button>

            <Button onClick={saveCorrection}>
              Save correction
            </Button>
          </div>
        </div>
      ) : (
        <>
          <h4>{finding.requirement_description}</h4>

          <div className="finding-category">
            {categoryLabel(finding.category)}
          </div>

          {evidenceStatus === 'MISSING' ? (
            <div className="missing-evidence">
              <span className="evidence-dash">—</span>
              <span>
                No source quotation. This decision was not addressed in
                the original request.
              </span>
            </div>
          ) : (
            <>
              <blockquote className="evidence-quote">
                <Icon name="quote" size={15} />
                <span>“{finding.evidence_quote}”</span>
              </blockquote>

              {finding.additional_evidence.map((citation, index) => (
                <blockquote
                  className="evidence-quote additional-evidence-quote"
                  key={`${finding.finding_id}-evidence-${index}`}
                >
                  <Icon name="quote" size={15} />
                  <span>
                    Additional source {index + 2}: “{citation.quote}”
                  </span>
                </blockquote>
              ))}
            </>
          )}

          <p className="finding-explanation">
            {finding.explanation}
          </p>

          {finding.unanswered_decision && (
            <div className="decision-note">
              <strong>Needs an answer</strong>
              <span>{finding.unanswered_decision}</span>
            </div>
          )}

          {correction && (
            <div className="finding-correction-history">
              <strong>
                {correction.markedIncorrect
                  ? 'AI interpretation marked incorrect'
                  : 'User correction saved'}
              </strong>

              <p>Original: {correction.originalDescription}</p>

              <div className="correction-status-comparison">
                <p>
                  <span>Original status</span>
                  <strong>{correction.originalStatus}</strong>
                </p>

                <p>
                  <span>Updated status</span>
                  <strong>{correction.correctedStatus}</strong>
                </p>
              </div>

              <p>
                Updated wording: {correction.correctedDescription}
              </p>

              <small>
                Changed: {new Date(correction.updatedAt).toLocaleString()}
              </small>

              <small>
                User correction · Not independently verified against source
              </small>
            </div>
          )}

          <div className="finding-footer">
            <span className="validated-indicator">
              <Icon name="shield" size={13} />
              {evidenceStatus === 'MISSING'
                ? 'No evidence expected'
                : 'Original AI evidence'}
            </span>

            <div className="finding-card-actions">
              <button
                type="button"
                className="text-action"
                onClick={startEditing}
              >
                <Icon name="edit" size={13} />
                Correct finding
              </button>

              <button
                type="button"
                className="text-action"
                onClick={() => onViewSource(finding)}
              >
                {evidenceStatus === 'MISSING'
                  ? 'View source context'
                  : 'View in source'}
                <Icon name="arrow" size={13} />
              </button>
            </div>
          </div>
        </>
      )}
    </article>
  );
}

function FindingGroup({
  status,
  findings,
  corrections,
  onViewSource,
  onSaveCorrection,
}: {
  status: FindingStatus;
  findings: RequirementFinding[];
  corrections: Record<string, FindingCorrection>;
  onViewSource: (finding: RequirementFinding) => void;
  onSaveCorrection: (
    finding: RequirementFinding,
    description: string,
    status: FindingStatus,
    markedIncorrect: boolean
  ) => void;
}) {
  const title =
    status === 'CONFIRMED'
      ? 'Confirmed'
      : status === 'UNCLEAR'
        ? 'Unclear'
        : 'Missing';

  const descriptions = {
    CONFIRMED:
      'Explicitly stated in the request, with supporting source wording.',
    UNCLEAR:
      'Mentioned by the client, but the meaning or scope needs clarification.',
    MISSING:
      'A relevant project decision is not addressed in the original request.',
  };

  return (
    <section className={`finding-group group-${status.toLowerCase()}`}>
      <div className="finding-group-heading">
        <div className="finding-group-label">
          <StatusMark status={status} />
          <div>
            <h3>{title}</h3>
            <p>{descriptions[status]}</p>
          </div>
        </div>

        <span className="count-pill">
          {findings.length.toString().padStart(2, '0')}
        </span>
      </div>

      {findings.length > 0 ? (
        <div className="finding-list">
          {findings.map((finding) => (
            <FindingCard
              key={finding.finding_id}
              finding={finding}
              correction={corrections[finding.finding_id]}
              onViewSource={onViewSource}
              onSaveCorrection={onSaveCorrection}
            />
          ))}
        </div>
      ) : (
        <div className="empty-group">
          No {title.toLowerCase()} findings were returned for this request.
        </div>
      )}
    </section>
  );
}

function RelationshipCard({
  relationship,
  onViewSource,
  onViewFinding,
}: {
  relationship: RequirementRelationship;
  onViewSource: (relationship: RequirementRelationship) => void;
  onViewFinding: (findingId: string) => void;
}) {
  const isConflict = relationship.relationship_type === 'CONFLICT';
  const isDependency = relationship.relationship_type === 'DEPENDENCY';

  const relationshipHeading =
    isDependency && relationship.evidence.length > 0
      ? relationship.evidence[0].quote
      : relationship.description;

  return (
    <article
      className={`relationship-card ${
        isConflict ? 'relationship-conflict' : 'relationship-dependency'
      }`}
      id={`relationship-${relationship.relationship_id}`}
    >
      <div className="relationship-card-top">
        <span className="relationship-id">
          {relationship.relationship_id}
        </span>

        <span aria-hidden="true" className="relationship-separator">
          ·
        </span>

        <span
          className={`relationship-type ${
            isConflict
              ? 'relationship-type-conflict'
              : 'relationship-type-dependency'
          }`}
        >
          {isConflict ? 'CONFLICT' : 'DEPENDENCY'}
        </span>
      </div>

      <h4>{relationshipHeading}</h4>

      <p className="relationship-explanation">
        {isDependency
          ? 'The dependent work should proceed only after its prerequisite is complete.'
          : relationship.explanation}
      </p>

      {relationship.prerequisite && relationship.dependent && (
        <div
          className="dependency-flow"
          style={{
            display: 'flex',
            alignItems: 'stretch',
            flexWrap: 'wrap',
            gap: '12px',
          }}
        >
          <div
            className="dependency-node"
            style={{
              display: 'flex',
              flex: '1 1 180px',
              flexDirection: 'column',
              gap: '8px',
              minWidth: 0,
            }}
          >
            <span>PREREQUISITE</span>
            <strong>{relationship.prerequisite}</strong>
          </div>

          <span
            className="dependency-arrow"
            aria-hidden="true"
            style={{
              alignSelf: 'center',
              flex: '0 0 auto',
            }}
          >
            →
          </span>

          <div
            className="dependency-node"
            style={{
              display: 'flex',
              flex: '1 1 180px',
              flexDirection: 'column',
              gap: '8px',
              minWidth: 0,
            }}
          >
            <span>DEPENDS ON IT</span>
            <strong>{relationship.dependent}</strong>
          </div>
        </div>
      )}

      {relationship.evidence.length > 0 && (
        <div className="relationship-evidence">
          <strong>Original source evidence</strong>

          {relationship.evidence.map((evidence, index) => (
            <blockquote
              className="evidence-quote"
              key={`${relationship.relationship_id}-evidence-${index}`}
            >
              <Icon name="quote" size={15} />
              <span>“{evidence.quote}”</span>
            </blockquote>
          ))}

          <button
            type="button"
            className="text-action"
            onClick={() => onViewSource(relationship)}
          >
            View highlighted source <Icon name="arrow" size={13} />
          </button>
        </div>
      )}

      {relationship.clarification_question && (
        <div className="relationship-question">
          <strong>Clarification needed</strong>
          <p>{relationship.clarification_question}</p>
        </div>
      )}

      {relationship.related_finding_ids.length > 0 && (
        <div className="relationship-findings">
          <span>RELATED FINDINGS</span>

          <div
            style={{
              display: 'flex',
              flexWrap: 'wrap',
              alignItems: 'center',
              gap: '12px',
              marginTop: '8px',
            }}
          >
            {relationship.related_finding_ids.map((findingId) => (
              <button
                type="button"
                className="text-action"
                key={findingId}
                onClick={() => onViewFinding(findingId)}
              >
                {findingId} <Icon name="arrow" size={12} />
              </button>
            ))}
          </div>
        </div>
      )}
    </article>
  );
}

function RelationshipSection({
  relationships,
  onViewSource,
  onViewFinding,
}: {
  relationships: RequirementRelationship[];
  onViewSource: (relationship: RequirementRelationship) => void;
  onViewFinding: (findingId: string) => void;
}) {
  const conflicts = relationships.filter(
    (relationship) => relationship.relationship_type === 'CONFLICT'
  );

  const dependencies = relationships.filter(
    (relationship) => relationship.relationship_type === 'DEPENDENCY'
  );

  return (
    <section
      className="relationships-section"
      aria-labelledby="relationships-title"
    >
      <SectionHeading
        eyebrow="02 / REQUIREMENT RELATIONSHIPS"
        title="Conflicts & dependencies"
        description="Requirements can contradict one another or depend on another task being completed first. Review the source evidence behind each relationship."
      />

      {relationships.length === 0 ? (
        <div className="empty-inline">
          No explicit conflicts or dependencies were detected in this request.
          This does not guarantee that every requirement is compatible.
        </div>
      ) : (
        <div className="relationships-content">
          {conflicts.length > 0 && (
            <div className="relationship-group">
              <div className="relationship-group-heading">
                <div>
                  <h3>Conflicting requirements</h3>
                  <p>
                    These requirements may not be achievable together as stated.
                    The client may need to clarify the intended scope.
                  </p>
                </div>
                <span className="relationship-count">
                  {conflicts.length.toString().padStart(2, '0')}
                </span>
              </div>

              <div className="relationships-grid">
                {conflicts.map((relationship) => (
                  <RelationshipCard
                    key={relationship.relationship_id}
                    relationship={relationship}
                    onViewSource={onViewSource}
                    onViewFinding={onViewFinding}
                  />
                ))}
              </div>
            </div>
          )}

          {dependencies.length > 0 && (
            <div className="relationship-group">
              <div className="relationship-group-heading">
                <div>
                  <h3>Requirement dependencies</h3>
                  <p>
                    These statements establish an order: one requirement
                    depends on another being ready or completed first.
                  </p>
                </div>
                <span className="relationship-count">
                  {dependencies.length.toString().padStart(2, '0')}
                </span>
              </div>

              <div className="relationships-grid">
                {dependencies.map((relationship) => (
                  <RelationshipCard
                    key={relationship.relationship_id}
                    relationship={relationship}
                    onViewSource={onViewSource}
                    onViewFinding={onViewFinding}
                  />
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </section>
  );
}

function BriefSectionEditor({
  sectionKey,
  section,
  editing,
  onItemChange,
  onNoteChange,
  editedItems,
  editedNotes,
}: {
  sectionKey: BriefSectionKey;
  section: BriefSection;
  editing: boolean;
  onItemChange: (
    sectionKey: BriefSectionKey,
    findingId: string,
    value: string
  ) => void;
  onNoteChange: (sectionKey: BriefSectionKey, value: string) => void;
  editedItems: Set<string>;
  editedNotes: Set<BriefSectionKey>;
}) {
  return (
    <section
      className={`brief-section ${
        section.items.length === 0 ? 'brief-section-empty' : ''
      }`}
    >
      <div className="brief-section-heading">
        <h4>{section.title}</h4>

        <span className={`brief-state brief-state-${section.status.toLowerCase()}`}>
          {section.status === 'CONFIRMED'
            ? 'CONFIRMED'
            : section.status === 'UNRESOLVED'
              ? 'UNRESOLVED'
              : section.status === 'NONE'
                ? 'NONE'
                : 'TO BE CONFIRMED'}
        </span>
      </div>

      {section.items.length > 0 ? (
        <div className="brief-item-list">
          {section.items.map((item) => (
            <div className="brief-item-editor" key={item.finding_id}>
              <span className="brief-item-marker" aria-hidden="true">
                ↳
              </span>

              <div className="brief-item-main">
                {editing ? (
                  <textarea
                    aria-label={`Edit ${section.title} item ${item.finding_id}`}
                    value={item.text}
                    rows={Math.max(
                      2,
                      Math.min(5, Math.ceil(item.text.length / 90))
                    )}
                    onChange={(event) =>
                      onItemChange(
                        sectionKey,
                        item.finding_id,
                        event.target.value
                      )
                    }
                  />
                ) : (
                  <p>{item.text}</p>
                )}

                <span className="brief-source-ref">
                  {item.finding_id}

                  {item.evidence_quote
                    ? ` · Original source: “${item.evidence_quote}”`
                    : ' · User-reviewed content'}

                  {editedItems.has(item.finding_id)
                    ? ' · USER EDITED / SOURCE NOT RE-VALIDATED'
                    : ''}
                </span>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="brief-empty-field">
          {editing ? (
            <textarea
              aria-label={`Edit ${section.title}`}
              value={section.note ?? 'To be confirmed.'}
              rows={2}
              onChange={(event) =>
                onNoteChange(sectionKey, event.target.value)
              }
            />
          ) : (
            <>
              <p>{section.note ?? 'To be confirmed.'}</p>

              {editedNotes.has(sectionKey) && (
                <span className="brief-source-ref">
                  USER EDITED / STATUS REMAINS UNRESOLVED
                </span>
              )}
            </>
          )}
        </div>
      )}
    </section>
  );
}

function formatBrief(
  brief: GeneratedBrief,
  editedItems: Set<string> = new Set(),
  editedNotes: Set<BriefSectionKey> = new Set()
): string {
  return BRIEF_SECTIONS.map((key) => {
    const section = brief[key];

    const lines = section.items.length > 0
      ? section.items.map((item) =>
          `- ${item.text}${item.status !== 'CONFIRMED' ? ' [UNRESOLVED]' : ''}${editedItems.has(item.finding_id) ? ' [USER EDITED — NOT RE-VALIDATED AGAINST SOURCE]' : ''}`
        ).join('\n')
      : `- ${section.note ?? 'To be confirmed.'}${editedNotes.has(key) ? ' [USER EDITED — SECTION STATUS UNCHANGED]' : ''}`;

    return `${section.title.toUpperCase()}\n${lines}`;
  }).join('\n\n');
}

function formatQuestions(questions: ClarificationQuestion[]): string {
  return questions.map((question, index) =>
    `${index + 1}. [${question.priority}] ${question.question_text}\n   Related finding: ${question.related_finding_id}\n   Reason: ${question.reason_for_asking}`
  ).join('\n\n');
}

function VagueExpressionList({
  expressions,
  onViewFinding,
}: {
  expressions: VagueExpression[];
  onViewFinding: (findingId: string) => void;
}) {
  if (expressions.length === 0) {
    return (
      <div className="empty-inline">
        No vague expressions were returned by the analysis.
      </div>
    );
  }

  return (
    <div className="vague-list">
      {expressions.map((expression, index) => (
        <div
          className="vague-item"
          key={`${expression.related_finding_id}-${index}`}
        >
          <div className="vague-phrase">
            “{expression.phrase}”
          </div>

          <p>{expression.reason}</p>

          <button
            type="button"
            className="text-action"
            onClick={() =>
              onViewFinding(expression.related_finding_id)
            }
          >
            View related finding <Icon name="arrow" size={13} />
          </button>
        </div>
      ))}
    </div>
  );
}

function QuestionCard({
  question,
  onCopy,
  onViewFinding,
}: {
  question: ClarificationQuestion;
  onCopy: (text: string, label: string) => void;
  onViewFinding: (findingId: string) => void;
}) {
  return (
    <article className="question-card">
      <div className="question-top">
        <span className="question-id">{question.question_id}</span>
        <PriorityBadge priority={question.priority} />
      </div>

      <p className="question-text">{question.question_text}</p>
      <p className="question-reason">{question.reason_for_asking}</p>

      <div
        className="question-impact"
        aria-label={`Impact score ${question.priority_score} out of 12`}
      >
        <strong>IMPACT {question.priority_score}/12</strong>
        <span>Scope {question.priority_factors.scope_impact}/3</span>
        <span>Estimate {question.priority_factors.estimation_impact}/3</span>
        <span>Delivery {question.priority_factors.delivery_impact}/3</span>
        <span>Dependencies {question.priority_factors.dependency_impact}/3</span>
      </div>

      <div className="question-footer">
        <button
          type="button"
          className="text-action"
          onClick={() => onViewFinding(question.related_finding_id)}
        >
          Finding {question.related_finding_id}
        </button>

        <Button
          variant="outline"
          onClick={() =>
            onCopy(
              question.question_text,
              `Question ${question.question_id}`
            )
          }
        >
          <Icon name="copy" size={14} /> Copy
        </Button>
      </div>
    </article>
  );
}

export default function Results({
  analysis,
  brief,
  onBriefChange,
  checkedItems,
  onChecklistChange,
  onCopy,
  onStartNew,
}: ResultsProps) {
  const [editingBrief, setEditingBrief] = useState(false);
  const [selectedFindingId, setSelectedFindingId] = useState<string | null>(null);
  const [selectedRelationshipId, setSelectedRelationshipId] = useState<string | null>(null);

  const [corrections, setCorrections] = useState<
    Record<string, FindingCorrection>
  >({});

  const [editedItems, setEditedItems] = useState<Set<string>>(
    () => new Set()
  );

  const [editedNotes, setEditedNotes] = useState<Set<BriefSectionKey>>(
    () => new Set()
  );

  const selectedFinding = analysis.findings.find(
    (finding) => finding.finding_id === selectedFindingId
  );

  useEffect(() => {
    if (!selectedFindingId && !selectedRelationshipId) return;

    const target =
      document.querySelector(
        '#source-panel [data-selected-evidence="true"]'
      ) ?? document.getElementById('source-panel');

    target?.scrollIntoView({
      behavior: 'smooth',
      block: 'center',
    });
  }, [selectedFindingId, selectedRelationshipId]);

  useEffect(() => {
    setCorrections({});
    setSelectedFindingId(null);
    setSelectedRelationshipId(null);
    setEditedItems(new Set());
    setEditedNotes(new Set());
    setEditingBrief(false);
  }, [analysis.analysis_id]);

  const correctedFindings = analysis.findings.map((finding) => {
    const correction = corrections[finding.finding_id];

    if (!correction) return finding;

    return {
      ...finding,
      requirement_description: correction.correctedDescription,
      status: correction.correctedStatus,
    };
  });

  const confirmed = correctedFindings.filter(
    (finding) => finding.status === 'CONFIRMED'
  );

  const unclear = correctedFindings.filter(
    (finding) => finding.status === 'UNCLEAR'
  );

  const missing = correctedFindings.filter(
    (finding) => finding.status === 'MISSING'
  );

  const visibleChecklist = analysis.deliverables_checklist
    .filter((item) => {
      const correction = corrections[item.source_finding_id];

      if (!correction) return true;

      return (
        correction.correctedStatus === 'CONFIRMED' &&
        !correction.markedIncorrect
      );
    })
    .map((item) => {
      const correction = corrections[item.source_finding_id];

      if (!correction) return item;

      return {
        ...item,
        deliverable_text: correction.correctedDescription,
      };
    });

  const completedCount = visibleChecklist.filter(
    (item) => checkedItems[item.item_id]
  ).length;

  function updateBriefItem(
    sectionKey: BriefSectionKey,
    findingId: string,
    value: string
  ) {
    const section = brief[sectionKey];

    const updatedSection = {
      ...section,
      items: section.items.map((item) =>
        item.finding_id === findingId
          ? { ...item, text: value }
          : item
      ),
    };

    onBriefChange({
      ...brief,
      [sectionKey]: updatedSection,
    });

    setEditedItems((current) => new Set(current).add(findingId));
  }

  function updateBriefNote(
    sectionKey: BriefSectionKey,
    value: string
  ) {
    onBriefChange({
      ...brief,
      [sectionKey]: {
        ...brief[sectionKey],
        note: value,
      },
    });

    setEditedNotes((current) => new Set(current).add(sectionKey));
  }

  function saveCorrection(
    finding: RequirementFinding,
    description: string,
    status: FindingStatus,
    markedIncorrect: boolean
  ) {
    const previousCorrection = corrections[finding.finding_id];

    const correction: FindingCorrection = {
      originalDescription:
        previousCorrection?.originalDescription ??
        finding.requirement_description,

      originalStatus:
        previousCorrection?.originalStatus ??
        finding.status,

      correctedDescription: description,
      correctedStatus: status,
      markedIncorrect,
      updatedAt: new Date().toISOString(),
    };

    setCorrections((current) => ({
      ...current,
      [finding.finding_id]: correction,
    }));

    const updatedBrief = { ...brief };

    BRIEF_SECTIONS.forEach((key) => {
      const section = updatedBrief[key];

      const matchingItems = section.items.filter(
        (item) => item.finding_id === finding.finding_id
      );

      if (matchingItems.length === 0) return;

      updatedBrief[key] = {
        ...section,
        items: section.items.map((item) =>
          item.finding_id === finding.finding_id
            ? {
                ...item,
                text: description,
                status,
              }
            : item
        ),
      };
    });

    onBriefChange(updatedBrief);

    setEditedItems((current) =>
      new Set(current).add(finding.finding_id)
    );
  }

  function viewSource(finding: RequirementFinding) {
    setSelectedRelationshipId(null);
    setSelectedFindingId(finding.finding_id);
  }

  function viewRelationship(relationship: RequirementRelationship) {
    setSelectedFindingId(null);
    setSelectedRelationshipId(relationship.relationship_id);
  }

  function viewFinding(findingId: string) {
    const finding = analysis.findings.find(
      (item) => item.finding_id === findingId
    );

    if (finding) {
      viewSource(finding);
      return;
    }

    document.getElementById(`finding-${findingId}`)?.scrollIntoView({
      behavior: 'smooth',
      block: 'center',
    });
  }

  return (
    <section
      className="results-shell"
      id="analysis-results"
      aria-labelledby="results-title"
    >
      <div className="results-header">
        <div>
          <div className="eyebrow">02 / ANALYSIS OUTPUT</div>
          <h2 id="results-title">
            Here's what<br /><em>the request says.</em>
          </h2>
          <p>
            Review the source, inspect the findings and shape the brief
            before you share it.
          </p>
        </div>

        <div className="results-header-actions">
          <Button
            variant="outline"
            onClick={() =>
              onCopy(
                formatBrief(brief, editedItems, editedNotes),
                'Complete brief'
              )
            }
          >
            <Icon name="copy" size={15} /> Copy brief
          </Button>

          <Button onClick={onStartNew}>
            New analysis <Icon name="refresh" size={15} />
          </Button>
        </div>
      </div>

      <div className="result-stats" aria-label="Analysis summary">
        <div className="stat-block">
          <span className="stat-label">CONFIRMED</span>
          <strong className="stat-confirmed">{confirmed.length}</strong>
          <span>explicit findings</span>
        </div>

        <div className="stat-block">
          <span className="stat-label">UNCLEAR</span>
          <strong className="stat-unclear">{unclear.length}</strong>
          <span>need clarification</span>
        </div>

        <div className="stat-block">
          <span className="stat-label">MISSING</span>
          <strong className="stat-missing">{missing.length}</strong>
          <span>decisions not stated</span>
        </div>

        <div className="stat-block">
          <span className="stat-label">CHECKLIST</span>
          <strong>
            {completedCount}/{visibleChecklist.length}
          </strong>
          <span>items checked off</span>
        </div>
      </div>

      <section
        className="source-panel"
        id="source-panel"
        aria-labelledby="source-title"
      >
        <div className="panel-heading">
          <div>
            <div className="eyebrow">SOURCE OF TRUTH</div>
            <h3 id="source-title">Original request</h3>
          </div>

          <span className="source-lock">
            <Icon name="shield" size={14} /> Preserved
          </span>
        </div>

        {selectedFinding && (
          <div className="selected-source-notice" role="status">
            <strong>{selectedFinding.finding_id} selected:</strong>{' '}

            {selectedFinding.status === 'MISSING'
              ? 'This decision was not stated in the original request, so there is no source quotation to highlight.'
              : 'The original AI evidence for this finding is outlined below.'}

            {corrections[selectedFinding.finding_id] && (
              <p>
                This finding has a user correction. The original source
                evidence has not been changed or re-validated.
              </p>
            )}
          </div>
        )}

        {selectedRelationshipId && (
          <div className="selected-source-notice" role="status">
            <strong>{selectedRelationshipId} selected:</strong>{' '}
            The source evidence for this conflict or dependency is highlighted below.
          </div>
        )}

        <SourceText
          original={analysis.original_request}
          findings={analysis.findings}
          expressions={analysis.vague_expressions}
          relationships={analysis.relationships ?? []}
          selectedFindingId={selectedFindingId}
          selectedRelationshipId={selectedRelationshipId}
        />

        <div className="source-legend">
          <span>
            <i className="legend-swatch confirmed-swatch" />
            Confirmed evidence
          </span>

          <span>
            <i className="legend-swatch unclear-swatch" />
            Unclear wording
          </span>

          <span>
            <i className="legend-swatch vague-swatch" />
            Vague expression
          </span>

          <span className="source-legend-note">
            Missing items have no source highlight.
          </span>
        </div>
      </section>

      <section
        className="findings-section"
        aria-labelledby="findings-title"
      >
        <SectionHeading
          eyebrow="01 / REQUIREMENT REVIEW"
          title="The findings"
          description="Every claim stays connected to the request. Missing decisions are shown without invented quotations."
        />

        <div className="findings-grid">
          <FindingGroup
            status="CONFIRMED"
            findings={confirmed}
            corrections={corrections}
            onViewSource={viewSource}
            onSaveCorrection={saveCorrection}
          />

          <FindingGroup
            status="UNCLEAR"
            findings={unclear}
            corrections={corrections}
            onViewSource={viewSource}
            onSaveCorrection={saveCorrection}
          />

          <FindingGroup
            status="MISSING"
            findings={missing}
            corrections={corrections}
            onViewSource={viewSource}
            onSaveCorrection={saveCorrection}
          />
        </div>
      </section>

      <RelationshipSection
        relationships={analysis.relationships ?? []}
        onViewSource={viewRelationship}
        onViewFinding={viewFinding}
      />

      <section className="vague-panel" aria-labelledby="vague-title">
        <div className="vague-panel-head">
          <div>
            <div className="eyebrow">LANGUAGE TO UNPACK</div>
            <h3 id="vague-title">Vague expressions</h3>
            <p>
              Words that carry intent, but not yet a measurable decision.
            </p>
          </div>

          <span className="vague-count">
            {analysis.vague_expressions.length.toString().padStart(2, '0')}
          </span>
        </div>

        <VagueExpressionList
          expressions={analysis.vague_expressions}
          onViewFinding={viewFinding}
        />
      </section>

      <section
        className="brief-editor-panel"
        aria-labelledby="brief-title"
      >
        <div className="brief-panel-head">
          <div>
            <div className="eyebrow">02 / WORKING DOCUMENT</div>
            <h3 id="brief-title">
              Project brief <span className="draft-tag">DRAFT</span>
            </h3>
            <p>
              Confirmed information is separated from unresolved decisions.
              Your edits stay local to this workspace.
            </p>
          </div>

          <div className="brief-actions">
            <Button
              variant={editingBrief ? 'magenta' : 'outline'}
              onClick={() =>
                setEditingBrief((current) => !current)
              }
            >
              <Icon name="edit" size={15} />
              {editingBrief ? 'Done editing' : 'Edit brief'}
            </Button>

            <Button
              onClick={() =>
                onCopy(
                  formatBrief(brief, editedItems, editedNotes),
                  'Complete brief'
                )
              }
            >
              <Icon name="copy" size={15} /> Copy brief
            </Button>
          </div>
        </div>

        {editingBrief && (
          <div className="editing-notice" role="status">
            <Icon name="edit" size={15} />
            Editing mode is on. Changes do not alter the original request
            or convert an unresolved item into a client-confirmed requirement.
          </div>
        )}

        <div className="brief-document">
          <div className="brief-document-top">
            <span>BRIEFREADY / PROJECT NOTES</span>
            <span>
              ANALYSIS {analysis.analysis_id.slice(0, 8).toUpperCase()}
            </span>
          </div>

          <div className="brief-document-title">
            <span>PROJECT BRIEF</span>
            <h4>
              Working scope<br /><em>and open decisions.</em>
            </h4>
          </div>

          <div className="brief-sections-grid">
            {BRIEF_SECTIONS.map((key) => (
              <BriefSectionEditor
                key={key}
                sectionKey={key}
                section={brief[key]}
                editing={editingBrief}
                onItemChange={updateBriefItem}
                onNoteChange={updateBriefNote}
                editedItems={editedItems}
                editedNotes={editedNotes}
              />
            ))}
          </div>

          <div className="brief-document-footer">
            <span>AI-GENERATED DRAFT · HUMAN REVIEW REQUIRED</span>
            <span>BRIEFREADY / 01</span>
          </div>
        </div>
      </section>

      <section
        className="deliverables-panel"
        aria-labelledby="checklist-title"
      >
        <div className="checklist-heading">
          <div>
            <div className="eyebrow">03 / CONFIRMED SCOPE</div>
            <h3 id="checklist-title">Deliverables checklist</h3>
            <p>
              Only confirmed deliverables appear here. Checking an item
              is your own progress marker.
            </p>
          </div>

          <div className="checklist-progress">
            <strong>
              {completedCount}/{visibleChecklist.length}
            </strong>
            <span>checked</span>
          </div>
        </div>

        {visibleChecklist.length > 0 ? (
          <div className="checklist-list">
            {visibleChecklist.map((item) => {
              const correction = corrections[item.source_finding_id];

              return (
                <label
                  className={`checklist-item ${
                    checkedItems[item.item_id] ? 'is-complete' : ''
                  }`}
                  key={item.item_id}
                >
                  <input
                    type="checkbox"
                    checked={Boolean(checkedItems[item.item_id])}
                    onChange={(event) =>
                      onChecklistChange(
                        item.item_id,
                        event.target.checked
                      )
                    }
                  />

                  <span className="custom-check" aria-hidden="true">
                    <Icon name="check" size={14} />
                  </span>

                  <span className="checklist-content">
                    <strong>{item.deliverable_text}</strong>

                    <small>
                      {item.item_id}
                      {' · Source finding '}
                      {item.source_finding_id}
                      {' · '}
                      “{item.source_quote}”
                      {correction
                        ? ' · USER CORRECTED / NOT SOURCE-REVALIDATED'
                        : ''}
                    </small>
                  </span>

                  <span className="checklist-confirmed">
                    {correction ? 'USER REVIEWED' : 'CONFIRMED'}
                  </span>
                </label>
              );
            })}
          </div>
        ) : (
          <div className="empty-checklist">
            <span className="empty-checklist-mark">—</span>

            <div>
              <strong>No confirmed deliverables identified.</strong>
              <p>
                This request names features and task dependencies, but does
                not explicitly identify a concrete deliverable to check off.
                Features are preserved in the brief; they are not
                automatically converted into deliverables.
              </p>
            </div>
          </div>
        )}
      </section>

      <section
        className="questions-panel"
        aria-labelledby="questions-title"
      >
        <div className="questions-heading">
          <div>
            <div className="eyebrow">04 / NEXT CONVERSATION</div>
            <h3 id="questions-title">Ask the client</h3>
            <p>
              Questions are linked to the decisions that remain unresolved.
            </p>
          </div>

          <Button
            variant="outline"
            onClick={() =>
              onCopy(
                formatQuestions(analysis.clarification_questions),
                'All clarification questions'
              )
            }
            disabled={analysis.clarification_questions.length === 0}
          >
            <Icon name="copy" size={15} /> Copy all questions
          </Button>
        </div>

        {analysis.clarification_questions.length > 0 ? (
          <div className="questions-grid">
            {analysis.clarification_questions.map((question) => (
              <QuestionCard
                key={question.question_id}
                question={question}
                onCopy={onCopy}
                onViewFinding={viewFinding}
              />
            ))}
          </div>
        ) : (
          <div className="empty-inline">
            No clarification questions were generated for this request.
          </div>
        )}
      </section>

      <section
        className="validation-note"
        aria-label="Evidence validation and human review notice"
      >
        <div className="validation-icon">
          <Icon name="shield" size={20} />
        </div>

        <div>
          <strong>
            Original AI source validation:{' '}
            {analysis.evidence_validation.validation_status}
          </strong>

          <p>
            {analysis.evidence_validation.semantic_correctness_note}
          </p>

          <p>{analysis.disclaimer}</p>

          {Object.keys(corrections).length > 0 && (
            <p>
              {Object.keys(corrections).length} finding(s) have user
              corrections. These changes do not alter the original
              AI validation results.
            </p>
          )}
        </div>

        <div className="validation-counts">
          <span>
            {analysis.evidence_validation.quotations_passed}/
            {analysis.evidence_validation.quotations_checked} quotes checked
          </span>

          <span>
            {analysis.evidence_validation.missing_findings_valid}/
            {analysis.evidence_validation.missing_findings_checked} missing reviewed
          </span>

          <span>
            {analysis.evidence_validation.conflicts_detected} conflicts flagged
          </span>
        </div>
      </section>

      <div className="results-bottom-actions">
        <Button variant="outline" onClick={onStartNew}>
          <Icon name="refresh" size={15} /> Start another request
        </Button>

        <span>
          Original source preserved · Edits remain in this browser session
        </span>
      </div>
    </section>
  );
}
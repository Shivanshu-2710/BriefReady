
import { useEffect, useMemo, useState } from 'react';
import type {
  AnalysisResponse,
  BriefSection,
  ClarificationQuestion,
  FindingStatus,
  GeneratedBrief,
  RequirementFinding,
  VagueExpression,
} from '../types/api';
import { Button, Icon, PriorityBadge, SectionHeading, StatusBadge, StatusMark, categoryLabel } from './ui';

type BriefSectionKey = keyof GeneratedBrief;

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
  selectedFindingId,
}: {
  original: string;
  findings: RequirementFinding[];
  expressions: VagueExpression[];
  selectedFindingId: string | null;
}) {
  const segments = useMemo(() => {
    const ranges = findings.flatMap((finding) => {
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
      }));
    }).filter((range) =>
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

      return {
        text: original.slice(start, end),
        status,
        isVague,
        isSelected,
      };
    });
  }, [original, findings, expressions, selectedFindingId]);

  return (
    <p className="source-text">
      {segments.map((segment, index) =>
        segment.status || segment.isVague || segment.isSelected ? (
          <mark
            key={`${index}-${segment.status ?? 'vague'}`}
            data-selected-evidence={segment.isSelected ? 'true' : undefined}
            className={`source-highlight ${
              segment.status
                ? `source-highlight-${segment.status.toLowerCase()}`
                : ''
            } ${
              segment.isVague ? 'source-highlight-vague' : ''
            } ${
              segment.isSelected ? 'source-highlight-selected' : ''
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
  onViewSource,
}: {
  finding: RequirementFinding;
  onViewSource: (finding: RequirementFinding) => void;
}) {
  return (
    <article
      className={`finding-card finding-${finding.status.toLowerCase()}`}
      id={`finding-${finding.finding_id}`}
    >
      <div className="finding-card-top">
        <div className="finding-id">{finding.finding_id}</div>
        <StatusBadge status={finding.status} />
      </div>

      <h4>{finding.requirement_description}</h4>
      <div className="finding-category">{categoryLabel(finding.category)}</div>

      {finding.status === 'MISSING' ? (
        <div className="missing-evidence">
          <span className="evidence-dash">—</span>
          <span>No source quotation. This decision was not addressed in the original request.</span>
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
              <span>Additional source {index + 2}: “{citation.quote}”</span>
            </blockquote>
          ))}
        </>
      )}

      <p className="finding-explanation">{finding.explanation}</p>

      {finding.unanswered_decision && (
        <div className="decision-note">
          <strong>Needs an answer</strong>
          <span>{finding.unanswered_decision}</span>
        </div>
      )}

      <div className="finding-footer">
        <span className="validated-indicator">
          <Icon name="shield" size={13} />
          {finding.evidence_validated && finding.status !== 'MISSING'
            ? 'Evidence checked'
            : finding.status === 'MISSING'
              ? 'No evidence expected'
              : 'Review evidence'}
        </span>

        <button
          type="button"
          className="text-action"
          onClick={() => onViewSource(finding)}
        >
          {finding.status === 'MISSING' ? 'View source context' : 'View in source'}
          <Icon name="arrow" size={13} />
        </button>
      </div>
    </article>
  );
}

function FindingGroup({
  status,
  findings,
  onViewSource,
}: {
  status: FindingStatus;
  findings: RequirementFinding[];
  onViewSource: (finding: RequirementFinding) => void;
}) {
  const title =
    status === 'CONFIRMED'
      ? 'Confirmed'
      : status === 'UNCLEAR'
        ? 'Unclear'
        : 'Missing';

  const descriptions = {
    CONFIRMED: 'Explicitly stated in the request, with supporting source wording.',
    UNCLEAR: 'Mentioned by the client, but the meaning or scope needs clarification.',
    MISSING: 'A relevant project decision is not addressed in the original request.',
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
              onViewSource={onViewSource}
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
  onItemChange: (sectionKey: BriefSectionKey, findingId: string, value: string) => void;
  onNoteChange: (sectionKey: BriefSectionKey, value: string) => void;
  editedItems: Set<string>;
  editedNotes: Set<BriefSectionKey>;
}) {
  return (
    <section className={`brief-section ${section.items.length === 0 ? 'brief-section-empty' : ''}`}>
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
              <span className="brief-item-marker" aria-hidden="true">↳</span>
              <div className="brief-item-main">
                {editing ? (
                  <textarea
                    aria-label={`Edit ${section.title} item ${item.finding_id}`}
                    value={item.text}
                    rows={Math.max(2, Math.min(5, Math.ceil(item.text.length / 90)))}
                    onChange={(event) =>
                      onItemChange(sectionKey, item.finding_id, event.target.value)
                    }
                  />
                ) : (
                  <p>{item.text}</p>
                )}

                <span className="brief-source-ref">
                  {item.finding_id}
                  {item.evidence_quote
                    ? ` · Source: “${item.evidence_quote}”`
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
              onChange={(event) => onNoteChange(sectionKey, event.target.value)}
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
    return <div className="empty-inline">No vague expressions were returned by the analysis.</div>;
  }

  return (
    <div className="vague-list">
      {expressions.map((expression, index) => (
        <div className="vague-item" key={`${expression.related_finding_id}-${index}`}>
          <div className="vague-phrase">“{expression.phrase}”</div>
          <p>{expression.reason}</p>
          <button
            type="button"
            className="text-action"
            onClick={() => onViewFinding(expression.related_finding_id)}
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

      <div className="question-impact" aria-label={`Impact score ${question.priority_score} out of 12`}>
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
          type="button"
          variant="outline"
          onClick={() => onCopy(question.question_text, `Question ${question.question_id}`)}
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

  const selectedFinding = analysis.findings.find(
    (finding) => finding.finding_id === selectedFindingId
  );

  useEffect(() => {
    if (!selectedFindingId) return;

    const target =
      document.querySelector('#source-panel [data-selected-evidence="true"]') ??
      document.getElementById('source-panel');

    target?.scrollIntoView({
      behavior: 'smooth',
      block: 'center',
    });
  }, [selectedFindingId]);

  const [editedItems, setEditedItems] = useState<Set<string>>(() => new Set());
  const [editedNotes, setEditedNotes] = useState<Set<BriefSectionKey>>(() => new Set());

  const confirmed = analysis.findings.filter((finding) => finding.status === 'CONFIRMED');
  const unclear = analysis.findings.filter((finding) => finding.status === 'UNCLEAR');
  const missing = analysis.findings.filter((finding) => finding.status === 'MISSING');

  const completedCount = analysis.deliverables_checklist.filter(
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
        item.finding_id === findingId ? { ...item, text: value } : item
      ),
    };

    onBriefChange({ ...brief, [sectionKey]: updatedSection });
    setEditedItems((current) => new Set(current).add(findingId));
  }

  function updateBriefNote(sectionKey: BriefSectionKey, value: string) {
    onBriefChange({
      ...brief,
      [sectionKey]: { ...brief[sectionKey], note: value },
    });

    setEditedNotes((current) => new Set(current).add(sectionKey));
  }

  function viewSource(finding: RequirementFinding) {
    setSelectedFindingId(finding.finding_id);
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
    <section className="results-shell" id="analysis-results" aria-labelledby="results-title">
      <div className="results-header">
        <div>
          <div className="eyebrow">02 / ANALYSIS OUTPUT</div>
          <h2 id="results-title">Here's what<br /><em>the request says.</em></h2>
          <p>Review the source, inspect the findings and shape the brief before you share it.</p>
        </div>

        <div className="results-header-actions">
          <Button
            type="button"
            variant="outline"
            onClick={() => onCopy(formatBrief(brief, editedItems, editedNotes), 'Complete brief')}
          >
            <Icon name="copy" size={15} /> Copy brief
          </Button>
          <Button type="button" onClick={onStartNew}>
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
          <strong>{completedCount}/{analysis.deliverables_checklist.length}</strong>
          <span>items checked off</span>
        </div>
      </div>

      <section className="source-panel" id="source-panel" aria-labelledby="source-title">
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
              : 'The matching evidence for this finding is outlined below.'}
          </div>
        )}

        <SourceText
          original={analysis.original_request}
          findings={analysis.findings}
          expressions={analysis.vague_expressions}
          selectedFindingId={selectedFindingId}
        />

        <div className="source-legend">
          <span><i className="legend-swatch confirmed-swatch" /> Confirmed evidence</span>
          <span><i className="legend-swatch unclear-swatch" /> Unclear wording</span>
          <span><i className="legend-swatch vague-swatch" /> Vague expression</span>
          <span className="source-legend-note">Missing items have no source highlight.</span>
        </div>
      </section>

      <section className="findings-section" aria-labelledby="findings-title">
        <SectionHeading
          eyebrow="01 / REQUIREMENT REVIEW"
          title="The findings"
          description="Every claim stays connected to the request. Missing decisions are shown without invented quotations."
        />

        <div className="findings-grid">
          <FindingGroup status="CONFIRMED" findings={confirmed} onViewSource={viewSource} />
          <FindingGroup status="UNCLEAR" findings={unclear} onViewSource={viewSource} />
          <FindingGroup status="MISSING" findings={missing} onViewSource={viewSource} />
        </div>
      </section>

      <section className="vague-panel" aria-labelledby="vague-title">
        <div className="vague-panel-head">
          <div>
            <div className="eyebrow">LANGUAGE TO UNPACK</div>
            <h3 id="vague-title">Vague expressions</h3>
            <p>Words that carry intent, but not yet a measurable decision.</p>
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

      <section className="brief-editor-panel" aria-labelledby="brief-title">
        <div className="brief-panel-head">
          <div>
            <div className="eyebrow">02 / WORKING DOCUMENT</div>
            <h3 id="brief-title">Project brief <span className="draft-tag">DRAFT</span></h3>
            <p>Confirmed information is separated from unresolved decisions. Your edits stay local to this workspace.</p>
          </div>

          <div className="brief-actions">
            <Button
              type="button"
              variant={editingBrief ? 'magenta' : 'outline'}
              onClick={() => setEditingBrief((current) => !current)}
            >
              <Icon name="edit" size={15} />
              {editingBrief ? 'Done editing' : 'Edit brief'}
            </Button>
            <Button
              type="button"
              onClick={() => onCopy(formatBrief(brief, editedItems, editedNotes), 'Complete brief')}
            >
              <Icon name="copy" size={15} /> Copy brief
            </Button>
          </div>
        </div>

        {editingBrief && (
          <div className="editing-notice" role="status">
            <Icon name="edit" size={15} />
            Editing mode is on. Changes do not alter the original request or convert an unresolved item into a client-confirmed requirement.
          </div>
        )}

        <div className="brief-document">
          <div className="brief-document-top">
            <span>BRIEFREADY / PROJECT NOTES</span>
            <span>ANALYSIS {analysis.analysis_id.slice(0, 8).toUpperCase()}</span>
          </div>

          <div className="brief-document-title">
            <span>PROJECT BRIEF</span>
            <h4>Working scope<br /><em>and open decisions.</em></h4>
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

      <section className="deliverables-panel" aria-labelledby="checklist-title">
        <div className="checklist-heading">
          <div>
            <div className="eyebrow">03 / CONFIRMED SCOPE</div>
            <h3 id="checklist-title">Deliverables checklist</h3>
            <p>Only explicitly confirmed deliverables appear here. Checking an item is your own progress marker.</p>
          </div>

          <div className="checklist-progress">
            <strong>{completedCount}/{analysis.deliverables_checklist.length}</strong>
            <span>checked</span>
          </div>
        </div>

        {analysis.deliverables_checklist.length > 0 ? (
          <div className="checklist-list">
            {analysis.deliverables_checklist.map((item) => (
              <label
                className={`checklist-item ${checkedItems[item.item_id] ? 'is-complete' : ''}`}
                key={item.item_id}
              >
                <input
                  type="checkbox"
                  checked={Boolean(checkedItems[item.item_id])}
                  onChange={(event) =>
                    onChecklistChange(item.item_id, event.target.checked)
                  }
                />
                <span className="custom-check" aria-hidden="true">
                  <Icon name="check" size={14} />
                </span>
                <span className="checklist-content">
                  <strong>{item.deliverable_text}</strong>
                  <small>
                    {item.item_id} · Source finding {item.source_finding_id} · “{item.source_quote}”
                  </small>
                </span>
                <span className="checklist-confirmed">CONFIRMED</span>
              </label>
            ))}
          </div>
        ) : (
          <div className="empty-checklist">
            <span className="empty-checklist-mark">—</span>
            <div>
              <strong>No confirmed deliverables identified.</strong>
              <p>The analysis did not return a finding in the confirmed deliverables category. Review the findings before defining scope.</p>
            </div>
          </div>
        )}
      </section>

      <section className="questions-panel" aria-labelledby="questions-title">
        <div className="questions-heading">
          <div>
            <div className="eyebrow">04 / NEXT CONVERSATION</div>
            <h3 id="questions-title">Ask the client</h3>
            <p>Questions are linked to the decisions that remain unresolved.</p>
          </div>

          <Button
            type="button"
            variant="outline"
            onClick={() => onCopy(formatQuestions(analysis.clarification_questions), 'All clarification questions')}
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

      <section className="validation-note" aria-label="Evidence validation and human review notice">
        <div className="validation-icon">
          <Icon name="shield" size={20} />
        </div>

        <div>
          <strong>Source validation: {analysis.evidence_validation.validation_status}</strong>
          <p>{analysis.evidence_validation.semantic_correctness_note}</p>
          <p>{analysis.disclaimer}</p>
        </div>

        <div className="validation-counts">
          <span>
            {analysis.evidence_validation.quotations_passed}/{analysis.evidence_validation.quotations_checked} quotes checked
          </span>
          <span>
            {analysis.evidence_validation.missing_findings_valid}/{analysis.evidence_validation.missing_findings_checked} missing reviewed
          </span>
          <span>
            {analysis.evidence_validation.conflicts_detected} conflicts flagged
          </span>
        </div>
      </section>

      <div className="results-bottom-actions">
        <Button type="button" variant="outline" onClick={onStartNew}>
          <Icon name="refresh" size={15} /> Start another request
        </Button>
        <span>Original source preserved · Edits remain in this browser session</span>
      </div>
    </section>
  );
}

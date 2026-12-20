import type { ButtonHTMLAttributes, ReactNode } from 'react';
import type { FindingStatus, QuestionPriority, RequirementCategory } from '../types/api';

export function Icon({ name, size = 18 }: { name: 'arrow' | 'spark' | 'copy' | 'check' | 'refresh' | 'close' | 'alert' | 'file' | 'quote' | 'plus' | 'external' | 'list' | 'message' | 'edit' | 'shield' | 'clock'; size?: number }) {
  const common = { width: size, height: size, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 1.9, strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const, 'aria-hidden': true as const };
  const paths: Record<string, ReactNode> = {
    arrow: <><path d="M5 12h14"/><path d="m13 5 7 7-7 7"/></>,
    spark: <><path d="m12 3 1.8 6.2L20 11l-6.2 1.8L12 19l-1.8-6.2L4 11l6.2-1.8L12 3Z"/><path d="m19 16 .8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8L19 16Z"/></>,
    copy: <><rect x="8" y="8" width="12" height="13" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h2"/></>,
    check: <><path d="m5 12 4 4L19 6"/></>,
    refresh: <><path d="M20 7v5h-5"/><path d="M4 17v-5h5"/><path d="M5.6 9a7 7 0 0 1 11.8-2L20 12M4 12l2.6 5a7 7 0 0 0 11.8-2"/></>,
    close: <><path d="m6 6 12 12M18 6 6 18"/></>,
    alert: <><path d="M12 3 2.8 20h18.4L12 3Z"/><path d="M12 9v5M12 17h.01"/></>,
    file: <><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z"/><path d="M14 2v6h6M8 13h8M8 17h8"/></>,
    quote: <><path d="M3 21c3-2 5-5 5-9H3V5h7v7c0 4-2 7-7 9ZM14 21c3-2 5-5 5-9h-5V5h7v7c0 4-2 7-7 9Z"/></>,
    plus: <><path d="M12 5v14M5 12h14"/></>,
    external: <><path d="M14 3h7v7M10 14 21 3"/><path d="M19 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h6"/></>,
    list: <><path d="M9 6h12M9 12h12M9 18h12"/><path d="M4 6h.01M4 12h.01M4 18h.01"/></>,
    message: <><path d="M21 11.5a8.4 8.4 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.4 8.4 0 0 1-3.8-.9L3 21l1.9-5.7a8.4 8.4 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.4 8.4 0 0 1 3.8-.9h.5a8.5 8.5 0 0 1 8 8v.5Z"/></>,
    edit: <><path d="m15 5 4 4M4 20l4-.8L19 8a2.8 2.8 0 0 0-4-4L4 15l0 5Z"/></>,
    shield: <><path d="M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11Z"/><path d="m9 12 2 2 4-4"/></>,
    clock: <><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></>,
  };
  return <svg {...common}>{paths[name]}</svg>;
}

export function Button({ children, className = '', variant = 'solid', ...props }: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: 'solid' | 'outline' | 'ghost' | 'magenta' }) {
  return <button className={`button button-${variant} ${className}`.trim()} {...props}>{children}</button>;
}

export function StatusBadge({ status }: { status: FindingStatus }) {
  const label = status === 'CONFIRMED' ? 'Confirmed' : status === 'UNCLEAR' ? 'Unclear' : 'Missing';
  return <span className={`status-badge status-${status.toLowerCase()}`}><span className="status-dot" aria-hidden="true" />{label}</span>;
}

export function PriorityBadge({ priority }: { priority: QuestionPriority }) {
  return <span className={`priority-badge priority-${priority.toLowerCase()}`}>{priority.toLowerCase()}</span>;
}

export function SectionHeading({ eyebrow, title, description, action }: { eyebrow: string; title: string; description?: string; action?: ReactNode }) {
  return <div className="section-heading"><div><div className="eyebrow">{eyebrow}</div><h2>{title}</h2>{description && <p>{description}</p>}</div>{action && <div className="section-heading-action">{action}</div>}</div>;
}

export function categoryLabel(category: RequirementCategory): string {
  const labels: Record<RequirementCategory, string> = {
    deliverables: 'Deliverable',
    features: 'Feature',
    design: 'Design',
    content: 'Content',
    dates_deadlines: 'Timeline',
    responsibilities: 'Responsibility',
    constraints: 'Constraint',
    acceptance_criteria: 'Acceptance criteria',
  };
  return labels[category];
}

export function StatusMark({ status }: { status: FindingStatus }) {
  const label = status === 'CONFIRMED' ? '✓' : status === 'UNCLEAR' ? '?' : '—';
  return <span className={`status-mark status-mark-${status.toLowerCase()}`} aria-hidden="true">{label}</span>;
}

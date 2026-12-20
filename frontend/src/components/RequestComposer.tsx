import { useState } from 'react';
import { Button, Icon } from './ui';

export const MAX_REQUEST_LENGTH = 12_000;

const EXAMPLE_REQUEST = 'Hi, I need a modern website for my small consulting business. It should look professional, work well on mobile and be completed as soon as possible. I want visitors to learn about our services and contact us. I can provide some information about the company. Please let me know what you need from me.';

interface RequestComposerProps {
  value: string;
  onChange: (value: string) => void;
  onAnalyze: () => void;
  isLoading: boolean;
  errorMessage: string | null;
  onRetry: () => void;
  onClear: () => void;
}

export default function RequestComposer({ value, onChange, onAnalyze, isLoading, errorMessage, onRetry, onClear }: RequestComposerProps) {
  const [exampleLoaded, setExampleLoaded] = useState(false);

  const characterCount = Array.from(value).length;

  function loadExample() {
    onChange(EXAMPLE_REQUEST);
    setExampleLoaded(true);
  }

  function clearInput() {
    onClear();
    setExampleLoaded(false);
  }

  return (
    <section className="composer-card" id="workspace" aria-labelledby="request-title">
      <div className="composer-topline">
        <div className="step-marker">01 <span>/ INPUT</span></div>
        <span className="input-meta">PLAIN TEXT · ONE REQUEST</span>
      </div>
      <div className="composer-title-row">
        <div>
          <h2 id="request-title">Start with the<br /><em>original request.</em></h2>
          <p>Paste the message exactly as you received it. BriefReady will inspect what is stated — and what still needs an answer.</p>
        </div>
        <div className="composer-stamp" aria-hidden="true"><span>NO</span><strong>GUESS<br />WORK</strong><span>ALLOWED</span></div>
      </div>

      <label className="sr-only" htmlFor="request-text">Client project request</label>
      <textarea
        id="request-text"
        className="request-textarea"
        value={value}
        onChange={(event) => {
          const nextValue = event.target.value;
          if (Array.from(nextValue).length <= MAX_REQUEST_LENGTH) {
            onChange(nextValue);
            setExampleLoaded(false);
          }
        }}
        placeholder={'Example: “Build a modern website for my business. It should be mobile-friendly and ready ASAP. I will provide some company information.”'}
        rows={8}
        disabled={isLoading}
        aria-describedby="request-help request-counter"
      />
      <div className="textarea-footer">
        <span id="request-help" className="helper-text">Keep the client's wording intact. Avoid adding your own assumptions.</span>
        <span id="request-counter" className={`character-count ${characterCount > MAX_REQUEST_LENGTH * 0.92 ? 'near-limit' : ''}`}>{characterCount.toLocaleString()} / {MAX_REQUEST_LENGTH.toLocaleString()}</span>
      </div>

      <div className="composer-actions">
        <div className="secondary-actions">
          <Button type="button" variant="outline" onClick={loadExample} disabled={isLoading}><Icon name="file" size={16} /> Load example</Button>
          <Button type="button" variant="ghost" onClick={clearInput} disabled={isLoading || value.length === 0}><Icon name="close" size={16} /> Clear</Button>
          {exampleLoaded && <span className="loaded-note"><Icon name="check" size={14} /> Sample inserted</span>}
        </div>
        <Button type="button" className="analyze-button" onClick={onAnalyze} disabled={isLoading || !value.trim() || characterCount > MAX_REQUEST_LENGTH}>
          {isLoading ? <><span className="spinner" aria-hidden="true" /> Analysing request</> : <>Analyse request <Icon name="arrow" size={17} /></>}
        </Button>
      </div>

      {isLoading && (
        <div className="processing-state" role="status" aria-live="polite">
          <span className="processing-pulse" aria-hidden="true" />
          <div><strong>Working through the source.</strong><span>Waiting for the backend to return a validated analysis. This may take a moment.</span></div>
        </div>
      )}

      {errorMessage && !isLoading && (
        <div className="error-panel" role="alert">
          <div className="error-icon"><Icon name="alert" size={19} /></div>
          <div className="error-copy"><strong>Analysis could not be completed</strong><p>{errorMessage}</p><Button type="button" variant="outline" onClick={onRetry}><Icon name="refresh" size={15} /> Retry analysis</Button></div>
        </div>
      )}
    </section>
  );
}

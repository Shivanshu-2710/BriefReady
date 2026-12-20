import { useEffect, useRef, useState } from 'react';
import RequestComposer from './components/RequestComposer';
import Results from './components/Results';
import { Button, Icon } from './components/ui';
import { analyzeRequest, ApiRequestError } from './services/api';
import { copyText } from './utils/clipboard';
import type { AnalysisResponse, GeneratedBrief } from './types/api';

interface ToastState {
  message: string;
  type: 'success' | 'error';
}

export default function App() {
  const [requestText, setRequestText] = useState('');
  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null);
  const [brief, setBrief] = useState<GeneratedBrief | null>(null);
  const [checkedItems, setCheckedItems] = useState<Record<string, boolean>>({});
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [toast, setToast] = useState<ToastState | null>(null);
  const toastTimer = useRef<number | null>(null);

  useEffect(() => () => {
    if (toastTimer.current !== null) window.clearTimeout(toastTimer.current);
  }, []);

  useEffect(() => {
    if (analysis) {
      window.requestAnimationFrame(() => document.getElementById('analysis-results')?.scrollIntoView({ behavior: 'smooth', block: 'start' }));
    }
  }, [analysis]);

  function showToast(message: string, type: ToastState['type'] = 'success') {
    if (toastTimer.current !== null) window.clearTimeout(toastTimer.current);
    setToast({ message, type });
    toastTimer.current = window.setTimeout(() => setToast(null), 3200);
  }

  function handleRequestChange(value: string) {
    setRequestText(value);
    setErrorMessage(null);
    // Never leave results on screen after the source text has changed.
    if (analysis) {
      setAnalysis(null);
      setBrief(null);
      setCheckedItems({});
    }
  }

  async function handleAnalyze() {
    if (!requestText.trim() || isLoading) return;
    setIsLoading(true);
    setErrorMessage(null);
    setAnalysis(null);
    setBrief(null);
    setCheckedItems({});

    try {
      const result = await analyzeRequest(requestText);
      setAnalysis(result);
      setBrief(structuredClone(result.brief));
      setCheckedItems(Object.fromEntries(result.deliverables_checklist.map((item) => [item.item_id, item.completed])));
    } catch (error) {
      const message = error instanceof ApiRequestError
        ? error.message
        : 'An unexpected error occurred while contacting the BriefReady backend.';
      setErrorMessage(message);
    } finally {
      setIsLoading(false);
    }
  }

  async function handleCopy(text: string, label: string) {
    try {
      await copyText(text);
      showToast(`${label} copied to clipboard.`);
    } catch (error) {
      showToast(error instanceof Error ? error.message : 'Clipboard access failed. Please try again.', 'error');
    }
  }

  function handleChecklistChange(itemId: string, checked: boolean) {
    setCheckedItems((current) => ({ ...current, [itemId]: checked }));
  }

  function handleStartNew() {
    setAnalysis(null);
    setBrief(null);
    setCheckedItems({});
    setErrorMessage(null);
    window.requestAnimationFrame(() => document.getElementById('workspace')?.scrollIntoView({ behavior: 'smooth', block: 'start' }));
  }

  function handleReset() {
    setRequestText('');
    setAnalysis(null);
    setBrief(null);
    setCheckedItems({});
    setErrorMessage(null);
    setToast(null);
    window.requestAnimationFrame(() => {
      document.getElementById('workspace')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      document.getElementById('request-text')?.focus();
    });
  }

  return (
    <div className="app-shell">
      <header className="site-header">
        <a className="brand-lockup" href="#top" aria-label="BriefReady home">
          <span className="brand-mark">BR<span>↗</span></span>
          <span className="brand-name">briefready<span>®</span></span>
        </a>
        <nav className="main-nav" aria-label="Main navigation">
          <a href="#how-it-works">How it works</a>
          <a href="#workspace">Analyse a request</a>
        </nav>
        <div className="header-right"><span className="availability-dot" aria-hidden="true" /><span className="header-status">REQUIREMENTS CLARITY TOOL</span><Button type="button" variant="outline" className="reset-header" onClick={handleReset} disabled={isLoading || (!requestText && !analysis)}>Reset workspace <Icon name="refresh" size={14} /></Button></div>
      </header>

      <main id="top">
        <section className="hero-section">
          <div className="hero-grid-overlay" aria-hidden="true" />
          <div className="hero-content">
            <div className="hero-kicker"><span className="hero-kicker-line" /> A BETTER FIRST BRIEF STARTS HERE</div>
            <h1>Vague in.<br /><em>Clear out.</em></h1>
            <p>Turn the client's first message into a project brief you can actually work from. See what's confirmed, what's unclear and what still needs an answer.</p>
            <a className="hero-link" href="#workspace">Bring a request <Icon name="arrow" size={16} /></a>
          </div>
          <div className="hero-art" aria-label="Conceptual illustration of a client request becoming a structured brief">
            <div className="art-grid" aria-hidden="true" />
            <div className="art-orbit orbit-one" aria-hidden="true" />
            <div className="art-orbit orbit-two" aria-hidden="true" />
            <div className="art-card art-card-source"><div className="art-card-label">INCOMING / 001</div><div className="art-lines"><i /><i /><i /><i /></div><span className="art-quote">“Need a modern site ASAP…”</span></div>
            <div className="art-arrow"><Icon name="arrow" size={25} /></div>
            <div className="art-card art-card-output"><div className="art-card-label">BRIEF / READY</div><div className="art-status-row"><b className="art-dot cyan-dot" /> CONFIRMED</div><div className="art-status-row"><b className="art-dot pink-dot" /> UNCLEAR</div><div className="art-status-row"><b className="art-dot yellow-dot" /> MISSING</div><div className="art-output-rule" /></div>
            <div className="art-sticker">NO<br />GUESS<br />WORK</div>
            <span className="art-coordinate">CONCEPT / SIGNAL → STRUCTURE</span>
          </div>
          <div className="hero-bottomline"><span>01 — PASTE THE REQUEST</span><span>02 — CHECK THE EVIDENCE</span><span>03 — CLARIFY BEFORE COMMITTING</span></div>
        </section>

        <section className="principle-strip" id="how-it-works">
          <div className="principle-title"><span>THE RULE</span><strong>Never make a brief<br />more certain than its source.</strong></div>
          <div className="principle-item"><span className="principle-index">A.</span><div><strong>Confirmed</strong><p>What the client explicitly said.</p></div></div>
          <div className="principle-item"><span className="principle-index">B.</span><div><strong>Unclear</strong><p>What needs an interpretation.</p></div></div>
          <div className="principle-item"><span className="principle-index">C.</span><div><strong>Missing</strong><p>What the request never settled.</p></div></div>
        </section>

        <div className="main-content">
          <RequestComposer
            value={requestText}
            onChange={handleRequestChange}
            onAnalyze={handleAnalyze}
            isLoading={isLoading}
            errorMessage={errorMessage}
            onRetry={handleAnalyze}
            onClear={() => handleRequestChange('')}
          />

          {analysis && brief && (
            <Results
              analysis={analysis}
              brief={brief}
              onBriefChange={setBrief}
              checkedItems={checkedItems}
              onChecklistChange={handleChecklistChange}
              onCopy={handleCopy}
              onStartNew={handleStartNew}
            />
          )}

          {!analysis && !isLoading && !errorMessage && (
            <section className="empty-state" aria-label="What happens next">
              <div className="empty-state-symbol" aria-hidden="true"><span>?</span><i /><b /></div>
              <div><div className="eyebrow">YOUR WORKSPACE IS READY</div><h2>Clarity starts<br /><em>with the source.</em></h2><p>Paste a real client request above. Your analysis will appear here, with every extracted requirement connected back to its original wording.</p></div>
              <span className="empty-state-index">BR / 001</span>
            </section>
          )}
        </div>
      </main>

      <footer className="site-footer">
        <a className="brand-lockup footer-brand" href="#top"><span className="brand-mark">BR<span>↗</span></span><span className="brand-name">briefready<span>®</span></span></a>
        <p>Make every requirement traceable.<br />Make every uncertainty visible.</p>
        <span className="footer-classification">SOURCE FIRST / HUMAN APPROVED</span>
      </footer>

      {toast && <div className={`toast toast-${toast.type}`} role="status" aria-live="polite"><Icon name={toast.type === 'success' ? 'check' : 'alert'} size={17} />{toast.message}<button type="button" aria-label="Dismiss notification" onClick={() => setToast(null)}><Icon name="close" size={15} /></button></div>}
    </div>
  );
}

import React, { useState } from 'react';
import { AlertTriangle, X, ExternalLink } from 'lucide-react';

const STORAGE_KEY = 'sg-disclaimer-dismissed';

/**
 * DisclaimerBanner
 *
 * Displayed globally across all pages. Persists dismissal state in
 * localStorage so returning users are not interrupted on every visit,
 * but always shows on first load.
 *
 * This banner is a legal/ethical requirement for any AI-driven fintech UI.
 */
export const DisclaimerBanner: React.FC = () => {
  const [dismissed, setDismissed] = useState(() =>
    localStorage.getItem(STORAGE_KEY) === 'true'
  );

  if (dismissed) return null;

  const handleDismiss = () => {
    localStorage.setItem(STORAGE_KEY, 'true');
    setDismissed(true);
  };

  return (
    <div
      role="alert"
      aria-live="polite"
      className="w-full bg-amber-500/10 border-b border-amber-500/30 text-amber-200 px-4 py-2"
    >
      <div className="container flex items-start sm:items-center justify-between gap-3">
        <div className="flex items-start sm:items-center gap-2 text-sm leading-snug">
          <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5 sm:mt-0 text-amber-400" />
          <span>
            <strong className="font-semibold text-amber-300">
              Not Financial Advice.
            </strong>{' '}
            StockGenie uses experimental AI models. Predictions are{' '}
            <em>for educational purposes only</em> and must not be used to make
            real investment decisions.{' '}
            <a
              href="https://www.sec.gov/investor/pubs/tenthingstoconsider.htm"
              target="_blank"
              rel="noopener noreferrer"
              className="underline underline-offset-2 hover:text-amber-100 inline-flex items-center gap-0.5"
            >
              Learn about investment risk
              <ExternalLink className="h-3 w-3" />
            </a>
          </span>
        </div>
        <button
          onClick={handleDismiss}
          aria-label="Dismiss disclaimer"
          className="shrink-0 p-1 rounded hover:bg-amber-500/20 transition-colors"
        >
          <X className="h-4 w-4 text-amber-400" />
        </button>
      </div>
    </div>
  );
};

export default DisclaimerBanner;

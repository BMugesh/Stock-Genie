import React from 'react';
import { AlertTriangle, RefreshCw } from 'lucide-react';

interface Props {
  message: string;
  onRetry?: () => void;
}

const ErrorMessage: React.FC<Props> = ({ message, onRetry }) => (
  <div className="bg-destructive/10 border border-destructive/20 rounded-lg p-4 flex items-center gap-3">
    <AlertTriangle className="h-5 w-5 text-destructive shrink-0" />
    <span className="text-sm text-foreground flex-1">{message}</span>
    {onRetry && (
      <button onClick={onRetry} className="flex items-center gap-1 text-xs text-primary hover:underline">
        <RefreshCw className="h-3 w-3" /> Retry
      </button>
    )}
  </div>
);

export default React.memo(ErrorMessage);

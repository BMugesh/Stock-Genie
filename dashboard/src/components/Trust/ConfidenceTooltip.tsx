import React from 'react';
import { HelpCircle, BrainCircuit } from 'lucide-react';
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from '@/components/ui/tooltip';

interface ConfidenceTooltipProps {
  confidence: number;
}

export const ConfidenceTooltip: React.FC<ConfidenceTooltipProps> = ({ confidence }) => {
  const confidencePercent = Math.round(confidence * 100);
  
  // Calculate color intensity based on confidence level
  const isHigh = confidencePercent >= 65;
  const isMedium = confidencePercent >= 50 && confidencePercent < 65;
  const colorClass = isHigh 
    ? "text-emerald-400 drop-shadow-[0_0_8px_rgba(52,211,153,0.5)] bg-emerald-500/10 border-emerald-500/20" 
    : isMedium 
      ? "text-amber-400 drop-shadow-[0_0_8px_rgba(251,191,36,0.5)] bg-amber-500/10 border-amber-500/20"
      : "text-rose-400 drop-shadow-[0_0_8px_rgba(244,63,94,0.5)] bg-rose-500/10 border-rose-500/20";

  return (
    <TooltipProvider>
      <Tooltip delayDuration={300}>
        <TooltipTrigger asChild>
          <div className="group relative inline-flex items-center gap-1.5 cursor-help transition-all duration-300">
            <div className={`px-2 py-0.5 rounded-md border backdrop-blur-md transition-colors ${colorClass}`}>
              <span className="text-sm font-bold tracking-tight font-mono">{confidencePercent}%</span>
            </div>
            <HelpCircle className="h-4 w-4 text-zinc-500 group-hover:text-zinc-300 transition-colors" />
          </div>
        </TooltipTrigger>
        <TooltipContent 
          side="top" 
          className="max-w-[280px] bg-zinc-950/90 backdrop-blur-xl border border-white/10 shadow-[0_0_30px_rgba(0,0,0,0.5)] p-4 rounded-xl"
        >
          <div className="flex items-start gap-3">
            <div className="p-2 bg-indigo-500/20 rounded-lg shrink-0">
              <BrainCircuit className="h-5 w-5 text-indigo-400" />
            </div>
            <div>
              <p className="font-semibold text-zinc-100 mb-1 leading-none text-sm">Model Confidence</p>
              <p className="text-zinc-400 text-xs leading-relaxed">
                The AI is <span className="text-zinc-200 font-medium">{confidencePercent}%</span> certain about this prediction.
                This reflects the historical alignment of technical indicators, sequence patterns, and current market volatility.
              </p>
            </div>
          </div>
        </TooltipContent>
      </Tooltip>
    </TooltipProvider>
  );
};
